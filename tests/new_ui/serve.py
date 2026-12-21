"""Try the new interface (website/new) against the real server, on a made-up folder (tests/new_ui/fake_folder.py).

    python -m tests.new_ui.serve [--port 8766] [--no-name]

Builds the folder in a temp dir (about a minute: the 24 works are graded by the real grading code with a fake Claude),
points this process only at it, and serves the real dashboard.web_server.Handler at http://localhost:8766/new/ (the
current site at http://localhost:8766/). Never port 8765, where the real system of this computer runs, and never
web_server.serve(): no scheduler, no self-update, no skills, no public board. Nothing here reaches Claude, Chrome,
Moodle, OneDrive, the desktop or the repo's .env:
  - grading asks a fake Claude (fake_folder.fake_answer, seeded by the work's pages), so "בדוק" grades for real;
  - `claude` is "not installed"; every pull and upload answers "not connected", by Claude in Chrome and by a pasted
    script alike: no pull or upload script is built (POST /api/pull {script} or {byScript}, POST /api/upload/start
    {byScript} skip require_moodle, so those are refused on their own), and the fake folder's Moodle ids (99000001,
    99000002) can't be real ones;
  - no process is started and nothing is opened on the desktop (POST /api/open);
  - "my name" (POST /api/me) is saved to a .env in the temp dir. --no-name starts with no name, to see that panel.
Removes the temp dir when it ends with Ctrl+C or an error (a killed process leaves it in %TEMP%).
For trying screens by hand only: product code never imports it.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import zlib
from pathlib import Path

PORT, REAL_PORT = 8766, 8765
NAME = "מתן"


def isolate(tmp: Path, name: str | None) -> None:
    """This process's settings, before anything from the dashboard is imported: every folder inside `tmp`."""
    shared = tmp / "shared"
    os.environ.update({
        "ASSIGNMENT_CHECKER_ROOT": str(shared),
        "ASSIGNMENT_DATA": str(shared / "Exercise Checking System"),
        "ASSIGNMENT_WORK": str(tmp / "work"),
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


def patch(tmp: Path) -> None:
    """Fakes for everything that would leave this process (as tests/dashboard/conftest.py does for the tests)."""
    from dashboard import actions, onedrive_check, script_upload, updater
    from grading import grade as grading
    from moodle import claude_code, claude_driver, console_script, ingest, settings
    import report.pdf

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
    claude_code.find_claude = lambda: None
    claude_driver.find_claude = lambda: None
    claude_code.auth_status = lambda *a, **k: {"logged_in": False, "message": "שרת בדיקה: אין כאן Claude Code."}
    claude_driver.auth_status = claude_code.auth_status
    claude_driver.ClaudeChromeDriver = not_connected
    claude_driver.open_chrome = lambda *a, **k: False
    actions._make_downloader = not_connected
    actions._make_driver = not_connected
    actions._make_checker = not_connected
    actions.require_moodle = not_connected
    actions.subprocess.Popen = refuse
    # the scripts a person pastes into Moodle's console: their routes skip require_moodle, so each is refused here
    claude_driver.parts_script = not_connected
    console_script.build = not_connected
    console_script.build_upload = not_connected
    actions.pull_script = not_connected
    actions._list_from_script = not_connected

    class NoScriptDriver(script_upload.ScriptDriver):  # a subclass, so isinstance checks in actions still work
        def __init__(self, *a, **k):
            not_connected()

    script_upload.ScriptDriver = NoScriptDriver
    if hasattr(os, "startfile"):
        os.startfile = lambda *a, **k: None  # POST /api/open opens a folder in Explorer: not from a test server
    grading.claude_ask = lambda schema=None, effort=None: fake_ask
    report.pdf.find_browser = not_connected
    onedrive_check._cloud_files = lambda: None
    onedrive_check.running = lambda: True
    onedrive_check.needs_signin = lambda: False
    onedrive_check.start = lambda: False
    ingest.downloads_dir = lambda: tmp / "downloads"
    updater._version = "new-ui-test"


def inside(path: Path, tmp: Path) -> bool:
    try:
        Path(path).resolve().relative_to(tmp.resolve())
        return True
    except ValueError:
        return False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tests.new_ui.serve", description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-name", action="store_true", help="start with no GRADER_NAME (the name panel)")
    args = ap.parse_args(argv)
    if args.port == REAL_PORT:
        print(f"פורט {REAL_PORT} שמור למערכת האמיתית במחשב הזה. אפשר כל פורט אחר, למשל {PORT}.", file=sys.stderr)
        return 2

    tmp = Path(tempfile.mkdtemp(prefix="bodek-new-ui-"))
    try:
        return _serve(tmp, args.port, None if args.no_name else NAME)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)  # Ctrl+C or an error; a process that is killed leaves it in %TEMP%


def _serve(tmp: Path, port: int, name: str | None) -> int:
    isolate(tmp, name)

    from http.server import ThreadingHTTPServer

    from dashboard import actions, web_server
    from moodle import paths, shared_folder
    from tests.new_ui import fake_folder

    patch(tmp)
    if not (inside(paths.data_dir(), tmp) and inside(paths.work_dir(), tmp)):
        print(f"עצירה: התיקייה לא בתוך {tmp} ({paths.data_dir()}, {paths.work_dir()}).", file=sys.stderr)
        return 1
    print(f"בונה תיקייה מדומה ב-{tmp} (כדקה)...", flush=True)
    built = fake_folder.build(tmp / "shared")
    root = shared_folder.find_root()
    if not inside(root, tmp) or built.resolve() != root.resolve() or paths.data_dir().resolve() != root.resolve():
        print(f"עצירה: נבנתה {built}, והשרת קורא את {root} ({paths.data_dir()}).", file=sys.stderr)
        return 1
    web_server.connect_stores()
    actions._use_root(root)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), web_server.Handler)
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
