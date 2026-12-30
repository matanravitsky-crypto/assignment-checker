"""The made-up folder of the new interface (fake_folder.py) as the real server reads it (actions.state), and the
isolation of the test server (serve.py). The folder is built once for the module: its 24 works are graded by the real
grading code with a fake Claude, about a minute."""
from __future__ import annotations

import json
import re
import socket
from collections import Counter
from pathlib import Path

import pytest

from dashboard import actions
from grading import grade as grading
from moodle import claude_code, claude_driver, course_settings, paths
from rubric import skill
from tests.new_ui import fake_folder, serve

ROOT = Path(__file__).resolve().parents[2]


def _refuse(*a, **k):
    raise AssertionError("the fake folder is graded only by its fake Claude")


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    tmp = tmp_path_factory.mktemp("fake-folder")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("ASSIGNMENT_WORK", str(tmp / "work"))
        mp.setenv("ASSIGNMENT_DATA", str(tmp / "shared" / fake_folder.SYSTEM))
        mp.delenv("ANTHROPIC_API_KEY", raising=False)
        mp.delenv("GRADER_NAME", raising=False)
        mp.setattr(claude_code, "find_claude", lambda: None)
        mp.setattr(grading, "claude_ask", _refuse)
        return fake_folder.build(tmp / "shared", tmp / "rubric-work")


@pytest.fixture(scope="module")
def state(built) -> dict:
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("ASSIGNMENT_DATA", str(built))
        mp.setenv("ASSIGNMENT_WORK", str(built.parent.parent / "work"))
        mp.setenv("GRADER_NAME", fake_folder.ME)
        mp.setattr(claude_driver, "auth_status", lambda *a, **k: {"logged_in": False, "message": "fake"})
        mp.setattr(actions, "refresh_status_soon", lambda: None)
        return actions.state(built)


def _course(state: dict, course_id: str) -> list[dict]:
    """The assignments of one course of one semester, by its id ("2026-2027/A/Linear Algebra")."""
    (cid,) = [c["id"] for c in state["courses"] if c["folder"] == course_id]
    return [a for a in state["assignments"] if a["courseId"] == cid]


def test_two_years_of_semesters_and_the_courses_in_them(state):
    """The layout of #201: two years with A, B and C each; Linear Algebra in two semesters, Discrete Mathematics in one."""
    assert [(p["year"], p["semester"]) for p in state["periods"]] == [(y, s) for y in fake_folder.YEARS for s in "ABC"]
    assert [(c["folder"], c["name"]) for c in state["courses"]] == [
        (fake_folder.EARLIER_ID, "אלגברה לינארית"), (fake_folder.DM_ID, "מתמטיקה בדידה"), (fake_folder.LA_ID, "אלגברה לינארית")]
    assert _course(state, fake_folder.DM_ID) == []
    la = _course(state, fake_folder.LA_ID)
    assert [(a["folder"], bool(a["empty"])) for a in la] == [
        (fake_folder.GRADED, False), (fake_folder.PULLED, False), (fake_folder.EMPTY, True),
            (fake_folder.POLICY, False)]
    assert la[fake_folder.EMPTY_SLOT]["subs"] == [] and la[fake_folder.EMPTY_SLOT]["moodleId"] is None
    assert all(a["courseFolder"] == fake_folder.LA_ID for a in la)


def test_the_earlier_semester_has_one_pulled_assignment_and_settings_of_its_own(state, built):
    (a,) = _course(state, fake_folder.EARLIER_ID)
    assert a["folder"] == fake_folder.EARLIER_HW and a["moodleId"] == "99000003" and a["pulledAt"] == "2026-03-21T00:05"
    assert len(a["subs"]) == fake_folder.N_EARLIER and {s["status"] for s in a["subs"]} == {"pulled"}
    assert course_settings.read(built / fake_folder.EARLIER_ID)["level"] == fake_folder.EARLIER_LEVEL
    assert course_settings.read(built / fake_folder.LA_ID)["at"] is None  # the current semester saved none


def test_the_last_pull_is_in_the_current_semester(state):
    last = max((a for a in state["assignments"] if a["pulledAt"]), key=lambda a: a["pulledAt"])
    assert (last["courseFolder"], last["folder"]) == (fake_folder.LA_ID, fake_folder.PULLED)


def test_slot_0_has_24_graded_works_that_vary(state):
    a = _course(state, fake_folder.LA_ID)[0]
    subs = a["subs"]
    assert a["folder"] == fake_folder.GRADED and a["moodleId"] == "99000001" and not a["noRubric"]
    assert len(subs) == fake_folder.N_GRADED
    assert Counter(s["status"] for s in subs) == {"graded": 22, "returned": 2}
    assert {s["id"] for s in subs if s["status"] == "returned"} == set(fake_folder.RETURNED)
    assert {s["id"] for s in subs if s["reviewKind"]} == fake_folder.UNREADABLE
    assert {s["id"] for s in subs if s["approved"]} == set(fake_folder.APPROVED)
    assert {s["claim"]["who"] for s in subs} == {fake_folder.ME, fake_folder.OTHER}
    assert len({s["score"] for s in subs}) > 5          # the points vary
    assert sum(1 for s in subs if s["marks"]) > 15      # and so do the marks
    assert all(m["part"] and m["deduct"] > 0 for s in subs for m in s["marks"])


def test_slot_1_is_pulled_and_not_graded(state):
    a = _course(state, fake_folder.LA_ID)[1]
    assert a["folder"] == fake_folder.PULLED and not a["noRubric"]
    assert len(a["subs"]) == fake_folder.N_PULLED
    assert {s["status"] for s in a["subs"]} == {"pulled"}
    assert sorted(s["id"] for s in a["subs"] if s["claim"]) == fake_folder.TAKEN_BY_OTHER
    assert a["pulledAt"] == "2026-12-05T00:09"


