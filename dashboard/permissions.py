"""שער ההרשאות של השרת: לכל כתובת, מה היא דורשת ממי שפונה, ומה מסתירים בתשובה.

הטבלאות GET ו-POST הן המקום היחיד שקובע מי רשאי לקרוא לכל כתובת של השרת (dashboard/web_server.py):

    OPEN            בלי התחברות: האתר עצמו, מצב המערכת, וההתחברות
    SIGNED          כל מי שברשימת ההרשאות
    STAFF           מנהל או עורך
    "sees:<דבר>"    מה שצופה רואה רק אם סומן לו (moodle/access.py, VIEWER_SEES); עורך ומנהל תמיד
    "can:<פעולה>"   פעולה של עורך, אם סומנה לו (EDITOR_CAN); מנהל תמיד
    ADMIN           מנהל בלבד

כתובת של /api/ שלא מופיעה בטבלה היא של מנהל בלבד: מי שמוסיף כתובת לשרת ושוכח להגדיר אותה כאן לא פותח אותה
לאף אחד (tests/dashboard/test_permissions.py בודק שכל כתובת שבשרת מופיעה כאן).

כשהפעולה שייכת לקורס (course בבקשה), גם הקורס נבדק: מי שהוגבל לקורסים מסוימים לא נוגע באחרים. תשובות שמכילות
כמה קורסים (`state`, `by_course`) מסוננות כאן לפני שהן נשלחות.

כל זה חל רק כשיש רשימת הרשאות (access.enabled). בלעדיה השרת עובד כמו לפני שההרשאות נבנו.
"""
from __future__ import annotations

import posixpath

from moodle import access

OPEN, SIGNED, STAFF, ADMIN = "open", "signed", "staff", "admin"
HEADER = "X-Session"   # המפתח של הכניסה, בכל בקשה של האתר
QUERY = "s"            # ובכתובת, לתמונות ולקבצים שהדפדפן מבקש בעצמו (GET בלבד)

GET = {
    "/api/health": OPEN,
    "/api/auth": OPEN,
    "/api/state": SIGNED,
    "/api/changes": SIGNED,
    "/api/stats": "sees:stats",
    "/api/report": "sees:reports",
    "/api/report/file": "sees:reports",
    "/api/grade-log": "sees:works",
    "/api/reference": "sees:works",
    "/api/pages": "sees:works",
    "/api/page": "sees:works",
    "/api/file": "sees:works",
    # מה רץ עכשיו במחשב הזה (משיכה, בדיקה, העלאה), ומי לקח מה: של מי שעובד
    "/api/upload": STAFF,
    "/api/grades": STAFF,
    "/api/moodle": STAFF,
    "/api/ready": STAFF,
    "/api/grade": STAFF,
    "/api/pull": STAFF,
    "/api/copying": STAFF,
    "/api/claims": STAFF,
    "/api/integrity": STAFF,
    # הסנכרון לוואן דרייב של המרצה קורא את כל קובצי הקורס
    "/api/access": ADMIN,          # רשימת ההרשאות והיומן שלה: מסך "הרשאות" של המנהל
    "/api/sync/courses": ADMIN,
    "/api/sync/script.js": OPEN,   # קוד מהריפו, בלי נתונים
    "/api/sync/list": ADMIN,
    "/api/sync/file": ADMIN,
}

POST = {
    "/api/auth/login": OPEN,
    "/api/auth/logout": OPEN,
    "/api/refresh": SIGNED,
    "/api/claude/login": STAFF,
    "/api/claude/install": STAFF,
    "/api/me": STAFF,
    "/api/open": STAFF,
    "/api/moodle/check": STAFF,
    "/api/ready/check": STAFF,
    "/api/tasks": STAFF,
    "/api/pull": "can:pull",
    "/api/grade": "can:grade",
    "/api/grade/stop": "can:grade",
    "/api/claims": "can:grade",
    "/api/copying": "can:grade",
    "/api/review": "can:review",
    "/api/official-key": "can:rubric",
    "/api/reference": "can:rubric",
    "/api/report": "can:reports",
    "/api/report/edits": "can:reports",
    "/api/report/summary": "can:reports",
    "/api/report/summary/suggest": "can:reports",
    "/api/return": "can:return",
    "/api/upload/prepare": "can:return",
    "/api/upload/start": "can:return",
    "/api/upload/stop": "can:return",
    "/api/grades/start": "can:return",
    "/api/integrity/fix": ADMIN,
    "/api/access": ADMIN,
}

