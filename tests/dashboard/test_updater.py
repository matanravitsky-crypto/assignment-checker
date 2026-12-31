"""The system updates itself from GitHub while it runs (dashboard/updater.py), but never in the middle of work, never on
a checkout someone develops in, and only when keeper.py is there to bring it back. Everything that takes time happens
before it stops: Matan, 2026-12-31, "no connection" for two minutes at every update."""
from __future__ import annotations

import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from dashboard import actions, scheduler, updater
from tests.dashboard.helpers import call

HEAD, NEW = "a" * 40, "b" * 40


class Git:
    """git in the tests: answers by the first argument, records every call. A value of None is a failed command."""

    def __init__(self, **answers):
        self.answers = {"rev-parse --abbrev-ref HEAD": "main", "status": "", "fetch": "", "rev-parse origin/main": NEW,
                        "rev-parse HEAD": HEAD, "merge-base": "", **answers}
        self.calls = []

    def __call__(self, *args):
        self.calls.append(args)
        line = " ".join(args)
        for key in sorted(self.answers, key=len, reverse=True):
            if line.startswith(key):
                return self.answers[key]
        raise AssertionError(f"unexpected git {line}")


def test_an_update_waits_when_main_moved_forward():
    assert updater.waiting_update(git=Git()) == NEW


@pytest.mark.parametrize("answers, why", [
    ({"rev-parse --abbrev-ref HEAD": "pull-for-everyone"}, "another branch: someone develops here"),
    ({"status": " M dashboard/actions.py"}, "edited files: git pull would fail or lose them"),
    ({"status": None}, "git itself failed"),
    ({"fetch": None}, "no network"),
    ({"rev-parse origin/main": HEAD}, "nothing new"),
    ({"merge-base": None}, "the history went apart: git pull --ff-only would fail"),
])
def test_no_update_when_this_checkout_should_not_move(answers, why):
    assert updater.waiting_update(git=Git(**answers), running=HEAD[:7]) is None, why


def test_a_server_older_than_its_checkout_restarts():
    """`git pull` by hand while the server ran: the files are new, the code in memory is not (2026-11-10)."""
    pulled = Git(**{"rev-parse origin/main": NEW, "rev-parse HEAD": NEW})
    assert updater.waiting_update(git=pulled, running=HEAD[:7]) == NEW
    assert updater.waiting_update(git=pulled, running=NEW[:7]) is None, "already runs it"
    assert updater.waiting_update(git=pulled, running="") is None, "no version known: never restart blindly"


def test_tick_prepares_only_when_idle_and_someone_brings_the_server_back():
    prepared = []

    def tick(busy=(), kept=True, waiting=lambda: NEW, tried=lambda target: False):
        return updater.tick(lambda: list(busy), kept, waiting=waiting, tried=tried,
                            prepare=lambda target: prepared.append(target) or True)

    assert tick() == (NEW, 0) and prepared == [NEW]
    prepared.clear()
    # a pull (or grading, an upload, a night pull...) runs: look again in a few minutes
    assert tick(busy=["pull"]) == (None, updater.BUSY_RETRY_S)
    # not under keeper.py (a test server): nobody would start it again
    assert tick(kept=False) == (None, updater.check_s())
    # nothing new on GitHub
    assert tick(waiting=lambda: None) == (None, updater.check_s())
    # a version that did not start here before
    assert tick(tried=lambda target: target == NEW) == (None, updater.check_s())
    assert prepared == []


def test_a_version_that_does_not_start_is_never_taken(tmp_path, monkeypatch):
    """A broken main used to take every computer down until someone fixed it. Now each stays on what works."""
    monkeypatch.setattr(updater, "_state_path", lambda: tmp_path / updater.STATE_FILE)
    asked = []

    def broken(target):
        asked.append(target)
        return False
    for _ in range(2):
        assert updater.tick(list, True, waiting=lambda: NEW, prepare=broken) == (None, updater.check_s())
    assert asked == [NEW]  # not tried again every hour


