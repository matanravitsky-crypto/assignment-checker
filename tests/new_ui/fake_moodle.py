"""A made-up Moodle for trying the upload script by hand (python -m tests.new_ui.serve --moodle 8767).

The upload of /new ends in a script a person pastes into Moodle's console (moodle/console_upload.js). It works only on a
Moodle page of another address, which may not connect to this computer (BGU's Content-Security-Policy), and asks the
system through the tab that opened it. This server gives that page: the grading table, the feedback-ZIP form with its file
picker and confirmation list, and the offline grading worksheet, built as BGU's Moodle answered the script on 2026-12-21
(CLAUDE.md, "What the first real run showed"). It keeps what was uploaded in memory, so the script's check afterwards reads
back what Moodle holds. Students are the made-up ones of the made-up folder (tests/new_ui/fake_folder.py), as numbers.

A pull runs too: the table shows when each student submitted, `more` made-up students submitted and were not pulled yet
(and three did not submit), and a download goes to the test server's own Downloads folder, not to the person's (SAVE).

Only for tests and for trying screens by hand: product code never imports it.
"""
from __future__ import annotations

import csv
import html
import io
import json
import re
import threading
import zipfile
from email.parser import BytesParser
from email.policy import HTTP
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

from moodle import paths

ROOT = "/moodle"
VIEW = ROOT + "/mod/assign/view.php"
CSP = "default-src 'self' 'unsafe-inline'; connect-src 'self' https:"   # as BGU: its page cannot reach http://localhost
SESSKEY = "madeup0001"
ITEM = {"uploadzip": "700001", "uploadgrades": "700002"}
FIELD = {"uploadzip": "feedbackzip", "uploadgrades": "gradesfile"}
PLUGIN = {"uploadzip": "file", "uploadgrades": "offline"}
STRINGS = {"gradeupdate": "Set grade for {$a->student} to {$a->grade}",
           "feedbackupdate": "Set field \"{$a->field}\" for \"{$a->student}\" to \"{$a->text}\""}
MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]
# what the page downloads goes to the test server's Downloads: the browser of whoever tries it keeps nothing
SAVE = """<script>window.M = { cfg: { sesskey: "%s" } };
const kept = new Map();
URL.createObjectURL = (b) => { const u = "blob:made-up/" + kept.size; kept.set(u, b); return u; };
URL.revokeObjectURL = () => {};
const click = HTMLAnchorElement.prototype.click;
HTMLAnchorElement.prototype.click = function () {
  if (!this.download || !kept.has(this.href)) return click.call(this);
  fetch("/made-up/download?name=" + encodeURIComponent(this.download), { method: "POST", body: kept.get(this.href) });
};</script>""" % SESSKEY


def words(d: datetime) -> str:
    """A time as BGU's Hebrew Moodle shows it."""
    return f"יום שישי, {d.day} {MONTHS[d.month - 1]} {d.year}, {d.hour % 12 or 12}:{d.minute:02} {'PM' if d.hour >= 12 else 'AM'}"


SHEET = ["Identifier", "Full name", "Email address", "Status", "Grade", "Maximum grade", "Last modified (grade)", "Feedback comments"]


