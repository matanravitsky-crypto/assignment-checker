"""רשימת ההרשאות: מי רשאי להיכנס למערכת, באיזה תפקיד, לאילו קורסים ומה מותר לו.

הרשימה היא קובץ אחד בתיקייה המשותפת, `Access/Permissions.json`, ורק מנהל משנה אותה (דרך הפונקציות כאן).
כל שינוי נרשם גם ב-`Access/Permissions log/<מי>.jsonl`, קובץ לכל מנהל, רק מוסיפים שורות.

שלושה תפקידים:
    admin   מנהל: הכול, כולל שינוי הרשימה עצמה. תמיד יש לפחות אחד.
    editor  עורך: עובד על המטלות בקורסים שלו. `can` אומר אילו פעולות (EDITOR_CAN); בלי `can` = כולן.
    viewer  צופה: רק מסתכל, בקורסים שלו. `sees` אומר על מה (VIEWER_SEES); "progress" תמיד.
`courses` חסר = כל הקורסים. למנהל אין הגבלות.

כל עוד הקובץ לא קיים (`enabled` מחזיר False) אין הרשאות והמערכת עובדת כמו לפני כן. קובץ שקיים ולא נקרא
נועל את כולם (`Broken`), ולא פותח: רשימה פגומה אף פעם לא נחשבת "אין רשימה".

המודול הזה לא יודע איך אדם מזדהה (Google) ולא מה השרת עושה עם התשובה: הוא רק שומר את הרשימה ועונה
"מותר או אסור" (`allows`). כתובת המייל כאן היא מה שכבר אומת במקום אחר.
"""
from __future__ import annotations

import json
import re
import socket
from datetime import datetime, timedelta
from pathlib import Path

from . import atomic, paths

ROLES = ("admin", "editor", "viewer")
EDITOR_CAN = ("pull", "grade", "review", "rubric", "reports", "return")  # מה עורך יכול לעשות
VIEWER_SEES = ("progress", "stats", "reports", "works")                   # מה צופה יכול לראות
NEW_VIEWER_SEES = ("progress", "stats")                                   # ברירת המחדל לצופה חדש
SETUP = "setup"                                                           # מי "הוסיף" את המנהל הראשון

_EMAIL = re.compile(r"^[a-z0-9][a-z0-9._%+-]*@[a-z0-9-]+(\.[a-z0-9-]+)+$")


class AccessError(ValueError):
    """בקשה שאי אפשר לבצע (מי שמבקש אינו מנהל, מייל לא תקין, המנהל האחרון...). ההודעה בעברית, למסך."""


class Broken(AccessError):
    """קובץ ההרשאות קיים אבל לא נקרא או לא תקין. עד שמתקנים אותו אף אחד לא נכנס."""


# ---------- הקבצים ----------
def folder(root: Path) -> Path:
    return Path(root) / paths.ACCESS


def file(root: Path) -> Path:
    return folder(root) / paths.PERMISSIONS


def enabled(root: Path) -> bool:
    """האם יש רשימת הרשאות. בלי רשימה המערכת פתוחה כמו לפני שההרשאות נבנו."""
    return file(root).exists()


def conflicts(root: Path) -> list[str]:
    """עותקי התנגשות ש-OneDrive יצר לקובץ ההרשאות (שני מנהלים שינו בשני מחשבים לפני סנכרון). אדם צריך להכריע."""
    d = folder(root)
    if not d.is_dir():
        return []
    stem, suffix = Path(paths.PERMISSIONS).stem, Path(paths.PERMISSIONS).suffix
    return sorted(p.name for p in d.iterdir()
                  if p.is_file() and p.name != paths.PERMISSIONS and p.name.startswith(stem) and p.suffix == suffix)


def email_of(text) -> str:
    """כתובת מייל בצורה אחת: בלי רווחים, באותיות קטנות. AccessError כשזו לא כתובת."""
    email = str(text or "").strip().lower()
    if not _EMAIL.match(email):
        raise AccessError("כתובת המייל לא תקינה.")
    return email


# ---------- קריאה ----------
def read(root: Path) -> list[dict]:
    """כל האנשים ברשימה. רשימה ריקה כשאין קובץ. Broken כשהקובץ קיים ולא תקין."""
    path = file(root)
    try:
        st = path.stat()
    except OSError:
        return []
    sig = (st.st_mtime_ns, st.st_size)
    hit = _read_cache.get(str(path))
    if hit and hit[0] == sig:  # השרת שואל בכל בקשה: קובץ שלא השתנה לא נקרא שוב
        return [dict(p) for p in hit[1]]
    out = _load(path)
    _read_cache[str(path)] = (sig, out)
    return [dict(p) for p in out]