def _repo(tmp_path, files):
    """git for rehearse(): `archive` packs `files`, as the real one does."""
    def git(*args):
        if args[0] == "diff":
            return ""
        assert args[0] == "archive"
        with zipfile.ZipFile(args[args.index("-o") + 1], "w") as z:
            for name, text in files.items():
                z.writestr(name, text)
        return ""
    return git


def test_the_rehearsal_runs_the_new_version_from_its_own_folder(tmp_path):
    """Never from the checkout: the server that still works reads its files from there."""
    seen = {}

    def run(cmd, **kw):
        seen.update(cmd=cmd, cwd=Path(kw["cwd"]), text=(Path(kw["cwd"]) / "dashboard" / "x.py").read_text(), timeout=kw["timeout"])
        return SimpleNamespace(returncode=0)
    assert updater.rehearse(NEW, git=_repo(tmp_path, {"dashboard/x.py": "new"}), run=run)
    assert seen["cmd"] == [sys.executable, "-m", "dashboard", "rehearse"] and seen["text"] == "new"
    assert updater.REPO not in seen["cwd"].parents and not seen["cwd"].exists()  # and it is cleaned up
    assert seen["timeout"] == updater.REHEARSE_S


def test_only_a_version_that_fails_to_start_stops_the_update(tmp_path):
    git = _repo(tmp_path, {"dashboard/x.py": "new"})
    assert not updater.rehearse(NEW, git=git, run=lambda cmd, **kw: SimpleNamespace(returncode=1))

    def slow(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 1)
    assert updater.rehearse(NEW, git=git, run=slow)  # a long read of the folder is not a broken version

    def never(cmd, **kw):
        pytest.fail("a new library is not installed yet: the version can't start before keeper.py installs it")
    assert updater.rehearse(NEW, git=lambda *a: None if a[0] == "diff" else "", run=never)
    assert updater.rehearse(NEW, git=lambda *a: None if a[0] == "archive" else "", run=never)


def test_claude_code_is_updated_too_and_never_holds_the_update(monkeypatch):
    """start.bat did it at every restart (an old version refuses the new models), and it no longer runs at each one."""
    ran = []
    monkeypatch.setattr(updater.claude_code, "find_claude", lambda: "claude.exe")
    monkeypatch.setenv("CLAUDE_UPDATE_WAIT_S", "7")

    def stuck(cmd, **kw):
        ran.append((cmd, kw["timeout"]))
        raise subprocess.TimeoutExpired(cmd, 7)
    updater.update_claude(run=stuck)
    assert ran == [(["claude.exe", "update"], 7)]
    monkeypatch.setattr(updater.claude_code, "find_claude", lambda: None)
    updater.update_claude(run=stuck)
    assert len(ran) == 1


def test_the_files_move_to_the_version_that_was_checked():
    git = Git(**{"merge ": ""})
    assert updater.advance(NEW, git=git) and git.calls == [("merge", "--ff-only", "-q", NEW)]
    assert not updater.advance(NEW, git=Git(**{"merge ": None}))


def test_the_try_is_remembered_on_this_computer(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "_state_path", lambda: tmp_path / "work" / updater.STATE_FILE)
    monkeypatch.setattr(updater, "_version", "aaaaaaa")
    assert not updater.tried(NEW)
    updater.remember_try(NEW)
    assert updater.tried(NEW) and not updater.tried(HEAD)


def test_check_interval_comes_from_env(monkeypatch):
    monkeypatch.setenv("UPDATE_CHECK_MINUTES", "90")
    assert updater.check_s() == 90 * 60
    monkeypatch.setenv("UPDATE_CHECK_MINUTES", "1")
    assert updater.check_s() == 5 * 60  # not more often than every 5 minutes
    monkeypatch.setenv("UPDATE_CHECK_MINUTES", "soon")
    assert updater.check_s() == 60 * 60


def test_start_only_on_the_watched_port_and_when_on(monkeypatch):
    assert updater.start(8768, lambda: None, threading.Lock(), list) is None  # a test server never stops itself
    monkeypatch.setenv("AUTO_UPDATE", "off")
    assert updater.start(updater.WATCHED_PORT, lambda: None, threading.Lock(), list) is None