def test_slot_1_pull_is_held_by_other(state):
    a1 = _course(state, fake_folder.LA_ID)[1]
    assert a1["owners"]["pull"]["who"] == fake_folder.OTHER
    assert a1["owners"]["return"] is None
    assert _course(state, fake_folder.LA_ID)[0]["owners"]["pull"] is None  # nobody holds Assignment 0's pull


def test_no_student_name_anywhere(built):
    for key in built.rglob(paths.KEY):
        for line in key.read_text(encoding="utf-8-sig").splitlines()[1:]:
            number, anon, pid, folder, original = line.split(",")
            assert re.fullmatch(r"Student \d{4}_\d{6}_assignsubmission_file", folder) and folder.startswith(f"Student {number}_")
    assert not list(built.rglob("*@*"))
    # what the files say, not only their names: no email, no 9-digit run (an ID number). Hex digests (sha256, the
    # ledger's event ids: 16 characters or more, with a letter) and the decimals of a box's place are not a person's
    texts = [f for f in built.rglob("*") if f.is_file() and f.suffix.lower() in {".csv", ".json", ".jsonl", ".txt"}]
    assert len(texts) > 20
    for f in texts:
        # an activity log event's id (activity_log.event_id: sha256[:16] of an entry with microseconds) is all digits
        # about once in 1,850 events, so it is dropped by its key, letters or not
        text = re.sub(r'"id": "[0-9a-f]{16}"', "", f.read_text(encoding="utf-8-sig"))
        text = re.sub(r"\b(?=[0-9a-f]*[a-f])[0-9a-f]{16,}\b", "", text)
        text = text.replace(socket.gethostname(), "")       # this computer's own name; a GitHub Mac's holds 12 digits
        assert "@" not in text, f
        assert not re.search(r"(?<![\d.])\d{9,}", text), (f, re.search(r"(?<![\d.])\d{9,}", text))


def test_fake_answer_is_the_same_for_the_same_seed_and_valid():
    one, two = fake_folder.fake_answer(5), fake_folder.fake_answer(5)
    assert one == two
    d = json.loads(fake_folder.fake_answer(2))
    assert d["needs_review"] and d["review_kind"] == "unreadable"
    assert [q["label"] for q in d["questions"]] == [q["label"] for q in fake_folder.RUBRIC0]
    assert all(q["comment"] for q in d["questions"])


def test_serve_refuses_the_real_port(capsys):
    assert serve.main(["--port", "8765"]) == 2
    assert "8765" in capsys.readouterr().err


def test_serve_points_this_process_only_into_its_temp_dir(tmp_path, monkeypatch):
    for k in ("ASSIGNMENT_CHECKER_ROOT", "ASSIGNMENT_DATA", "ASSIGNMENT_WORK", "RUBRIC_WORK", "DOWNLOADS_DIR", "INSTALL_SKILLS",
              "AUTO_UPDATE", "SCHEDULE_PULL", "PUBLIC_STATUS_GIST", "ANTHROPIC_API_KEY", "GRADER_NAME"):
        monkeypatch.setenv(k, "kept by monkeypatch")
    serve.isolate(tmp_path, None)
    assert serve.inside(paths.data_dir(), tmp_path) and serve.inside(paths.work_dir(), tmp_path)
    assert serve.inside(paths.downloads_dir(), tmp_path)
    from rubric import work
    assert serve.inside(work.root(), tmp_path)             # the rubric engine's pages never go to ~/.rubric-work
    import os
    assert "GRADER_NAME" not in os.environ and "ANTHROPIC_API_KEY" not in os.environ
    assert os.environ["SCHEDULE_PULL"] == "off" and os.environ["AUTO_UPDATE"] == "off"
    serve.isolate(tmp_path, "מתן")
    assert os.environ["GRADER_NAME"] == "מתן"


def test_serve_access_makes_a_made_up_list_and_a_session_with_no_google(tmp_path, monkeypatch):
    """--access: the list in the temp data folder, made-up people only, and the session the browser gets from
    /test-sign-in, kept as website/auth.js keeps one."""
    import threading
    import urllib.request
    from http.server import ThreadingHTTPServer

    from dashboard import auth, permissions, web_server
    from moodle import access
    monkeypatch.setattr(web_server, "_sessions", auth.Sessions())
    root = tmp_path / "data"
    (root / fake_folder.LA_ID).mkdir(parents=True)
    key, until, email = serve.open_access(root, "editor", fake_folder.LA, ["grade", "review"])
    assert access.enabled(root) and all(p["email"].endswith("@example.com") for p in access.read(root))
    who = access.person(root, web_server._sessions.who(key))
    assert who["email"] == email and who["role"] == "editor" and who["courses"] == [fake_folder.LA]
    assert permissions.me(who)["can"] == ["grade", "review"]
    assert not permissions.allowed(who, "can:rubric", fake_folder.LA) and permissions.allowed(who, "can:review", fake_folder.LA)
    with monkeypatch.context() as mp:  # never outside the temp dir (made up here, so a checkout inside %TEMP% passes too)
        mp.setattr(serve.tempfile, "gettempdir", lambda: str(tmp_path / "temp"))
        with pytest.raises(RuntimeError):
            serve.open_access(tmp_path / "elsewhere", "admin", fake_folder.LA, None)
    assert not (tmp_path / "elsewhere").exists()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), serve.handler_with_sign_in(key, until))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{httpd.server_address[1]}{serve.SIGN_IN_PATH}", timeout=30) as r:
            page = r.read().decode("utf-8")
    finally:
        httpd.shutdown()
    saved = json.loads(json.loads(re.search(r'setItem\("ac:session", ("(?:[^"\\]|\\.)*")\)', page).group(1)))
    assert saved == {"key": key, "until": until} and 'location.replace("/new/")' in page


