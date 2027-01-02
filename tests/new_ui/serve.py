"""Try the new interface (website/new) against the real server, on a made-up folder (tests/new_ui/fake_folder.py).

    python -m tests.new_ui.serve [--port 8766] [--claude none|out|in|ending] [--no-name] [--access ROLE [--course NAME] [--can a,b]] [--moodle PORT] [--comments-only]

Builds the folder in a temp dir, in the year/semester layout (2025-2026 and 2026-2027, A/B/C; about a minute: the 24
works are graded by the real grading code with a fake Claude),
points this process only at it, and serves the real dashboard.web_server.Handler at http://localhost:8766/new/ (the
current site at http://localhost:8766/). Never port 8765, where the real system of this computer runs, and never
web_server.serve(): no scheduler, no self-update, no skills, no public board. Nothing here reaches Claude, Chrome,
Moodle, OneDrive, the desktop or the repo's .env:
  - grading asks a fake Claude (fake_folder.fake_answer, seeded by the work's pages), so "בדוק" grades for real;
  - `claude` is "not installed" (--claude none, the default), installed but signed out (out), signed in (in) or signed in
    with a sign-in that ends in four days (ending); the
    install and the sign-in buttons are fakes that flip it after two polls of GET /api/ready and run nothing;
    every pull and upload answers "not connected", by Claude in Chrome and by a pasted
    script alike: no pull or upload script is built (POST /api/pull {script} or {byScript}, POST /api/upload/start
    {byScript} skip require_moodle, so those are refused on their own), and the fake folder's Moodle ids (99000001,
    99000002) can't be real ones;
  - no process is started and nothing is opened on the desktop (POST /api/open);
  - a rubric build (the rubric screen's "בניית מחוון מעבודות", Assignment 1 once its draft is thrown away) asks a fake Claude
    (fake_folder.fake_role: a made-up rubric for the assignment's own labels, two made-up guesses): a few seconds, no tokens;
  - a calibration (the approved phase's "לכיול ←", Assignment 3: its 8 works count as graded by its current rubric; Assignment 0's
    panel says "עוד 24 עבודות") asks the same fake Claude: a made-up patch, a note and a points question reach the dilemma screen;
  - the rubric's PDF is built without TeX (rubric.pdf.render is fake_render: render_md.py and a placeholder PDF), so the
    table editor of Assignment 1's made-up draft saves and approves, and a dilemma decided into a section patches it
    (apply_patches.py runs in this process: fake_run_script);
  - "my name" (POST /api/me) is saved to a .env in the temp dir. --no-name starts with no name, to see that panel.
--access ROLE puts the interface behind the sign-in and permissions (dashboard/permissions.py), with no Google: a
made-up permissions list in the temp data folder (an admin, lecturer@example.com), a made-up person of ROLE (admin,
manager, editor or viewer; of --course only, default Linear Algebra: a course NAME, as the permissions list holds it,
so it holds in every semester; an editor's actions narrowed with --can, e.g. grade,review), and a session for that
person in the server's own sessions. Opening
http://localhost:8766/test-sign-in puts that session in the browser (as auth.js keeps it) and goes on to /new/;
without it, /new/ shows the sign-in screen.
--comments-only makes the course Linear Algebra of 2026-2027 one of "רק הערות, בלי ציון" (its course settings, mode "none"), to
see every screen with no grade.
--moodle PORT (e.g. 8767) also serves a made-up Moodle (tests/new_ui/fake_moodle.py) at another address, and only then the
scripts are built, for that address: "העלאה למודל", "לבדוק במודל כמה יש" and "משוך הגשות" run to their end, with the
script pasted into the console of the page the button opened. 60 more students submitted there than were pulled; what
the page downloads goes to the temp dir.
Removes the temp dir when it ends with Ctrl+C or an error (a killed process leaves it in %TEMP%).
For trying screens by hand only: product code never imports it.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import time
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

PORT, REAL_PORT = 8766, 8765
MORE_IN_MOODLE = 60      # --moodle: how many made-up students submitted and were not pulled yet
ROLE_DELAY_S = 2.0       # each made-up role of a build takes this long, so the build screen can be looked at (and stopped)
NAME = "מתן"
# --access: made-up people only (example.com is reserved for examples), one per role
ADMIN = ("lecturer@example.com", "מרצה לדוגמה")
PEOPLE = {"admin": ADMIN, "manager": ("manager@example.com", "מנהלת קורס לדוגמה"),
          "editor": ("grader@example.com", "בודקת לדוגמה"), "viewer": ("viewer@example.com", "צופה לדוגמה")}
SIGN_IN_PATH = "/test-sign-in"


# The made-up Claude Code of this computer (--claude): what GET /api/ready and the grading page see. "pending" is a fake
# install or sign-in that still runs: [which, polls left], so a page polling /api/ready sees it busy before it ends
CLAUDE: dict = {"installed": False, "logged_in": False, "pending": None}
PENDING_POLLS = 2
STATES = {"none": (False, False), "out": (True, False), "in": (True, True), "ending": (True, True)}


def set_claude(state: str) -> None:
    CLAUDE.update(installed=STATES[state][0], logged_in=STATES[state][1], pending=None, ending=state == "ending")


def isolate(tmp: Path, name: str | None) -> None:
    """This process's settings, before anything from the dashboard is imported: every folder inside `tmp`."""
    shared = tmp / "shared"
    os.environ.update({
        "ASSIGNMENT_CHECKER_ROOT": str(shared),
        "ASSIGNMENT_DATA": str(shared / "Exercise Checking System"),
        "ASSIGNMENT_WORK": str(tmp / "work"),
        "RUBRIC_WORK": str(tmp / "rubric-work"),     # the rubric engine's local work folder (rubric/work.py), never ~/.rubric-work
        "DOWNLOADS_DIR": str(tmp / "downloads"),
        "INSTALL_SKILLS": "off", "AUTO_UPDATE": "off", "SCHEDULE_PULL": "off", "PUBLIC_STATUS_GIST": "",
    })
    for key in ("ANTHROPIC_API_KEY", "GRADER_NAME"):
        os.environ.pop(key, None)
    if name:
        os.environ["GRADER_NAME"] = name
    (tmp / "downloads").mkdir(parents=True, exist_ok=True)


