"""התחברות: בדיקת האישור החתום של Google, וכניסות.

מי שמתחבר באתר עם חשבון Google מקבל מ-Google "אישור זהות" חתום (ID token, JWT). כאן בודקים אותו ופותחים כניסה:

    verify      האישור אמיתי: חתום במפתח של Google (RS256), ניתן לאפליקציה שלנו (aud), לא פג, הכתובת אומתה,
                והארגון הוא אחד מהמותרים. מחזיר את מה שכתוב בו (email, sub...). כל דבר אחר: AuthError.
    GoogleKeys  המפתחות הציבוריים של Google. נשמרים במחשב (תיקיית העבודה המקומית, לא OneDrive) ומתרעננים פעם
                ביום, או כשמגיע אישור שחתום במפתח שעוד לא מוכר.
    Sessions    כניסות פתוחות, בזיכרון של השרת בלבד: מפתח אקראי ← מייל, עד SESSION_HOURS שעות. נשמר רק גיבוב
                של המפתח. הפעלה מחדש של השרת סוגרת את כולן, חוץ מעדכון עצמי: השרת שנעצר מוסר אותן לשרת שעולה
                במקומו (hand_over, take_over; מתן, 2026-12-31: כל עדכון ניתק את כולם מ-Google, כמה פעמים ביום).
    sign_in     הכול יחד: אישור תקין + המייל ברשימת ההרשאות (moodle/access.py) + החשבון הוא זה שרשום ליד המייל
                ← כניסה. כל ניסיון נרשם ב-`Access/Sign-in log/<מחשב>.jsonl`.

המודול לא יודע דבר על HTTP ועל השרת: עדיין אף אחד לא קורא לו (השער בשרת נבנה בנפרד). בלי מזהה אפליקציה
(GOOGLE_CLIENT_ID) אי אפשר להתחבר בכלל.

בדיקת החתימה כתובה כאן בלי ספרייה חיצונית (אין מה להתקין במחשבי הצוות): RSA עם PKCS#1 v1.5 ו-SHA-256 הוא
חישוב אחד, pow(חתימה, e, n), והשוואה מלאה מול הבלוק שאמור להתקבל. tests/dashboard/test_auth.py בודק אותה גם מול
אישור שנחתם ב-OpenSSL.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import socket
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from moodle import access, atomic, paths

# מזהה האפליקציה שנרשמה ב-Google (לא סוד: הדפדפן של כל מי שנכנס רואה אותו). הפרויקט bodek-hacham בארגון
# post.bgu.ac.il; נרשם 2026-12-18. GOOGLE_CLIENT_ID ב-.env גובר (לניסוי, או לרישום אחר).
# המזהה לבדו לא מפעיל דבר: כל עוד אין רשימת הרשאות (moodle/access.py) אין התחברות.
CLIENT_ID = "485909408216-7k6uunkrojbrsqutoedtuccufrgamp2f.apps.googleusercontent.com"
ISSUERS = ("accounts.google.com", "https://accounts.google.com")
KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
KEYS_FILE = "Google sign-in keys.json"   # בתיקיית העבודה המקומית
KEYS_MAX_AGE_S = 24 * 3600
KEYS_RETRY_S = 300                        # מפתח לא מוכר: לא שואלים את Google שוב לפני שעברו 5 דקות
DOMAINS = ("*",)  # כל חשבון Google שכתובתו ברשימת ההרשאות (אורי, 2026-12-21: חלק מהצוות ב-Gmail). SIGN_IN_DOMAINS ב-.env מגביל
                  # לארגונים, למשל "post.bgu.ac.il,bgu.ac.il"; הרישום ב-Google צריך להיות External כדי ש-Gmail ייכנס
CLOCK_SKEW_S = 60
MIN_KEY_BITS = 2048
SESSION_HOURS = 24
HANDOVER_FILE = "Open sign-ins.json"      # בתיקיית העבודה המקומית, רק לרגע ההחלפה: נמחק כשהשרת החדש קורא אותו
HANDOVER_S = 15 * 60                      # ישן מזה: לא עדכון שנגמר עכשיו, ולכן לא פותחים ממנו כניסות
MAX_SESSIONS = 200
MAX_TOKEN_CHARS = 8192
# DigestInfo של SHA-256 (RFC 8017, 9.2): מה שבא לפני הגיבוב בתוך הבלוק החתום
_SHA256_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


class AuthError(Exception):
    """ההתחברות נדחתה. `reason` קצר לקוד וליומן; ההודעה בעברית, למסך."""

    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason


def client_id() -> str:
    return (os.environ.get("GOOGLE_CLIENT_ID") or CLIENT_ID).strip()


def domains() -> tuple[str, ...]:
    raw = os.environ.get("SIGN_IN_DOMAINS")
    return tuple(d.strip().lower() for d in raw.split(",") if d.strip()) if raw else DOMAINS


# ---------- האישור של Google ----------
def _b64(text: str) -> bytes:
    if not isinstance(text, str) or not text or set(text) - set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"):
        raise ValueError("not base64url")
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _signature_ok(signed: bytes, signature: bytes, n: int, e: int) -> bool:
    """חתימת RS256 (RSASSA-PKCS1-v1_5 עם SHA-256) על `signed`, מול המפתח הציבורי (n, e)."""
    k = (n.bit_length() + 7) // 8
    if n.bit_length() < MIN_KEY_BITS or e < 3 or e % 2 == 0 or len(signature) != k:
        return False
    s = int.from_bytes(signature, "big")
    if s >= n:
        return False
    digest = hashlib.sha256(signed).digest()
    expected = b"\x00\x01" + b"\xff" * (k - 3 - len(_SHA256_PREFIX) - len(digest)) + b"\x00" + _SHA256_PREFIX + digest
    return hmac.compare_digest(pow(s, e, n).to_bytes(k, "big"), expected)


def verify(token: str, keys: dict, *, audience: str, allowed_domains: tuple[str, ...] = DOMAINS, now: float | None = None) -> dict:
    """מה שכתוב באישור (email באותיות קטנות, sub, name, hd), אחרי שכל הבדיקות עברו. AuthError אחרת.

    keys: {kid: (n, e)}, המפתחות הציבוריים של Google."""
    bad = AuthError("bad_token", "האישור מ-Google לא תקין. אפשר לנסות להתחבר שוב.")
    if not audience:
        raise AuthError("not_configured", "ההתחברות עוד לא הוגדרה במערכת.")
    if not isinstance(token, str) or len(token) > MAX_TOKEN_CHARS or token.count(".") != 2:
        raise bad
    head64, body64, sig64 = token.split(".")
    try:
        head, claims, signature = json.loads(_b64(head64)), json.loads(_b64(body64)), _b64(sig64)
    except ValueError:
        raise bad from None
    if not isinstance(head, dict) or not isinstance(claims, dict) or head.get("alg") != "RS256":
        raise bad  # רק RS256: לא "none", ולא HS256 עם המפתח הציבורי כסוד
    key = keys.get(head.get("kid")) if isinstance(head.get("kid"), str) else None
    if key is None:
        raise AuthError("unknown_key", "האישור חתום במפתח שלא מוכר. אפשר לנסות להתחבר שוב.")
    if not _signature_ok(f"{head64}.{body64}".encode("ascii"), signature, *key):
        raise bad
    # מכאן האישור באמת מ-Google. עכשיו: האם הוא בשבילנו, בתוקף, ושל חשבון שמותר
    now = time.time() if now is None else now
    exp, iat = claims.get("exp"), claims.get("iat")
    if claims.get("iss") not in ISSUERS or claims.get("aud") != audience:
        raise AuthError("not_for_us", "האישור מ-Google לא ניתן למערכת הזו.")
    if not isinstance(exp, (int, float)) or isinstance(exp, bool) or exp + CLOCK_SKEW_S < now:
        raise AuthError("expired", "האישור מ-Google פג. צריך להתחבר שוב.")
    if isinstance(iat, (int, float)) and not isinstance(iat, bool) and iat - CLOCK_SKEW_S > now:
        raise AuthError("expired", "השעון במחשב לא מכוון, ולכן אי אפשר לבדוק את האישור מ-Google.")
    email, sub = claims.get("email"), claims.get("sub")
    if not isinstance(email, str) or not isinstance(sub, str) or not sub or claims.get("email_verified") is not True:
        raise AuthError("unverified", "Google לא אישר את כתובת המייל של החשבון הזה.")
    try:
        email = access.email_of(email)
    except access.AccessError:
        raise AuthError("unverified", "Google לא אישר את כתובת המייל של החשבון הזה.") from None
    hd = claims.get("hd")
    if "*" not in allowed_domains and (not isinstance(hd, str) or hd.lower() not in allowed_domains):
        raise AuthError("other_account", "החשבון הזה לא שייך לארגון שמותר להתחבר ממנו.")
    return {"email": email, "sub": sub, "name": str(claims.get("name") or "")[:80], "hd": hd if isinstance(hd, str) else ""}


# ---------- המפתחות של Google ----------
def _fetch_keys() -> dict:
    with urllib.request.urlopen(KEYS_URL, timeout=15) as r:  # noqa: S310 (כתובת קבועה של Google)
        return json.loads(r.read(1_000_000))


def _parse_keys(jwks) -> dict:
    out = {}
    for k in jwks.get("keys", []) if isinstance(jwks, dict) else []:
        try:
            if k.get("kty") == "RSA" and k.get("alg", "RS256") == "RS256" and isinstance(k.get("kid"), str):
                out[k["kid"]] = (int.from_bytes(_b64(k["n"]), "big"), int.from_bytes(_b64(k["e"]), "big"))
        except (ValueError, KeyError, AttributeError, TypeError):
            continue
    return out


class GoogleKeys:
    """המפתחות הציבוריים של Google, לפי kid. `get(kid)` מרענן מ-Google כשהם ישנים או כשה-kid לא מוכר."""

    def __init__(self, cache: Path | None = None, fetch=_fetch_keys):
        self._cache = Path(cache) if cache else paths.work_dir() / KEYS_FILE
        self._fetch = fetch
        self._lock = threading.Lock()
        self._keys: dict = {}
        self._at = 0.0      # מתי הובאו מ-Google
        self._asked = 0.0   # מתי שאלנו את Google בפעם האחרונה (גם אם נכשל)
        saved = atomic.read_json(self._cache, {})
        if isinstance(saved, dict) and isinstance(saved.get("at"), (int, float)):
            self._keys, self._at = _parse_keys(saved.get("jwks")), float(saved["at"])

    def _refresh(self, now: float) -> None:
        self._asked = now
        try:
            jwks = self._fetch()
            keys = _parse_keys(jwks)
        except Exception:  # אין רשת, תשובה משובשת: נשארים עם מה שיש
            return
        if keys:
            self._keys, self._at = keys, now
            try:
                atomic.write_json_atomic(self._cache, {"at": now, "jwks": jwks})
            except OSError:
                pass

    def get(self, kid: str | None = None, now: float | None = None) -> dict:
        """כל המפתחות. אם `kid` ניתן ולא מוכר, או שהמפתחות ישנים, קודם שואלים את Google (לא יותר מפעם ב-KEYS_RETRY_S)."""
        now = time.time() if now is None else now
        with self._lock:
            stale = now - self._at > KEYS_MAX_AGE_S
            if (stale or (kid is not None and kid not in self._keys)) and now - self._asked >= KEYS_RETRY_S:
                self._refresh(now)
            return dict(self._keys)


def kid_of(token) -> str | None:
    """ה-kid שכתוב בראש האישור (לפני שנבדק דבר), כדי לדעת איזה מפתח לבקש."""
    try:
        kid = json.loads(_b64(token.split(".")[0])).get("kid")
        return kid if isinstance(kid, str) else None
    except (ValueError, AttributeError, IndexError):
        return None


# ---------- כניסות ----------
class Sessions:
    """כניסות פתוחות בזיכרון. המפתח שהדפדפן מחזיק אקראי (256 ביט); כאן נשמר רק הגיבוב שלו."""

    def __init__(self, hours: float = SESSION_HOURS):
        self._ttl = hours * 3600
        self._lock = threading.Lock()
        self._open: dict[str, tuple[str, float]] = {}  # גיבוב המפתח ← (מייל, עד מתי)

    @staticmethod
    def _h(key) -> str:
        return hashlib.sha256(str(key).encode("utf-8", "replace")).hexdigest()

    def open(self, email: str, now: float | None = None) -> tuple[str, float]:
        """פותח כניסה ומחזיר (המפתח לדפדפן, עד מתי היא תקפה)."""
        now = time.time() if now is None else now
        key, until = secrets.token_urlsafe(32), now + self._ttl
        with self._lock:
            self._open = {h: v for h, v in self._open.items() if v[1] > now}
            while len(self._open) >= MAX_SESSIONS:  # הישנה ביותר יוצאת
                del self._open[min(self._open, key=lambda h: self._open[h][1])]
            self._open[self._h(key)] = (email, until)
        return key, until

    def who(self, key, now: float | None = None) -> str | None:
        """המייל שמאחורי המפתח, או None כשאין כניסה כזו או שהיא פגה."""
        if not key or not isinstance(key, str):
            return None
        now = time.time() if now is None else now
        with self._lock:
            found = self._open.get(self._h(key))
            if found and found[1] <= now:
                del self._open[self._h(key)]
                found = None
        return found[0] if found else None

    def hand_over(self, path: Path, now: float | None = None) -> None:
        """השרת נעצר כדי להתעדכן: הכניסות הפתוחות לקובץ מקומי. גיבובים בלבד, שאי אפשר להיכנס איתם."""
        now = time.time() if now is None else now
        with self._lock:
            mine = {h: list(v) for h, v in self._open.items() if v[1] > now}
        try:
            atomic.write_json_atomic(path, {"at": now, "open": mine})
        except OSError:
            pass  # מתחברים שוב, כמו אחרי כל הפעלה

    def take_over(self, path: Path, now: float | None = None) -> None:
        """השרת שעלה אחרי עדכון ממשיך את הכניסות, כל אחת עד הזמן שלה. הקובץ נמחק תמיד, גם כשהוא ישן או פגום."""
        now = time.time() if now is None else now
        data = atomic.read_json(path, None)
        try:
            path.unlink(missing_ok=True)
        except OSError:
            return  # קובץ שלא נמחק היה פותח כניסות גם בהפעלה הבאה
        try:
            if not 0 <= now - data["at"] <= HANDOVER_S:
                return
            kept = {str(h): (str(email), float(until)) for h, (email, until) in data["open"].items()
                    if now < until <= now + self._ttl}
        except (TypeError, KeyError, ValueError, AttributeError):
            return
        with self._lock:
            self._open.update(kept)

    def close(self, key) -> None:
        with self._lock:
            self._open.pop(self._h(key), None)

    def close_all(self, email: str) -> int:
        """סוגר את כל הכניסות של אדם במחשב הזה (למשל כשהוסר מהרשימה). מחזיר כמה נסגרו."""
        with self._lock:
            mine = [h for h, v in self._open.items() if v[0] == email]
            for h in mine:
                del self._open[h]
        return len(mine)


# ---------- התחברות ----------
def sign_in(root: Path, token: str, keys: GoogleKeys, sessions: Sessions, now: float | None = None) -> dict:
    """אישור של Google ← כניסה. מחזיר {"key", "until", "person"} או מעלה AuthError. כל ניסיון נרשם ביומן."""
    try:
        who = verify(token, keys.get(kid_of(token), now), audience=client_id(), allowed_domains=domains(), now=now)
    except AuthError as e:
        _log(root, "refused", e.reason)
        raise
    email = who["email"]
    try:
        person = access.person(root, email)
    except access.Broken as e:
        _log(root, "refused", "broken_list")
        raise AuthError("broken_list", str(e)) from None
    if person is None:
        # מי שלא ברשימה (אולי סטודנט): המייל שלו לא נכתב לתיקייה המשותפת, רק טביעה קצרה שלו
        _log(root, "refused", "not_listed", who=hashlib.sha256(email.encode()).hexdigest()[:12])
        raise AuthError("not_listed", "אין לך הרשאה למערכת. אפשר לפנות למנהל.")
    if not access.bind(root, email, who["sub"]):
        _log(root, "refused", "other_account_same_address", who=email)
        raise AuthError("other_account_same_address",
                        "הכתובת הזו רשומה על חשבון Google אחר. המנהל צריך לאשר את החשבון החדש.")
    key, until = sessions.open(email, now)
    _log(root, "signed_in", "", who=email)
    return {"key": key, "until": until, "person": person}


def current(root: Path, key, sessions: Sessions, now: float | None = None) -> dict | None:
    """השורה של מי שמחזיק את המפתח, כפי שהיא ברשימה עכשיו. None כשאין כניסה, או כשהוא כבר לא ברשימה
    (ואז הכניסה נסגרת). access.Broken עולה כמו שהיא: רשימה פגומה נועלת."""
    email = sessions.who(key, now)
    if email is None:
        return None
    person = access.person(root, email)
    if person is None:
        sessions.close(key)
    return person


def _log(root: Path, action: str, reason: str, **details) -> None:
    """שורה ביומן הכניסות של המחשב הזה. רק כשיש רשימת הרשאות (אחרת אין תיקיית Access), ואף פעם לא מפיל התחברות."""
    try:
        if not access.enabled(root):
            return
        path = access.folder(root) / paths.SIGN_IN_LOG / (socket.gethostname() + ".jsonl")
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"at": datetime.now().astimezone().isoformat(timespec="seconds"), "pc": socket.gethostname(),
                 "action": action, **({"reason": reason} if reason else {}), **details}
        with path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass
