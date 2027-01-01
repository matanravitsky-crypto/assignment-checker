"""A pretend Moodle for the tests that run the pasted scripts themselves (moodle/console_watch.js with
download_parts.js, and moodle/console_upload.js) in a real browser: the grading table in pages, "download selected",
the feedback-ZIP form with its file picker and confirmation page, the grading worksheet with its preview, the files
of every student, and the Content-Security-Policy BGU Moodle sends. It behaves as BGU Moodle was seen to behave on
the real runs (CLAUDE.md, "What the first real run showed"), and `mode` turns on each thing that went wrong there.
Made-up students only. Nothing here is used outside tests."""
from __future__ import annotations

import csv
import io
import json
import os
import re
import shutil
import threading
import time
import zipfile
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from subprocess import Popen  # taken here, at import: the dashboard tests replace subprocess.Popen while they run
from urllib.parse import parse_qs, quote, urlparse

from moodle import paths

VIEW = "/moodle/mod/assign/view.php"
SESSKEY, CONTEXT, REPO = "pretendsess1", 777, "3"
T_GRADE = {"he": "קביעת ציון עבור {$a->student} ל־{$a->grade}", "en": "Set grade for {$a->student} to {$a->grade}"}
T_FEEDBACK = {"he": 'קביעת השדה "{$a->field}" עבור "{$a->student}" ל־"{$a->text}"',
              "en": 'Set field "{$a->field}" for "{$a->student}" to "{$a->text}"'}
HEAD = ["Identifier", "Full name", "Email address", "Status", "Grade", "Maximum Grade", "Grade can be changed",
        "Last modified (submission)", "Last modified (grade)", "Feedback comments"]
SUBMITTED = "יום ראשון, 20 דצמבר 2026, 10:00 AM"
DRAWER = ('<div class="drawer" data-region="right-hand-drawer"><div data-region="message-drawer" role="region">'
          '<div role="alert" class="alert">מחק עבורי ועבור כל השאר 12</div><p>למחוק את 7 ההודעות?</p></div></div>')

_BROWSERS = (
    r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
    r"%LocalAppData%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
)


def find_browser() -> str | None:
    """Chrome or Edge on this computer, or None (then the browser tests are skipped)."""
    forced = os.environ.get("TEST_BROWSER")
    if forced:
        return forced if Path(forced).is_file() else None
    for p in _BROWSERS:
        p = os.path.expandvars(p)
        if Path(p).is_file():
            return p
    return next((shutil.which(n) for n in ("google-chrome", "chrome", "chromium", "chromium-browser", "msedge")
                 if shutil.which(n)), None)


class Student:
    def __init__(self, pid: str, name: str, files: dict[str, bytes]):
        self.pid, self.name, self.files = pid, name, dict(files)
        self.user = str(50000 + int(pid))  # the grading table knows user ids, the ZIP and the worksheet participant ids
        self.email = f"s{pid}@post.example"
        self.feedback: dict[str, bytes] = {}
        self.grade, self.comment = "", ""
        self.submitted: str = SUBMITTED if files else "-"

    @property
    def folder(self) -> str:
        return f"{self.name}_{self.pid}_assignsubmission_file"


def page(body: str, lang: str = "he") -> str:
    return (f"<!doctype html><html dir='rtl' lang='{lang}'><head><meta charset='utf-8'><title>Pretend Moodle</title>"
            f"</head><body><div id='region-main' role='main'>{body}</div></body></html>")


