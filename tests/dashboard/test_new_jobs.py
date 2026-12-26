"""The registry of background rubric jobs (dashboard/new_jobs.py): one job per assignment, the self-update waits for it,
and the local work folder's sweep never deletes under a running one."""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import pytest

from dashboard import new_jobs
from rubric import work


@pytest.fixture(autouse=True)
def empty_registry():
    new_jobs._jobs.clear()
    new_jobs._ids.clear()
    yield
    for job in list(new_jobs._jobs.values()):
        job.stop.set()
    new_jobs._jobs.clear()
    new_jobs._ids.clear()


class Gate:
    """A job function that waits until the test lets it end."""

    def __init__(self, result=None):
        self.go, self.started, self.result = threading.Event(), threading.Event(), result

    def __call__(self, job):
        self.started.set()
        job.step("working", 1, 3, "עובד")
        self.go.wait(10)
        return self.result


def wait_until(cond, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_a_job_runs_and_is_found_by_its_key():
    gate = Gate({"ok": True})
    job = new_jobs.start("build", "2026-2027/A/Linear Algebra/Assignment 1", gate, moodle_id="99000001")
    assert gate.started.wait(5) and new_jobs.get("2026-2027/A/Linear Algebra/Assignment 1") is job
    assert job.view()["running"] and job.view()["phase"] == "working" and job.view()["kind"] == "build"
    assert new_jobs.running_jobs() == ["rubric build"] and new_jobs.active_ids() == frozenset({"99000001"})
    gate.go.set()
    assert wait_until(lambda: not job.running)
    assert job.result == {"ok": True} and new_jobs.running_jobs() == [] and new_jobs.active_ids() == frozenset()
    assert new_jobs.get("elsewhere") is None


def test_a_key_that_runs_refuses_a_second_job_and_a_finished_one_is_never_reused():
    gate = Gate()
    first = new_jobs.start("build", "k", gate)
    assert gate.started.wait(5)
    with pytest.raises(new_jobs.Running) as e:
        new_jobs.start("approve", "k", Gate())
    assert e.value.key == "k" and "רצה" in str(e.value)
    assert new_jobs.stop("k") is True and first.stop.is_set()
    gate.go.set()
    assert wait_until(lambda: not first.running)
    first.stop.set()                                   # a stop flag left behind...
    second = new_jobs.start("approve", "k", lambda job: {"again": True})
    assert second is not first and not second.stop.is_set()      # ...cannot carry over to the next job
    assert wait_until(lambda: not second.running) and new_jobs.get("k") is second


def test_stop_says_whether_there_was_a_running_job():
    assert new_jobs.stop("nothing") is False
    job = new_jobs.start("build", "k", lambda j: None)
    assert wait_until(lambda: not job.running)
    assert new_jobs.stop("k") is False


def test_a_failing_job_keeps_its_error_and_stops_running():
    def boom(job):
        raise RuntimeError("נכשל כאן")
    job = new_jobs.start("build", "k", boom)
    assert wait_until(lambda: not job.running) and job.error == "נכשל כאן"
    assert new_jobs.running_jobs() == []


def test_the_key_of_an_assignment_is_its_course_id_and_folder(tmp_path):
    a = tmp_path / "2026-2027" / "A" / "Linear Algebra" / "Assignment 1"
    assert new_jobs.key_of(a) == "2026-2027/A/Linear Algebra/Assignment 1"


# ---------- the sweep of ~/.rubric-work-site ----------
def _old_pages(moodle_id):
    pages = work.pages_dir(moodle_id)
    pages.mkdir(parents=True)
    f = pages / "0001-1.png"
    f.write_bytes(b"x")
    old = time.time() - 30 * 86400
    os.utime(f, (old, old))
    return pages


def test_the_sweep_deletes_idle_pages_but_not_under_a_running_job():
    busy, idle = _old_pages("99000001"), _old_pages("99000002")
    gate = Gate()
    new_jobs.start("build", "a/b/c", gate, moodle_id="99000001")
    assert gate.started.wait(5)
    assert new_jobs.sweep_once() == ["99000002"]
    assert busy.exists() and not idle.exists()
    gate.go.set()
    assert wait_until(lambda: not new_jobs.running_jobs())
    assert new_jobs.sweep_once() == ["99000001"] and not busy.exists()


def test_the_sweep_stays_in_the_work_folder_of_this_run(monkeypatch, tmp_path):
    """RUBRIC_WORK (tests/conftest.py gives every test its own) decides; the home folder's default is never looked at."""
    poison = tmp_path / "home" / ".rubric-work-site"
    monkeypatch.setattr(work, "ROOT", poison)
    _old_pages("99000003")
    seen = []
    real = work.sweep
    monkeypatch.setattr(work, "sweep", lambda **k: seen.append(work.root()) or real(**k))
    assert new_jobs.sweep_once() == ["99000003"]
    assert seen == [Path(os.environ["RUBRIC_WORK"])] and not poison.exists()


def test_start_sweep_runs_one_sweep_at_once_and_then_every_interval(monkeypatch):
    ticks = []
    monkeypatch.setattr(new_jobs, "sweep_once", lambda: ticks.append(1) or [])
    t = new_jobs.start_sweep(interval_s=0.01)
    assert t.daemon and wait_until(lambda: len(ticks) >= 3)
    new_jobs._sweep_stop.set()
    t.join(5)
    assert not t.is_alive()
    new_jobs._sweep_stop.clear()
