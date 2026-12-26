"""Five sample works graded by the draft (item 19)."""
from __future__ import annotations

import json
import threading
from urllib.parse import quote

import pytest

from dashboard import new_jobs
from rubric import draft
from tests.dashboard.helpers import COURSE, HDR, HW, call
from tests.dashboard.new_rubric.helpers import LABELS5, act, finished, rubric_of, set_points, state


@pytest.fixture
def grader(monkeypatch):
    """grading's Claude is the fake of tests/fakes.py (FakeGrader for the five labels at 20): a sample run asks it through
    claude_ask, as a real one asks Claude Code. No zoom pass (LOCATE off)."""
    from grading import grade
    from tests.fakes import FakeGrader
    fake = FakeGrader(LABELS5, points=20)
    monkeypatch.setattr(grade, "claude_ask", lambda schema=None, effort=None: fake)
    monkeypatch.setenv("LOCATE", "off")
    return fake


def samples_of(server):
    return call(server, "GET", f"/api/new/rubric/samples?course={quote(COURSE)}&assignment={quote(HW)}", headers=HDR)


def test_samples_start_only_after_a_yes(server, a_dir, hw_draft, grader):
    for body in ({}, {"confirm": "yes"}, {"confirm": True, "numbers": "0001"}, {"confirm": True, "numbers": ["0042"]},
                 {"confirm": True, "numbers": []}, {"confirm": True, "numbers": ["0001"] * 6}):   # more than samples.N: refused
        st, got = act(server, "samples", **body)
        assert st == 400 and got["error"], body
    assert new_jobs.get(new_jobs.key_of(a_dir)) is None and grader.requests == []
    assert "כן" in act(server, "samples")[1]["error"]


def test_samples_run_as_a_job_and_write_nothing_to_the_shared_folder(server, root, a_dir, hw_draft, grader):
    before = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    got = state(server)[1]["samples"]
    assert got["count"] == 0 and got["next"] == ["0001", "0002", "0003"] and got["cost"]
    st, answer = act(server, "samples", confirm=True)
    assert st == 202 and answer["job"]["kind"] == "samples"
    job = finished(server, "samples")
    assert job["error"] == "" and job["result"]["numbers"] == ["0001", "0002", "0003"]
    assert len(grader.requests) == 3 and all("--- Rubric.md ---" in grader.system(i) for i in range(3))
    after = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert after == before                                                         # no grade, no note, no claim, no lock
    st, got = samples_of(server)
    assert st == 200 and got["count"] == 3 and [r["number"] for r in got["results"]] == ["0001", "0002", "0003"]
    one = got["results"][0]
    assert set(one) >= {"number", "grade", "points", "comments", "marks", "unsure", "questions"} and len(one["points"]) == 5
    text = json.dumps(got, ensure_ascii=False)
    from tests.dashboard.helpers import NAMES
    assert not any(name in text for name in NAMES.values()) and "1001" not in text   # numbers only, never a name or an id
    assert state(server)[1]["samples"]["count"] == 3


def test_samples_of_the_numbers_chosen(server, a_dir, hw_draft, grader):
    assert act(server, "samples", confirm=True, numbers=["0002"])[0] == 202
    assert finished(server, "samples")["result"]["numbers"] == ["0002"]
    assert [r["number"] for r in samples_of(server)[1]["results"]] == ["0002"]


def test_samples_need_a_draft_and_wait_for_a_job(server, a_dir, render, grader):
    st, got = act(server, "samples", confirm=True)
    assert st == 400 and got["error"] and grader.requests == []                   # no draft to grade by
    set_points(a_dir)
    r = rubric_of()
    sha = draft.save_rubric(a_dir, r)
    render(r, draft.draft_dir(a_dir))
    draft.write_state(a_dir, kind="built", step="samples", by="מתן", opened_at="2026-12-23T09:00:00", rendered_from=sha)
    hold = threading.Event()
    new_jobs.start("round", new_jobs.key_of(a_dir), lambda job: hold.wait(20))
    try:
        st, got = act(server, "samples", confirm=True)
        assert st == 409 and got["error"]
    finally:
        hold.set()
