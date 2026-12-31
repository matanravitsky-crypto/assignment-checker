"""python -m moodle | grading | copying work in the same folder as the site.

Until 2026-11-03 they looked only in ASSIGNMENT_DATA (default ~/Exercise Checking System) and never for the synced
OneDrive folder, which only the site's server found. So on a teammate's computer, where the data is only in OneDrive,
"python -m grading <id>" said the assignment does not exist, and a teammate's Claude concluded that the system works
only on the computers of the people who set it up.
"""
from __future__ import annotations

import json
import sys
from types import SimpleNamespace

import pytest

from copying import __main__ as copying_cli
from moodle import settings, shared_folder
from grading import __main__ as grading_cli
from moodle import __main__ as moodle_cli, paths
from tests.layout import LINEAR_ID

MID = "3438636"


def _assignment(system, course=LINEAR_ID, name="Assignment 0"):
    a = system / course / name
    a.mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({"id": MID}), encoding="utf-8")
    return a


@pytest.fixture
def synced(tmp_path, monkeypatch):
    """A computer whose only copy of the data is the synced course folder, and no .env."""
    monkeypatch.delenv("ASSIGNMENT_DATA", raising=False)
    monkeypatch.delenv("ASSIGNMENT_CHECKER_ROOT", raising=False)
    monkeypatch.setattr(settings, "REPO_DIR", tmp_path / "repo")  # never the real .env (Ori's names a real folder)
    monkeypatch.setattr(shared_folder, "onedrive_roots", lambda: [])
    monkeypatch.setattr(shared_folder.Path, "home", staticmethod(lambda: tmp_path))
    return _assignment(tmp_path / "BGU" / "נדב מאיר - YallaLinearit" / "Exercise Checking System")


def test_moodle_status_finds_the_synced_folder(synced, monkeypatch):
    seen = []
    monkeypatch.setattr(sys, "argv", ["moodle", "status", MID])
    monkeypatch.setattr(moodle_cli.status, "status", lambda target: seen.append(target) or {
        "key_rows": None, "grades_rows": None, "downloads": [], "to_grade": 0, "marked": 0, "upload_files": 0,
        "unsafe_names": []})
    moodle_cli.main()
    assert seen == [synced]


def test_grading_finds_the_synced_folder(synced, monkeypatch):
    seen = []
    monkeypatch.setattr(grading_cli.grade, "grade_assignment", lambda folder, *a, **k: seen.append(folder) or
                        SimpleNamespace(summary=lambda: "", notes=[], failed={}, review=[], graded=[]))
    assert grading_cli.main([MID]) == 0
    assert seen == [synced]


def test_copying_finds_the_synced_folder(synced, monkeypatch):
    seen = []
    monkeypatch.setattr(copying_cli.check, "check_assignment", lambda folder, **k: seen.append(folder) or
                        SimpleNamespace(summary=lambda: "", pairs=[], repeated=[]))
    assert copying_cli.main([MID]) == 0
    assert seen == [synced]


def test_assignment_data_set_by_hand_still_wins(synced, tmp_path, monkeypatch):
    other = _assignment(tmp_path / "elsewhere")
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path / "elsewhere"))
    seen = []
    monkeypatch.setattr(copying_cli.check, "check_assignment", lambda folder, **k: seen.append(folder) or
                        SimpleNamespace(summary=lambda: "", pairs=[], repeated=[]))
    assert copying_cli.main([MID]) == 0
    assert seen == [other]


def test_the_root_in_env_file_counts_for_the_commands_too(synced, tmp_path, monkeypatch):
    """Ori keeps a local copy and names it in the repo's .env (ASSIGNMENT_CHECKER_ROOT), as the site reads it."""
    local = _assignment(tmp_path / "Local copy" / "Exercise Checking System")
    (tmp_path / "repo").mkdir()
    (tmp_path / "repo" / ".env").write_text(f"ASSIGNMENT_CHECKER_ROOT={paths.root_of(local)}\n", encoding="utf-8")
    seen = []
    monkeypatch.setattr(copying_cli.check, "check_assignment", lambda folder, **k: seen.append(folder) or
                        SimpleNamespace(summary=lambda: "", pairs=[], repeated=[]))
    assert copying_cli.main([MID]) == 0
    assert seen == [local]


# ---------- the server's start (2026-12-10) ----------
# The same mistake came back through the server: at its start it found the synced folder for the site but left
# ASSIGNMENT_DATA unset until the first pull, so what it ran in the background read ~/Exercise Checking System. The
# assignment skills (grade-linear-N) found no package there, said nothing, and were never installed on any computer
# that only syncs OneDrive. These tests start the server as such a computer does.

class _NoServer:
    """The HTTP server in these tests: starts nothing and ends at once, as Ctrl+C would."""

    def __init__(self, *a, **k):
        pass

    def serve_forever(self):
        raise KeyboardInterrupt

    def shutdown(self):
        pass

    def server_close(self):
        pass


def _no_data_variable(monkeypatch):
    monkeypatch.setenv("ASSIGNMENT_DATA", "")  # recorded, so the server's own setting is undone after the test
    monkeypatch.delenv("ASSIGNMENT_DATA")