def test_the_fake_claude_of_the_server_answers_by_the_assignments_rubric():
    req = {"system": [{"text": f"... {fake_folder.RUBRIC1[0]['label']} ..."}],
           "messages": [{"content": [{"type": "image", "source": {"data": "AAAA"}}]}]}
    d = json.loads(serve.fake_ask(req))
    assert [q["label"] for q in d["questions"]] == [q["label"] for q in fake_folder.RUBRIC1]
    assert serve.fake_ask(req) == serve.fake_ask(req)


# The real Handler of a patched process (a child process, so the patches stay there): the routes that skip
# require_moodle and the one that opens Explorer are refused too.
_SERVER_CHECK = r"""
import json, os, sys, threading, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from tests.new_ui import fake_folder, serve
tmp = Path(sys.argv[1])
serve.isolate(tmp, "Tester")  # ASCII: this text goes through the command line
from http.server import ThreadingHTTPServer
from dashboard import actions, web_server
from moodle import paths
opened = []
os.startfile = lambda *x, **k: opened.append(x)  # stands for Explorer (also where os has none): serve.patch replaces it
from rubric import tex
(tmp / "tex").mkdir()
(tmp / "tex" / tex._EXE).write_bytes(b"x")
tex.DIRS = [tmp / "tex"]
assert tex.find()
serve.patch(tmp)
root = tmp / "shared" / fake_folder.SYSTEM
a = root / fake_folder.LA_ID / fake_folder.GRADED
a.mkdir(parents=True)
(a / paths.INFO).write_text(json.dumps(fake_folder._details("99000001", fake_folder.GRADED, "Assignment 0", fake_folder.RUBRIC0,
                                                           "2026-11-20T23:59:00")), encoding="utf-8")
web_server.connect_stores()
actions._use_root(root)
httpd = ThreadingHTTPServer(("127.0.0.1", 0), web_server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
def post(path, body):
    req = urllib.request.Request(f"http://127.0.0.1:{httpd.server_address[1]}{path}", method="POST",
                                 data=json.dumps(body).encode(), headers={"X-Assignment-Checker": "1",
                                                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
where = {"course": fake_folder.LA_ID, "assignment": fake_folder.GRADED}
# the lecturers' report: its suggestion would run the claude CLI and its PDF would run Chrome or Edge. Claude is "installed"
# here, so only serve's replacement stands between these calls and a process; every process start is counted
import report.pdf, report.suggest
serve.set_claude("in")
started = []
refused = actions.subprocess.Popen  # serve's refuse
def counting(*a, **k):
    started.append(a)
    return refused(*a, **k)
actions.subprocess.Popen = counting
def attempt(fn, *a):
    try:
        fn(*a)
        return "ran"
    except BaseException as e:
        return f"{type(e).__name__}: {e}"
out = {
    "suggest": attempt(report.suggest.ask_claude, "x"),
    "print": attempt(report.pdf.html_to_pdf, "<p>x</p>"),
    "suggest route": post("/api/report/summary/suggest", where),
    "report route": post("/api/report", where),
}
out["report started"] = len(started)
out.update({
    "pull script": post("/api/pull", {**where, "script": True}),
    "pull by script": post("/api/pull", {**where, "byScript": True}),
    "upload by script": post("/api/upload/start", {**where, "batchId": "b1", "byScript": True}),
    "upload": post("/api/upload/start", {**where, "batchId": "b1"}),
    "verify": post("/api/upload/verify/start", where),
    "open": post("/api/open", {**where, "which": "upload"}),
})
# "Claude, what did you understand?" (dashboard/new_understand.py) runs the claude CLI by subprocess.run: Claude is
# "installed" here, so only serve's replacement stands between the route and a process; any start is counted
import subprocess
real_run, runs, popen_before = subprocess.run, [], len(started)
def counting_run(*a, **k):
    runs.append(a)
    raise RuntimeError("a process was started")
subprocess.run = counting_run
out["understand"] = post("/api/new/course-settings/understand", {"course": fake_folder.LA_ID, "text": "only comments, no grade"})
subprocess.run = real_run
out["understand started"] = len(runs) + len(started) - popen_before
# the rubric screen, on a computer that has MiKTeX (a file stands for its xelatex, put there before serve.patch)
with urllib.request.urlopen(f"http://127.0.0.1:{httpd.server_address[1]}/api/new/rubric?" + urllib.parse.urlencode(where), timeout=30) as r:
    out["rubric"] = [r.status, json.loads(r.read())["tex"]["found"]]
httpd.shutdown()
out["opened"] = len(opened)
print(json.dumps(out, ensure_ascii=False))
"""


