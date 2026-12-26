"""The background jobs of the rubric engine in the new interface: one registry, one job per assignment.

A job is a `grading.claude_jobs.Job` that runs `fn(job)` in a thread of its own (`claude_jobs.start`); the screen reads
its `view()`. The key of a job is the assignment (`key_of`: `<year>/<semester>/<course>/<assignment>`), and a key whose job
is running refuses another (`Running`): `start` makes a NEW `Job` every time and never reuses an old one, so a `stop` flag
left on a finished job can not carry over to the next one.

**A job function writes to the draft from its own thread.** The draft's hold (rubric/draft.py `holding`, `writing`) is
per thread: the thread that takes the lock is the one that writes under it, so the job function takes `draft.holding(a_dir)`
itself, in its own thread, and every write goes through it. The request handler that starts the job never holds it.

What runs here keeps the computer's self-update waiting (`web_server._busy_jobs`: `running_jobs`), and the local work
folder of its assignment is not swept away under it (`active_ids`, `sweep_once`, `start_sweep`).
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from grading.claude_jobs import Job, start as _run
from moodle import paths
from rubric import work

SWEEP_EVERY_S = 6 * 3600
RUNNING = "ריצה של המחוון הזה כבר רצה כאן. אפשר לעצור אותה, או לחכות שתסתיים"

_lock = threading.Lock()
_jobs: dict[str, Job] = {}
_ids: dict[str, str | None] = {}           # key -> the Moodle id of the assignment (for the work folder's sweep)
_sweep_stop = threading.Event()


class Running(Exception):
    """A job of this assignment is running now."""

    def __init__(self, key: str):
        super().__init__(RUNNING)
        self.key = key


def key_of(a_dir: Path) -> str:
    return paths.course_id_of(a_dir) + "/" + Path(a_dir).name


def start(kind: str, key: str, fn: Callable[[Job], dict | None], moodle_id: str | None = None) -> Job:
    """Runs `fn(job)` in the background as a new Job of `kind` under `key`. `Running` when that key's job runs.
    `moodle_id`: the assignment's, so the sweep of the work folder leaves its pages while this job runs."""
    with _lock:
        old = _jobs.get(key)
        if old is not None and old.running:
            raise Running(key)
        job = Job(kind, key)
        job.running = True                  # before the lock is let go, so a second start sees it
        _jobs[key], _ids[key] = job, moodle_id
    _run(job, fn)
    return job


def get(key: str) -> Job | None:
    with _lock:
        return _jobs.get(key)


def stop(key: str) -> bool:
    """Asks the running job of `key` to stop (its `stop` event); False when none runs."""
    job = get(key)
    if job is None or not job.running:
        return False
    job.stop.set()
    return True


def running_jobs() -> list[str]:
    """What runs now, for the self-update's "busy" list: one "rubric <kind>" per running job."""
    with _lock:
        return [f"rubric {job.kind}" for job in _jobs.values() if job.running]


def active_ids() -> frozenset[str]:
    """The Moodle ids of the assignments whose job runs now."""
    with _lock:
        return frozenset(i for key, i in _ids.items() if i and _jobs[key].running)


def sweep_once() -> list[str]:
    """One sweep of the local work folder (rubric/work.py: pages of an assignment nobody touched for 14 days), never
    under a running job. The folder is `work.root()`: RUBRIC_WORK when it is set, else `~/.rubric-work-site`
    (the site's own: never the rubric-builder skill's `~/.rubric-work`)."""
    return work.sweep(active=active_ids())


def start_sweep(interval_s: float = SWEEP_EVERY_S) -> threading.Thread:
    """A thread that sweeps at its start and then every `interval_s`; a failed sweep is printed and tried again later."""
    _sweep_stop.clear()

    def loop() -> None:
        while True:
            try:
                sweep_once()
            except Exception as e:           # the sweep is housekeeping: it never stops the server
                print(f"ניקוי תיקיית העבודה של המחוון נכשל: {e}")
            if _sweep_stop.wait(interval_s):
                return

    thread = threading.Thread(target=loop, name="rubric-sweep", daemon=True)
    thread.start()
    return thread