NOT_SIGNED_IN = "צריך להתחבר כדי להמשיך."
NOT_ALLOWED = "אין לך הרשאה לפעולה הזו. אפשר לפנות למנהל."


def need(method: str, path: str) -> str:
    """מה הכתובת דורשת. מה שאינו /api/ הוא קובצי האתר (פתוחים, כדי שמסך ההתחברות ייטען)."""
    if not path.startswith("/api/"):
        return OPEN
    return (GET if method == "GET" else POST).get(path, ADMIN)


def allowed(person: dict | None, what: str, course: str | None = None) -> bool:
    """האם למי שפונה (שורה מרשימת ההרשאות, או None כשלא התחבר) מותר `what`, בקורס הזה אם יש."""
    if what == OPEN:
        return True
    if person is None:
        return False
    if what == STAFF:
        return person.get("role") in ("admin", "editor") and (course is None or access.sees_course(person, course))
    return access.allows(person, what, course)


NO_COURSE = "\x00"  # "קורס" שאין לאף אחד: בקשה שאי אפשר לדעת לאיזה קורס היא שייכת נסגרת לכל מי שהוגבל לקורסים


def _first_folder(path: str) -> str:
    """התיקייה הראשונה שהנתיב באמת מגיע אליה, אחרי ש-".." ו-"." נפתרו. "Discrete Mathematics/../Linear Algebra/x"
    הוא Linear Algebra, לא Discrete Mathematics. נתיב שיוצא מהתיקייה, או ריק: NO_COURSE."""
    first = posixpath.normpath(path.replace("\\", "/").lstrip("/") or ".").split("/")[0]
    return NO_COURSE if first in ("", ".", "..") else first


def course_of(path: str, params: dict) -> str | None:
    """הקורס שהבקשה נוגעת בו (שם תיקיית הקורס), או None כשהיא לא שייכת לקורס אחד.

    נקבע לפי המקום שהשרת יגיע אליו בפועל: `course` ו-`assignment` יחד (או `path` של /api/file), אחרי פתרון "..".
    אחרת מי שמותר לו קורס אחד היה מגיע לאחר עם assignment="../<הקורס האחר>/<מטלה>"."""
    if path == "/api/file":  # path=<קורס>/<מטלה>/...
        value = params.get("path")
        return _first_folder(value) if isinstance(value, str) else NO_COURSE
    course, assignment = params.get("course"), params.get("assignment")
    if course is None or course == "":
        return None if assignment in (None, "") else NO_COURSE
    if not isinstance(course, str) or not isinstance(assignment, (str, type(None))):
        return NO_COURSE
    return _first_folder(course + "/" + (assignment or ""))


# ---------- מה שהאתר צריך לדעת על מי שמחובר ----------
def me(person: dict | None) -> dict | None:
    """מי מחובר ומה מותר לו, לאתר (כדי להסתיר כפתורים; האכיפה עצמה היא כאן בשרת)."""
    if person is None:
        return None
    role = person["role"]
    return {"email": person["email"], "name": person.get("name") or person["email"].split("@")[0], "role": role,
            "courses": None if role == "admin" else person.get("courses"),
            "can": list(access.EDITOR_CAN) if role == "admin" else
                   [c for c in access.EDITOR_CAN if access.allows(person, f"can:{c}")],
            "sees": [s for s in access.VIEWER_SEES if access.allows(person, f"sees:{s}")]}


