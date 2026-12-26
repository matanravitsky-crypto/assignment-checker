"""Fixtures for the dashboard tests (the constants and helpers are in helpers.py)."""
from __future__ import annotations

import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from moodle import claude_driver, ingest, paths
from dashboard import actions, onedrive_check, updater
from tests.sample_files import homework_pdf

from tests.layout import DISCRETE_ID, LINEAR
from tests.dashboard.helpers import COURSE, HW, MID, NAMES, write_key


@pytest.fixture(autouse=True)
def fresh_dashboard_state(monkeypatch, tmp_path):
    """Module-level state of dashboard.actions starts empty in every test, and no test can start `claude`."""
    actions._send = actions.SendJob()
    actions._stop.clear()
    actions._grade_stop.clear()
    actions._moodle_cache = None
    actions._hashes.clear()
    actions._ready_cache.clear()
    actions._checking = False
    actions._login, actions._install = actions._Background(actions.LOGIN_MINUTES), actions._Background(actions.INSTALL_MINUTES)
    monkeypatch.delenv("MOODLE_READY", raising=False)
    # the local work folder (extracted originals, the computer's pull lock): never the real one in a test
    monkeypatch.setenv("ASSIGNMENT_WORK", str(tmp_path / "Moodle originals"))
    monkeypatch.setenv("GRADER_NAME", "מתן")
    # the local work folder (extracted originals, the computer's pull lock): never the real one in a test
    monkeypatch.setenv("ASSIGNMENT_WORK", str(tmp_path / "Moodle originals"))
    # no test starts a login or an installer, whatever is installed on this computer
    monkeypatch.setattr(actions.subprocess, "Popen", lambda *a, **k: pytest.fail("a test started a real process"))
    # the version /api/health and /api/changes report (dashboard/updater.py): known, without running git
    monkeypatch.setattr(updater, "_version", "test")
    # the "סנכרון" button's OneDrive check: never the real OneDrive of this computer. Healthy, unless a test says otherwise
    monkeypatch.setattr(onedrive_check, "_cloud_files", lambda: None)
    monkeypatch.setattr(onedrive_check, "running", lambda: True)
    monkeypatch.setattr(onedrive_check, "needs_signin", lambda: False)
    monkeypatch.setattr(onedrive_check, "start", lambda: pytest.fail("a test started OneDrive"))
    monkeypatch.setattr(claude_driver, "auth_status", lambda *a, **k: {"logged_in": False, "message": "fake"})
    # no test opens Moodle or reads the real Downloads folder: "Moodle" drops the assignment's ZIP into a temp Downloads
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    monkeypatch.setattr(ingest, "downloads_dir", lambda: downloads)
    monkeypatch.setattr(actions, "DOWNLOAD_POLL_S", 0.01)
    monkeypatch.setattr(actions, "_make_downloader", lambda: FakeDownloader(downloads))
    # pulls and uploads check Chrome and Moodle first (actions.require_moodle): connected, unless a test says otherwise
    monkeypatch.setattr(claude_driver, "ClaudeChromeDriver", ConnectedChrome)
    monkeypatch.setattr(claude_driver, "open_chrome", lambda *a, **k: False)


@pytest.fixture(autouse=True)
def skills_stay_in_tmp(monkeypatch, tmp_path):
    """An approve job or a publish installs the assignment's grading skill: into a temp folder, never into the real
    ~/.claude/skills, and a draft package never into the real ~/.grading-skill-drafts (Plan B P15)."""
    from dashboard import new_rubric_skill
    from tools import assignment_skill, extract_skill
    monkeypatch.setattr(extract_skill, "_commit", lambda: "test")      # the skeleton's manifest asks git; no test starts a process
    monkeypatch.setattr(new_rubric_skill, "SKILLS_DIR", tmp_path / "installed skills")
    monkeypatch.setattr(assignment_skill, "DRAFTS", tmp_path / "skill drafts")


class ConnectedChrome:
    """Claude in Chrome in the tests: the extension is connected and Moodle is logged in."""
    answer = {"chrome": True, "moodle": True, "message": "Chrome ו-Moodle מוכנים.", "answered": True}

    def check(self, info):
        return dict(self.answer)


class FakeDownloader:
    """Moodle in the tests: "downloads" a ZIP of the assignment, as Chrome would."""

    def __init__(self, downloads, result=None):
        self.downloads, self.result, self.calls = downloads, result, []

    def download(self, info):
        self.calls.append(info["id"])
        if self.result:
            return self.result
        (self.downloads / f"214193210120271-x-{info['id']}.zip").write_bytes(b"zip from moodle")
        return {"status": "started", "message": "ok"}


@pytest.fixture
def root(tmp_path, monkeypatch):
    """עותק מוקטן של YallaLinearit/Exercise Checking System, כמו שאורי בנה."""
    course_folder = tmp_path / "BGU" / "נדב מאיר - YallaLinearit"
    (course_folder / "Recordings").mkdir(parents=True)
    r = course_folder / "Exercise Checking System"
    (r / DISCRETE_ID).mkdir(parents=True)
    a = r / COURSE / HW
    for sub in (paths.TO_GRADE, paths.MARKED, paths.UPLOAD):
        (a / sub).mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({
        "id": MID, "course": LINEAR, "course_id": "67024", "name": HW, "due": "2026-10-26T23:59:00+02:00",
        "questions": [{"sheet": "דף קבוצות", "numbers": [11, 12]}, {"sheet": "דף מספרים מרוכבים", "numbers": [6, 7, 8]}],
        "title": "הגשה 0 - קבוצות ומרוכבים", "course_title": "אלגברה לינארית להנדסה", "notes": "הורד ב-21/10",
    }, ensure_ascii=False), encoding="utf-8")
    rows = []
    for i, pid in enumerate(("1001", "1002", "1003"), start=1):
        n = f"{i:04d}"
        (a / paths.TO_GRADE / f"{n}.pdf").write_bytes(homework_pdf(NAMES[pid], HW))
        rows.append({"number": n, "anon_file": f"{n}.pdf", "participant_id": pid,
                     "original_folder": f"{NAMES[pid]}_{pid}_assignsubmission_file", "original_file": "hw.pdf"})
    # לסטודנט 0002 יש שני קבצים
    (a / paths.TO_GRADE / "0002-2.pdf").write_bytes(homework_pdf(NAMES["1002"], HW))
    rows.append({"number": "0002", "anon_file": "0002-2.pdf", "participant_id": "1002",
                 "original_folder": f"{NAMES['1002']}_1002_assignsubmission_file", "original_file": "part2.pdf"})
    write_key(a, rows)
    (a / "Moodle download 2026-10-21 16-28.zip").write_bytes(b"original download")
    monkeypatch.setenv("ASSIGNMENT_CHECKER_ROOT", str(course_folder))
    monkeypatch.setenv("ASSIGNMENT_DATA", str(r))      # as web_server.serve sets it at start: the factory finds assignments by it
    return r


@pytest.fixture
def server(root):
    from dashboard.web_server import Handler
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_port
    srv.shutdown()
