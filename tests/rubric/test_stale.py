"""rubric/stale.py: which unapproved graded works were graded with an older material (item 21). Reads only."""
from __future__ import annotations

import json

import pytest

from grading import grade
from moodle import claims, grades, paths
from rubric import stale


@pytest.fixture(autouse=True)
def _me(monkeypatch):
    monkeypatch.setenv("GRADER_NAME", "בודקת")


def put(a, n, fp="", approved=False):
    """One graded work as grading leaves it: a notes file (with `rubric_fp` when given) and a grade row."""
    note = {"points": [50.0, 50.0], "comments": ["", ""], "mistakes": [[], []], "unsure": [False, False], "marks": []}
    grade.write_notes(a, n, {**note, **({"rubric_fp": fp} if fp else {})})
    grades.update_own(a, n, {"grade": "100", "feedback": "f", "graded_by": "בודקת", "graded_at": "2026-12-20T10:00:00",
                             "approved": "בודקת 2026-12-21 10:00" if approved else ""}, who="בודקת")


@pytest.fixture
def six(assignment):
    """6 graded: 0001-0002 approved, 0003 old (mine), 0004 old (taken by another), 0005 without a fingerprint (free), 0006 current."""
    now = grade.context_fingerprint(assignment)
    put(assignment, "0001", "aaaaaaaaaaaaaaaa", approved=True)
    put(assignment, "0002", "", approved=True)
    put(assignment, "0003", "aaaaaaaaaaaaaaaa")
    put(assignment, "0004", "aaaaaaaaaaaaaaaa")
    put(assignment, "0005")
    put(assignment, "0006", now)
    claims.take(assignment, ["0003"], "בודקת")
    claims.take(assignment, ["0004"], "יוסי")
    return assignment


def test_stale_works(six):
    s = stale.stale_works(six)
    assert s["fingerprint"] == grade.context_fingerprint(six)
    assert s["older"] == ["0003", "0004"] and s["unknown"] == ["0005"] and s["approved"] == 2
    assert s["others"] == {"יוסי": 1}
    assert s["mine"] == ["0003"] and s["free"] == ["0005"]


def test_an_approved_work_is_never_offered(six):
    s = stale.stale_works(six)
    assert not {"0001", "0002"} & (set(s["older"]) | set(s["unknown"]) | set(s["mine"]) | set(s["free"]))


def test_nothing_is_stale_when_every_note_is_current(assignment):
    now = grade.context_fingerprint(assignment)
    put(assignment, "0001", now)
    put(assignment, "0002", now, approved=True)
    s = stale.stale_works(assignment)
    assert (s["older"], s["unknown"], s["mine"], s["free"], s["others"], s["approved"]) == ([], [], [], [], {}, 1)


def test_the_rubric_changing_makes_every_unapproved_work_older(assignment):
    put(assignment, "0001", grade.context_fingerprint(assignment))
    ped = assignment / paths.PEDAGOGY[1]
    ped.mkdir(parents=True, exist_ok=True)
    (ped / "Rubric.md").write_text("# מחוון חדש\n", encoding="utf-8")
    assert stale.stale_works(assignment)["older"] == ["0001"]


def test_a_graded_work_with_a_broken_notes_file_is_unknown(assignment):
    put(assignment, "0001", grade.context_fingerprint(assignment))
    grade.notes_path(assignment, "0001").write_text("{not json", encoding="utf-8")
    assert stale.stale_works(assignment)["unknown"] == ["0001"]


def test_a_work_with_no_grade_row_is_not_graded_so_not_listed(assignment):
    grade.write_notes(assignment, "0001", {"rubric_fp": "aaaaaaaaaaaaaaaa"})
    s = stale.stale_works(assignment)
    assert s["older"] == [] and s["unknown"] == []


def test_stale_works_writes_nothing_and_runs_no_claude(six, monkeypatch):
    import hashlib
    from pathlib import Path

    def tree(folder: Path) -> str:
        h = hashlib.sha256()
        for p in sorted(folder.rglob("*")):
            if p.is_file():
                h.update(p.relative_to(folder).as_posix().encode() + p.read_bytes())
        return h.hexdigest()

    monkeypatch.setattr(grade, "claude_ask", lambda *a, **k: pytest.fail("Claude was called"))
    before = tree(six.parents[3])
    stale.stale_works(six)
    assert tree(six.parents[3]) == before


def test_the_answer_is_json_and_holds_numbers_and_team_names_only(six):
    json.dumps(stale.stale_works(six))
    text = json.dumps(stale.stale_works(six), ensure_ascii=False)
    assert "Dana" not in text and "Noa" not in text