# ---------- מסך "הרשאות" של המנהל ----------
def access_view(root, course_names: list[str]) -> dict:
    """הרשימה כולה, היומן שלה (מהחדש לישן) ומה אפשר לבחור. רק למנהל (GET /api/access)."""
    people = [{k: v for k, v in p.items() if k != "sub"} | {"signedIn": bool(p.get("sub"))} for p in access.read(root)]
    log = [{"at": e.get("at"), "by": e.get("by"), "action": e.get("action"), "email": e.get("email"),
            "from": (e.get("before") or {}).get("role"), "to": (e.get("after") or {}).get("role")}
           for e in reversed(access.history(root)[-200:])]
    return {"people": people, "log": log, "courses": course_names, "editorCan": list(access.EDITOR_CAN),
            "viewerSees": list(access.VIEWER_SEES)}


def access_change(root, by: str, body: dict) -> dict:
    """פעולה אחת של המנהל על הרשימה (POST /api/access). AccessError כשהיא לא אפשרית."""
    if not isinstance(body, dict):
        raise access.AccessError("בקשה לא תקינה.")
    action, email = body.get("action"), body.get("email")
    fields = {k: body[k] for k in ("name", "role", "courses", "can", "sees") if k in body}
    if action == "add":
        return access.add(root, by, email, fields.pop("name", ""), fields.pop("role", "viewer"), **fields)
    if action == "change":
        return access.change(root, by, email, **fields)
    if action == "remove":
        return access.remove(root, by, email)
    if action == "transfer":
        return access.transfer(root, by, email)
    if action == "forget":
        return access.forget_account(root, by, email)
    raise access.AccessError("פעולה לא מוכרת.")


# ---------- סינון תשובות ----------
_HIDDEN_SUB = {"q": [], "score": None, "feedback": None, "issue": None, "review": "", "claim": None, "gradedBy": None,
               "files": []}


def state(person: dict | None, st: dict) -> dict:
    """המצב לאתר, רק עם הקורסים שמותרים לאדם. מי שלא רואה עבודות וציונים מקבל מכל עבודה רק את המצב שלה (נבדקה,
    מחכה...), כדי שהספירות יישארו, בלי ציון, הערות, קבצים ומי בדק."""
    if person is None or person.get("role") == "admin":
        return st
    courses = [c for c in st.get("courses", []) if access.sees_course(person, c.get("folder"))]
    ids = {c.get("id") for c in courses}
    out = []
    for a in st.get("assignments", []):
        # מטלה שלא השתנתה חוזרת רק עם id ("c0a3"): הקורס שלה הוא מה שלפני ה-"a" האחרונה
        if a.get("courseId", str(a.get("id", "")).rpartition("a")[0]) not in ids:
            continue
        if "subs" in a and not access.allows(person, "sees:works", a.get("courseFolder")):
            a = {**a, "subs": [{**s, **_HIDDEN_SUB} for s in a["subs"]], "log": [], "hidden": True}
        out.append(a)
    kept = {**st, "courses": courses, "assignments": out}
    for k in ("grading", "sending", "copyCheck"):  # מה שרץ במחשב הזה על קורס שאינו שלו: בלי שם המטלה ובלי הפרטים
        if k in kept:
            kept[k] = job(person, kept[k])
    if person.get("role") != "editor":  # מה שרץ במחשב הזה, והשימוש ב-Claude: של מי שעובד, לא של צופה
        for k in ("grading", "sending", "copyCheck", "usage"):
            kept.pop(k, None)
    return kept


def job(person: dict | None, status):
    """מצב של עבודה שרצה במחשב (משיכה, בדיקה, העלאה, העתקות). כשהיא על קורס שהאדם לא רואה, חוזרת אותה צורה ריקה:
    לא רצה, בלי קורס, מטלה, מספרים וסיכום."""
    if person is None or person.get("role") == "admin" or not isinstance(status, dict):
        return status
    course = status.get("course")
    if not course or access.sees_course(person, course):
        return status
    return {k: (type(v)() if isinstance(v, (str, bool, int, float, list, dict)) else None) for k, v in status.items()}


def by_course(person: dict | None, rows: list, what: str = SIGNED) -> list:
    """רשימה של שורות עם "course" (סטטיסטיקה, תקינות): רק הקורסים שבהם מותר לאדם `what`."""
    if person is None or person.get("role") == "admin":
        return rows
    return [r for r in rows if isinstance(r, dict) and allowed(person, what, r.get("course"))]