class Assignment:
    """One assignment as Moodle holds it: a row per student of the key, with the submission the folder has."""

    def __init__(self, a_dir: Path, more: int = 0):
        self.students: dict[str, dict] = {}
        self.drafts: dict[str, bytes] = {}     # draft item id -> the file that waits in it
        self.imports: list[dict] = []          # what was confirmed, one line each: for the person who looks
        with (a_dir / paths.KEY).open(encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                s = self.students.setdefault(r["participant_id"], {
                    "name": f"Student {r['number']}", "email": f"student{r['number']}@example.com",
                    "grade": "", "comment": "", "feedback": {}, "submission": {}, "when": datetime(2026, 10, 1, 14, 1)})
                s["submission"][r["anon_file"]] = (a_dir / paths.TO_GRADE / r["anon_file"]).read_bytes()
        work = next(iter(self.students.values()), {"submission": {"x": b"%PDF"}})["submission"]
        for i in range(more + 3 if more else 0):   # not pulled yet; the last three did not submit
            pid = str(310000 + i)
            self.students[pid] = {"name": f"Student M{i}", "email": f"m{i}@example.com", "grade": "", "comment": "", "feedback": {},
                                  "submission": {"hw.pdf": next(iter(work.values())) + b"%% %d" % i} if i < more else {},
                                  "when": datetime.now() - timedelta(days=1) if i < more else None}

    def zip_of(self, pids: list[str]) -> bytes:
        """"Download selected": a folder per student who submitted."""
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            for pid in pids:
                for name, data in self.students[pid]["submission"].items():
                    z.writestr(f"{self.students[pid]['name']}_{pid}_assignsubmission_file/{name}", data)
        return out.getvalue()

    def zip_files(self) -> list[tuple[str, str, bytes]]:
        """The draft ZIP as Moodle reads it: (participant id, file name, bytes), only for students it knows."""
        out = []
        with zipfile.ZipFile(io.BytesIO(self.drafts.get(ITEM["uploadzip"], b""))) as z:
            for n in z.namelist():
                m = re.search(r"_(\d+)_assignsubmission_file", n)
                if m and m.group(1) in self.students and not n.endswith("/"):
                    out.append((m.group(1), n.rsplit("/", 1)[-1], z.read(n)))
        return out

    def sheet(self) -> bytes:
        f = io.StringIO()
        w = csv.writer(f)
        w.writerow(SHEET)
        for pid, s in self.students.items():
            w.writerow([f"Participant {pid}", s["name"], s["email"], "Submitted for grading", s["grade"], "100.00", "-", s["comment"]])
        return f.getvalue().encode("utf-8-sig")

    def sheet_changes(self) -> list[tuple[str, str, str]]:
        """What the draft worksheet would change: (participant id, "grade" or "comment", the new value)."""
        rows = list(csv.DictReader(io.StringIO(self.drafts.get(ITEM["uploadgrades"], b"").decode("utf-8-sig"))))
        out = []
        for r in rows:
            pid = r["Identifier"].split()[-1]
            for key, col in (("grade", "Grade"), ("comment", "Feedback comments")):
                if pid in self.students and (r.get(col) or "") and r[col] != self.students[pid][key]:
                    out.append((pid, key, r[col]))
        return out


def handler(assignments: dict[str, Assignment], origin: str, downloads: Path | None = None):
    class Moodle(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, body, kind="text/html; charset=utf-8", status=200, name=""):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind)
            if name:
                self.send_header("Content-Disposition", f'attachment; filename="{name}"')
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _page(self, inside: str):
            self._send(f"<!doctype html><html lang='he' dir='rtl'><meta charset='utf-8'><title>Moodle (made up)</title>"
                       f"<div role='main' id='region-main'><h2>Moodle מדומה, לבדיקות בלבד</h2>{inside}</div></html>")

        def _form(self, mid: str, action: str, more: str = "", submit: str = "submitbutton", options: bool = True):
            picker = json.dumps({"itemid": int(ITEM[action]), "client_id": "c1", "env": "filepicker", "maxbytes": -1, "areamaxbytes": -1,
                                 "context": {"id": 5}, "accepted_types": [".zip" if action == "uploadzip" else ".csv"],
                                 "repositories": {"4": {"id": "4", "type": "upload", "name": "Upload {a} file"}}})
            hidden = {"id": mid, "action": "viewpluginpage", "pluginaction": action, "plugin": PLUGIN[action],
                      "pluginsubtype": "assignfeedback", "sesskey": SESSKEY, FIELD[action]: ITEM[action]}
            self._page(f"<form method='post' action='{VIEW}'>"
                       + "".join(f"<input type='hidden' name='{k}' value='{v}'>" for k, v in hidden.items()) + more
                       + f"<input type='submit' name='{submit}' value='Submit'><input type='submit' name='cancel' value='Cancel'></form>"
                       + (f"<script>/* M.form_filepicker.init(Y, {picker}); */</script>" if options else ""))

        def do_GET(self):
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path.startswith(ROOT + "/pluginfile.php/"):
                _, _, _, mid, plugin, _, pid, name = url.path.split("/", 7)
                held = assignments[mid].students[pid]["feedback" if plugin == "assignfeedback_file" else "submission"]
                return self._send(held[unquote(name)], "application/pdf")
            if url.path == "/made-up/imports":     # what was confirmed until now, for the person who looks
                return self._send(json.dumps({m: a.imports for m, a in assignments.items()}, ensure_ascii=False, indent=1), "application/json")
            a = assignments.get(q.get("id", ""))
            if url.path != VIEW or a is None:
                return self._send("not here", status=404)
            if q.get("pluginaction") == "downloadgrades":
                return self._send(a.sheet(), "text/csv; charset=utf-8")
            if q.get("pluginaction") == "uploadzip":
                return self._form(q["id"], "uploadzip")
            if q.get("pluginaction") == "uploadgrades":
                return self._form(q["id"], "uploadgrades", "<input type='checkbox' name='ignoremodified' value='1'>")
            page, size = int(q.get("page", 0)), 10     # the real table is in pages too
            some = list(a.students.items())[page * size:(page + 1) * size]
            link = lambda pid, plugin, area, n: f"<a href='{ROOT}/pluginfile.php/{q['id']}/{plugin}/{area}/{pid}/{quote(n)}'>{html.escape(n)}</a>"
            self._page(SAVE + "<table><thead><tr>" + "".join(
                f"<th class='header c{i}'>{t}</th>" for i, t in enumerate(["", "שם", "דואר", "ציון", "עדכון אחרון (הגשה)", "הגשה", "משוב"])) + "</tr></thead>" + "".join(
                f"<tr><td><input type='checkbox' name='selectedusers' value='{pid}'></td><td>{s['name']}</td><td>{s['email']}</td><td>{s['grade'] or '-'}</td>"
                f"<td class='cell c4'>{words(s['when']) if s['when'] else '-'}</td>"
                f"<td>{''.join(link(pid, 'assignsubmission_file', 'submission_files', n) for n in s['submission'])}</td>"
                f"<td>{''.join(link(pid, 'assignfeedback_file', 'feedback_files', n) for n in s['feedback'])}</td></tr>" for pid, s in some) + "</table>")

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            url = urlparse(self.path)
            if self.headers.get("Origin") != origin:   # a form of another page: Moodle's sesskey would refuse it
                return self._send("wrong origin", status=403)
            if url.path == "/made-up/download" and downloads:
                name = Path(parse_qs(url.query)["name"][0]).name
                (downloads / name).write_bytes(body)
                return self._send("saved")
            if url.path == ROOT + "/repository/repository_ajax.php":
                form = BytesParser(policy=HTTP).parsebytes(b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + body)
                part = {p.get_param("name", header="content-disposition"): p for p in form.iter_parts()}
                text = lambda k: part[k].get_payload(decode=True).decode()
                if text("sesskey") != SESSKEY or text("repo_id") != "4":
                    return self._send(json.dumps({"error": "sesskey"}), "application/json")
                for a in assignments.values():
                    a.drafts[text("itemid")] = part["repo_upload_file"].get_payload(decode=True)
                return self._send(json.dumps({"url": "draft", "id": text("itemid"), "file": text("title")}), "application/json")
            if url.path == ROOT + "/lib/ajax/service.php":
                ask = json.loads(body)[0]["args"]["strings"]
                return self._send(json.dumps([{"error": False, "data": [{**s, "string": STRINGS[s["stringid"]]} for s in ask]}]), "application/json")
            f = {k: v[0] for k, v in parse_qs(body.decode()).items()}
            a = assignments.get(f.get("id", ""))
            if url.path != VIEW or a is None or f.get("sesskey") != SESSKEY or "cancel" in f:
                return self._send("not here", status=404)
            if f.get("operation") == "downloadselected":
                pids = [p for p in f["selectedusers"].split(",") if p in a.students and a.students[p]["submission"]]
                return self._send(a.zip_of(pids), "application/zip", name=f"90417-HW-{f['id']}.zip") if pids else self._page("nothing")
            sure = "<input type='hidden' name='confirm' value='1'><input type='hidden' name='importid' value='9'>"
            if f["pluginaction"] == "uploadzip":
                files = a.zip_files()
                if "confirm" not in f:
                    return self._form(f["id"], "uploadzip", sure + "<ul>" + "".join(
                        f"<li>{html.escape(a.students[pid]['name'])}: {html.escape(n)}</li>" for pid, n, _ in files) + "</ul>", options=False)
                for pid, n, data in files:
                    a.students[pid]["feedback"][n] = data
                a.imports.append({"kind": "files", "count": len(files)})
                return self._page(f"<div class='alert'>{len(files)} feedback files added, 0 updated</div>")
            if f["pluginaction"] == "uploadgrades":
                changes = a.sheet_changes() if f.get("ignoremodified") == "1" or "confirm" in f else []   # Hebrew dates: every row is skipped
                if "confirm" not in f:
                    lines = [STRINGS["gradeupdate"].replace("{$a->student}", a.students[p]["name"]).replace("{$a->grade}", v) if k == "grade"
                             else STRINGS["feedbackupdate"].replace("{$a->student}", a.students[p]["name"]).replace("{$a->field}", "Feedback comments").replace("{$a->text}", v)
                             for p, k, v in changes]
                    return self._form(f["id"], "uploadgrades", sure + "<ul>" + "".join(f"<li>{html.escape(t)}</li>" for t in lines) + "</ul>", options=False)
                for pid, key, value in changes:
                    a.students[pid][key] = value
                a.imports.append({"kind": "grades", "count": sum(k == "grade" for _, k, _ in changes)})
                return self._page(f"<div class='alert'>{sum(k == 'grade' for _, k, _ in changes)} grades updated</div>")
            self._send("not here", status=404)

    return Moodle


def start(root: Path, port: int, more: int = 0, downloads: Path | None = None) -> tuple[ThreadingHTTPServer, str]:
    """Serve every assignment of the made-up folder `root` that has a Moodle id, with `more` students that were not pulled.
    `downloads`: where a pull's parts are saved. Returns (the server, its origin)."""
    found = {}
    for info in root.rglob(paths.INFO):
        mid = str(json.loads(info.read_text(encoding="utf-8")).get("id") or "")
        if mid and (info.parent / paths.KEY).exists():
            found[mid] = Assignment(info.parent, more)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), BaseHTTPRequestHandler)
    origin = f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.RequestHandlerClass = handler(found, origin, downloads)
    threading.Thread(target=httpd.serve_forever, name="made-up-moodle", daemon=True).start()
    return httpd, origin