def test_the_test_server_refuses_the_moodle_scripts_and_opens_nothing(tmp_path):
    import os
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-c", _SERVER_CHECK, str(tmp_path)], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", timeout=180, check=False, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    for what in ("pull script", "pull by script", "upload by script", "upload"):
        status, body = out[what]
        assert status == 422 and "שרת בדיקה" in body.get("error", ""), (what, out[what])
    status, body = out["verify"]  # start_verify is stubbed to a RuntimeError, which the route answers as 409 (it catches only LookupError and RuntimeError)
    assert status == 409 and "שרת בדיקה" in body.get("error", ""), out["verify"]
    assert out["open"][0] == 200 and out["opened"] == 0  # answered, and nothing opened: os.startfile is serve's no-op
    # the report: the suggestion and the PDF both fail with the test server's own words, and no process was started
    assert "שרת בדיקה" in out["suggest"] and out["suggest"].startswith("RuntimeError"), out["suggest"]
    assert "שרת בדיקה" in out["print"], out["print"]
    for what in ("suggest route", "report route"):  # this assignment has no graded work, so the routes stop earlier still: never a 200
        assert out[what][0] in (404, 409, 422) and out[what][1].get("error"), (what, out[what])
    assert out["report started"] == 0, out["report started"]
    # Claude reading the free text: refused with the test server's own words, shown by the page (not a blank answer)
    status, body = out["understand"]
    assert status == 422 and "שרת בדיקה" in body.get("error", ""), out["understand"]
    assert out["understand started"] == 0, out["understand started"]
    assert out["rubric"] == [200, False], out["rubric"]    # the rubric screen's state is read, with no MiKTeX, whatever this computer has


# The made-up Claude Code of `--claude none`: installing and signing in flip what GET /api/ready says, after two polls in
# which they still run, and no process is ever started
_CLAUDE_CHECK = r"""
import json, os, sys, threading, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import quote
from tests.new_ui import fake_folder, serve
tmp = Path(sys.argv[1])
serve.isolate(tmp, "Tester")
from http.server import ThreadingHTTPServer
from dashboard import actions, web_server
from moodle import paths
serve.patch(tmp, "none")
started = []
refused = actions.subprocess.Popen  # serve's refuse
def counting(*a, **k):
    started.append(a)
    return refused(*a, **k)
actions.subprocess.Popen = counting
root = tmp / "shared" / fake_folder.SYSTEM
a = root / fake_folder.LA_ID / fake_folder.GRADED
a.mkdir(parents=True)
(a / paths.INFO).write_text(json.dumps(fake_folder._details("99000001", fake_folder.GRADED, "Assignment 0", fake_folder.RUBRIC0,
                                                           "2026-11-20T23:59:00")), encoding="utf-8")
web_server.connect_stores()
actions._use_root(root)
httpd = ThreadingHTTPServer(("127.0.0.1", 0), web_server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{httpd.server_address[1]}"
def call(path, body=None):
    req = urllib.request.Request(base + path, method="POST" if body is not None else "GET",
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"X-Assignment-Checker": "1", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
ready = lambda: call(f"/api/ready?course={quote(fake_folder.LA_ID)}&assignment={quote(fake_folder.GRADED)}")[1]
pick = lambda d: {k: d[k] for k in ("installed", "installing", "logged_in", "login_running")}
out = {"start": pick(ready())}
out["install"] = call("/api/claude/install", {})[0]
out["installing"] = [pick(ready()) for _ in range(2)]
out["installed"] = pick(ready())
out["login"] = call("/api/claude/login", {"restart": False})[0]
out["logging"] = [pick(ready()) for _ in range(2)]
out["logged"] = pick(ready())
httpd.shutdown()
out["started"] = len(started)
print(json.dumps(out, ensure_ascii=False))
"""


def test_the_test_server_fakes_claude_install_and_sign_in(tmp_path):
    import os
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-c", _CLAUDE_CHECK, str(tmp_path)], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", timeout=180, check=False, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["start"] == {"installed": False, "installing": False, "logged_in": False, "login_running": False}
    assert out["install"] == 200
    # two polls in which the install still runs (so the page's busy branch and its polling show), then it is done
    assert out["installing"] == [{"installed": False, "installing": True, "logged_in": False, "login_running": False}] * 2
    assert out["installed"] == {"installed": True, "installing": False, "logged_in": False, "login_running": False}
    assert out["login"] == 200
    assert out["logging"] == [{"installed": True, "installing": False, "logged_in": False, "login_running": True}] * 2
    assert out["logged"] == {"installed": True, "installing": False, "logged_in": True, "login_running": False}
    assert out["started"] == 0, "no process may be started: serve's refuse stands for Popen"


def test_claude_out_and_in_start_the_made_up_computer_as_asked():
    for state, want in (("none", (False, False)), ("out", (True, False)), ("in", (True, True))):
        serve.set_claude(state)
        assert (serve.CLAUDE["installed"], serve.CLAUDE["logged_in"]) == want
    serve.set_claude("none")


def test_slot_3_grades_moodle_by_what_was_handed_in(state):
    a = _course(state, fake_folder.LA_ID)[3]
    assert a["folder"] == fake_folder.POLICY and a["coursePolicy"]["perQuestion"] == "any"
    assert len(a["subs"]) == fake_folder.N_POLICY and all(s["courseGrade"] is not None for s in a["subs"])
    assert {s["id"] for s in a["subs"] if not all(s["submitted"])} == fake_folder.PART_HANDED
    # a work that handed in all but its last question gets less than the full grade, one that handed in all gets 100
    by = {s["id"]: s for s in a["subs"]}
    assert all(by[n]["courseGrade"] < 100 for n in fake_folder.PART_HANDED)
    assert all(s["courseGrade"] == 100 for s in a["subs"] if s["id"] not in fake_folder.PART_HANDED)


def test_slot_0_has_a_copying_pair(state):
    a0 = _course(state, fake_folder.LA_ID)[0]
    assert a0["folder"] == fake_folder.GRADED and a0["copying"] and not a0["copying"]["stale"]
    a, b = fake_folder.COPIED
    assert {"a": a, "b": b, "level": "strong"} in [{k: p[k] for k in ("a", "b", "level")} for p in a0["copying"]["pairs"]]
    # the other assignments never ran the check
    assert all(x["copying"] is None for x in _course(state, fake_folder.LA_ID)[1:])


