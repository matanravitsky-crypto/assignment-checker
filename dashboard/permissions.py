"""שער ההרשאות של השרת: לכל כתובת, מה היא דורשת ממי שפונה, ומה מסתירים בתשובה.

הטבלאות GET ו-POST הן המקום היחיד שקובע מי רשאי לקרוא לכל כתובת של השרת (dashboard/web_server.py):

    OPEN            בלי התחברות: האתר עצמו, מצב המערכת, וההתחברות
    SIGNED          כל מי שברשימת ההרשאות
    STAFF           מי שעובד: אדמין, מנהל קורס או בודק תרגילים
    MANAGE          מי שנותן הרשאות: אדמין, או מנהל קורס (בקורסים שלו בלבד; moodle/access.py אוכף)
    COURSE_MANAGE   מנהל של הקורס שהבקשה נוגעת בו (`course` בבקשה): אדמין, או מנהל קורס שהקורס הזה בקורסים שלו. בלי קורס ידוע: אף אחד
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

from moodle import access, paths

OPEN, SIGNED, STAFF, MANAGE, ADMIN = "open", "signed", "staff", "manage", "admin"
COURSE_MANAGE = "manage:course"   # קבלת כלל שנלמד להגדרות הקורס (dashboard/new_rubric.py, rubric/learned.py): של מנהל הקורס הזה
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
    "/api/upload/preparing": STAFF,
    "/api/grades": STAFF,
    "/api/moodle": STAFF,
    "/api/ready": STAFF,
    "/api/grade": STAFF,
    "/api/pull": STAFF,
    "/api/copying": STAFF,
    "/api/claims": STAFF,
    "/api/integrity": STAFF,
    # הממשק החדש (website/new, dashboard/new_api.py): מי עבר על איזו עבודה, והגדרות הקורס. הקורס מ-course בבקשה
    "/api/new/reviewed": "sees:works",
    "/api/new/reviewed-sections": "sees:works",   # POST בלבד (GET עונה 404): הסעיפים שעברתי עליהם מגיעים עם reviewed
    "/api/new/course-settings": SIGNED,
    "/api/new/regrade": "can:grade",
    "/api/new/details": SIGNED,    # השאלות, כללי ההגשה, הציון המרבי והניקוד של מטלה: כמו הגדרות הקורס
    "/api/new/marked": "sees:works",        # העבודה המסומנת כמו שהסטודנט יקבל אותה, והעמודים שלה (new_marked.py)
    "/api/new/marked-page": "sees:works",
    "/api/new/material": SIGNED,   # דף התרגילים והפתרון הרשמי של מטלה (קריאה): כמו פרטי המטלה
    "/api/new/moodle-count": "can:pull",    # POST בלבד (GET עונה 404)
    "/api/new/course-settings/understand": "can:rubric",  # POST בלבד (GET עונה 404); כמו שמירת הגדרות הקורס
    "/api/new/rubric": SIGNED,     # מצב המחוון של מטלה (dashboard/new_rubric.py): קריאה בלבד, כמו פרטי המטלה
    # MiKTeX במחשב הזה (קריאה, בדיקה והתקנה): של המחשב ולא של קורס, ולכן בלי קורס בבקשה. ההתקנה היא על המחשב של מי שלוחץ
    # (השרת מקומי), ו-"can:rubric" הוא מי שבונה מחוון. לכל כתובת POST יש כאן גם GET שעונה 404, ולהפך
    "/api/new/rubric/table": "can:rubric",      # הטבלה של הטיוטה: קריאה (GET) ושמירה עם בניית PDF (POST); שניהם משנים/חושפים את מה שהבדיקה תקרא
    "/api/new/rubric/open": "can:rubric",       # פתיחת מחוון מאושר לעריכה (POST)
    "/api/new/rubric/render": "can:rubric",
    "/api/new/rubric/step": "can:rubric",
    "/api/new/rubric/approve": "can:rubric",    # מסירה ואישור (POST): הכתובת היחידה שמחליפה את המחוון שהבדיקה קוראת
    "/api/new/rubric/discard": "can:rubric",
    "/api/new/rubric/dilemmas": "can:rubric",   # דילמות של הטיוטה: קריאה (GET) והכרעה, הוספה ומחיקה (POST); הכרעה משנה את הטיוטה
    "/api/new/rubric/build": "can:rubric",      # בנייה של טיוטה מ-Y עבודות (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/stop": "can:rubric",       # עצירת הבנייה שרצה כאן (POST)
    "/api/new/rubric/remark": "can:review",     # הערה על המחוון (POST; מבדיקה, מעבודות לדוגמה או מהמסך): כמו עריכת ציון, שמסמנת אותה
    "/api/new/rubric/remark-remove": "can:rubric",  # הסרת הערה פתוחה שנכתבה בטעות (POST)
    "/api/new/rubric/note-why": "can:review",   # למה הערה של המערכת לא טובה (POST): הצעה לכלל של הקורס, שמנהל הקורס מאשר
    "/api/new/rubric/guidance": "can:rubric",   # ההנחיות של הצוות למטלה (POST): נכנסות למכוון, לבדיקה ולסקיל שלה
    "/api/new/rubric/round": "can:rubric",      # סבב הערות (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/next": "can:rubric",       # ההערות לוועדה ועוד 5 עבודות לפי הטיוטה (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/calibrate": "can:rubric",  # כיול מעבודות שנבדקו (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/questions": "can:rubric",  # עוד 10 שאלות על הטיוטה (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/patches": "can:rubric",    # החלת התיקונים שסומנו בטיוטה (POST)
    "/api/new/rubric/import": "can:rubric",     # מחוון קיים (PDF, תמונה, Word, טקסט) לתמלול ולטיוטה (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/import-text": "can:rubric", # שמירת הטקסט של מחוון מיובא (POST): משנה את הטיוטה שהמסירה תעתיק
    "/api/new/rubric/samples": "can:rubric",    # עבודות לדוגמה לפי הטיוטה: התוצאות (GET) וריצה (POST) של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/publish": "can:rubric",    # בנייה מחדש ופרסום של סקיל הבדיקה של המטלה (POST): עבודת רקע שבונה חבילה בתיקיית הקורס ומתקינה אותה במחשב הזה, בלי Claude
    "/api/new/rubric/stale": "can:grade",       # עבודות שנבדקו במחוון קודם (GET בלבד, קריאה): אלה שבדיקה חוזרת תיקח; מי שבודק, כמו /api/new/regrade
    "/api/new/rubric/learned": "can:rubric",    # הצעות לכללי הקורס (GET, בלי מטלה): מי שבונה מחוון רואה; לקבל או לדחות (POST) רק מנהל הקורס (COURSE_MANAGE)
    "/api/new/tex": "can:rubric",
    "/api/new/tex/check": "can:rubric",
    "/api/new/tex/install": "can:rubric",
    # הסנכרון לוואן דרייב של המרצה קורא את כל קובצי הקורס
    "/api/access": MANAGE,         # רשימת ההרשאות: מסך "הרשאות". מנהל קורס מקבל רק את הבודקים של הקורסים שלו
    "/api/course/options": ADMIN,  # החלון "הוספה": קורס חדש או מטלות לקורס, כמו "קורס חדש" שהוא של האדמין
    "/api/sync/courses": ADMIN,
    "/api/sync/script.js": OPEN,   # קוד מהריפו, בלי נתונים
    "/api/sync/list": ADMIN,
    "/api/sync/file": ADMIN,
    # הסקריפט שהודבק במודל (moodle/console_upload.js), ישר או דרך הלשונית של האתר: בלי מפתח כניסה. האסימון של הריצה
    # הוא המפתח (_script_upload), כמו ב-POST של worksheet ו-result, שלא מגיעים לכאן בכלל
    "/api/upload/script/next": OPEN,
    "/api/upload/script/zip": OPEN,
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
    "/api/upload/prepare/start": "can:return",
    "/api/upload/prepare/close": "can:return",
    "/api/upload/paste": "can:return",
    "/api/upload/start": "can:return",
    "/api/upload/stop": "can:return",
    "/api/grades/start": "can:return",
    "/api/upload/verify/start": "can:return",  # the check against Moodle after an upload: reads only
    # הממשק החדש: "עברתי" הוא חלק מהבדיקה הידנית; הגדרות הקורס משנות איך כל הקורס נבדק, כמו מחוון
    "/api/new/reviewed": "can:review",
    "/api/new/reviewed-sections": "can:review",
    "/api/new/course-settings": "can:rubric",
    "/api/new/regrade": "can:grade",
    "/api/new/details": "can:rubric",  # Assignment details.json, שהבדיקה קוראת: כמו המחוון והמכוון
    "/api/new/marked": "can:review",        # GET בלבד (POST עונה 404)
    "/api/new/marked-page": "can:review",
    "/api/new/material": "can:rubric",  # דף תרגילים ופתרון רשמי שהבדיקה קוראת: כמו המחוון והמכוון
    "/api/new/moodle-count": "can:pull",    # הסקריפט שסופר במודל, והמספרים שהוא החזיר (new_moodle_count.py)
    "/api/new/course-settings/understand": "can:rubric",  # Claude קורא את המלל החופשי: מי ששומר את ההגדרות (Task 6c)
    # מנוע המחוון (dashboard/new_rubric.py): בנייה, אישור והערות משנים מה שהבדיקה קוראת, כמו המחוון והמכוון. עד שנכתב להן
    # POST הכתובות עונות 404 גם כאן, כמו שכתובת של POST בלבד עונה 404 ב-GET: הטבלה מכסה כל כתובת, וכל משימה מוסיפה את שלה
    "/api/new/rubric": "can:rubric",
    "/api/new/rubric/table": "can:rubric",      # הטבלה של הטיוטה: קריאה (GET) ושמירה עם בניית PDF (POST); שניהם משנים/חושפים את מה שהבדיקה תקרא
    "/api/new/rubric/open": "can:rubric",       # פתיחת מחוון מאושר לעריכה (POST)
    "/api/new/rubric/render": "can:rubric",
    "/api/new/rubric/step": "can:rubric",
    "/api/new/rubric/approve": "can:rubric",    # מסירה ואישור (POST): הכתובת היחידה שמחליפה את המחוון שהבדיקה קוראת
    "/api/new/rubric/discard": "can:rubric",
    "/api/new/rubric/dilemmas": "can:rubric",   # דילמות של הטיוטה: קריאה (GET) והכרעה, הוספה ומחיקה (POST); הכרעה משנה את הטיוטה
    "/api/new/rubric/build": "can:rubric",      # בנייה של טיוטה מ-Y עבודות (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/stop": "can:rubric",       # עצירת הבנייה שרצה כאן (POST)
    "/api/new/rubric/remark": "can:review",     # הערה על המחוון (POST; מבדיקה, מעבודות לדוגמה או מהמסך): כמו עריכת ציון, שמסמנת אותה
    "/api/new/rubric/remark-remove": "can:rubric",  # הסרת הערה פתוחה שנכתבה בטעות (POST)
    "/api/new/rubric/note-why": "can:review",   # למה הערה של המערכת לא טובה (POST): הצעה לכלל של הקורס, שמנהל הקורס מאשר
    "/api/new/rubric/guidance": "can:rubric",   # ההנחיות של הצוות למטלה (POST): נכנסות למכוון, לבדיקה ולסקיל שלה
    "/api/new/rubric/round": "can:rubric",      # סבב הערות (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/next": "can:rubric",       # ההערות לוועדה ועוד 5 עבודות לפי הטיוטה (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/calibrate": "can:rubric",  # כיול מעבודות שנבדקו (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/questions": "can:rubric",  # עוד 10 שאלות על הטיוטה (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/patches": "can:rubric",    # החלת התיקונים שסומנו בטיוטה (POST)
    "/api/new/rubric/import": "can:rubric",     # מחוון קיים (PDF, תמונה, Word, טקסט) לתמלול ולטיוטה (POST): ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/import-text": "can:rubric", # שמירת הטקסט של מחוון מיובא (POST): משנה את הטיוטה שהמסירה תעתיק
    "/api/new/rubric/samples": "can:rubric",    # עבודות לדוגמה לפי הטיוטה: התוצאות (GET) וריצה (POST) של Claude במחשב הזה, מהמנוי של מי שלוחץ
    "/api/new/rubric/publish": "can:rubric",    # בנייה מחדש ופרסום של סקיל הבדיקה של המטלה (POST): עבודת רקע שבונה חבילה בתיקיית הקורס ומתקינה אותה במחשב הזה, בלי Claude
    "/api/new/rubric/stale": "can:grade",       # עבודות שנבדקו במחוון קודם (GET בלבד, קריאה): אלה שבדיקה חוזרת תיקח; מי שבודק, כמו /api/new/regrade
    "/api/new/rubric/learned": COURSE_MANAGE,   # קבלת הצעה לכלל של הקורס או "לא עכשיו" (POST; GET עונה 404 כאן): מנהל הקורס הזה בלבד, כי כלל חדש משנה איך כל הקורס נבדק
    "/api/new/tex": "can:rubric",
    "/api/new/tex/check": "can:rubric",
    "/api/new/tex/install": "can:rubric",
    "/api/integrity/fix": ADMIN,
    "/api/access": MANAGE,
    "/api/courses": ADMIN,         # קורס חדש (מסך ההרשאות, עם מנהל)
    "/api/course": ADMIN,          # הכפתור "הוספה": קורס חדש או מטלות נוספות, בשנה ובסמסטר
    # הסקריפט שהודבק במודל: web_server.do_POST עונה להן לפני השער, כך שהשורות האלה לא נקראות. הן כאן כדי שהטבלה
    # תכסה כל כתובת של השרת (test_every_address_of_the_server_is_in_the_table), ו-OPEN הוא מה שקורה בפועל:
    # האסימון של הריצה הוא המפתח (_script_upload)
    "/api/upload/script/result": OPEN,
    "/api/upload/script/worksheet": OPEN,
}

STAFF_ROLES = ("admin", "manager", "editor")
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
        return person.get("role") in STAFF_ROLES and (course is None or access.sees_course(person, course))
    if what == MANAGE:
        return access.manages(person)
    if what == COURSE_MANAGE:   # the request's course (a folder name the gate resolved): the admin or a manager OF IT; with no known course, nobody
        return course is not None and course != NO_COURSE and access.manages(person, course)
    return access.allows(person, what, course)


NO_COURSE = "\x00"  # "קורס" שאין לאף אחד: בקשה שאי אפשר לדעת לאיזה קורס היא שייכת נסגרת לכל מי שהוגבל לקורסים


def _first_folder(path: str) -> str:
    """שם הקורס שהנתיב באמת מגיע אליו, אחרי ש-".." ו-"." נפתרו. הקורס יושב ב-<שנה>/<סמסטר>/<קורס>, ולכן
    "2026-2027/A/Discrete Mathematics/../Linear Algebra/x" הוא Linear Algebra, לא Discrete Mathematics.
    נתיב שיוצא מהתיקייה, ריק, או שנעצר לפני הקורס (שנה בלי סמסטר וקורס): NO_COURSE."""
    parts = posixpath.normpath(path.replace("\\", "/").lstrip("/") or ".").split("/")
    if parts[0] in ("", ".", ".."):
        return NO_COURSE
    if paths.YEAR_FOLDER.fullmatch(parts[0]):
        return parts[2] if len(parts) >= 3 and parts[1] in paths.SEMESTERS else NO_COURSE
    return parts[0]  # a plain name (the way old requests and the permissions list say it)


def course_of(path: str, params: dict) -> str | None:
    """הקורס שהבקשה נוגעת בו (שם תיקיית הקורס, בלי השנה והסמסטר), או None כשהיא לא שייכת לקורס אחד.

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
            "courses": None if role == "admin" else person.get("courses"), "manages": access.manages(person),
            "can": list(access.EDITOR_CAN) if role == "admin" else
                   [c for c in access.EDITOR_CAN if access.allows(person, f"can:{c}")],
            "sees": [s for s in access.VIEWER_SEES if access.allows(person, f"sees:{s}")]}