def _run_loop(monkeypatch, tick, lock, busy=list, advance=lambda target: True):
    monkeypatch.setattr(updater, "FIRST_CHECK_S", 0.01)
    monkeypatch.setattr(updater, "check_s", lambda: 0.01)
    monkeypatch.setattr(updater, "BUSY_RETRY_S", 0.01)
    monkeypatch.setattr(updater, "tick", tick)
    monkeypatch.setattr(updater, "advance", advance)
    monkeypatch.setattr(updater, "_version", "test")
    stopped = threading.Event()
    t = updater.start(updater.WATCHED_PORT, stopped.set, lock, busy, True)
    return t, stopped


def _until(done):
    deadline = time.time() + 5
    while not done() and time.time() < deadline:
        time.sleep(0.01)
    return done()


def test_the_server_stops_holding_the_buttons_lock(monkeypatch):
    """From the last check to the end of the process no pull can start: the lock stays taken."""
    lock = threading.Lock()
    t, stopped = _run_loop(monkeypatch, lambda busy, kept: (NEW, 0), lock)
    assert stopped.wait(5)
    t.join(5)
    assert not t.is_alive() and lock.locked()


def test_a_button_in_progress_puts_the_update_off(monkeypatch):
    lock, ticks = threading.Lock(), []
    lock.acquire()  # a pull runs (web_server holds the lock for the whole POST /api/pull)
    t, stopped = _run_loop(monkeypatch, lambda busy, kept: ticks.append(1) or (NEW, 0), lock)
    time.sleep(0.2)
    assert not ticks and not stopped.is_set()  # never even looked while the button ran
    lock.release()
    assert stopped.wait(5)


def test_the_buttons_work_while_the_update_is_prepared(monkeypatch):
    """The preparation takes minutes, so it holds nothing. Work that began meanwhile goes first."""
    lock, working, moved, free = threading.Lock(), [], [], []

    def tick(busy, kept):
        free.append(not lock.locked())
        if len(free) == 1:
            working.append("grading")  # someone pressed "בדוק" during the preparation
        return NEW, 0
    t, stopped = _run_loop(monkeypatch, tick, lock, busy=lambda: list(working), advance=lambda target: moved.append(target) or True)
    assert _until(lambda: len(free) >= 3) and all(free)
    assert not moved and not stopped.is_set()
    working.clear()
    assert stopped.wait(5) and moved == [NEW]


def test_files_that_did_not_move_leave_the_server_up(monkeypatch):
    """start.bat's git pull used to run after the server stopped: one that failed cut the site for nothing."""
    lock, tries = threading.Lock(), []
    t, stopped = _run_loop(monkeypatch, lambda busy, kept: (NEW, 0), lock, advance=lambda target: tries.append(1) and False)
    assert _until(lambda: len(tries) >= 2)
    assert not stopped.is_set()
    assert lock.acquire(timeout=1)
    lock.release()


def test_a_failed_check_never_keeps_the_lock(monkeypatch):
    lock, calls = threading.Lock(), []

    def tick(busy, kept):
        calls.append(1)
        raise RuntimeError("git exploded")

    _run_loop(monkeypatch, tick, lock)
    assert _until(lambda: len(calls) >= 3)  # it keeps checking
    assert lock.acquire(timeout=1)  # and the buttons still work
    lock.release()


def test_running_jobs_lists_what_runs(monkeypatch):
    assert actions.running_jobs() == []
    monkeypatch.setattr(actions._pull, "running", True)
    monkeypatch.setattr(actions, "_checking", True)
    assert actions.running_jobs() == ["pull", "chrome check"]


def test_night_window_follows_the_scheduler(monkeypatch):
    monkeypatch.setattr(scheduler, "_awake", True)
    assert scheduler.in_night_window()


def test_the_site_gets_the_version_with_every_change_check(server, monkeypatch):
    """The site reloads itself when the version changes: the server came back updated."""
    monkeypatch.setattr(updater, "_version", "abc1234")
    st, body = call(server, "GET", "/api/changes")
    assert st == 200 and body["version"] == "abc1234" and body["sig"]
    assert call(server, "GET", "/api/health")[1]["version"] == "abc1234"