def test_copy_kinds_are_the_checks_kinds():
    import shutil
    import subprocess

    from copying import check

    node = shutil.which("node")
    assert node, "node is needed for the model tests"
    r = subprocess.run([node, "--input-type=module", "-e",
                        'import * as NM from "./website/new/model/index.js"; console.log(JSON.stringify(Object.keys(NM.COPY_KIND)))'],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == list(check.KIND_TEXT)


def test_slot_0_has_a_stuck_lock_for_the_integrity_banner(built):
    """Assignment 0 holds a two-hour-old pull lock of OTHER: datastore.doctor reports it as a lock problem the admin's
    fix can clear, and the other assignments are clean of locks."""
    import time

    from datastore import doctor

    a0 = built / fake_folder.LA_ID / fake_folder.GRADED
    lock = a0 / paths.PULL_LOCK
    assert lock.read_text(encoding="utf-8") == fake_folder.STUCK_LOCK
    assert fake_folder.STUCK_LOCK.startswith(fake_folder.OTHER)
    assert 110 * 60 < time.time() - lock.stat().st_mtime < 130 * 60
    rep = doctor.check(a0).as_dict()
    locks = [p for p in rep["problems"] if p["code"] in ("stale_lock", "dead_lock")]
    assert len(locks) == 1 and locks[0]["code"] == "stale_lock" and locks[0]["where"] == paths.PULL_LOCK
    assert rep["fixable"] == ["stale_lock"] and rep["summary"]["warn"] >= 1
    other = doctor.check(built / fake_folder.LA_ID / fake_folder.PULLED).as_dict()
    assert [p for p in other["problems"] if "lock" in p["code"]] == []


def test_the_state_has_usage(state):
    usage = state["usage"]
    assert usage is not None and usage["runs"] > 0
    assert usage["costUsd"] > 0 and set(usage["models"]) == {"claude-sonnet-5-5", "claude-opus-5-5"}


def test_the_made_up_usage_lines_have_the_shape_claude_cli_writes(built, tmp_path, monkeypatch):
    from grading import claude_cli
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path))
    claude_cli.log_usage(json.dumps({"usage": {"input_tokens": 1}, "num_turns": 2, "total_cost_usd": 0.5, "duration_ms": 1000}), "m")
    real = json.loads((tmp_path / paths.USAGE_LOG).read_text(encoding="utf-8").splitlines()[0])
    made = json.loads((built / paths.USAGE_LOG).read_text(encoding="utf-8").splitlines()[0])
    assert set(made) == set(real)


