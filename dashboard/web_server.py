"""שרת מקומי: מגיש את האתר ומחבר את הכפתורים שלו לתיקיית OneDrive.

מפעילים אותו במחשב שמסנכרן את התיקייה (start.bat, או python -m dashboard serve),
ונכנסים ל-http://localhost:8765. שם הכפתור "משוך הגשות" מושך באמת לתוך OneDrive,
והכפתור "בדוק" שולח את ההגשות הממוספרות ל-Claude (צריך ANTHROPIC_API_KEY ב-.env).
האתר הציבורי (https://bodek-hacham.vercel.app) מתחבר לשרת הזה כשהוא פועל במחשב,
ובלעדיו לא מציג נתונים.

השרת מאזין רק למחשב עצמו (127.0.0.1), ואתרים אחרים לא יכולים להפעיל אותו:
כל בקשה שמשנה משהו חייבת כותרת מיוחדת ומקור (Origin) של השרת עצמו או של האתר הציבורי,
ורק האתר הציבורי מקבל הרשאת CORS לקרוא את התשובות.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import shutil
import threading
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import stats
from datastore import ledger
from grading import grade as grading, grade_edit
from moodle import access, claims, moodle_table, paths, settings as cfg
from rubric import importing

from . import actions, auth, folder_view, keeper, new_api, new_jobs, new_marked, onedrive_check, permissions, public_status, scheduler, skills, sync, updater

WEBSITE = cfg.REPO_DIR / "website"
HEADER = "X-Assignment-Checker"
# האתר הציבורי ב-Vercel: רק הכתובת הזו בדיוק (לא כתובות תצוגה מקדימה של Vercel)
SITE_ORIGINS = ("https://bodek-hacham.vercel.app",)
# הוואן דרייב של המרצה: סקריפט בלשונית שלו (onedrive/sync.js) קורא מכאן את קובצי הקורס ומעלה רק מה שהשתנה.
# המקור הזה מקבל CORS רק לכתובות /api/sync/, ורק לקריאה
SYNC_ORIGIN = "https://bgu365-my.sharepoint.com"
SYNC_PREFIX = "/api/sync/"
# מודל: הסקריפט שהאדם מדביק בעמוד ההגשות (moodle/console_upload.js) לוקח מכאן את קובצי ה-ZIP של ההעלאה ומדווח מה
# מודל ענה. המקור הזה מקבל CORS רק לכתובות /api/upload/script/, וכל קריאה צריכה את האסימון של הריצה
MOODLE_ORIGIN = "https://moodle.bgu.ac.il"
SCRIPT_PREFIX = "/api/upload/script/"
_lock = threading.Lock()  # משיכה אחת בכל פעם
# התחברות והרשאות (dashboard/auth.py, permissions.py). רק כשיש רשימת הרשאות בתיקייה (moodle/access.py); בלעדיה
# השרת עובד כמו תמיד. הכניסות בזיכרון של השרת הזה בלבד; שרת שעולה מחדש כדי להתעדכן מוסר אותן לשרת שאחריו
_sessions = auth.Sessions()
_keys: auth.GoogleKeys | None = None
_SESSION_IN_URL = re.compile(r"([?&]" + permissions.QUERY + r"=)[^&\s]+")


def _course_names(root) -> list[str]:
    """הקורסים שאפשר לתת עליהם הרשאה: אלה שהאתר מציג."""
    return sorted({c.name for c in folder_view.courses(root) if folder_view.is_course(c)})  # the same course every semester: once


def _google_keys() -> auth.GoogleKeys:
    global _keys
    if _keys is None:
        _keys = auth.GoogleKeys()
    return _keys
FILE_TYPES = (".pdf", ".jpg", ".jpeg", ".png")  # מה אפשר להוריד מ-"1 - Submissions to grade"
STALE_UPLOAD = "הקבצים השתנו מאז ההכנה. צריך ללחוץ שוב על 'העלה למודל'."
# כתובת → (הפעולה ב-actions, איך קוראים לה בהודעת שגיאה). אלה רצות תחת _lock
_LOCKED_STEPS = {
    "/api/pull": ("pull", "המשיכה"),
    "/api/return": ("prepare_return", "הכנת ההחזרה"),
    "/api/upload/prepare": ("prepare_send", "הכנת ההעלאה"),
}


class SiteServer(ThreadingHTTPServer):
    # ברירת המחדל היא 5 חיבורים בתור, וב-Windows השישי נדחה. הממשק החדש הוא כמאה קבצים, ודפדפן שאחד מהם נדחה לו מציג דף ריק
    request_queue_size = 128


class Handler(SimpleHTTPRequestHandler):
    server_version = "AssignmentChecker"
    # הסוג של קובצי האתר לא תלוי במחשב: ב-Windows תוכנה אחרת יכולה לרשום ש-.js הוא טקסט, והדפדפן לא מריץ מודול כזה (website/new/)
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".css": "text/css",
                      ".html": "text/html", ".svg": "image/svg+xml", ".json": "application/json"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEBSITE), **kwargs)

    def log_request(self, code="-", size="-"):  # שקט בקונסול, חוץ משגיאות
        try:
            if int(code) >= 400:
                # המפתח של הכניסה, כשהוא בכתובת (תמונות וקבצים), לא נכתב ליומן
                self.requestline = _SESSION_IN_URL.sub(r"\1...", getattr(self, "requestline", ""))
                super().log_request(code, size)
        except (TypeError, ValueError):
            pass

    # ---------- אבטחה ----------
    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _write_ok(self) -> bool:
        if self.headers.get(HEADER) != "1":
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin in SITE_ORIGINS or urlparse(origin).hostname in ("127.0.0.1", "localhost")

    def end_headers(self):
        # האתר הציבורי קורא את התשובות (CORS). אתרים אחרים לא
        headers = getattr(self, "headers", None)
        origin = headers.get("Origin") if headers else None
        if origin in SITE_ORIGINS or (origin == SYNC_ORIGIN and self.path.startswith(SYNC_PREFIX)) \
                or (origin == MOODLE_ORIGIN and self.path.startswith(SCRIPT_PREFIX)):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        if not urlparse(getattr(self, "path", "") or "").path.startswith("/api/"):
            # קובצי האתר: הדפדפן בודק בכל טעינה אם יש גרסה חדשה (אחרי עדכון מ-GitHub), אחרת נשארת גרסה ישנה
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_OPTIONS(self):
        """בקשת ה-preflight של הדפדפן לפני שהאתר הציבורי פונה לשרת (כולל Private Network Access של Chrome)."""
        origin = self.headers.get("Origin")
        sync = origin == SYNC_ORIGIN and self.path.startswith(SYNC_PREFIX)
        script = origin == MOODLE_ORIGIN and self.path.startswith(SCRIPT_PREFIX)
        if not self._host_ok() or (origin not in SITE_ORIGINS and not sync and not script):
            return self.send_error(HTTPStatus.FORBIDDEN)
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Methods", "GET" if sync else "GET, POST")
        self.send_header("Access-Control-Allow-Headers", f"Content-Type, {HEADER}, {permissions.HEADER}")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ---------- הרשאות ----------
    _person: dict | None = None  # מי מחובר בבקשה הזו (שורה מרשימת ההרשאות); None גם כשאין הרשאות בכלל

    def _gate(self, method: str, path: str, params) -> bool:
        """האם הבקשה ממשיכה. כשיש רשימת הרשאות: מזהה את מי שפונה לפי המפתח של הכניסה, ובודק מול הטבלה
        ב-permissions.py. מי שלא עובר מקבל כאן תשובה (401 בלי התחברות, 403 בלי הרשאה) והבקשה נעצרת."""
        self._person = None
        root = actions.root_info()[0]
        if not root or not access.enabled(root):
            return True
        params = params if isinstance(params, dict) else {}
        what = permissions.need(method, path)
        key = self.headers.get(permissions.HEADER) or (params.get(permissions.QUERY) if method == "GET" else None)
        try:
            self._person = auth.current(root, key, _sessions)
        except access.Broken as e:
            if what == permissions.OPEN:
                return True  # האתר ומסך ההתחברות נטענים, ו-/api/auth אומר מה הבעיה
            self._json({"error": str(e), "locked": True}, HTTPStatus.SERVICE_UNAVAILABLE)
            return False
        if permissions.allowed(self._person, what, permissions.course_of(path, params)):
            return True
        if self._person is None:
            self._json({"error": permissions.NOT_SIGNED_IN, "signIn": True}, HTTPStatus.UNAUTHORIZED)
        else:
            self._json({"error": permissions.NOT_ALLOWED}, HTTPStatus.FORBIDDEN)
        return False

    def _auth_view(self) -> dict:
        """למסך ההתחברות: האם יש הרשאות, מזהה האפליקציה ב-Google, ומי מחובר."""
        root = actions.root_info()[0]
        on, problem = bool(root and access.enabled(root)), None
        if on:
            try:
                access.read(root)
            except access.Broken as e:
                problem = str(e)
        return {"on": on, "clientId": auth.client_id(), "me": permissions.me(self._person), "problem": problem,
                "conflicts": access.conflicts(root) if on else []}

    # ---------- תשובות ----------
    def _json(self, data, status=HTTPStatus.OK):
        body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _pdf(self, data: bytes, name: str):
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _page(self, data: bytes, current: bool):
        """עמוד של עבודה כתמונה. current: התבקש עם v של ההגשה כמו שהיא עכשיו, ולכן לא ישתנה תחת אותה כתובת (קובץ שהשתנה
        = v אחר): הדפדפן שומר אותו, וחזרה לעבודה או מעבר לעבודה שחוממה מראש לא מבקשים שוב. בלי v (אתר ישן): לא נשמר."""
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, max-age=1209600, immutable" if current else "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _root(self):
        root, err = actions.root_info()
        if not root:
            self._json({"error": err}, HTTPStatus.SERVICE_UNAVAILABLE)
        return root

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def _discard_body(self) -> None:
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if 0 < n <= 1_000_000:
            self.rfile.read(n)
        elif n:
            self.close_connection = True

    # ---------- GET ----------
    def do_GET(self):
        if not self._host_ok():
            return self.send_error(HTTPStatus.FORBIDDEN)
        url = urlparse(self.path)
        if not self._gate("GET", url.path, {k: v[0] for k, v in parse_qs(url.query).items()}):
            return
        if url.path == "/api/auth":
            return self._json(self._auth_view())
        if url.path == "/api/access":  # מסך "הרשאות": רק מנהל מגיע לכאן (permissions.GET)
            root = self._root()
            return root and self._json(permissions.access_view(root, _course_names(root), self._person))
        if url.path == "/api/health":
            # עונה מיד: מצב Claude Code נבדק ברקע (quick_status). checking=true עד שיש תשובה, והאתר שואל שוב
            root, err = actions.root_info()
            st, via = actions.quick_status(), actions.quick_via()
            return self._json({"ok": True, "root": str(root) if root else None, "error": err,
                               "moodle": bool(st and st.get("logged_in")), "claude": via is not None, "claudeVia": via,
                               # ההתחברות ל-Claude נגמרת 30 יום אחרי שנעשתה. קרוב לסוף: היום, והאתר מציע לחדש בלחיצה
                               "claudeEnds": actions.claude_ends_soon(),
                               "checking": st is None and via is None, "version": updater.version(),
                               "access": bool(root and access.enabled(root)),
                               # האתר: "משוך" ו"העלה למודל" נותנים סקריפט להדבקה, Claude לא פותח את מודל
                               "pullByScript": True, "uploadByScript": True, "uploadWindow": True, "moodleOrigin": MOODLE_ORIGIN,
                               # הממשק החדש (website/new/): האתר מראה את הקישור אליו רק כשהשרת הזה כבר מכיר את /api/new/
                               "newSite": True})
        if url.path == "/api/upload/preparing":
            return self._json(permissions.job(self._person, actions.prepare_status()))
        if url.path == "/api/upload":
            return self._json(permissions.job(self._person, actions.send_status()))
        if url.path == "/api/grades":
            # כמה ציונים יעלו בלחיצה על "העלה ציונים" (מספרים בלבד). לא נוגע במודל
            root = self._root()
            if not root:
                return
            query = parse_qs(url.query)
            course, assignment = query.get("course", [""])[0], query.get("assignment", [""])[0]
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json(actions.grades_summary(root, course, assignment))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
        if url.path == "/api/moodle":
            return self._json(actions.moodle_status())
        if url.path == "/api/ready":
            # מהירה: לא מפעילה בדיקת כרום. מי שרוצה בדיקה קורא ל-POST /api/ready/check
            root = self._root()
            if not root:
                return
            query = parse_qs(url.query)
            course, assignment = query.get("course", [""])[0], query.get("assignment", [""])[0]
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json(actions.readiness(root, course, assignment))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
        if url.path == "/api/state":
            # ?have=<id>:<sig>,...: המטלות שכבר יש לאתר. מטלה שלא השתנתה חוזרת בלי התוכן שלה ("same")
            root = self._root()
            have = dict(x.split(":", 1) for x in parse_qs(url.query).get("have", [""])[0].split(",") if ":" in x)
            return root and self._json(permissions.state(self._person, actions.state(root, have)))
        if url.path == "/api/changes":
            # חתימה של התיקייה. האתר שואל כל כמה שניות, וטוען מחדש רק כשהיא משתנה. version: המערכת התעדכנה
            # (dashboard/updater.py), והאתר טוען את עצמו מחדש כדי לקבל גם את הקבצים החדשים שלו. oneDriveConnected: false =
            # OneDrive לא מחובר לתיקייה, והאתר אומר שהמספרים ישנים בלי לחכות ללחיצה על "סנכרון"
            root = self._root()
            return root and self._json({"sig": actions.changes(root), "version": updater.version(),
                                       "oneDriveConnected": onedrive_check.connected(root)})
        if url.path == "/api/integrity":
            # שער השלמות (datastore doctor): בעיות לכל מטלה, או ?course=&assignment=. מספרים בלבד, אף פעם לא שמות
            root = self._root()
            if not root:
                return
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            try:
                return self._json(permissions.by_course(
                    self._person, actions.integrity_view(root, q.get("course"), q.get("assignment")), permissions.STAFF))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
        if url.path == "/api/course/options":
            # מה הטופס "הוספה" מציג: שנים, קורסים שכבר קיימים עם שמם בעברית וכמה מטלות יש בכל אחד
            root = self._root()
            if not root:
                return
            return self._json(actions.course_options(root))
        if url.path == "/api/stats":
            # מסד הנתונים הסטטיסטי (stats/): כל המטלות, או ?course=<תיקיית הקורס>. מספרים בלבד
            root = self._root()
            if not root:
                return
            return self._json(permissions.by_course(
                self._person, actions.stats_view(root, parse_qs(url.query).get("course", [None])[0]), "sees:stats"))
        if url.path in ("/api/report", "/api/report/file"):
            # הדוח המקצועי לסגל: מה לבחור בחלון (ועל הדוח השמור), או הדוח השמור עצמו להורדה
            root = self._root()
            if not root:
                return
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if not q.get("course") or not q.get("assignment"):
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                if url.path == "/api/report":
                    return self._json(actions.report_view(root, q["course"], q["assignment"]))
                found = actions.report_saved(root, q["course"], q["assignment"])
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            if not found:
                return self._json({"error": "אין דוח שמור למטלה הזו"}, HTTPStatus.NOT_FOUND)
            return self._pdf(*found)
        if url.path == "/api/grade":
            return self._json(permissions.job(self._person, actions.grade_status()))
        if url.path == "/api/pull":  # כמה התקדמה המשיכה, בזמן שה-POST שלה עוד רץ
            return self._json(permissions.job(self._person, actions.pull_status()))
        if url.path == "/api/copying":
            return self._json(permissions.job(self._person, actions.copying_status()))
        if url.path == "/api/new/marked-page":   # עמוד של העבודה המסומנת, כתמונה (new_marked.py)
            root = self._root()
            if not root:
                return
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            try:
                data, v = new_marked.page(root, q.get("course", ""), q.get("assignment", ""), q.get("number", ""), int(q.get("page") or 0))
            except (FileNotFoundError, ValueError):
                return self.send_error(HTTPStatus.NOT_FOUND)
            return self._page(data, q.get("v") == v)
        if url.path.startswith("/api/new/"):  # הממשק החדש (dashboard/new_api.py)
            return (root := self._root()) and self._json(*new_api.get(root, url.path, parse_qs(url.query)))
        if url.path == "/api/claims":
            # מי לקח איזו עבודה. האתר שואל כל כמה שניות, כדי לראות מה אחרים בצוות סימנו
            root = self._root()
            if not root:
                return
            query = parse_qs(url.query)
            course, assignment = query.get("course", [""])[0], query.get("assignment", [""])[0]
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json(actions.claims_view(root, course, assignment))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
        if url.path == "/api/pull":  # כמה התקדמה המשיכה, בזמן שה-POST שלה עוד רץ
            return self._json(permissions.job(self._person, actions.pull_status()))
        if url.path == "/api/grade-log":
            # יומן העריכות של ציון עבודה אחת: מי, מתי, מאיזה ציון לאיזה ולמה (activity_log)
            root = self._root()
            if not root:
                return
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            course, assignment, number = q.get("course", ""), q.get("assignment", ""), q.get("number", "")
            if not course or not assignment or not number.isdigit():
                return self._json({"error": "חסרים קורס, מטלה ומספר הגשה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json({"entries": actions.grade_history(root, course, assignment, number),
                                   "history": actions.grade_ledger(root, course, assignment, number)})
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
        if url.path == "/api/reference":
            # לבדיקה הידנית: נוסח השאלה ופתרון המרצה לכל שאלה במחוון
            root = self._root()
            if not root:
                return
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if not q.get("course") or not q.get("assignment"):
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json({"questions": actions.reference(root, q["course"], q["assignment"])})
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except Exception:  # noqa: BLE001  אין מחוון, גיליון פגום: הדף עובד גם בלי הנוסח
                import traceback
                traceback.print_exc()  # הפרטים ליומן של המחשב הזה; לאתר רק משפט קבוע, בלי נתיבים
                return self._json({"questions": [], "error": "לא הצלחתי לקרוא את השאלות והפתרונות של המטלה."})
        if url.path in ("/api/pages", "/api/page"):
            # עמודי הגשה כתמונות, לבדיקה הידנית: /api/pages אומר כמה עמודים, /api/page מחזיר עמוד אחד
            root = self._root()
            if not root:
                return
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            course, assignment, number = q.get("course", ""), q.get("assignment", ""), q.get("number", "")
            if not course or not assignment or not number.isdigit():
                return self._json({"error": "חסרים קורס, מטלה ומספר הגשה"}, HTTPStatus.BAD_REQUEST)
            try:
                if url.path == "/api/pages":
                    # ahead=1: עבודה שהאתר מחמם מראש (הבאות בתור), העמודים שלה מצוירים אחרי העבודה שמוצגת
                    info = actions.page_info(root, course, assignment, number, ahead=q.get("ahead") == "1")
                    return self._json({"pages": len(info["sizes"]), "sizes": info["sizes"], "v": info["v"]})
                data, v = actions.page_image_v(root, course, assignment, number, int(q.get("page") or 0))
            except (FileNotFoundError, ValueError):
                return self.send_error(HTTPStatus.NOT_FOUND)
            return self._page(data, q.get("v") == v)
        if url.path == "/api/file":
            root = self._root()
            if not root:
                return
            query = parse_qs(url.query)
            rel = query.get("path", [""])[0]
            target = (root / rel).resolve()
            # רק קבצים של הגשות (תיקיות 1-2-3): PDF, ובהגשות גם תמונות; וגם המחוון המודפס, Rubric.pdf שבתיקייה "פדגוגי".
            # טבלת המפתח, עם השמות, לא יוצאת מהתיקייה
            allowed = (folder_view.SUBMISSIONS, folder_view.GRADED, folder_view.READY)
            kinds = FILE_TYPES if target.parent.name == folder_view.SUBMISSIONS else (".pdf",)
            rubric_pdf = target.parent.name in paths.PEDAGOGY and target.name == actions.RUBRIC_PDF
            # וה-PDF של הטיוטה, שהאתר החדש מראה לפני האישור: Working notes/Draft/Rubric.pdf בתוך "פדגוגי" (רק הוא, לא קובץ אחר בטיוטה)
            rubric_pdf = rubric_pdf or (target.name == actions.RUBRIC_PDF and target.parent.name == paths.RUBRIC_DRAFT
                                        and target.parent.parent.name == paths.RUBRIC_NOTES
                                        and target.parent.parent.parent.name in paths.PEDAGOGY)
            # המכוון הרשמי שהועלה מהאתר: "Official key/" שבתיקיית המטלה
            key_file = target.parent.name == paths.OFFICIAL_KEY and target.suffix.lower() in actions.KEY_FILE_TYPES
            if key_file:
                kinds = actions.KEY_FILE_TYPES
            # והקובץ שממנו יובא מחוון (האתר החדש מראה אותו לפני האישור): Working notes/Draft/Source/<שם> בתוך "פדגוגי", בסוגים שהייבוא מקבל
            source_file = (target.parent.name == "Source" and target.parent.parent.name == paths.RUBRIC_DRAFT
                           and target.parent.parent.parent.name == paths.RUBRIC_NOTES
                           and target.parent.parent.parent.parent.name in paths.PEDAGOGY)
            if source_file:
                kinds = importing.ACCEPT
            if (not target.is_file() or not target.is_relative_to(root.resolve())
                    or target.suffix.lower() not in kinds
                    or (target.parent.name not in allowed and not rubric_pdf and not key_file and not source_file)):
                return self.send_error(HTTPStatus.NOT_FOUND)
            data = target.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            if query.get("download", [""])[0] == "1":
                # הורדה: "0023 - submission.pdf" או "0023 - graded.pdf", כדי שההגשה והבדוקה לא יידרסו זו את זו
                which = "graded" if target.parent.name == folder_view.GRADED else "submission"
                self.send_header("Content-Disposition", f'attachment; filename="{target.stem} - {which}{target.suffix.lower()}"')
            self.end_headers()
            self.wfile.write(data)
            return
        if url.path.startswith(SYNC_PREFIX):
            return self._sync(url)
        if url.path.startswith(SCRIPT_PREFIX):
            return self._script_upload(url)
        if url.path.startswith("/api/"):
            return self.send_error(HTTPStatus.NOT_FOUND)
        return super().do_GET()

    def _sync(self, url) -> None:
        """בשביל onedrive/sync.js בלשונית של הוואן דרייב: אילו קורסים יש, אילו קבצים יש בקורס, והקובץ עצמו.

        הכל מתוך תיקיית הנתונים במחשב הזה (ASSIGNMENT_DATA, ברירת מחדל ~/Exercise Checking System), שממנה
        מעלים לוואן דרייב. רק קריאה, ורק מתוך תיקיית קורס. Moodle originals, עם השמות, לא שם ולא יוצא מכאן."""
        query = parse_qs(url.query)
        try:
            if url.path == SYNC_PREFIX + "courses":
                return self._json({"courses": sync.courses()})
            if url.path == SYNC_PREFIX + "script.js":
                # הסקריפט עצמו, כדי שהלשונית תטען אותו מכאן בשורה אחת (קוד מהריפו, בלי נתונים)
                data = sync.SCRIPT.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/javascript; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
            course = query.get("course", [""])[0]
            if url.path == SYNC_PREFIX + "list":
                return self._json({"course": course, "files": sync.list_files(course)})
            if url.path == SYNC_PREFIX + "file":
                data = sync.read_file(course, query.get("path", [""])[0])
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
        except FileNotFoundError:
            return self.send_error(HTTPStatus.NOT_FOUND)
        return self.send_error(HTTPStatus.NOT_FOUND)

    def _script_upload(self, url, body: dict | None = None, sheet: bytes | None = None) -> None:
        """בשביל moodle/console_upload.js בלשונית של מודל: ה-ZIP הבא של ההעלאה שמחכה, הקובץ עצמו, ומה מודל ענה.
        רק עם האסימון של הריצה (נוצר ב"העלה למודל" ונכתב לסקריפט), ורק ה-ZIP שהסקריפט מחזיק עכשיו."""
        origin = self.headers.get("Origin")
        local = origin is None or urlparse(origin).hostname in ("127.0.0.1", "localhost")
        driver = actions.script_driver(parse_qs(url.query).get("token", [""])[0])
        if driver is None or not (local or origin == MOODLE_ORIGIN or origin in SITE_ORIGINS):
            return self.send_error(HTTPStatus.FORBIDDEN)
        if sheet is not None:
            return self._json({"ok": driver.worksheet(sheet)})
        if body is not None:
            if url.path != SCRIPT_PREFIX + "result":
                return self.send_error(HTTPStatus.NOT_FOUND)
            return self._json({"ok": driver.result(body)})
        if url.path == SCRIPT_PREFIX + "next":
            asked = parse_qs(url.query)
            if "of" in asked:  # הסקריפט באמצע הווידוא מספר כמה קרא, ולא מבקש משימה
                try:
                    driver.progress(int(asked["read"][0]), int(asked["of"][0]))
                except (KeyError, ValueError):
                    pass
                return self._json({"state": "wait"})
            return self._json(driver.next(asked.get("run", [""])[0]))
        if url.path == SCRIPT_PREFIX + "zip":
            path = driver.zip_path(parse_qs(url.query).get("name", [""])[0])
            if path is None or not path.is_file():
                return self.send_error(HTTPStatus.NOT_FOUND)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(path.stat().st_size))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            with open(path, "rb") as f:
                shutil.copyfileobj(f, self.wfile, 1 << 20)
            return
        return self.send_error(HTTPStatus.NOT_FOUND)

    # ---------- POST ----------
    def do_POST(self):
        if self._host_ok() and urlparse(self.path).path == SCRIPT_PREFIX + "worksheet":
            # גיליון הציונים שהסקריפט הביא ממודל: הקובץ עצמו, לא JSON. נשמר רק בתיקייה של הריצה, מחוץ לתיקייה המשותפת
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = 0
            if not 0 < n <= actions.script_upload.WORKSHEET_MAX_BYTES:
                self.close_connection = True
                return self.send_error(HTTPStatus.BAD_REQUEST)
            return self._script_upload(urlparse(self.path), sheet=self.rfile.read(n))
        if self._host_ok() and urlparse(self.path).path == SCRIPT_PREFIX + "result":
            # מהסקריפט בלשונית של מודל: בלי הכותרת של האתר, עם האסימון של הריצה (נבדק ב-_script_upload)
            try:
                body = self._body()
            except ValueError:
                return self.send_error(HTTPStatus.BAD_REQUEST)
            return self._script_upload(urlparse(self.path), body if isinstance(body, dict) else {})
        if not self._host_ok() or not self._write_ok():
            self._discard_body()  # else Windows may reset the connection before the client reads the 403
            return self.send_error(HTTPStatus.FORBIDDEN)
        url = urlparse(self.path)
        body = self._body()
        if not self._gate("POST", url.path, body):
            return
        if url.path == "/api/auth/login":
            # האישור החתום ש-Google נתן לדפדפן (credential) ← כניסה. dashboard/auth.py בודק אותו ואת רשימת ההרשאות
            root = actions.root_info()[0]
            if not root or not access.enabled(root):
                return self._json({"error": "במערכת הזו אין הרשאות, ולכן אין צורך להתחבר."}, HTTPStatus.CONFLICT)
            try:
                got = auth.sign_in(root, body.get("credential") if isinstance(body, dict) else None, _google_keys(), _sessions)
            except auth.AuthError as e:
                return self._json({"error": str(e), "reason": e.reason}, HTTPStatus.UNAUTHORIZED)
            if got["person"].get("name") and not claims.name_set():
                # מחשב שעוד לא נקבע בו שם בצוות: השם מרשימת ההרשאות (מי בדק, מי לקח). שם שכבר נקבע לא משתנה
                try:
                    actions.set_my_name(root, got["person"]["name"])
                except actions.UserError:
                    pass
            return self._json({"key": got["key"], "until": got["until"], "me": permissions.me(got["person"])})
        if url.path == "/api/access":
            root = actions.root_info()[0]
            if not root or self._person is None:
                return self._json({"error": "במערכת הזו עוד אין רשימת הרשאות."}, HTTPStatus.CONFLICT)
            try:
                permissions.access_change(root, self._person["email"], body)
            except access.AccessError as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except TypeError:
                return self._json({"error": "בקשה לא תקינה."}, HTTPStatus.UNPROCESSABLE_ENTITY)
            return self._json(permissions.access_view(root, _course_names(root), access.person(root, self._person["email"])))
        if url.path == "/api/courses":  # קורס חדש: רק אדמין מגיע לכאן (permissions.POST), ורק כשיש רשימת הרשאות
            root = actions.root_info()[0]
            if not root or self._person is None:
                return self._json({"error": "במערכת הזו עוד אין רשימת הרשאות."}, HTTPStatus.CONFLICT)
            try:
                if body.get("manager"):
                    permissions.course_manager(root, self._person["email"], body["manager"], None)
                made = actions.new_course(root, body.get("name"), body.get("title"), self._person["email"], body.get("year"),
                                          body.get("semester"), body.get("count"), body.get("start"))
                if body.get("manager"):  # מי שינהל את הקורס: מתווסף כמנהל קורס, או שהקורס מתווסף למנהל קורס קיים
                    permissions.course_manager(root, self._person["email"], body["manager"], made["folder"])
            except (actions.UserError, access.AccessError) as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            return self._json(permissions.access_view(root, _course_names(root), self._person) | {"made": made})
        if url.path == "/api/auth/logout":
            _sessions.close(self.headers.get(permissions.HEADER))
            return self._json({"ok": True})
        if url.path == "/api/claude/login":  # these two work on this computer, not on the shared folder: no root needed
            return self._json(actions.start_claude_login(restart=body.get("restart") is True))
        if url.path == "/api/claude/install":
            return self._json(actions.start_claude_install())
        if url.path == "/api/me":  # השם שלי בצוות. נשמר במחשב הזה, גם כשתיקיית OneDrive עוד לא נמצאה
            try:
                return self._json(actions.set_my_name(actions.root_info()[0], body.get("name")))
            except actions.UserError as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
        root = self._root()
        if not root:
            return
        if url.path.startswith("/api/new/"):  # הממשק החדש (dashboard/new_api.py)
            return self._json(*new_api.post(root, url.path, body))
        if url.path == "/api/course":
            # הכפתור "הוספה": פותח קורס עם המטלות שלו (ואת השנה והסמסטרים, אם עוד אין). שום דבר לא נמחק
            try:
                return self._json(actions.add_course(root, body.get("year"), body.get("semester"), body.get("name"),
                                                     body.get("title"), body.get("count"), body.get("start")))
            except actions.UserError as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
        if url.path == "/api/refresh":
            # הכפתור "סנכרון": קורא מחדש את כל התיקייה ובודק ש-OneDrive מסנכרן אותה (מפעיל אותו אם הוא לא רץ)
            try:
                got = actions.refresh(root)
                return self._json({**got, "state": permissions.state(self._person, got["state"])} if "state" in got else got)
            except actions.UserError as e:
                return self._json({"error": str(e)}, HTTPStatus.SERVICE_UNAVAILABLE)
        if url.path == "/api/pull" and body.get("cancel") is True:  # "ביטול" בזמן שהמשיכה מחכה לסקריפט
            return self._json(actions.cancel_script_wait())
        if url.path == "/api/pull" and body.get("script") is True:
            # הסקריפט שהאדם מדביק ב-console של מודל, והכתובת של עמוד ההגשות. לא מתחיל משיכה (אותה כתובת: אותה הרשאה)
            if not body.get("course") or not body.get("assignment"):
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json(actions.pull_script(
                    root, body["course"], body["assignment"], str(body["moodleId"]) if body.get("moodleId") else None,
                    body.get("full") is True, body["limit"] if type(body.get("limit")) is int and body["limit"] > 0 else 0,
                    rest=body.get("rest") is True))
            except actions.UserError as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
        if url.path in _LOCKED_STEPS:
            # משיכה: moodle ingest. החזרה: moodle upload. הכנת העלאה: moodle send. אחת בכל פעם
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            if not _lock.acquire(blocking=False):
                return self._json({"error": "פעולה אחרת כבר רצה. כדאי לנסות שוב בעוד רגע."}, HTTPStatus.CONFLICT)
            run, what = _LOCKED_STEPS[url.path]
            try:
                # הגשה שעוד לא נמשכה: המשיכה הראשונה שולחת גם את מזהה המטלה במודל
                extra = {"moodle_id": str(body["moodleId"])} if url.path == "/api/pull" and body.get("moodleId") else {}
                if url.path == "/api/pull" and body.get("full") is True:  # את כולם, לא רק מה שהשתנה מאז המשיכה הקודמת
                    extra["full"] = True
                if url.path == "/api/pull" and not extra.get("full") and isinstance(body.get("limit"), int) \
                        and not isinstance(body.get("limit"), bool) and body["limit"] > 0:
                    extra["limit"] = body["limit"]  # רק כמה הגשות (למשל לניסוי), לא את כולן
                if url.path == "/api/upload/prepare" and body.get("byScript") is True:
                    extra["by_script"] = True  # קובצי ZIP בגודל של העלאה בסקריפט
                if url.path == "/api/pull" and body.get("byScript") is True:  # האדם מוריד בסקריפט, Claude לא פותח את מודל
                    extra["by_script"] = True
                return self._json(getattr(actions, run)(root, course, assignment, **extra))
            except actions.UserError as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except Exception as e:  # השגיאה מוצגת באתר במקום שהשרת ייפול
                return self._json({"error": f"{what} נכשלה: {e}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
            finally:
                _lock.release()
        if url.path == "/api/upload/prepare/start":
            # הכנת ההעלאה ברקע: האתר מראה אחוזים וזמן (GET /api/upload/preparing), ורענון לא מאבד כלום
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            now = actions.prepare_status()
            if now["running"] and (now["course"], now["assignment"]) == (course, assignment):
                return self._json(now, HTTPStatus.ACCEPTED)  # לחיצה שנייה: אותה הכנה
            if not _lock.acquire(blocking=False):
                return self._json({"error": "פעולה אחרת כבר רצה. כדאי לנסות שוב בעוד רגע."}, HTTPStatus.CONFLICT)
            try:
                return self._json(actions.start_prepare(root, course, assignment, release=_lock.release), HTTPStatus.ACCEPTED)
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except RuntimeError as e:
                return self._json({"error": str(e)}, HTTPStatus.CONFLICT)
        if url.path == "/api/upload/paste":
            # הסקריפט של ההעלאה שרצה ומחכה להדבקה, שוב: העמוד רוענן, או שהלשונית של מודל נסגרה
            try:
                port = self.server.server_address[1]
                home = [*SITE_ORIGINS, f"http://127.0.0.1:{port}", f"http://localhost:{port}"]
                return self._json(actions.script_again(root, body.get("course"), body.get("assignment"), home))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except RuntimeError as e:
                return self._json({"error": str(e)}, HTTPStatus.CONFLICT)
        if url.path == "/api/upload/prepare/close":
            return self._json(actions.forget_prepare())
        if url.path == "/api/upload/start":
            # אחרי "כן" של אדם על האצווה שהוכנה. ההעלאה רצה ברקע, והאתר שואל על המצב ב-GET /api/upload
            course, assignment, batch_id = body.get("course"), body.get("assignment"), body.get("batchId")
            if not course or not assignment or not isinstance(batch_id, str) or not batch_id:
                return self._json({"error": "חסרים קורס, מטלה ומזהה אצווה"}, HTTPStatus.BAD_REQUEST)
            try:
                script = {}
                if body.get("byScript") is True:  # האדם מדביק סקריפט בעמוד של מודל; Claude לא פותח את מודל
                    port = self.server.server_address[1]
                    script = {"by_script": True, "dry_run": body.get("dryRun") is True,
                              "home": [*SITE_ORIGINS, f"http://127.0.0.1:{port}", f"http://localhost:{port}"]}
                return self._json(actions.start_send(root, course, assignment, batch_id, **script), HTTPStatus.ACCEPTED)
            except actions.UserError as e:  # למשל התוסף בכרום או מודל לא מחוברים (actions.require_moodle)
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except ValueError as e:
                if str(e) == "stale":
                    return self._json({"error": STALE_UPLOAD}, HTTPStatus.CONFLICT)
                return self._json({"error": f"ההעלאה לא התחילה: {e}"}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except RuntimeError as e:
                return self._json({"error": str(e)}, HTTPStatus.CONFLICT)
        if url.path == "/api/upload/verify/start":
            # רק הווידוא מול מודל (קריאה בלבד): הסקריפט קורא מה יש אצל כל סטודנט, והמערכת משווה למה שנשלח
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                port = self.server.server_address[1]
                home = [*SITE_ORIGINS, f"http://127.0.0.1:{port}", f"http://localhost:{port}"]
                return self._json(actions.start_verify(root, course, assignment, home=home), HTTPStatus.ACCEPTED)
            except LookupError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except RuntimeError as e:
                return self._json({"error": str(e)}, HTTPStatus.CONFLICT)
        if url.path == "/api/grades/start":
            # הכפתור "העלה ציונים", אחרי "כן" של אדם. רץ ברקע, והאתר שואל על המצב ב-GET /api/upload
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                script = {}
                if body.get("byScript") is True:  # כמו בקבצים: האדם מדביק סקריפט בעמוד של מודל
                    port = self.server.server_address[1]
                    script = {"by_script": True, "dry_run": body.get("dryRun") is True,
                              "home": [*SITE_ORIGINS, f"http://127.0.0.1:{port}", f"http://localhost:{port}"]}
                return self._json(actions.start_grades(root, course, assignment, **script), HTTPStatus.ACCEPTED)
            except actions.UserError as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except RuntimeError as e:
                return self._json({"error": str(e)}, HTTPStatus.CONFLICT)
        if url.path == "/api/upload/stop":
            return self._json(actions.stop_send())
        if url.path == "/api/grade/stop":
            return self._json(actions.stop_grading())
        if url.path in ("/api/moodle/check", "/api/ready/check"):
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            check = actions.check_moodle if url.path == "/api/moodle/check" else actions.check_ready
            try:
                return self._json(check(root, course, assignment))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except RuntimeError as e:  # העלאה רצה עכשיו: הבדיקה וההעלאה היו מפעילות את אותו כרום
                return self._json({"error": str(e)}, HTTPStatus.CONFLICT)
            except Exception as e:
                return self._json({"error": f"הבדיקה נכשלה: {e}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        if url.path == "/api/grade":
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            ids = body.get("ids")
            if ids is not None and (not isinstance(ids, list) or not all(isinstance(i, str) and i.isdigit() for i in ids)):
                return self._json({"error": "רשימת ההגשות לא תקינה"}, HTTPStatus.BAD_REQUEST)
            model = body.get("model") or grading.default_model()
            if not (isinstance(model, str) and model.startswith("claude-")):
                return self._json({"error": "מודל לא מוכר"}, HTTPStatus.BAD_REQUEST)
            try:
                parallel = max(1, min(int(body.get("parallel") or grading.DEFAULT_PARALLEL), 20))
            except (TypeError, ValueError):
                parallel = grading.DEFAULT_PARALLEL
            try:
                job = actions.start_grading(root, course, assignment, ids, model=model, parallel=parallel,
                                            instructions=str(body.get("instructions") or "")[:5000],
                                            send_solution=body.get("sendSolution", True) is not False,
                                            # רק הממשק החדש שולח wholeAnswer (website/new/model/grading.js): מהאתר הזה הבדיקה כמו תמיד
                                            **({"whole": True} if body.get("wholeAnswer") is True else {}))
            except grading.NoApiKey as e:
                return self._json({"error": str(e), "noKey": True}, HTTPStatus.BAD_REQUEST)
            except grading.NoRubric as e:
                return self._json({"error": str(e), "noRubric": True}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except RuntimeError as e:
                return self._json({"error": str(e)}, HTTPStatus.CONFLICT)
            return self._json(job, HTTPStatus.ACCEPTED)
        if url.path == "/api/official-key":
            # המכוון הרשמי של המרצה: קובץ (base64), טקסט מודבק, ניקוד לכל שאלה, או remove
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not isinstance(assignment, str) or not assignment or "/" in assignment or "\\" in assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            points = body.get("points")
            if points is not None and not (isinstance(points, dict) and all(isinstance(k, str) for k in points)):
                return self._json({"error": "הניקוד לא תקין"}, HTTPStatus.BAD_REQUEST)
            text = body.get("text")
            try:
                data = base64.b64decode(body["data"], validate=True) if isinstance(body.get("data"), str) else None
            except ValueError:
                return self._json({"error": "הקובץ לא הגיע שלם"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json(actions.save_official_key(
                    root, course, assignment, file_name=body.get("fileName"), data=data,
                    text=text if isinstance(text, str) else None, points=points, remove=body.get("remove") is True))
            except actions.UserError as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except OSError as e:  # OneDrive באמצע סנכרון, קובץ פתוח
                return self._json({"error": f"מכוון המרצה לא נשמר: {e}"}, HTTPStatus.CONFLICT)
        if url.path == "/api/report/edits":
            # עריכות הצוות בדוח לפני ההפקה (report/edits.py): נשמרות ליד הדוח
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json(actions.report_save_edits(root, course, assignment, body.get("edits")))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except OSError as e:  # OneDrive באמצע סנכרון
                return self._json({"error": f"העריכות לא נשמרו: {e}"}, HTTPStatus.CONFLICT)
        if url.path == "/api/reference":
            # הבדיקה הידנית: נוסח של הצוות לשאלה, לתשובה או לפתרון של סעיף (text ריק: חוזרים לנוסח המרצה)
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json({"questions": actions.reference_edit(root, course, assignment, body.get("label"),
                                                                       body.get("field"), body.get("text"))})
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except actions.UserError as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except OSError as e:  # OneDrive באמצע סנכרון
                return self._json({"error": f"הנוסח לא נשמר: {e}"}, HTTPStatus.CONFLICT)
        if url.path in ("/api/report/summary", "/api/report/summary/suggest"):
            # החלק הפותח של הדוח ("מה למדנו"): שמירת עריכות הטיוטה, או הצעה מ-Claude שבמחשב הזה
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                if url.path.endswith("/suggest"):
                    return self._json(actions.report_suggest_summary(root, course, assignment))
                return self._json(actions.report_save_summary(root, course, assignment, body.get("edits")))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except actions.UserError as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except OSError as e:  # OneDrive באמצע סנכרון
                return self._json({"error": f"הטיוטה לא נשמרה: {e}"}, HTTPStatus.CONFLICT)
        if url.path == "/api/report":
            # הפקת הדוח לפי הבחירה בחלון. הדוח המלא נשמר גם בתיקייה המשותפת כדוח האחרון של המטלה
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                data, name, _ = actions.report_generate(root, course, assignment, body.get("options"))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except actions.UserError as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            return self._pdf(data, name)
        if url.path == "/api/integrity/fix":
            # תיקון של מה ש-datastore doctor יודע לתקן לבד. dryRun (ברירת מחדל) רק אומר מה היה נעשה
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json(actions.fix_integrity(root, course, assignment, dry_run=bool(body.get("dryRun", True))))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
        if url.path == "/api/copying":
            # בדיקת העתקות (copying/check.py): בלי Claude, רצה ברקע, והאתר שואל על המצב ב-GET /api/copying
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json(actions.start_copying(root, course, assignment), HTTPStatus.ACCEPTED)
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except RuntimeError as e:
                return self._json({"error": str(e)}, HTTPStatus.CONFLICT)
        if url.path == "/api/tasks":
            # לוקח או משחרר את המשיכה ("pull") או את ההחזרה ("return") של מטלה
            course, assignment, stage = body.get("course"), body.get("assignment"), body.get("stage")
            if not course or not isinstance(assignment, str) or not assignment or "/" in assignment or "\\" in assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json(actions.set_task(root, course, assignment, stage, body.get("take") is True))
            except actions.UserError as e:
                return self._json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except (OSError, ValueError) as e:
                return self._json({"error": f"הסימון לא נשמר: {e}"}, HTTPStatus.CONFLICT)
        if url.path == "/api/claims":
            # לוקח עבודות ("take": מספרים, או "next": כמה מהפנויות) או מחזיר עבודות שלי ("release")
            course, assignment = body.get("course"), body.get("assignment")
            if not course or not assignment:
                return self._json({"error": "חסרים קורס ומטלה"}, HTTPStatus.BAD_REQUEST)
            numbers = lambda v: isinstance(v, list) and len(v) <= 5000 and all(isinstance(n, str) and n.isdigit() for n in v)
            take, release, nxt = body.get("take") or [], body.get("release") or [], body.get("next") or 0
            if not numbers(take) or not numbers(release) or not isinstance(nxt, int) or not 0 <= nxt <= 5000:
                return self._json({"error": "רשימת העבודות לא תקינה"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json(actions.change_claims(root, course, assignment, take, release, nxt))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except (OSError, ValueError) as e:  # הקובץ שלי לא נקרא (OneDrive באמצע סנכרון?): לא דורסים אותו
                return self._json({"error": f"הסימון לא נשמר: {e}"}, HTTPStatus.CONFLICT)
        if url.path == "/api/review":
            # בדיקה ידנית: אדם קבע ניקוד, הערות ומשוב לעבודה אחת. נשמר ב-Grades.csv כמאושר
            course, assignment, number = body.get("course"), body.get("assignment"), body.get("number")
            points = body.get("points")
            if not course or not assignment or not isinstance(number, str) or not number.isdigit():
                return self._json({"error": "חסרים קורס, מטלה ומספר הגשה"}, HTTPStatus.BAD_REQUEST)
            if not isinstance(points, list) or not all(isinstance(p, (int, float)) and not isinstance(p, bool) for p in points):
                return self._json({"error": "הניקוד לא תקין"}, HTTPStatus.BAD_REQUEST)
            try:
                return self._json(actions.save_review(root, course, assignment, number, points, body.get("comments") or [],
                                                      str(body.get("feedback") or ""), body.get("mistakes"),
                                                      reason=str(body.get("reason") or ""), marks=body.get("marks"),
                                                      submitted=body.get("submitted")))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            except grade_edit.ReasonRequired as e:
                return self._json({"error": str(e), "needReason": True}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except grade_edit.EditIncomplete as e:  # חלק מהמקומות עודכנו: האתר אומר איפה, ושמירה חוזרת משלימה
                return self._json({"error": str(e), "updated": e.updated, "failed": e.failed}, HTTPStatus.CONFLICT)
            except grading.GradingError as e:
                return self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            except Exception as e:
                return self._json({"error": f"השמירה נכשלה: {e}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        if url.path == "/api/open":
            # פותח בסייר הקבצים: תיקיית ההורדות (לשם מודל מוריד את ה-ZIP), תיקיית המטלה, או תיקיית ההעלאה
            try:
                asg = actions.find_assignment(root, body.get("course", ""), body.get("assignment", ""))
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            which = body.get("which")
            target = (paths.downloads_dir() if which == "inbox"
                      else asg.dir / folder_view.READY if which == "upload" else asg.dir)
            target.mkdir(exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(target)  # noqa: S606 - תיקייה קבועה, לא מהמשתמש
            return self._json({"opened": str(target)})
        return self.send_error(HTTPStatus.NOT_FOUND)


def connect_stores() -> None:
    """מרכיב את המערכת: מחבר ל-grading את מה שנגזר מהציונים, כי grading לא מייבא אותם בעצמו.
    - יומן האירועים (datastore/ledger.py) לעריכת ציונים: "עריכה התחילה" נרשמת לפני שאר היעדים, כך שקריסה באמצע עריכה
      נראית ב-doctor (incomplete_edit). connect_database(None) מנתק.
    - מסד הנתונים הסטטיסטי (stats/): נבנה מחדש אחרי כל ריצת בדיקה ואחרי כל עריכה. הדוח לסגל (report/) לא נבנה לבד: הוא
      מופק בלחיצה על "הפקת דוח", אחרי שאדם עבר על הטיוטה (אריאל, 2026-12-03). connect_stats(None) מנתק.
    - טבלת הציונים למודל (moodle/moodle_table.py, Grades for Moodle.csv): נבנית מחדש אחרי כל ריצת בדיקה ואחרי כל
      עריכה, ועריכה שלא הגיעה אליה נכשלת (טבלה ישנה = ציון ישן למודל). connect_moodle_table(None) מנתק.
    נקרא בהפעלת הדשבורד."""
    grade_edit.connect_database(ledger.LedgerStore())
    def build_stats(assignment_dir, by=None):
        return stats.build(assignment_dir, by=by)   # נקרא בזמן הקריאה, כך שהחלפה של stats.build (בבדיקות) נתפסת

    grade_edit.connect_stats(build_stats)
    grade_edit.connect_moodle_table(moodle_table.build)


def _busy_jobs() -> list[str]:
    """מה רץ עכשיו במחשב הזה, וההתעדכנות העצמית (dashboard/updater.py) לא מפעילה מחדש באמצעו: משיכה, בדיקה, העלאה, העתקות,
    ריצת מחוון (new_jobs) והמשיכה של הלילה."""
    return actions.running_jobs() + new_jobs.running_jobs() + (["night pull"] if scheduler.in_night_window() else [])


def rehearse() -> None:
    """חזרה של גרסה חדשה לפני שהשרת עובר אליה (updater.prepare), בתהליך נפרד ומתיקייה זמנית. הייבוא של הקובץ הזה הוא
    הבדיקה שהגרסה עולה. אחר כך התיקייה נקראת בקוד החדש ונשמרת בדיסק (actions.VIEW_CACHE), וכשהשרת עולה בו האתר נפתח מיד
    ולא מחכה לקריאה של דקה או שתיים. רק קורא מהתיקייה המשותפת. קריאה שנכשלה לא עוצרת עדכון: גם היום השרת עולה בלעדיה."""
    connect_stores()
    root = actions.root_info()[0]
    if not root:
        return
    actions._use_root(root)
    try:
        actions.state(root)
    except Exception as e:  # noqa: BLE001
        print(f"קריאת התיקייה מראש נכשלה: {type(e).__name__}")
    actions.wait_for_views()


def serve(port: int = 8765, open_browser: bool = True, kept: bool = False) -> int:
    """מחזיר keeper.RESTART כשהשרת נעצר כדי לעלות מיד בגרסה חדשה, אחרת 0. `kept`: רץ תחת keeper, שיעלה אותו שוב."""
    cfg.load_env()
    connect_stores()
    root, err = actions.root_info()
    if root:
        print(f"תיקיית המערכת: {root}")
        # מכאן כל מה שהשרת מריץ ברקע (התקנת הסקילים, המשיכה הלילית, לוח המספרים, הסנכרון) קורא את התיקייה הזאת
        # דרך paths.data_dir(). עד 2026-12-10 זה קרה רק במשיכה או בהכנת החזרה, ולכן בהפעלה הן חיפשו ב-
        # ~/Exercise Checking System, ובכל מחשב שמסנכרן רק את OneDrive סקילי המטלות לא הותקנו לעולם.
        actions._use_root(root)
    else:
        print(err)
        print("\nהאתר יעלה בכל זאת, ויציג את ההסבר הזה עד שהתיקייה תסתנכרן.")
    httpd = SiteServer(("127.0.0.1", port), Handler)
    scheduler.start(_lock)  # משיכה מתוזמנת ביום שההגשה נגמרת (dashboard/scheduler.py)
    # מתעדכנת לבד מ-GitHub כשאף אחד לא עובד עליה (dashboard/updater.py): מכינה הכול, נעצרת, ו-keeper מעלה אותה מיד מעודכנת
    restart = threading.Event()

    def stop_to_update() -> None:
        restart.set()
        httpd.shutdown()

    updater.start(port, stop_to_update, _lock, _busy_jobs, kept)
    _sessions.take_over(paths.work_dir() / auth.HANDOVER_FILE)  # מי שהיה מחובר לפני העדכון נשאר מחובר
    # לוח המספרים הציבורי באתר: רק במחשב שיש ב-.env שלו PUBLIC_STATUS_GIST (dashboard/public_status.py)
    public_status.start()
    # הסקיל exercise-grader נבנה מהקוד של המחשב הזה, כך שכל אחד בצוות מקבל את הגרסה שב-main (dashboard/skills.py)
    skills.start()
    # תיקיית העבודה של בניית מחוון באתר (~/.rubric-work-site, עמודי הסטודנטים שצוירו) מתנקה מעצמה אחרי 14 ימים בלי נגיעה (rubric/work.py)
    new_jobs.start_sweep()
    if root:
        actions.warm_state_soon(root)  # הקריאה הראשונה של התיקייה, לפני שמישהו פותח את האתר
    actions.refresh_status_soon()  # כבר עכשיו, כדי שהתשובה תהיה מוכנה כשהאתר נפתח
    url = f"http://localhost:{port}/"
    print(f"\nבודק חכם פועל: {url}\nכדי לעצור: Ctrl+C או לסגור את החלון.")
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    if not restart.is_set():
        return 0
    _sessions.hand_over(paths.work_dir() / auth.HANDOVER_FILE)
    return keeper.RESTART