_read_cache: dict[str, tuple[tuple[int, int], list[dict]]] = {}


def _load(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        people = data["people"]
        if not isinstance(people, list) or not people:
            raise ValueError("no people")
        out = [_checked(p) for p in people]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Broken("קובץ ההרשאות לא תקין, ולכן אף אחד לא יכול להיכנס עד שמנהל מתקן אותו.") from e
    emails = [p["email"] for p in out]
    if len(set(emails)) != len(emails) or not any(p["role"] == "admin" for p in out):
        raise Broken("קובץ ההרשאות לא תקין (מייל שמופיע פעמיים, או אין מנהל), ולכן אף אחד לא יכול להיכנס.")
    return out


def person(root: Path, email) -> dict | None:
    """השורה של האדם ברשימה, או None כשהוא לא ברשימה (או כשהמייל אינו כתובת)."""
    try:
        email = email_of(email)
    except AccessError:
        return None
    return next((p for p in read(root) if p["email"] == email), None)


def allows(who: dict | None, need: str, course: str | None = None) -> bool:
    """האם לאדם הזה (שורה מהרשימה) מותר `need`, בקורס `course` אם הפעולה שייכת לקורס.

    need:  "signed"        כל מי שברשימה
           "admin"         מנהל בלבד
           "can:<פעולה>"   פעולה של עורך (EDITOR_CAN)
           "sees:<דבר>"    דבר שצופה יכול לראות (VIEWER_SEES); עורך רואה הכול בקורסים שלו
    דרישה שלא מוכרת אסורה לכל מי שאינו מנהל.
    """
    if not who or who.get("role") not in ROLES:
        return False
    if who["role"] == "admin":
        return True
    if need == "admin":
        return False
    if course is not None and who.get("courses") is not None and course not in who["courses"]:
        return False
    if need == "signed":
        return True
    kind, _, what = need.partition(":")
    if kind == "sees" and what in VIEWER_SEES:
        return who["role"] == "editor" or what == "progress" or what in (who.get("sees") or ())
    if kind == "can" and what in EDITOR_CAN and who["role"] == "editor":
        return who.get("can") is None or what in who["can"]
    return False


def sees_course(who: dict | None, course: str) -> bool:
    """האם הקורס הזה מוצג לאדם בכלל."""
    return allows(who, "signed", course)


# ---------- שינוי (מנהל בלבד) ----------
def init(root: Path, email, name: str = "") -> dict:
    """יוצר את הרשימה עם המנהל הראשון. מסרב כשכבר יש רשימה: משם והלאה רק מנהל משנה."""
    with atomic.process_lock(str(file(root))):
        if enabled(root):
            raise AccessError("כבר יש רשימת הרשאות. רק מנהל יכול לשנות אותה.")
        first = _person(email_of(email), name, "admin", None, None, None, SETUP)
        _write(root, [first])
        _log(root, SETUP, "init", first["email"], after=first)
        return first


def add(root: Path, by, email, name: str = "", role: str = "viewer", *, courses=None, can=None, sees=None) -> dict:
    """מנהל מוסיף אדם. AccessError כשהמייל כבר ברשימה."""
    with atomic.process_lock(str(file(root))):
        people, by = _as_admin(root, by)
        email = email_of(email)
        if any(p["email"] == email for p in people):
            raise AccessError("המייל הזה כבר ברשימה. אפשר לשנות את התפקיד שלו.")
        new = _person(email, name, role, courses, can, sees, by)
        _write(root, people + [new])
        _log(root, by, "add", email, after=new)
        return new


def change(root: Path, by, email, **fields) -> dict:
    """מנהל משנה שם, תפקיד, קורסים או הגדרות של אדם. רק השדות שניתנו משתנים. מסרב להוריד את המנהל האחרון."""
    unknown = set(fields) - {"name", "role", "courses", "can", "sees"}
    if unknown:
        raise AccessError(f"אי אפשר לשנות: {', '.join(sorted(unknown))}.")
    with atomic.process_lock(str(file(root))):
        people, by = _as_admin(root, by)
        email = email_of(email)
        old = next((p for p in people if p["email"] == email), None)
        if old is None:
            raise AccessError("המייל הזה לא ברשימה.")
        role = fields.get("role", old["role"])
        new = _person(email, fields.get("name", old.get("name", "")), role,
                      fields.get("courses", old.get("courses")),
                      fields.get("can", old.get("can") if role == old["role"] else None),
                      fields.get("sees", old.get("sees") if role == old["role"] else None),
                      old.get("added_by", by))
        new["added_at"] = old.get("added_at", new["added_at"])
        if old.get("sub"):
            new["sub"] = old["sub"]
        rest = [p for p in people if p["email"] != email]
        if old["role"] == "admin" and role != "admin" and not any(p["role"] == "admin" for p in rest):
            raise AccessError("זה המנהל האחרון. קודם ממנים מנהל אחר, ואז אפשר לשנות את התפקיד שלו.")
        _write(root, [new if p["email"] == email else p for p in people])
        _log(root, by, "change", email, before=old, after=new)
        return new


def remove(root: Path, by, email) -> dict:
    """מנהל מסיר אדם מהרשימה. מסרב להסיר את המנהל האחרון."""
    with atomic.process_lock(str(file(root))):
        people, by = _as_admin(root, by)
        email = email_of(email)
        old = next((p for p in people if p["email"] == email), None)
        if old is None:
            raise AccessError("המייל הזה לא ברשימה.")
        rest = [p for p in people if p["email"] != email]
        if not any(p["role"] == "admin" for p in rest):
            raise AccessError("זה המנהל האחרון. קודם ממנים מנהל אחר, ואז אפשר להסיר אותו.")
        _write(root, rest)
        _log(root, by, "remove", email, before=old)
        return old


def transfer(root: Path, by, email) -> dict:
    """מנהל מעביר את הניהול לאדם שכבר ברשימה: הוא נעשה מנהל, ומי שהעביר נעשה עורך של הכול, בכתיבה אחת
    (אין רגע בלי מנהל, ואין רגע שבו רק אחד מהשניים נכתב). מי שרוצה שני מנהלים משנה תפקיד ב-`change`."""
    with atomic.process_lock(str(file(root))):
        people, by = _as_admin(root, by)
        email = email_of(email)
        if email == by:
            raise AccessError("הניהול כבר אצלך.")
        old = next((p for p in people if p["email"] == email), None)
        if old is None:
            raise AccessError("המייל הזה לא ברשימה. קודם מוסיפים את האדם, ואז מעבירים אליו את הניהול.")
        new = {k: v for k, v in old.items() if k not in ("courses", "can", "sees")} | {"role": "admin"}
        out = []
        for p in people:
            if p["email"] == email:
                out.append(new)
            elif p["email"] == by:
                out.append({k: v for k, v in p.items() if k not in ("courses", "can", "sees")} | {"role": "editor"})
            else:
                out.append(p)
        _write(root, out)
        _log(root, by, "transfer", email, before=old, after=new)
        return new


def bind(root: Path, email, sub: str) -> bool:
    """בכניסה הראשונה: רושם את המספר הקבוע של החשבון (sub) ליד המייל. מחזיר True כשהחשבון הוא זה שרשום
    (או נרשם עכשיו), False כשליד המייל כבר רשום חשבון אחר: אותה כתובת, אדם אחר, ולא נכנסים עד שמנהל מאשר
    (`forget_account`)."""
    sub = str(sub or "").strip()
    if not sub:
        return False
    with atomic.process_lock(str(file(root))):
        people = read(root)
        email = email_of(email)
        who = next((p for p in people if p["email"] == email), None)
        if who is None:
            return False
        if who.get("sub"):
            return who["sub"] == sub
        who["sub"] = sub
        _write(root, people)
        _log(root, email, "first_sign_in", email)
        return True


def forget_account(root: Path, by, email) -> dict:
    """מנהל מאשר שהכתובת עברה לחשבון אחר: המספר הקבוע נמחק, והכניסה הבאה רושמת את החדש."""
    with atomic.process_lock(str(file(root))):
        people, by = _as_admin(root, by)
        email = email_of(email)
        who = next((p for p in people if p["email"] == email), None)
        if who is None:
            raise AccessError("המייל הזה לא ברשימה.")
        who.pop("sub", None)
        _write(root, people)
        _log(root, by, "forget_account", email)
        return who


def history(root: Path) -> list[dict]:
    """כל שינויי ההרשאות, מהישן לחדש."""
    out = []
    d = folder(root) / paths.PERMISSIONS_LOG
    for path in sorted(d.glob("*.jsonl")) if d.is_dir() else []:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if isinstance(entry, dict):
                out.append(entry)
    return sorted(out, key=lambda e: str(e.get("at", "")))


# ---------- פנימי ----------
def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


_last_log: datetime | None = None


def _log_time() -> str:
    """השעה לשורה ביומן. שתי שורות מאותו תהליך אף פעם לא מקבלות אותה שעה (השעון של ווינדוס גס), אז הסדר נשמר."""
    global _last_log
    now = datetime.now().astimezone()
    if _last_log is not None and now <= _last_log:
        now = _last_log + timedelta(microseconds=1)
    _last_log = now
    return now.isoformat(timespec="microseconds")


def _names(value, allowed: tuple, what: str) -> list[str] | None:
    if value is None:
        return None
    if isinstance(value, str) or not all(isinstance(v, str) for v in value):
        raise AccessError(f"{what}: צריך רשימה.")
    bad = [v for v in value if v not in allowed]
    if bad:
        raise AccessError(f"{what}: לא מוכר: {', '.join(bad)}.")
    return [v for v in allowed if v in value]  # בסדר קבוע, בלי כפילויות


def _courses(value) -> list[str] | None:
    if value is None:
        return None
    if isinstance(value, str) or not all(isinstance(v, str) and v.strip() for v in value):
        raise AccessError("קורסים: צריך רשימה של שמות קורסים.")
    if any(c in v for v in value for c in "/\\") or any(v.strip() in (".", "..") for v in value):
        raise AccessError("קורסים: שם של קורס הוא שם של תיקייה אחת, בלי / ובלי נקודות בלבד.")
    return sorted({v.strip() for v in value})


def _person(email: str, name, role: str, courses, can, sees, added_by: str) -> dict:
    """שורה תקינה ברשימה. למנהל אין הגבלות; לעורך רק `can`; לצופה רק `sees` (ו-"progress" תמיד)."""
    if role not in ROLES:
        raise AccessError("התפקיד צריך להיות מנהל, עורך או צופה.")
    who = {"email": email, "name": str(name or "").strip()[:80], "role": role}
    can, sees = _names(can, EDITOR_CAN, "פעולות"), _names(sees, VIEWER_SEES, "מה רואים")  # נבדקים בכל תפקיד
    if role != "admin":
        courses = _courses(courses)
        if courses is not None:
            who["courses"] = courses
    if role == "editor":
        if can is not None:
            who["can"] = can
    if role == "viewer":
        sees = NEW_VIEWER_SEES if sees is None else sees
        who["sees"] = [s for s in VIEWER_SEES if s in sees or s == "progress"]
    who["added_by"], who["added_at"] = added_by, _now()
    return who


def _checked(raw) -> dict:
    """שורה כפי שנקראה מהקובץ, אחרי בדיקה. ValueError כשהיא לא תקינה (ואז כל הקובץ Broken)."""
    if not isinstance(raw, dict):
        raise ValueError("not a person")
    who = _person(email_of(raw.get("email")), raw.get("name", ""), raw.get("role"), raw.get("courses"),
                  raw.get("can"), raw.get("sees") if raw.get("role") == "viewer" else None, str(raw.get("added_by", "")))
    who["added_at"] = str(raw.get("added_at", ""))
    if raw.get("sub"):
        who["sub"] = str(raw["sub"])
    return who


def _as_admin(root: Path, by) -> tuple[list[dict], str]:
    """הרשימה, והמייל של מי שמבקש, אחרי שנבדק שהוא מנהל ברשימה כפי שהיא עכשיו על הדיסק."""
    people = read(root)
    if not people:
        raise AccessError("עוד אין רשימת הרשאות.")
    try:
        by = email_of(by)
    except AccessError:
        by = ""
    if not any(p["email"] == by and p["role"] == "admin" for p in people):
        raise AccessError("רק מנהל יכול לשנות הרשאות.")
    return people, by


def _write(root: Path, people: list[dict]) -> None:
    atomic.write_json_atomic(file(root), {"changed_at": _now(), "people": people})


def _log(root: Path, by: str, action: str, email: str, **details) -> None:
    """שורה ביומן השינויים, בקובץ של מי ששינה. יומן שלא נכתב לא מבטל שינוי שכבר נשמר."""
    entry = {"at": _log_time(), "by": by, "pc": socket.gethostname(), "action": action, "email": email,
             **{k: {f: v for f, v in d.items() if f != "sub"} for k, d in details.items()}}
    path = folder(root) / paths.PERMISSIONS_LOG / (re.sub(r"[^a-z0-9._@-]", "_", by.lower()) + ".jsonl")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass
