"""רשימת ההרשאות: מי רשאי להיכנס למערכת, באיזה תפקיד, לאילו קורסים ומה מותר לו.

הרשימה היא קובץ אחד בתיקייה המשותפת, `Access/Permissions.json`, ורק מנהל משנה אותה (דרך הפונקציות כאן).
כל שינוי נרשם גם ב-`Access/Permissions log/<מי>.jsonl`, קובץ לכל מנהל, רק מוסיפים שורות.

התפקידים (Ori, 2026-12-21: "אדמין, מנהל קורס, בודק תרגילים"):
    admin    אדמין: הכול, בכל הקורסים: הוספת קורס, מינוי מנהלי קורס, שינוי הרשימה כולה. תמיד יש לפחות אחד.
    manager  מנהל קורס: כל העבודה בקורסים שלו, וגם הוספה והסרה של בודקים בקורסים שלו (ורק בהם).
    editor   בודק תרגילים: כל העבודה בקורסים שלו (משיכה, מחוון, בדיקה, דוחות, החזרה). לא נותן הרשאות.
             `can` (EDITOR_CAN) יכול לצמצם את הפעולות שלו; בלי `can` = כולן. האתר לא מציע את זה.
    viewer   צופה: רק מסתכל, בקורסים שלו (`sees`, VIEWER_SEES). נשאר בשרת, והאתר לא מציע אותו כרגע.
`courses` חסר = כל הקורסים. לאדמין אין הגבלות.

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

ROLES = ("admin", "manager", "editor", "viewer")
GRANTS = ("admin", "manager")                                            # מי נותן הרשאות (מנהל קורס: רק בקורסים שלו)
EDITOR_CAN = ("pull", "grade", "review", "rubric", "reports", "return")  # מה עורך יכול לעשות
VIEWER_SEES = ("progress", "stats", "reports", "works")                   # מה צופה יכול לראות
NEW_VIEWER_SEES = ("progress", "stats")                                   # ברירת המחדל לצופה חדש
class _Setup(str):
    """מי שיושב ליד התיקייה עצמה (שורת הפקודה). נבדק לפי העצם עצמו (`is`), כך שמחרוזת "setup" שהגיעה מבחוץ אינה הוא."""


SETUP = _Setup("setup")                                                   # מי "הוסיף" את האדמין הראשון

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
           "admin"         אדמין בלבד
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
    if course is not None:
        course = paths.course_name(course)   # a course id ("2026-2027/A/Linear Algebra") or its name: the same course
    if course is not None and who.get("courses") is not None and course not in who["courses"]:
        return False
    if need == "signed":
        return True
    kind, _, what = need.partition(":")
    if kind == "sees" and what in VIEWER_SEES:
        return who["role"] in ("manager", "editor") or what == "progress" or what in (who.get("sees") or ())
    if kind == "can" and what in EDITOR_CAN:
        if who["role"] == "manager":
            return True
        return who["role"] == "editor" and (who.get("can") is None or what in who["can"])
    return False


def manages(who: dict | None, course: str | None = None) -> bool:
    """האם האדם נותן הרשאות (בקורס הזה, אם ניתן): אדמין בכול, מנהל קורס בקורסים שלו."""
    if not who or who.get("role") not in GRANTS:
        return False
    return (who["role"] == "admin" or course is None or who.get("courses") is None
            or paths.course_name(course) in who["courses"])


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
    """אדמין מוסיף אדם; מנהל קורס מוסיף בודק לקורסים שלו. AccessError כשהמייל כבר ברשימה.
    מנהל קורס שמוסיף מי שכבר בודק בקורסים אחרים: הקורסים שלו מתווספים לבודק (הוא לא רואה אותו ברשימה שלו)."""
    with atomic.process_lock(str(file(root))):
        people, by, boss = _as_granter(root, by)
        email = email_of(email)
        old = next((p for p in people if p["email"] == email), None)
        if boss["role"] != "admin":
            if role != "editor" or can is not None or sees is not None:
                raise AccessError("מנהל קורס מוסיף רק בודקי תרגילים. תפקיד אחר נותן האדמין.")
            courses = _own(boss, _courses(courses))
            if old is not None and old["role"] == "editor" and old.get("courses") is not None:
                new = dict(old, courses=sorted(set(old["courses"]) | set(courses)))
                _write(root, [new if p["email"] == email else p for p in people])
                _log(root, by, "change", email, before=old, after=new)
                return new
        if old is not None:
            raise AccessError("המייל הזה כבר ברשימה. אפשר לשנות את התפקיד שלו." if boss["role"] == "admin" else
                              "המייל הזה כבר ברשימה בתפקיד אחר או בכל הקורסים. רק האדמין יכול לשנות אותו.")
        new = _person(email, name, role, courses, can, sees, by)
        _write(root, people + [new])
        _log(root, by, "add", email, after=new)
        return new


def change(root: Path, by, email, **fields) -> dict:
    """אדמין משנה שם, תפקיד, קורסים או הגדרות של אדם. רק השדות שניתנו משתנים. מסרב להוריד את האדמין האחרון.
    מנהל קורס משנה רק בודק תרגילים: מוסיף או מוריד לו את הקורסים שלו עצמו, ושם רק למי שכל הקורסים שלו אצלו."""
    unknown = set(fields) - {"name", "role", "courses", "can", "sees"}
    if unknown:
        raise AccessError(f"אי אפשר לשנות: {', '.join(sorted(unknown))}.")
    with atomic.process_lock(str(file(root))):
        people, by, boss = _as_granter(root, by)
        email = email_of(email)
        old = next((p for p in people if p["email"] == email), None)
        if old is None or (boss["role"] != "admin" and not _shares(boss, old)):
            raise AccessError("המייל הזה לא ברשימה.")
        if boss["role"] != "admin":
            fields = _manager_change(boss, old, fields)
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
    """אדמין מסיר אדם מהרשימה. מסרב להסיר את האדמין האחרון. מנהל קורס מסיר רק בודק שכל הקורסים שלו אצלו;
    בודק שעובד גם בקורס אחר הוא מוריד רק מהקורסים שלו (`change`)."""
    with atomic.process_lock(str(file(root))):
        people, by, boss = _as_granter(root, by)
        email = email_of(email)
        old = next((p for p in people if p["email"] == email), None)
        if old is None or (boss["role"] != "admin" and not _shares(boss, old)):
            raise AccessError("המייל הזה לא ברשימה.")
        if boss["role"] != "admin" and not (old["role"] == "editor" and _within(boss, old)):
            raise AccessError("אפשר להסיר רק בודק תרגילים שעובד רק בקורסים שלך. אחרת מורידים אותו מהקורס שלך, או פונים לאדמין.")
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
        raise AccessError("התפקיד צריך להיות אדמין, מנהל קורס או בודק תרגילים.")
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


def _as_granter(root: Path, by) -> tuple[list[dict], str, dict]:
    """הרשימה, המייל של מי שמבקש והשורה שלו, אחרי שנבדק שהוא אדמין או מנהל קורס ברשימה כפי שהיא עכשיו על הדיסק."""
    people = read(root)
    if not people:
        raise AccessError("עוד אין רשימת הרשאות.")
    if by is SETUP:  # שורת הפקודה במחשב שהתיקייה בו (python -m dashboard access add). השרת אף פעם לא שולח את זה:
        return people, SETUP, {"role": "admin"}  # הוא שולח את המייל של מי שמחובר, ו-SETUP אינו מייל
    try:
        by = email_of(by)
    except AccessError:
        by = ""
    boss = next((p for p in people if p["email"] == by and p["role"] in GRANTS), None)
    if boss is None:
        raise AccessError("רק אדמין או מנהל קורס יכולים לשנות הרשאות.")
    return people, by, boss


def _within(boss: dict, who: dict) -> bool:
    """האם כל הקורסים של האדם הם קורסים של מנהל הקורס."""
    if boss.get("courses") is None:
        return True
    return who.get("courses") is not None and set(who["courses"]) <= set(boss["courses"])


def _shares(boss: dict, who: dict) -> bool:
    """האם לאדם יש קורס משותף עם מנהל הקורס (ואז המנהל רואה אותו ברשימה שלו)."""
    if boss.get("courses") is None or who.get("courses") is None:
        return True
    return bool(set(who["courses"]) & set(boss["courses"]))


def _own(boss: dict, courses: list[str] | None) -> list[str] | None:
    """הקורסים שמנהל קורס נותן: רק משלו, ולפחות אחד. מנהל של כל הקורסים נותן מה שירצה."""
    if boss.get("courses") is None:
        return courses
    if not courses:
        raise AccessError("צריך לבחור לפחות קורס אחד מהקורסים שלך.")
    if not set(courses) <= set(boss["courses"]):
        raise AccessError("אפשר לתת הרשאה רק בקורסים שאתה מנהל.")
    return courses


def _manager_change(boss: dict, old: dict, fields: dict) -> dict:
    """מה מנהל קורס רשאי לשנות בבודק: להוסיף ולהוריד את הקורסים שלו עצמו; שם, רק כשכל הקורסים של הבודק אצלו."""
    if old["role"] != "editor" or set(fields) - {"name", "courses"}:
        raise AccessError("מנהל קורס משנה רק בודקי תרגילים, ורק את הקורסים והשם שלהם. שינוי אחר עושה האדמין.")
    if "name" in fields and not _within(boss, old):
        raise AccessError("הבודק הזה עובד גם בקורסים אחרים, ולכן את השם שלו משנה האדמין.")
    if "courses" in fields and boss.get("courses") is not None:
        new = _courses(fields["courses"])
        if old.get("courses") is None or new is None:
            raise AccessError("הבודק הזה (או הבקשה) על כל הקורסים. את זה משנה רק האדמין.")
        if not (set(new) ^ set(old["courses"])) <= set(boss["courses"]):
            raise AccessError("אפשר להוסיף ולהוריד רק קורסים שאתה מנהל.")
        if not new:
            raise AccessError("זה הקורס האחרון שלו. כדי להוציא אותו מהמערכת לוחצים על \"הסר מהמערכת\".")
    return fields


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
        raise AccessError("רק אדמין יכול לעשות את זה.")
    return people, by


def _write(root: Path, people: list[dict]) -> None:
    atomic.write_json_atomic(file(root), {"changed_at": _now(), "people": people})
    _read_cache.pop(str(file(root)), None)  # שתי כתיבות צמודות באותו גודל ובאותה שעה (שעון גס) לא יחזירו את הישנה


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