class PretendMoodle:
    """One assignment in a pretend Moodle, served on its own port. `mode` holds what goes wrong in a test."""

    def __init__(self, assignment_id: str, students: list[Student], name: str = "214193210120271-הגשה 0"):
        self.id, self.students, self.name = str(assignment_id), students, name
        self.mode: dict = {}
        self.script = ""            # what the person pastes into the Console
        self.states: list[dict] = []  # what the page showed, as it changed: the bar, its colour, the title
        self.saved: dict[str, bytes] = {}  # what the browser was told to save to Downloads
        self.asked: list[list[str]] = []   # the students of every "download selected"
        self.imports: list[dict] = []      # every feedback ZIP that was imported
        self.grade_runs: list[int] = []    # how many grades each confirmed worksheet changed
        self.posts: list[dict] = []        # every form that came in
        self.due = "יום רביעי, 28 אוקטובר 2026, 11:59 PM"
        self._drafts: dict[str, bytes] = {}
        self._pending: dict[str, object] = {}
        self._item = 555000
        self._lock = threading.Lock()
        self.born = time.time()
        handler = type("H", (_Handler,), {"moodle": self})
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_port
        self.origin = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    @classmethod
    def of_assignment(cls, a_dir: Path, assignment_id: str, **more) -> "PretendMoodle":
        """The students of an assignment folder of the tests, each with the files they handed in (from the key)."""
        by_pid: dict[str, Student] = {}
        with (a_dir / paths.KEY).open(encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                name = r["original_folder"].rsplit(f"_{r['participant_id']}_", 1)[0]
                s = by_pid.setdefault(r["participant_id"], Student(r["participant_id"], name, {}))
                s.files[r["original_file"]] = (a_dir / paths.TO_GRADE / r["anon_file"]).read_bytes()
                s.submitted = SUBMITTED
        return cls(assignment_id, list(by_pid.values()), **more)

    @property
    def grading_url(self) -> str:
        return f"{self.origin}{VIEW}?id={self.id}&action=grading"

    def student(self, pid: str) -> Student:
        return next(s for s in self.students if s.pid == str(pid))

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    # ---------- what the tests look at ----------
    def bars(self) -> list[str]:
        return [s["bar"] for s in self.states if s.get("bar")]

    def last(self) -> dict:
        return self.states[-1] if self.states else {}

    def wait(self, done, seconds: float = 60, what: str = "") -> None:
        end = time.time() + seconds
        while time.time() < end:
            if done():
                return
            time.sleep(0.05)
        raise AssertionError(f"waited {seconds} s for {what or 'the script'}; the page showed: {self.bars()[-4:]} "
                             f"errors: {[s for s in self.states if s.get('jsError')]}")

    def wait_bar(self, text: str, seconds: float = 60) -> str:
        self.wait(lambda: any(text in b for b in self.bars()), seconds, f"a bar with {text!r}")
        return next(b for b in self.bars() if text in b)

    # ---------- the pages ----------
    def shown(self) -> list[Student]:
        keep = self.mode.get("filter")  # the person's own filter on the grading table: only these are listed
        return [s for s in self.students if keep is None or s.pid in keep]

    def table(self, number: int) -> str:
        per = self.mode.get("perpage", 2)
        rows = self.shown()
        pages = max(1, -(-len(rows) // per))
        number = min(number, pages - 1)  # past the end Moodle shows the last page again
        out = []
        for i, s in enumerate(rows[number * per:(number + 1) * per]):
            subs = "".join(f'<a href="/moodle/pluginfile.php/{CONTEXT}/assignsubmission_file/submission_files/{s.user}/'
                           f'{quote(n)}">{n}</a> ' for n in s.files if not self.mode.get("no_links"))
            fbs = "".join(f'<a href="/moodle/pluginfile.php/{CONTEXT}/assignfeedback_file/feedback_files/{s.user}/'
                          f'{quote(n)}">{n}</a> ' for n in s.feedback)
            mail = "" if s.pid in self.mode.get("no_email", ()) else s.email
            out.append(f'<tr id="u{i}"><td class="cell c0"><input type="checkbox" name="selectedusers" value="{s.user}"></td>'
                       f'<td class="cell c1">{s.name}</td><td class="cell c2">{mail}</td><td class="cell c3">הוגש</td>'
                       f'<td class="cell c4">{s.grade}</td><td class="cell c5">{subs}</td>'
                       f'<td class="cell c6">{s.submitted}</td><td class="cell c7">{fbs}</td></tr>')
        folders = "" if self.mode.get("no_folders_box") else \
            f'<input type="checkbox" id="downloadasfolders_1" {"" if self.mode.get("folders_off") else "checked"}>'
        return page(f"""<h1>הגשות</h1>{folders}
<select name="filter"><option value="{self.mode.get('filter_name', '')}" selected>סינון</option></select>
<select name="perpage"><option value="{per}" selected>{per}</option></select>
<table class="generaltable"><thead><tr><th class="header c0"></th><th class="header c1">שם</th>
<th class="header c2">דואר</th><th class="header c3">מצב</th><th class="header c4">ציון</th>
<th class="header c5">קבצים</th><th class="header c6">עדכון אחרון (הגשה)</th><th class="header c7">משוב</th></tr></thead>
<tbody>{''.join(out)}</tbody></table>{DRAWER if self.mode.get('drawer') else ''}
<script>window.M = {{cfg: {{sesskey: "{SESSKEY}"}}}}; window.AUTOCLICK = {json.dumps(not self.mode.get('no_click'))};</script>
<script src="/harness/harness.js"></script>""" + ('<script src="/harness/script.js"></script>' if number == 0 else ""),
                    self.mode.get("lang", "he"))

    def picker(self, kind: str, item: int) -> str:
        options = {"repositories": {"5": {"id": "5", "name": "Recent {files}", "type": "recent"},
                                    REPO: {"id": REPO, "name": 'העלאת "קובץ"', "type": "upload"}},
                   "context": {"id": CONTEXT}, "client_id": "abc123", "itemid": item, "env": "filepicker",
                   "accepted_types": [kind], "maxbytes": 786432000, "areamaxbytes": -1}
        if self.mode.get("no_upload_repo"):
            del options["repositories"][REPO]
        return f"<script>Y.use('x', function() {{ M.form_filepicker.init(Y, {json.dumps(options, ensure_ascii=False)}); }});</script>"

    def hidden(self, action: str, plugin: str) -> str:
        return (f'<input type="hidden" name="id" value="{self.id}"><input type="hidden" name="action" value="viewpluginpage">'
                f'<input type="hidden" name="pluginaction" value="{action}"><input type="hidden" name="plugin" value="{plugin}">'
                f'<input type="hidden" name="pluginsubtype" value="assignfeedback"><input type="hidden" name="sesskey" value="{SESSKEY}">')

    def zip_form(self) -> str:
        self._item += 1
        field = self.mode.get("zip_field", "feedbackzip")
        return page(f"""<h1>העלאת קובצי משוב</h1><form action="view.php" method="post" id="mform1">
{self.hidden("uploadzip", "file")}<input type="hidden" name="_qf__assignfeedback_file_upload_zip_form" value="1">
<input type="hidden" name="{field}" id="id_feedbackzip" value="{self._item}">
<input type="submit" name="submitbutton" value="יבוא קבצי משוב"><input type="submit" name="cancel" value="ביטול">
</form>{self.picker(".zip", self._item)}""")

    def grades_form(self) -> str:
        self._item += 1
        return page(f"""<h1>העלאת גיליון ציונים</h1><form action="view.php" method="post" id="mform2">
{self.hidden("uploadgrades", "offline")}<input type="hidden" name="_qf__assignfeedback_offline_import_grades_form" value="1">
<input type="hidden" name="gradesfile" id="id_gradesfile" value="{self._item}">
<select name="encoding"><option value="UTF-8" selected>UTF-8</option></select>
<select name="separator"><option value="comma" selected>,</option></select>
<input type="hidden" name="ignoremodified" value="0"><input type="checkbox" name="ignoremodified" value="1">
<input type="submit" name="submitbutton" value="העלאת גיליון ציונים"><input type="submit" name="cancel" value="ביטול">
</form>{self.picker(".csv", self._item)}""", self.mode.get("lang", "he"))

    def worksheet(self) -> bytes:
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(HEAD)
        for s in self.students:
            w.writerow([f"Participant {s.pid}", s.name, self.mode.get("emails", {}).get(s.pid, s.email), "Submitted",
                        s.grade, "100.00", "Yes", s.submitted, "-", s.comment])
        return ("\ufeff" + out.getvalue()).encode("utf-8")

    # ---------- "download selected" ----------
    def selected(self, users: list[str]) -> tuple[bytes, str] | None:
        """(the body, its content type) of the submissions of these students, or None when none of them has a file."""
        self.asked.append(list(users))
        who = [s for s in self.students if s.user in users and s.files]
        files = [(s, n, d) for s in who for n, d in s.files.items()]
        if not files:
            return None
        if len(files) == 1 and not self.mode.get("always_zip"):  # one file: Moodle sends it as it is, with no ZIP
            return files[0][2], "application/pdf"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            for s, n, d in files:
                z.writestr(n if self.mode.get("flat") else f"{s.folder}/{n}", d)
        data = buf.getvalue()
        cuts = self.mode.get("cut", 0)  # Moodle ends a big ZIP early, and it still arrives as a finished answer
        if cuts and len(users) > 1:
            self.mode["cut"] = cuts - 1
            data = data[:len(data) // 2]
        return data, "application/zip"

    # ---------- the feedback ZIP ----------
    def take_zip(self, data: bytes) -> int:
        names = [n for n in zipfile.ZipFile(io.BytesIO(data)).namelist() if not n.endswith("/")]
        took = 0
        drop = set(self.mode.get("drop", ())) | set(self.mode.pop("drop_once", ()))  # Moodle leaves a file out and says nothing
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in names:
                m = re.fullmatch(r".+_(\d+)_assignsubmission_file/([^/]+)", n)
                s = next((s for s in self.students if m and s.pid == m.group(1)), None)
                if s is None or s.pid in drop:
                    continue
                target = self.student(self.mode["swap"][s.pid]) if s.pid in self.mode.get("swap", {}) else s
                target.feedback[m.group(2)] = z.read(n)
                took += 1
        self.imports.append({"files": len(names), "took": took})
        return len(names)


class _Handler(BaseHTTPRequestHandler):
    moodle: PretendMoodle
    protocol_version = "HTTP/1.0"

    def log_message(self, *a):
        pass

    def send(self, body, kind="text/html; charset=utf-8", status=200, more=()):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Security-Policy", "connect-src 'self' https:")  # as BGU Moodle sends
        for k, v in more:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def expired(self) -> bool:
        m = self.moodle
        if m.mode.get("expired"):  # an ended session at BGU: nginx's 404, not a login page
            self.send("<html><body><center><h1>404 Not Found</h1></center><hr><center>nginx</center></body></html>", status=404)
            return True
        return False

    def do_GET(self):
        m = self.moodle
        url = urlparse(self.path)
        q = {k: v[-1] for k, v in parse_qs(url.query).items()}
        if url.path == "/harness/harness.js":
            return self.send(HARNESS, "text/javascript; charset=utf-8")
        if url.path == "/harness/paste":  # a script pasted later, into a page that is already open
            return self.send(m.mode.pop("paste", ""), "text/plain; charset=utf-8")
        if url.path == "/harness/script.js":
            return self.send(m.script, "text/javascript; charset=utf-8")
        if url.path == "/favicon.ico":
            return self.send("", status=404)
        if self.expired():
            return
        files = re.fullmatch(rf"/moodle/pluginfile\.php/{CONTEXT}/(assignsubmission_file/submission_files|"
                             r"assignfeedback_file/feedback_files)/(\d+)/(.+)", url.path)
        if files:
            s = next((s for s in m.students if s.user == files.group(2)), None)
            held = (s.files if "submission" in files.group(1) else s.feedback) if s else {}
            name = [n for n in held if quote(n) == files.group(3) or n == files.group(3)]
            if not name or files.group(2) in m.mode.get("unreadable", ()):
                return self.send(page("אין קובץ"), status=404 if not name else 200)
            return self.send(held[name[0]], "application/pdf")
        if url.path == VIEW and q.get("id") != m.id and q.get("action") == "grading":
            return self.send(m.table(0))  # the grading page of another assignment
        if url.path != VIEW or q.get("id") != m.id:
            return self.send(page("אין עמוד כזה"), status=200 if url.path == VIEW else 404)
        if q.get("pluginaction") == "downloadgrades":
            if m.mode.get("no_worksheet"):  # "Offline grading worksheet" is off in the assignment: a page, not a file
                return self.send(page("<h1>הגשות</h1>"))
            return self.send(m.worksheet(), "application/download")
        if q.get("pluginaction") == "uploadgrades":
            return self.send(page("<h1>הגשות</h1>") if m.mode.get("no_worksheet") else m.grades_form())
        if q.get("pluginaction") == "uploadzip":
            return self.send(page("<h1>הגשות</h1>") if m.mode.get("no_zip_form") else m.zip_form())
        if q.get("action") == "grading":
            return self.send(m.table(int(q.get("page", 0))))
        return self.send(page(f"<h1>{m.name}</h1><div data-region='activity-dates'><div>נפתח: יום ראשון, 18 אוקטובר 2026, "
                              f"12:00 AM</div><div>מסתיים: {m.due}</div></div>"))

    def do_POST(self):
        m = self.moodle
        url = urlparse(self.path)
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        q = {k: v[-1] for k, v in parse_qs(url.query).items()}
        if url.path == "/harness/state":
            m.states.append({**json.loads(raw), "at": round(time.time() - m.born, 1)})
            return self.send("ok", "text/plain")
        if url.path == "/harness/saved":
            m.saved[q["name"]] = raw
            if m.mode.get("downloads"):  # as Chrome would: into the Downloads folder of the test
                (Path(m.mode["downloads"]) / q["name"]).write_bytes(raw)
            return self.send("ok", "text/plain")
        if self.expired():
            return
        if url.path == "/moodle/repository/repository_ajax.php":
            msg = BytesParser(policy=default).parsebytes(
                b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + raw)
            parts = {p.get_param("name", header="content-disposition"): p for p in msg.iter_parts()}
            text = {k: p.get_content().strip() for k, p in parts.items() if k not in ("repo_upload_file", "accepted_types[]")}
            if text.get("sesskey") != SESSKEY or text.get("repo_id") != REPO or text.get("ctx_id") != str(CONTEXT) \
                    or m.mode.get("draft_refused"):
                return self.send(json.dumps({"error": "הקובץ גדול מדי"}, ensure_ascii=False), "application/json")
            f = parts["repo_upload_file"]
            m._drafts[text["itemid"]] = f.get_payload(decode=True)
            return self.send(json.dumps({"url": "draft", "id": text["itemid"], "file": f.get_filename()}), "application/json")
        if url.path == "/moodle/lib/ajax/service.php":
            ask = json.loads(raw)[0]["args"]["strings"]
            if m.mode.get("no_strings"):
                return self.send(json.dumps([{"error": True, "exception": {"message": "x"}}]), "application/json")
            # a string comes in the language asked for; with none, in the person's own (not always the page's)
            own = m.mode.get("own_lang", "he")
            text = {"gradeupdate": T_GRADE, "feedbackupdate": T_FEEDBACK}
            return self.send(json.dumps([{"error": False, "data": [
                {"stringid": a["stringid"], "component": a["component"], "lang": a.get("lang", own),
                 "string": text[a["stringid"]].get(a.get("lang", own), text[a["stringid"]]["en"])} for a in ask]}],
                ensure_ascii=False), "application/json")
        if url.path != VIEW:
            return self.send(page("אין עמוד כזה"), status=404)
        form = {k: v[-1] for k, v in parse_qs(raw.decode("utf-8"), keep_blank_values=True).items()}
        m.posts.append(form)
        if form.get("sesskey") != SESSKEY or "cancel" in form:
            return self.send(page("<div class='alert alert-danger'>טופס לא תקין</div>"))
        if form.get("operation") == "downloadselected":
            got = m.selected(form.get("selectedusers", "").split(","))
            if got is None:
                return self.send(m.table(0))
            name = quote(f"{m.name}-{m.id}.zip")
            return self.send(got[0], got[1], more=[("Content-Disposition", f"attachment; filename*=UTF-8''{name}")])
        if form.get("pluginaction") == "uploadgrades":
            return self.grades(form)
        if form.get("pluginaction") != "uploadzip" or "submitbutton" not in form:
            return self.send(page("<div class='alert alert-danger'>טופס לא תקין</div>"))
        if form.get("confirm") == "1":
            data = m._pending.pop(form.get("importid", ""), None)
            if data is None:
                return self.send(page("<div class='alert alert-danger'>אין ייבוא כזה</div>"))
            return self.imported(m.take_zip(data))
        data = m._drafts.pop(form.get("feedbackzip", ""), None)
        if data is None or form.get("_qf__assignfeedback_file_upload_zip_form") != "1":
            return self.send(m.zip_form())  # no file: the form again
        if m.mode.get("at_once"):  # a Moodle that imports with no confirmation page
            return self.imported(m.take_zip(data))
        names = [n for n in zipfile.ZipFile(io.BytesIO(data)).namelist() if not n.endswith("/")]
        listed = max(0, len(names) + m.mode.get("listed", 0))  # BGU listed 31 of a ZIP of 32, and imported all 32
        m._item += 1
        m._pending[str(m._item)] = data
        items = "".join(f"<li>feedback.pdf ({i})</li>" for i in range(listed))
        self.send(page(f"""<h1>אישור</h1><form action="view.php" method="post">{m.hidden("uploadzip", "file")}
<input type="hidden" name="confirm" value="1"><input type="hidden" name="importid" value="{m._item}">
<ul>{items}</ul>{"" if m.mode.get("no_confirm_button") else '<input type="submit" name="submitbutton" value="אישור">'}
<input type="submit" name="cancel" value="ביטול"></form>"""))

    def imported(self, count: int):
        m = self.moodle
        count += m.mode.get("said", 0)
        self.send(page("<span class='notifications'><div class='alert alert-success' role='alert'>"
                       f"קובצי משוב שנוספו: {count}. קובצי משוב שעודכנו: 0.</div></span>"
                       "<table><tr><td>טבלת ההגשות</td></tr></table>" + (DRAWER if m.mode.get("drawer") else "")))

    def grades(self, form: dict):
        m = self.moodle
        lang = m.mode.get("lang", "he")
        if "submitbutton" not in form:
            return self.send(page("<div class='alert alert-danger'>טופס לא תקין</div>"))
        if form.get("confirm") == "1":
            rows = m._pending.pop(form.get("importid", ""), None)
            if rows is None:
                return self.send(page("<div class='alert alert-danger'>אין ייבוא כזה</div>"))
            for pid, grade, comment in rows:
                if pid not in m.mode.get("grade_lost", ()):
                    m.student(pid).grade, m.student(pid).comment = grade, comment
            m.grade_runs.append(len(rows))
            return self.send(page(f"<div class='alert alert-success' role='alert'>עודכנו {len(rows)} ציונים ומשובים</div>"))
        data = m._drafts.pop(form.get("gradesfile", ""), None)
        if data is None or form.get("_qf__assignfeedback_offline_import_grades_form") != "1":
            return self.send(page("<div class='alert alert-danger'>חסר קובץ</div>" + m.grades_form()))
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
        if rows[0] != HEAD:
            return self.send(page("<div class='alert alert-danger'>כותרות לא מוכרות</div>" + m.grades_form()))
        lines, changed = [], []
        for r in rows[1:]:
            s = m.student(r[0].split()[-1])
            grade, comment = r[4], r[9]
            if form.get("ignoremodified") != "1":  # Hebrew Moodle cannot read its own dates: every row "changed since"
                continue
            new = grade != "" and (s.grade == "" or float(s.grade) != float(grade))
            mark = "\u2068" if m.mode.get("bidi") else ""
            if new:
                lines.append(T_GRADE[lang].replace("{$a->student}", mark + s.name + mark).replace("{$a->grade}", grade))
            if comment != s.comment:
                lines.append(T_FEEDBACK[lang].replace("{$a->field}", "הערות משוב").replace("{$a->student}", s.name)
                             .replace("{$a->text}", comment))
            if new or comment != s.comment:
                changed.append((s.pid, f"{float(grade):.2f}" if grade != "" else s.grade, comment))
        lines = lines[m.mode.get("skip_lines", 0):]
        m._item += 1
        m._pending[str(m._item)] = changed
        body = "<ul>" + "".join(f"<li>{line}</li>" for line in lines) + "</ul>" if lines else "אין שינויים"
        self.send(page(f"""<h1>אישור השינויים</h1><form action="view.php" method="post">{m.hidden("uploadgrades", "offline")}
<input type="hidden" name="confirm" value="1"><input type="hidden" name="importid" value="{m._item}">
<input type="hidden" name="ignoremodified" value="1">{body}
<input type="submit" name="submitbutton" value="אישור"><input type="submit" name="cancel" value="ביטול"></form>""", lang))


# What runs in the pretend page next to the pasted script: it tells the test what the person would see (the bar, its
# colour, the title), clicks the bar when the script asks for a click, and hands over what Chrome would have saved
HARNESS = r"""
(() => {
  const post = (path, body) => fetch(path, { method: "POST", body }).catch(() => {});
  const blobs = new Map();
  const make = URL.createObjectURL.bind(URL);
  URL.createObjectURL = (b) => { const u = make(b); blobs.set(u, b); return u; };
  const click = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    if (this.download && blobs.has(this.href)) return post("/harness/saved?name=" + encodeURIComponent(this.download), blobs.get(this.href));
    return click.call(this);
  };
  window.addEventListener("error", (e) => post("/harness/state", JSON.stringify({ jsError: String(e.message) })));
  window.addEventListener("unhandledrejection", (e) => post("/harness/state", JSON.stringify({ jsError: String(e.reason) })));
  let last = "";
  setInterval(() => fetch("/harness/paste").then((r) => r.text()).then((t) => { if (t) (0, eval)(t); }).catch(() => {}), 200);
  setInterval(() => {
    const box = document.getElementById("bodek-upload") || document.getElementById("bodek-pull");
    if (box && box.onclick && window.AUTOCLICK) box.click();
    const now = JSON.stringify({ bar: box ? box.textContent : "", colour: box ? box.style.background : "",
      title: document.title, upload: window.__bodekUpload || null, pull: window.__moodleParts || null });
    if (now !== last) { last = now; post("/harness/state", now); }
  }, 50);
})();
"""


class Browser:
    """A headless Chrome (or Edge) on one page, with a profile of its own. Closed by the test."""

    def __init__(self, url: str, profile: Path):
        exe = find_browser()
        assert exe, "no Chrome or Edge on this computer"
        self.proc = Popen([exe, "--headless=new", f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
                           "--disable-popup-blocking", "--disable-extensions", "--disable-gpu", "--no-sandbox",
                           "--disable-dev-shm-usage",
                           "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                           "--disable-backgrounding-occluded-windows", "--remote-debugging-port=0",
                           # nothing outside this computer: the site's tab would ask the public board and Google
                           "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1", url])

    def close(self) -> None:
        self.proc.kill()
        try:
            self.proc.wait(10)
        except Exception:
            pass