def test_reference_fields_are_reports():
    """The three fields the wording panel offers are the ones report.reference_edits accepts, in the same order."""
    import shutil
    import subprocess

    import report

    node = shutil.which("node")
    assert node, "node is needed for the model tests"
    r = subprocess.run([node, "--input-type=module", "-e",
                        'import * as NM from "./website/new/model/index.js"; console.log(JSON.stringify(NM.REF_FIELDS))'],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == list(report.REFERENCE_FIELDS)


def test_slot_0_has_wording_for_its_questions(built):
    """The manual-review panel of Assignment 0 has something to show: its rubric.json `n` is the tail of the grading label (so
    the table reopens, see the test below), which leaves report.reference no rubric block per label, so the made-up folder
    holds the team's own wording (Reports/Reference edits.json): per label a question, a final answer and a solution."""
    import report
    from report import sources

    a0 = built / fake_folder.LA_ID / fake_folder.GRADED
    labels = [q["label"] for q in fake_folder.RUBRIC0]
    assert [b["question"] for b in sources.blocks(a0)] == [lb.removeprefix("דף ") for lb in labels]
    got = report.reference(a0, labels)
    assert [g["label"] for g in got] == labels
    for g in got:
        assert set(g["edits"]) == set(report.REFERENCE_FIELDS)
        assert all(g["edits"][f]["text"].strip() and g["edits"][f]["by"] for f in report.REFERENCE_FIELDS)


def test_the_state_reference_of_assignment_0_is_not_empty(built, state):
    """The same through the action the server's GET api/reference calls, in the course the state shows."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("ASSIGNMENT_DATA", str(built))
        got = actions.reference(built, fake_folder.LA_ID, fake_folder.GRADED)
    assert [g["label"] for g in got] == [q["label"] for q in fake_folder.RUBRIC0]
    assert all(g["edits"].get("question", {}).get("text", "").strip() for g in got)


def test_slot_0_has_a_sheet_and_a_solution(built, state):
    """Assignment 0 holds a made-up exercise sheet (3 pages) and official solution (2 pages): #details shows them."""
    from dashboard import new_material

    a0 = _course(state, fake_folder.LA_ID)[0]
    assert a0["solution"] is True
    v = new_material.view(built / fake_folder.LA_ID / fake_folder.GRADED)
    assert v["sheets"][0]["sheet"] == 1 and v["solution"]["pages"] == 2
    assert not new_material.view(built / fake_folder.LA_ID / fake_folder.EMPTY)["sheets"]   # the empty slot starts from nothing


def _phase(r: dict) -> str:
    """What website/new/model/ says the rubric screen shows for this state (the real NM.rubricPhase, in Node)."""
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("needs Node.js")
    script = 'import * as NM from "./website/new/model/index.js"; process.stdout.write(NM.rubricPhase(JSON.parse(process.argv[1])));'
    out = subprocess.run([node, "--input-type=module", "-e", script, json.dumps(r)], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8", timeout=60, check=True)
    return out.stdout


def test_the_rubric_screen_shows_assignment_0_approved_and_assignment_1_as_a_start(built):
    """Plan B, Task 4: the made-up folder holds an approved rubric for Assignment 0 and none for Assignment 1."""
    from dashboard import new_rubric_state
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("ASSIGNMENT_DATA", str(built))
        mp.setenv("RUBRIC_WORK", str(built.parent.parent / "rubric-work"))
        a0 = new_rubric_state.state(built, built / fake_folder.LA_ID / fake_folder.GRADED)
        a1 = new_rubric_state.state(built, built / fake_folder.LA_ID / fake_folder.PULLED)
    assert a0["file"]["md"] == "rendered" and a0["file"]["pdf"] is True and a0["file"]["approved"] is True
    assert a0["draft"] is None and a0["lock"] is None and a0["job"] is None and _phase(a0) == "approved"
    assert a0["materials"]["sheet"] == ["Exercise sheet 1 - Sets.pdf"] and a0["materials"]["solution"] == "Official solution.pdf"
    assert a0["materials"]["points"] is True and a0["materials"]["pointsConfirmed"] is True
    assert a1["file"]["md"] is None and a1["file"]["approved"] is False and _phase(a1) == "dilemmas"   # a built draft waits at its dilemmas (Task 7)
    assert a1["draft"]["kind"] == "built" and a1["draft"]["step"] == "dilemmas" and a1["draft"]["rendered"] is True
    assert a1["dilemmas"] == {"open": 3, "decided": 2}
    assert a1["materials"]["sheet"] == ["Exercise sheet 1 - Vectors.pdf"] and a1["materials"]["solution"] == "Official solution.pdf"
    assert a1["materials"]["submissions"] == fake_folder.N_PULLED and a1["materials"]["pointsConfirmed"]["by"] == fake_folder.ME


def test_the_calibration_panel_is_disabled_for_assignment_0_and_enabled_for_assignment_3(built):
    """Plan B, Task 15: Assignment 0's works were graded before its rubric was delivered (none counts: "עוד 24 עבודות"); Assignment 3's
    rubric was approved first, so its 8 works, every submission it has, count and the panel's button is on."""
    from dashboard import new_rubric_state
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("ASSIGNMENT_DATA", str(built))
        mp.setenv("RUBRIC_WORK", str(built.parent.parent / "rubric-work"))
        a0 = new_rubric_state.state(built, built / fake_folder.LA_ID / fake_folder.GRADED)
        a3 = new_rubric_state.state(built, built / fake_folder.LA_ID / fake_folder.POLICY)
    # uncounted (Ruling F-minors b): the one work with no rubric_fp (UNKNOWN_FP, graded before notes carried one) and no delivery after it;
    # the others carry an older rubric's fingerprint, which is not "before the site"
    assert a0["calibration"] == {"graded": 0, "needed": fake_folder.N_GRADED, "ok": False, "cost": "≈ 15–25K טוקנים", "imported": False, "open": 0, "last": None,
                                 "uncounted": 1}
    assert a3["calibration"] == {"graded": fake_folder.N_POLICY, "needed": 0, "ok": True, "cost": "≈ 15–25K טוקנים", "imported": False, "open": 0, "last": None,
                                 "uncounted": 0}
    assert _phase(a0) == "approved" and _phase(a3) == "approved" and a3["file"]["approved"] is True


def test_assignment_1_has_everything_a_build_needs(built, tmp_path, monkeypatch):
    """Plan B, Task 9: the exercise sheet, the official solution, the confirmed points and the works: `build.missing` is empty,
    so the rubric screen of Assignment 1 can start a build (after its draft is thrown away)."""
    from rubric import build
    monkeypatch.setenv("ASSIGNMENT_DATA", str(built))
    m = build.materials(built / fake_folder.LA_ID / fake_folder.PULLED)
    assert build.missing(m) == [] and m["ready"]["submissions"] == fake_folder.N_PULLED


def test_fake_role_answers_by_the_schema_and_the_merge_is_a_rubric_for_the_labels_it_was_told(built, tmp_path, monkeypatch):
    """The test server's Claude (tests/fakes.py, re-exported as fake_folder.fake_role): the chair gets a valid rubric for the
    labels and points of its own prompt, the new grader two guesses on the first work it was given, any other role a text."""
    from rubric import schemas, skill
    points = {q["label"]: q["points"] for q in fake_folder.RUBRIC1}
    prompt = "x\n- the points, fixed, per grading label: never change them: " + ", ".join(f"{k}: {v}" for k, v in points.items()) + "\nend"
    got = fake_folder.fake_role(prompt, [], schemas.MERGE, model="m")
    assert [q["n"] for q in got["rubric"]["questions"]] == list(points) and got["findings"] and got["methods"]
    assert {q["n"]: q["points"] for q in got["rubric"]["questions"]} == points
    assert skill.load("validate_rubric").problems(got["rubric"]) == []
    assert got["rubric"]["max_grade"] == 100
    work = tmp_path / "pages"
    work.mkdir()
    (work / "0007_1.jpg").write_bytes(b"x")
    (tmp_path / "rubric.json").write_text(json.dumps(got["rubric"], ensure_ascii=False), encoding="utf-8")
    new = fake_folder.fake_role("p", [tmp_path / "rubric.json", work / "0007_1.jpg"], schemas.NEW_GRADER, model="m")
    assert [g["number"] for g in new["guesses"]] == ["0007", "0007"] and new["guesses"][0]["q"] == fake_folder.RUBRIC1[0]["label"]
    assert new["fixes"]
    assert fake_folder.fake_role("p", [], schemas.TEXT, model="m")["text"].strip()
    assert "new_rubric_jobs.role = slow_role" in Path(serve.__file__).read_text(encoding="utf-8")


def test_the_approved_rubric_of_assignment_0_is_the_one_the_skill_renders(built):
    ped = built / fake_folder.LA_ID / fake_folder.GRADED / paths.PEDAGOGY[1]
    md = (ped / paths.RUBRIC_MD).read_text(encoding="utf-8")
    full = json.loads((ped / paths.RUBRIC_NOTES / paths.RUBRIC_JSON).read_text(encoding="utf-8"))
    assert "rubric.json" in md[:600] and md == skill.load("render_md").render(full) + fake_folder.BEHIND_NOTE       # Rubric.md is that file, rendered, and the note that makes the skill behind
    assert [q["points"] for q in full["questions"]] == [q["points"] for q in fake_folder.RUBRIC0]
    assert all(s["steps"] and s["errors"] and s["solution"] for q in full["questions"] for s in q["sections"])
    assert all(q["n"] in md for q in full["questions"])
    log = (ped / paths.RUBRIC_NOTES / paths.RUBRIC_LOG).read_text(encoding="utf-8")
    assert "- נמסר" in log and "- מאושר" in log and log.index("- נמסר") < log.index("- מאושר")


def test_assignment_1_has_a_built_draft_the_table_editor_can_read_and_save(built, tmp_path, monkeypatch):
    """The made-up draft of Assignment 1 is a valid rubric.json for its own questions (the same points grading uses), rendered
    from it, and the test server's fake render writes the two files the real one does."""
    from dashboard import new_rubric_draft
    from rubric import draft, edit
    a1 = built / fake_folder.LA_ID / fake_folder.PULLED
    monkeypatch.setenv("ASSIGNMENT_DATA", str(built))
    monkeypatch.setenv("RUBRIC_WORK", str(tmp_path / "rubric-work"))
    r = draft.read_rubric(a1)
    assert [q["n"] for q in r["questions"]] == [q["label"] for q in fake_folder.RUBRIC1]
    assert edit.check_table(a1, r) == ([], []) and edit.rendered(a1) is True
    assert edit.question_points(a1) == {q["label"]: q["points"] for q in fake_folder.RUBRIC1}
    md = (draft.draft_dir(a1) / paths.RUBRIC_MD).read_text(encoding="utf-8")
    assert md == skill.load("render_md").render(r) and "rubric.json" in md[:600]
    assert not (draft.pedagogy_dir(a1) / paths.RUBRIC_MD).exists()                       # nothing delivered
    assert new_rubric_draft.table(built, a1)["rendered"] is True
    md_file, pdf_file = serve.fake_render(r, tmp_path / "out")
    assert md_file.read_text(encoding="utf-8") == md and pdf_file.read_bytes().startswith(b"%PDF")
    assert "rubric_pdf.render = fake_render" in Path(serve.__file__).read_text(encoding="utf-8")


def test_the_fake_draft_is_made_up_only(built):
    a1 = built / fake_folder.LA_ID / fake_folder.PULLED
    text = " ".join(p.read_text(encoding="utf-8") for p in (a1 / paths.PEDAGOGY[1] / paths.RUBRIC_NOTES / "Draft").glob("*.*")
                    if p.suffix in (".json", ".md"))
    assert "@" not in text and not re.search(r"(?<![\d.])\d{9,}", text)


def test_assignment_0s_approved_rubric_reopens_with_nothing_blocking(built):
    """Its rubric.json passes the validator and deliver.rubric_points finds every grading label in it once, so "פתיחה לעריכה"
    gives a table with no blocking line and no points that differ from the details."""
    import json as _json
    from grading import grade
    from rubric import deliver, draft, edit, pdf

    a0 = built / fake_folder.LA_ID / fake_folder.GRADED
    r = _json.loads((a0 / paths.PEDAGOGY[1] / paths.RUBRIC_NOTES / paths.RUBRIC_JSON).read_text(encoding="utf-8"))
    assert pdf.problems(r) == []
    labels = [q["label"] for q in fake_folder.RUBRIC0]
    assert deliver.rubric_points(r, labels) == {q["label"]: q["points"] for q in fake_folder.RUBRIC0}
    assert edit.check_table(a0, r) == ([], [])


def test_assignment_1_has_three_open_dilemmas_one_decided_for_the_assignment_and_one_for_the_course(built, tmp_path, monkeypatch):
    """Plan B, Task 7: the made-up dilemmas are all new-grader ones, about the draft's own questions, with no person's data."""
    from rubric import dilemmas, draft
    a1 = built / fake_folder.LA_ID / fake_folder.PULLED
    monkeypatch.setenv("ASSIGNMENT_DATA", str(built))
    monkeypatch.setenv("RUBRIC_WORK", str(tmp_path / "rubric-work"))
    items = dilemmas.read(a1)
    assert [d["id"] for d in items] == ["d1", "d2", "d3", "d4", "d5"] and {d["source"] for d in items} == {"new-grader"}
    assert [bool(d["decision"]) for d in items] == [False, False, False, True, True] and dilemmas.counts(items) == {"open": 3, "decided": 2}
    labels = [q["label"] for q in fake_folder.RUBRIC1]
    assert all(d["q"] in labels and len(d["options"]) == 2 and d["seen"] > 0 for d in items)
    assert items[3]["decision"]["scope"] == "assignment" and items[3]["decision"]["by"] == fake_folder.ME
    assert items[4]["decision"]["scope"] == "course" and items[4]["decision"]["by"] == fake_folder.ME      # item 23: a proposal for the course's rules
    notes = (draft.draft_dir(a1) / paths.GRADING_NOTES_MD).read_text(encoding="utf-8")
    assert f"- {items[3]['q']}: {items[3]['text']} — הוכרע: חצי מהנקודות" in notes.splitlines()
    text = (draft.notes_dir(a1) / paths.DILEMMAS).read_text(encoding="utf-8")
    assert "@" not in text and not re.search(r"(?<![\d.])\d{8,}", text)
    assert draft.read_state(a1)["step"] == "dilemmas" and draft.read_state(a1)["rendered_from"] == draft.rubric_sha(a1)


def test_assignment_1_has_two_sample_works_graded_by_its_draft(built, monkeypatch):
    """write_samples: 2 works graded by the draft as it is now, in the made-up computer's own work folder only (never the
    shared folder), by number; each has its points per question and marks for the read-only view."""
    from rubric import samples, work
    monkeypatch.setenv("RUBRIC_WORK", str(built.parent.parent / "rubric-work"))
    monkeypatch.setenv("ASSIGNMENT_DATA", str(built))
    a1 = built / fake_folder.LA_ID / fake_folder.PULLED
    got = samples.view(a1)
    assert got["count"] == fake_folder.SAMPLES and got["older"] is False and got["by"] == fake_folder.ME and not got.get("error")
    assert got["numbers"] == samples.pick(a1)[:fake_folder.SAMPLES] == [r["number"] for r in got["results"]]
    for r in got["results"]:
        assert [q["label"] for q in r["questions"]] == [q["label"] for q in fake_folder.RUBRIC1]
        assert len(r["points"]) == len(fake_folder.RUBRIC1) and isinstance(r["marks"], list)
    assert any(r["marks"] for r in got["results"]), "the read-only view has marks to draw"
    assert samples.folder("99000002").is_relative_to(work.root()) and not samples.folder("99000002").is_relative_to(built.parent)
    assert not list(a1.glob("Grades*.csv")) and not (a1 / paths.NOTES).exists(), "nothing graded in the shared folder"


def test_assignment_0_has_a_published_skill_that_is_behind_its_rubric(built, monkeypatch):
    """The screen's "הסקיל מאחור": the package is in the made-up folder's own Grading skills, the skill in the temp tree (never
    ~/.claude/skills), and Rubric.md changed after the build."""
    from dashboard import new_rubric_skill
    monkeypatch.setenv("ASSIGNMENT_DATA", str(built))
    a0 = built / fake_folder.LA_ID / fake_folder.GRADED
    s = new_rubric_skill.skill_state(a0)
    assert s["published"] is True and s["canPublish"] is True and "error" not in s
    (name,) = s["names"]
    assert s["behind"] == {name: ["פדגוגי/Rubric.md"]}
    assert (built / fake_folder.LA_ID / paths.GRADING_SKILLS / name / "MANIFEST.json").is_file()
    installed = built.parent / "installed skills" / name
    assert (installed / "SKILL.md").is_file() and Path.home() / ".claude" not in installed.parents and built.parent in installed.parents
    # the other assignments have none, and a rebuild (what "לבנות שוב" does) catches the skill up
    assert new_rubric_skill.skill_state(built / fake_folder.LA_ID / fake_folder.PULLED)["published"] is False
    assert (a0 / paths.INFO).read_text(encoding="utf-8").count("grading_options") == 1


def test_assignment_0_shows_works_graded_by_an_older_rubric(built):
    """item 21: the rubric was delivered after the works were graded, so the unapproved ones are older (9 of them OTHER's, counted
    by holder), one note has no fingerprint, and the 4 approved ones are not offered."""
    from rubric import stale
    a0 = built / fake_folder.LA_ID / fake_folder.GRADED
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("GRADER_NAME", fake_folder.ME)
        s = stale.stale_works(a0)
    assert s["approved"] == len(fake_folder.APPROVED) and s["unknown"] == [fake_folder.UNKNOWN_FP]
    assert len(s["older"]) == 19 and s["others"] == {fake_folder.OTHER: 9}
    assert len(s["mine"]) == 11 - 0 and fake_folder.UNKNOWN_FP in s["mine"] and s["free"] == []
    assert not set(fake_folder.APPROVED) & (set(s["older"]) | set(s["unknown"]))


def test_the_course_has_the_two_learned_rule_proposals_and_the_ledger_still_agrees(built, tmp_path, monkeypatch):
    """Item 23: three approved works of Assignment 0 were edited down on one question, and one dilemma of Assignment 1 was decided for the
    whole course: course settings shows both as proposals, with counts and reasons and no work number; the ledger finds nothing wrong."""
    from datastore import ledger
    from rubric import learned
    course = built / fake_folder.LA_ID
    monkeypatch.setenv("ASSIGNMENT_DATA", str(built))
    got = learned.proposals(course)
    assert sorted(p["kind"] for p in got) == ["dilemma", "edits"], got
    edits = next(p for p in got if p["kind"] == "edits")
    assert (edits["from"], edits["count"], edits["direction"], edits["label"]) == (fake_folder.GRADED, 3, "down", fake_folder.RUBRIC0[-1]["label"])
    assert len(edits["reasons"]) == 2 and all(r.strip() for r in edits["reasons"])
    assert next(p for p in got if p["kind"] == "dilemma")["from"] == fake_folder.PULLED
    assert not re.search(r"\b000\d\b|\b001\d\b", json.dumps(got, ensure_ascii=False))
    assert ledger.compare(course / fake_folder.GRADED) == []
    # the earlier semester's Linear Algebra has none of them
    assert learned.proposals(built / fake_folder.EARLIER_ID) == []