def test_everything_the_server_starts_works_in_the_synced_folder(synced, monkeypatch):
    from dashboard import web_server

    _no_data_variable(monkeypatch)
    seen = {}

    def record(name):
        return lambda *a, **k: seen.setdefault(name, paths.data_dir())

    # every job the server starts at its start: each must already see the folder the site found
    for module in (web_server.scheduler, web_server.updater, web_server.public_status, web_server.skills):
        monkeypatch.setattr(module, "start", record(module.__name__))
    monkeypatch.setattr(web_server.actions, "refresh_status_soon", record("refresh_status_soon"))
    monkeypatch.setattr(web_server.actions, "warm_state_soon", record("warm_state_soon"))   # the first read of the folder
    monkeypatch.setattr(web_server.new_jobs, "start_sweep", record("new_jobs.start_sweep"))   # the rubric work folder's sweep
    monkeypatch.setattr(web_server, "connect_stores", lambda: None)
    monkeypatch.setattr(web_server, "SiteServer", _NoServer)
    web_server.serve(port=0, open_browser=False)
    assert len(seen) == 7
    assert set(seen.values()) == {paths.root_of(synced)}, seen


def test_the_assignment_skills_install_from_the_synced_folder(synced, tmp_path, monkeypatch):
    from dashboard import skills
    from tools import assignment_skill

    _no_data_variable(monkeypatch)
    seen = []
    monkeypatch.setattr(assignment_skill, "install_all", lambda home, data=None: seen.append(data) or [])
    assert skills.assignment_skills(tmp_path / "skills") == []
    assert seen == [paths.root_of(synced)]


def test_no_shared_folder_is_said_not_silent(tmp_path, monkeypatch):
    from dashboard import skills

    _no_data_variable(monkeypatch)
    monkeypatch.delenv("ASSIGNMENT_CHECKER_ROOT", raising=False)
    monkeypatch.setattr(settings, "REPO_DIR", tmp_path / "repo")
    monkeypatch.setattr(shared_folder, "onedrive_roots", lambda: [])
    monkeypatch.setattr(shared_folder.Path, "home", staticmethod(lambda: tmp_path))
    out = skills.assignment_skills(tmp_path / "skills")
    assert [r["action"] for r in out] == ["error"]
    assert "סקילי המטלות לא הותקנו" in out[0]["error"]


def test_the_server_starts_the_sweep_and_it_stays_in_the_home_folder(synced, monkeypatch):
    """The rubric part's work folder (rendered student pages) is swept by a job the server starts. In a test it never
    touches the real home folder: the sweep is started for the folder RUBRIC_WORK names, and the default one is poisoned."""
    import os
    from pathlib import Path

    from dashboard import web_server
    from rubric import work

    _no_data_variable(monkeypatch)
    poison = synced.parent / "home" / ".rubric-work-site"
    monkeypatch.setattr(work, "ROOT", poison)
    for module in (web_server.scheduler, web_server.updater, web_server.public_status, web_server.skills):
        monkeypatch.setattr(module, "start", lambda *a, **k: None)
    monkeypatch.setattr(web_server.actions, "refresh_status_soon", lambda: None)
    monkeypatch.setattr(web_server.actions, "warm_state_soon", lambda root: None)
    started = []
    monkeypatch.setattr(web_server.new_jobs, "start_sweep", lambda *a, **k: started.append(work.root()))
    monkeypatch.setattr(web_server, "connect_stores", lambda: None)
    monkeypatch.setattr(web_server, "SiteServer", _NoServer)
    web_server.serve(port=0, open_browser=False)
    assert started == [Path(os.environ["RUBRIC_WORK"])] and started[0] != poison and not poison.exists()


def test_the_self_update_waits_for_a_rubric_job(synced, monkeypatch):
    """What the updater asks (`busy`) is web_server._busy_jobs: the grading, pull and upload jobs, the rubric jobs and the
    night pull. A rubric build that a restart would cut off (it holds the committee's work) stops the update."""
    from dashboard import web_server

    _no_data_variable(monkeypatch)
    monkeypatch.setattr(web_server.actions, "running_jobs", lambda: ["grading"])
    monkeypatch.setattr(web_server.new_jobs, "running_jobs", lambda: ["rubric build"])
    monkeypatch.setattr(web_server.scheduler, "in_night_window", lambda: True)
    assert web_server._busy_jobs() == ["grading", "rubric build", "night pull"]
    monkeypatch.setattr(web_server.actions, "running_jobs", lambda: [])
    monkeypatch.setattr(web_server.new_jobs, "running_jobs", lambda: [])
    monkeypatch.setattr(web_server.scheduler, "in_night_window", lambda: False)
    assert web_server._busy_jobs() == []
    # and serve gives exactly it to the updater
    given = []
    for module in (web_server.scheduler, web_server.public_status, web_server.skills):
        monkeypatch.setattr(module, "start", lambda *a, **k: None)
    monkeypatch.setattr(web_server.updater, "start", lambda port, stop, lock, busy, kept: given.append(busy))
    monkeypatch.setattr(web_server.actions, "refresh_status_soon", lambda: None)
    monkeypatch.setattr(web_server.actions, "warm_state_soon", lambda root: None)
    monkeypatch.setattr(web_server.new_jobs, "start_sweep", lambda *a, **k: None)
    monkeypatch.setattr(web_server, "connect_stores", lambda: None)
    monkeypatch.setattr(web_server, "SiteServer", _NoServer)
    web_server.serve(port=0, open_browser=False)
    assert given == [web_server._busy_jobs]