def fake_ask(req: dict) -> str:
    """The fake Claude of a grading run from the site: the work's own pages pick its points (fake_folder.fake_answer)."""
    from tests.new_ui import fake_folder
    blocks = req.get("messages", [{}])[0].get("content", [])
    images = "".join(b["source"]["data"] for b in blocks if isinstance(b, dict) and b.get("type") == "image")
    rubric = fake_folder.RUBRIC1 if fake_folder.RUBRIC1[0]["label"] in str(req.get("system")) else fake_folder.RUBRIC0
    return fake_folder.fake_answer(zlib.crc32(images.encode("ascii")), rubric)


def fake_render(r: dict, out: Path):
    """The test server's pdf.render: no TeX here. Rubric.md as the skill's own render_md.py makes it from the rubric, and a
    one-page placeholder Rubric.pdf (the same two files the real render writes into `out`)."""
    import pymupdf
    from rubric import skill
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "Rubric.md").write_text(skill.load("render_md").render(r), encoding="utf-8")
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Rubric (made up, no TeX in the test server)")
    doc.save(str(out / "Rubric.pdf"))
    doc.close()
    return out / "Rubric.md", out / "Rubric.pdf"


def fake_run_script(real):
    """`rubric.skill.run_script` for a process-free server: apply_patches.py (a dilemma decided into a section, rubric.patches)
    runs in this process, the skill's own `apply` and validator on the same file the real run reads and writes, and answers
    as the process would (exit code, stdout, stderr). Any other script goes to `real`."""
    import json
    import subprocess
    from rubric import skill

    def run(name, *args, **kw):
        if name != "apply_patches":
            return real(name, *args, **kw)
        src, pfile = Path(args[0]), Path(args[1])
        r = json.loads(src.read_text(encoding="utf-8-sig"))
        try:
            lines = skill.load("apply_patches").apply(r, json.loads(pfile.read_text(encoding="utf-8")))
        except SystemExit as e:
            return subprocess.CompletedProcess(args, 1, "", str(e.code))
        bad = skill.load("validate_rubric").problems(r)
        if bad:
            return subprocess.CompletedProcess(args, 1, "\n".join(bad), "לא נכתב: המחוון אחרי התיקונים לא עובר את הבדיקה")
        src.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        return subprocess.CompletedProcess(args, 0, "\n".join(lines) + "\nOK", "")
    return run


