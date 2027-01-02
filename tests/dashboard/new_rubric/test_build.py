"""Starting, following, stopping and resuming a build (item 14)."""
from __future__ import annotations

import json
import threading
from datetime import datetime

import pymupdf
import pytest

from dashboard import new_jobs
from moodle import paths
from rubric import build, draft, samples
from tests.dashboard.new_rubric.helpers import _pdf, act, finished, notes, set_points, state


def _inked(path, pages: int) -> None:
    """A submission the sampler can read (a page of plain text is blank to it): a black block on every page."""
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page(width=595, height=842).draw_rect(pymupdf.Rect(60, 80 + 10 * i, 530, 700), color=(0, 0, 0), fill=(0, 0, 0))
    doc.save(str(path))
    doc.close()


@pytest.fixture
def buildable(root, a_dir):
    """The test assignment with everything a build needs: the sheet, the official solution, the points confirmed, 8 works the
    sampler reads. Claude is the fake of tests/fakes.py, the PDF is not rendered (MiKTeX is hidden by tests/conftest.py)."""
    _pdf(a_dir / "פדגוגי" / "Exercise sheet 1 - Sets.pdf", 2)
    _pdf(a_dir / "Official solution.pdf", 2)
    set_points(a_dir)
    info = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    info["points_confirmed"] = {"by": "מתן", "at": "2026-12-23T09:00:00"}
    (a_dir / paths.INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    for n in range(1, 9):
        _inked(a_dir / paths.TO_GRADE / f"{n:04d}.pdf", 1 + n % 3)
    return a_dir


@pytest.fixture(autouse=True)
def works(monkeypatch):
    """The committee's works after a build, without grading anything: what `samples.run_samples` was asked for (the run itself is
    tests/rubric/test_samples.py). `works.hold` keeps it waiting."""
    class Works(list):
        hold = None
    asked = Works()

    def run_samples(a_dir, job, *, by, **kw):
        asked.append({"draft": (draft.read_state(a_dir) or {}).get("step"), "kind": job.kind, "by": by, "next": samples.pick(a_dir)})
        return {"numbers": asked[-1]["next"]}
    monkeypatch.setattr(samples, "run_samples", run_samples)
    return asked


def build_it(server, **body):
    return act(server, "build", **{"y": 5, "confirm": True, **body})


@pytest.mark.parametrize("body,code", [({"y": 0, "confirm": True}, 400), ({"y": 99, "confirm": True}, 400), ({"y": 5}, 400),
                                       ({"y": 5, "confirm": "yes"}, 400), ({"y": "5", "confirm": True}, 400),
                                       ({"y": True, "confirm": True}, 400), ({}, 400)])
def test_build_request_is_checked(server, buildable, fake_claude, body, code):
    st, got = act(server, "build", **body)
    assert st == code and got["error"]
    assert new_jobs.get(new_jobs.key_of(buildable)) is None and draft.read_state(buildable) is None and fake_claude.calls == []


def test_a_build_asks_for_no_material_and_for_no_number_of_works(server, buildable, fake_claude, works):
    (buildable / "Official solution.pdf").unlink()
    (buildable / "פדגוגי" / "Exercise sheet 1 - Sets.pdf").unlink()
    st, got = act(server, "build", confirm=True)                                    # no y: nobody is asked how many
    assert st == 202 and finished(server, "samples")["error"] == ""
    assert state(server)[1]["draft"]["y"] == build.WORKS and len(works) == 1


def test_with_nothing_at_all_to_build_from_it_is_a_409(server, buildable, fake_claude):
    (buildable / "Official solution.pdf").unlink()
    (buildable / "פדגוגי" / "Exercise sheet 1 - Sets.pdf").unlink()
    for p in (buildable / paths.TO_GRADE).glob("*.pdf"):
        p.unlink()
    st, got = act(server, "build", confirm=True)
    assert st == 409 and got["error"] == build.NOTHING
    assert new_jobs.get(new_jobs.key_of(buildable)) is None and fake_claude.calls == [] and draft.read_state(buildable) is None


def test_a_build_goes_on_to_the_committees_first_works(server, buildable, fake_claude, works):
    st, got = build_it(server)
    assert st == 202 and got["job"]["kind"] == "build" and got["job"]["running"] is True
    job = finished(server, "samples")                                               # the same job, now as a run of works
    assert job["error"] == "" and job["limit"] is False and job["result"]["report"] and len(job["result"]["numbers"]) == 5
    assert works == [{"draft": "samples", "kind": "samples", "by": "מתן", "next": job["result"]["numbers"]}]
    got = state(server)[1]
    assert got["draft"]["step"] == "samples" and got["draft"]["kind"] == "built" and got["draft"]["y"] == 5
    assert got["draft"]["by"] == "מתן" and got["dilemmas"]["open"] >= 1 and got["lock"] is None
    assert (draft.draft_dir(buildable) / paths.RUBRIC_JSON).is_file()
    assert ["findings", "methods", "questions", "rubric"] in fake_claude.calls and ["guesses", "fixes"] in [sorted(c, reverse=True) for c in fake_claude.calls]
    assert threading.get_ident() not in fake_claude.threads and fake_claude.threads    # the roles ran on the job's own thread
    assert (draft.draft_dir(buildable) / paths.RUBRIC_JSON).read_text(encoding="utf-8").count("דף קבוצות 11") >= 1


def test_works_that_fail_after_a_build_leave_the_draft(server, buildable, fake_claude, monkeypatch):
    def run_samples(*a, **k):
        raise samples.grade.GradingError("נגמרה המכסה")
    monkeypatch.setattr(samples, "run_samples", run_samples)
    build_it(server)
    assert "המכסה" in finished(server, "samples")["error"] and state(server)[1]["draft"]["step"] == "samples"


def test_a_second_build_while_one_runs_is_refused(server, buildable, fake_claude):
    fake_claude.hold.clear()
    assert build_it(server)[0] == 202
    st, got = build_it(server)
    assert st == 409 and got["error"] == new_jobs.RUNNING
    running = state(server)[1]["job"]
    assert running["kind"] == "build" and running["running"] is True
    fake_claude.hold.set()
    assert finished(server, "samples")["error"] == ""


def test_a_build_while_another_computer_holds_the_run_is_a_409_with_who_and_since(server, buildable, fake_claude):
    (notes(buildable)).mkdir(parents=True, exist_ok=True)
    (notes(buildable) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    st, got = build_it(server)
    assert st == 409 and got["who"] == "נועה (OTHER-PC-9)" and got["since"]
    assert new_jobs.get(new_jobs.key_of(buildable)) is None and fake_claude.calls == [] and draft.read_state(buildable) is None
    assert act(server, "stop")[1] == {"stopped": False}


def test_a_stopped_build_is_interrupted_and_resumes_from_where_it_stopped(server, buildable, fake_claude):
    fake_claude.hold.clear()
    assert build_it(server)[0] == 202
    assert act(server, "stop") == (200, {"stopped": True})
    fake_claude.hold.set()
    job = finished(server, "build")
    assert "נעצרה" in job["error"] and job["limit"] is False
    got = state(server)[1]
    assert got["draft"]["step"] == "building" and got["draft"]["y"] == 5 and got["lock"] is None
    asked = len(fake_claude.calls)
    st, _ = build_it(server, y=got["draft"]["y"])                                   # "להמשיך מאיפה שנעצר": the draft's own Y
    assert st == 202
    assert finished(server, "samples")["error"] == "" and state(server)[1]["draft"]["step"] == "samples"
    assert len(fake_claude.calls) > asked
    assert act(server, "stop") == (200, {"stopped": False})                         # nothing runs now


def test_a_resume_with_another_y_ends_in_the_job_error_and_keeps_the_draft(server, buildable, fake_claude):
    fake_claude.hold.clear()
    assert build_it(server)[0] == 202
    act(server, "stop")
    fake_claude.hold.set()
    finished(server, "build")
    assert build_it(server, y=6)[0] == 202
    job = finished(server, "build")
    assert "5" in job["error"] and state(server)[1]["draft"]["step"] == "building"


def test_the_quota_running_out_is_the_jobs_limit_and_the_draft_waits_to_resume(server, buildable, fake_claude):
    from grading.claude_jobs import RoleFailed
    fake_claude.fail = RoleFailed("נגמרה המכסה של Claude", limit=True)
    assert build_it(server)[0] == 202
    job = finished(server, "build")
    assert job["limit"] is True and "המכסה" in job["error"]
    assert state(server)[1]["draft"]["step"] == "building" and state(server)[1]["lock"] is None
    fake_claude.fail = None
    assert act(server, "build", confirm=True)[0] == 202 and finished(server, "samples")["error"] == ""


def test_the_self_update_waits_for_a_rubric_job(monkeypatch):
    from dashboard import web_server
    monkeypatch.setattr(web_server.actions, "running_jobs", lambda: [])
    monkeypatch.setattr(web_server.scheduler, "in_night_window", lambda: False)
    go, started = threading.Event(), threading.Event()

    def work(job):
        started.set()
        go.wait(10)
        return {"report": []}
    assert web_server._busy_jobs() == []
    job = new_jobs.start("build", "2026-2027/A/Linear Algebra/Assignment 0", work)
    assert started.wait(10)
    assert web_server._busy_jobs() == ["rubric build"]
    go.set()
    for _ in range(500):
        if not job.running:
            break
        threading.Event().wait(0.01)
    assert not job.running and web_server._busy_jobs() == []