# ---------- מסך "הרשאות" של המנהל ----------
def access_view(root, course_names: list[str], person: dict | None = None) -> dict:
    """הרשימה, היומן שלה (מהחדש לישן) ומה אפשר לבחור (GET /api/access). אדמין (או person=None) מקבל הכול.
    מנהל קורס מקבל רק את הבודקים שיש להם קורס משלו, מכל בודק רק את הקורסים שלו עצמו (`elsewhere` אומר שיש
    לבודק עוד קורסים, בלי שמותיהם), רק את הקורסים שלו לבחירה, ובלי היומן."""
    people = [{k: v for k, v in p.items() if k != "sub"} | {"signedIn": bool(p.get("sub"))} for p in access.read(root)]
    mine = None if person is None or person.get("role") == "admin" else person.get("courses")
    if person is None or person.get("role") == "admin":
        log = [{"at": e.get("at"), "by": e.get("by"), "action": e.get("action"), "email": e.get("email"),
                "from": (e.get("before") or {}).get("role"), "to": (e.get("after") or {}).get("role")}
               for e in reversed(access.history(root)[-200:])]
    else:
        log, shown = [], []
        for p in people:
            if p["role"] != "editor" or p["email"] == person["email"]:
                continue
            if mine is not None:
                if p.get("courses") is None:
                    p = {**p, "elsewhere": True, "allCourses": True}
                elif set(p["courses"]) & set(mine):
                    p = {**p, "elsewhere": not set(p["courses"]) <= set(mine),
                         "courses": [c for c in p["courses"] if c in mine]}
                else:
                    continue
            shown.append({k: v for k, v in p.items() if k not in ("can", "sees", "added_by")})
        people = shown
        course_names = [c for c in course_names if mine is None or c in mine]
    return {"people": people, "log": log, "courses": course_names, "roles": list(access.ROLES),
            "full": person is None or person.get("role") == "admin"}