def patch(tmp: Path, claude: str = "none", moodle: bool = False) -> None:
    """Fakes for everything that would leave this process (as tests/dashboard/conftest.py does for the tests).
    `moodle`: a made-up Moodle is served here (--moodle), so the upload script stays real; to_made_up_moodle points it there."""
    set_claude(claude)
    from dashboard import actions, new_teach, new_understand, onedrive_check, script_upload, updater
    from grading import grade as grading
    from moodle import claude_code, claude_driver, console_script, ingest, settings
    import report.pdf
    import report.suggest
    from rubric import pdf as rubric_pdf, tex as rubric_tex

    env_file = tmp / ".env"

    def save_env(key: str, value: str) -> None:
        lines = [l for l in (env_file.read_text(encoding="utf-8").splitlines() if env_file.exists() else [])
                 if not l.startswith(f"{key}=")]
        env_file.write_text("\n".join(lines + [f"{key}={value}"]) + "\n", encoding="utf-8")
        os.environ[key] = value

    def not_connected(*a, **k):
        raise actions.UserError("שרת בדיקה: אין כאן חיבור למודל, ל-Chrome או ל-Claude.")

    def refuse(*a, **k):
        raise RuntimeError("שרת בדיקה: לא מפעילים כאן תהליכים.")

    settings.load_env = lambda: None
    settings.save_env = save_env
    def find_claude():
        return "claude-fake" if CLAUDE["installed"] else None

    def auth_status(*a, **k):
        if CLAUDE["logged_in"]:
            days = 4 if CLAUDE.get("ending") else 30
            return {"logged_in": True, "message": "שרת בדיקה: Claude Code מחובר (מדומה).",
                    "ends": (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()}
        return {"logged_in": False, "message": "שרת בדיקה: Claude Code לא מחובר (מדומה)." if CLAUDE["installed"]
                else "שרת בדיקה: אין כאן Claude Code."}

    def fake_start(which: str, then: dict):
        """The install and the sign-in: nothing is run; CLAUDE flips after PENDING_POLLS polls of /api/ready."""
        CLAUDE["pending"] = [which, PENDING_POLLS, then]
        actions._drop_status_cache()
        return {"started": True, "running": False, "message": f"שרת בדיקה: {'ההתקנה' if which == 'install' else 'ההתחברות'} מדומה."}

    real_readiness = actions.readiness

    def readiness(*a, **k):
        pend = CLAUDE["pending"]
        if pend and pend[1] <= 0:  # the fake run ended: what it did is now true
            CLAUDE.update(pend[2], pending=None)
            actions._drop_status_cache()
            pend = None
        out = real_readiness(*a, **k)
        if pend:
            pend[1] -= 1
            out["installing" if pend[0] == "install" else "login_running"] = True
        return out

    real_quick_status = actions.quick_status

    def quick_status():
        """GET /api/health: the click on "Claude" in the side menu asks here, not /api/ready, until the sign-in worked."""
        pend = CLAUDE["pending"]
        if pend and pend[0] == "login":
            pend[1] -= 1
            if pend[1] <= 0:
                CLAUDE.update(pend[2], pending=None)
                actions._drop_status_cache()
        return real_quick_status()

    actions.quick_status = quick_status
    claude_code.find_claude = find_claude
    claude_driver.find_claude = find_claude
    claude_code.auth_status = auth_status
    claude_driver.auth_status = auth_status
    actions.start_claude_install = lambda: fake_start("install", {"installed": True})
    actions.start_claude_login = lambda restart=False: (
        fake_start("login", {"logged_in": True, "ending": False}) if CLAUDE["installed"]
        else {"started": False, "running": False, "message": claude_driver.NOT_INSTALLED})
    actions.readiness = readiness
    claude_driver.ClaudeChromeDriver = not_connected
    claude_driver.open_chrome = lambda *a, **k: False
    actions._make_downloader = not_connected
    actions._make_driver = not_connected
    actions._make_checker = not_connected
    actions.require_moodle = not_connected
    real_popen = actions.subprocess.Popen

    def only_7zip(args, *a, **k):  # a pull opens the parts the made-up Moodle gave; nothing else starts
        if isinstance(args, (list, tuple)) and Path(str(args[0])).stem.lower() in ("7z", "7zz"):
            return real_popen(args, *a, **k)
        return refuse()

    actions.subprocess.Popen = only_7zip if moodle else refuse
    # the scripts a person pastes into Moodle's console: their routes skip require_moodle, so each is refused here
    if not moodle:
        claude_driver.parts_script = not_connected
        console_script.build = not_connected
        console_script.build_count = not_connected
        actions.pull_script = not_connected
        actions._list_from_script = not_connected

    def no_verify(*a, **k):  # the route catches only LookupError and RuntimeError (a UserError would not be answered)
        raise RuntimeError("שרת בדיקה: אין כאן מודל, ולכן אין מה לבדוק מולו.")

    class NoScriptDriver(script_upload.ScriptDriver):  # a subclass, so isinstance checks in actions still work
        def __init__(self, *a, **k):
            not_connected()

    if not moodle:
        console_script.build_upload = not_connected
        actions.start_verify = no_verify
        script_upload.ScriptDriver = NoScriptDriver
    if hasattr(os, "startfile"):
        os.startfile = lambda *a, **k: None  # POST /api/open opens a folder in Explorer: not from a test server
    grading.claude_ask = lambda schema=None, effort=None: fake_ask
    report.pdf.find_browser = not_connected

    def no_print(*a, **k):  # the report's PDF is printed by a real Chrome or Edge (--headless --print-to-pdf)
        raise report.pdf.NoBrowser("שרת בדיקה: לא מפעילים כאן Chrome או Edge, ולכן אי אפשר להדפיס PDF.")

    def no_suggestion(*a, **k):  # the report's suggestion runs the claude CLI; the route turns a RuntimeError into a Hebrew answer
        raise RuntimeError("שרת בדיקה: אין כאן Claude, ולכן אין הצעה לטיוטה.")

    report.pdf.html_to_pdf = no_print
    report.suggest.ask_claude = no_suggestion

    def no_understanding(*a, **k):  # "Claude, מה הבנת?" runs the claude CLI; the route answers a RuntimeError as 422
        raise RuntimeError("שרת בדיקה: אין כאן Claude, ולכן אף אחד לא קורא את הטקסט.")

    new_understand.ask = no_understanding
    new_teach.ask = no_understanding                 # the general wording of an explanation: it stays as the person wrote it
    rubric_pdf.render = fake_render                  # the table editor's save builds its PDF without xelatex
    rubric_tex.which, rubric_tex.DIRS = (lambda name: None), []   # a computer with no MiKTeX, also where there is one: asking its version starts a process
    from dashboard import new_rubric_jobs, new_rubric_skill
    from tests.new_ui.fake_folder import fake_role

    def slow_role(*a, **k):                          # a build (POST api/new/rubric/build) asks fake_role, never `claude`; slowly, to be seen
        time.sleep(ROLE_DELAY_S)
        return fake_role(*a, **k)
    new_rubric_jobs.role = slow_role
    from tools import extract_skill
    extract_skill._commit = lambda: "test-server"       # the skill's manifest asks git, and this process starts none
    new_rubric_skill.SKILLS_DIR = tmp / "installed skills"     # an approval and "לבנות שוב" assemble the grading skill here, never into ~/.claude/skills
    from rubric import skill as rubric_skill
    rubric_skill.run_script = fake_run_script(rubric_skill.run_script)   # a dilemma decided into a section patches the draft with no process
    onedrive_check._cloud_files = lambda: None
    onedrive_check.running = lambda: True
    onedrive_check.needs_signin = lambda: False
    onedrive_check.start = lambda: False
    ingest.downloads_dir = lambda: tmp / "downloads"
    updater._version = "new-ui-test"


def to_made_up_moodle(origin: str) -> None:
    """The upload script, its page and the only Moodle origin the server answers: the made-up Moodle at `origin`."""
    from dashboard import web_server
    from moodle import claude_driver
    real = web_server.MOODLE_ORIGIN
    claude_driver.GRADING_URL = claude_driver.GRADING_URL.replace(real, origin)
    web_server.MOODLE_ORIGIN = origin


def inside(path: Path, tmp: Path) -> bool:
    try:
        Path(path).resolve().relative_to(tmp.resolve())
        return True
    except ValueError:
        return False


def open_access(root: Path, role: str, course: str, can: list[str] | None) -> tuple[str, float, str]:
    """--access: a made-up permissions list in the temp data folder and a session, in the server's own sessions, for a
    made-up person of `role` (of `course` only, unless an admin). Returns (key, until, email). No Google, no network."""
    from dashboard import web_server
    from moodle import access
    if not inside(root, Path(tempfile.gettempdir())):
        raise RuntimeError(f"לא כותבים רשימת הרשאות מחוץ לתיקייה הזמנית: {root}")
    access.init(root, ADMIN[0], ADMIN[1])
    email, name = PEOPLE[role]
    if role != "admin":
        access.add(root, ADMIN[0], email, name, role, courses=[course], can=can)
    key, until = web_server._sessions.open(email)
    return key, until, email


def handler_with_sign_in(key: str, until: float):
    """The real Handler, and one more address on this test server only: SIGN_IN_PATH keeps the session in the browser
    exactly as website/auth.js keeps it after a Google sign-in (localStorage "ac:session"), then opens /new/."""
    import json
    from urllib.parse import urlparse

    from dashboard import web_server

    page = ("<!doctype html><meta charset=\"utf-8\"><title>test sign-in</title><script>"
            f"localStorage.setItem(\"ac:session\", {json.dumps(json.dumps({'key': key, 'until': until}))});"
            "location.replace(\"/new/\");</script>").encode("utf-8")

    class TestHandler(web_server.Handler):
        def do_GET(self):
            if self._host_ok() and urlparse(self.path).path == SIGN_IN_PATH:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                return
            super().do_GET()

    return TestHandler


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tests.new_ui.serve", description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--claude", choices=sorted(STATES), default="none",
                    help="this computer's made-up Claude Code: not installed (none), signed out (out), signed in (in)")
    ap.add_argument("--no-name", action="store_true", help="start with no GRADER_NAME (the name panel)")
    ap.add_argument("--access", choices=sorted(PEOPLE), help="behind the sign-in, as a made-up person of this role")
    ap.add_argument("--course", default="Linear Algebra",
                    help="--access: the course NAME of a manager, editor or viewer (every semester of it)")
    ap.add_argument("--can", default=None, help="--access editor: only these actions, e.g. grade,review")
    ap.add_argument("--moodle", type=int, default=None, metavar="PORT", help="also serve a made-up Moodle here, so the pull and upload scripts can run")
    ap.add_argument("--comments-only", action="store_true", help='Linear Algebra of 2026-2027 gives only comments, no grade (its settings, mode "none")')
    args = ap.parse_args(argv)
    if REAL_PORT in (args.port, args.moodle):
        print(f"פורט {REAL_PORT} שמור למערכת האמיתית במחשב הזה. אפשר כל פורט אחר, למשל {PORT}.", file=sys.stderr)
        return 2
    can = [c.strip() for c in args.can.split(",") if c.strip()] if args.can is not None else None

    tmp = Path(tempfile.mkdtemp(prefix="bodek-new-ui-"))
    try:
        return _serve(tmp, args.port, None if args.no_name else NAME, args.access and (args.access, args.course, can),
                      args.claude, args.moodle, args.comments_only)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)  # Ctrl+C or an error; a process that is killed leaves it in %TEMP%