def access_change(root, by: str, body: dict) -> dict:
    """פעולה אחת על הרשימה (POST /api/access), של אדמין או של מנהל קורס. מה מותר לכל אחד מהם נקבע
    ב-moodle/access.py. AccessError כשהיא לא אפשרית."""
    if not isinstance(body, dict):
        raise access.AccessError("בקשה לא תקינה.")
    action, email = body.get("action"), body.get("email")
    fields = {k: body[k] for k in ("name", "role", "courses", "can", "sees") if k in body}
    if action == "add":
        return access.add(root, by, email, fields.pop("name", ""), fields.pop("role", "editor"), **fields)
    if action == "change":
        return access.change(root, by, email, **_merged(root, by, email, fields))
    if action == "remove":
        return access.remove(root, by, email)
    if action == "transfer":
        return access.transfer(root, by, email)
    if action == "forget":
        return access.forget_account(root, by, email)
    raise access.AccessError("פעולה לא מוכרת.")


def course_manager(root, by: str, email, course: str | None) -> None:
    """האדמין ממנה מנהל לקורס: אדם חדש נוסף כמנהל של הקורס הזה, ומנהל קורס קיים מקבל גם אותו. מי שכבר ברשימה
    בתפקיד אחר לא משתנה כאן (התפקיד הוא לאדם, לא לקורס): AccessError, והאדמין מחליט בכרטיס שלו.
    course=None רק בודק שהמינוי אפשרי, לפני שהקורס נוצר."""
    old = access.person(root, access.email_of(email))
    if old is not None and old["role"] not in ("admin", "manager"):
        raise access.AccessError("האדם הזה כבר ברשימה כבודק תרגילים. קודם משנים את התפקיד שלו למנהל קורס בכרטיס שלו.")
    if course is None or (old is not None and (old["role"] == "admin" or old.get("courses") is None)):
        return
    if old is None:
        access.add(root, by, email, "", "manager", courses=[course])
    else:
        access.change(root, by, email, courses=old["courses"] + [course])


def _merged(root, by: str, email, fields: dict) -> dict:
    """מנהל קורס רואה ושולח רק את הקורסים שלו. הקורסים האחרים של הבודק, שהוא לא רואה, נשארים כמו שהם."""
    boss = access.person(root, by)
    if "courses" not in fields or not boss or boss.get("role") != "manager" or boss.get("courses") is None:
        return fields
    old, sent = access.person(root, email), fields["courses"]
    if not old or old.get("courses") is None or not isinstance(sent, list) or not all(isinstance(c, str) for c in sent):
        return fields
    return {**fields, "courses": [c for c in old["courses"] if c not in boss["courses"]] + sent}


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
    for k in ("grading", "sending", "preparing", "copyCheck"):  # מה שרץ במחשב הזה על קורס שאינו שלו: בלי שם המטלה ובלי הפרטים
        if k in kept:
            kept[k] = job(person, kept[k])
    if person.get("role") not in STAFF_ROLES:  # מה שרץ במחשב הזה, והשימוש ב-Claude: של מי שעובד, לא של צופה
        for k in ("grading", "sending", "preparing", "copyCheck", "usage"):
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