def _serve(tmp: Path, port: int, name: str | None, who: tuple | None = None, claude: str = "none", moodle: int | None = None,
           comments_only: bool = False) -> int:
    isolate(tmp, name)

    from dashboard import actions, web_server
    from moodle import course_settings, paths, shared_folder
    from tests.new_ui import fake_folder

    patch(tmp, claude, moodle is not None)
    if not (inside(paths.data_dir(), tmp) and inside(paths.work_dir(), tmp)):
        print(f"עצירה: התיקייה לא בתוך {tmp} ({paths.data_dir()}, {paths.work_dir()}).", file=sys.stderr)
        return 1
    print(f"בונה תיקייה מדומה ב-{tmp} (כדקה)...", flush=True)
    built = fake_folder.build(tmp / "shared", tmp / "rubric-work")   # the sample works go to RUBRIC_WORK (isolate)
    root = shared_folder.find_root()
    if not inside(root, tmp) or built.resolve() != root.resolve() or paths.data_dir().resolve() != root.resolve():
        print(f"עצירה: נבנתה {built}, והשרת קורא את {root} ({paths.data_dir()}).", file=sys.stderr)
        return 1
    if comments_only:
        course_settings.save(root / "2026-2027" / "A" / "Linear Algebra", NAME, {"moodle": {"mode": "none"}})
    web_server.connect_stores()
    actions._use_root(root)
    handler = web_server.Handler
    if who:
        key, until, email = open_access(root, *who)
        handler = handler_with_sign_in(key, until)
        print(f"הרשאות: {email} ({who[0]}). כניסה בלי Google: http://localhost:{port}{SIGN_IN_PATH}", flush=True)
    if moodle is not None:
        from tests.new_ui import fake_moodle
        _, origin = fake_moodle.start(root, moodle, MORE_IN_MOODLE, tmp / "downloads")
        to_made_up_moodle(origin)
        print(f"מודל מדומה: {origin} (מה שיובא אליו: {origin}/made-up/imports)", flush=True)
    httpd = web_server.SiteServer(("127.0.0.1", port), handler)
    print(f"http://localhost:{port}/new/", flush=True)
    print(f"(האתר הנוכחי: http://localhost:{port}/ · pid {os.getpid()} · Ctrl+C לעצירה)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
