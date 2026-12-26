"""grade.grade_offline: one work graded exactly as grade_assignment grades it, with nothing written anywhere (item 19)."""
import json

import pytest

from grading import grade
from moodle import claude_code
from tests.fakes import FakeGrader
from tests.grading.conftest import LABELS, NAME


@pytest.fixture(autouse=True)
def no_real_claude(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("בבדיקות משתמשים רק ב-Claude מדומה")
    monkeypatch.setattr(grade, "claude_ask", refuse)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(claude_code, "auth_status", lambda *a, **k: {"logged_in": False, "message": "fake"})


def test_grade_offline_writes_nothing(graded_assignment, fake_ask, tree_hash):
    before = tree_hash(graded_assignment)
    note, pdf = grade.grade_offline(graded_assignment, "0002", grade.load_context(graded_assignment), ask=fake_ask, model="m")
    assert tree_hash(graded_assignment) == before and len(note["points"]) == 2 and pdf.startswith(b"%PDF")


def test_grade_offline_writes_nothing_in_a_fresh_assignment_either(assignment, fake_ask, tree_hash):
    data = assignment.parents[3]                       # the whole data folder: no claim, no grade row, no usage line
    before = tree_hash(data)
    note, pdf = grade.grade_offline(assignment, "0001", grade.load_context(assignment), ask=fake_ask, model="m")
    assert tree_hash(data) == before
    assert not (assignment / "Who grades what").exists() and not (assignment / "Grading notes").exists()
    assert note["grade"] == grade.compute_grade(note["points"], grade.load_context(assignment)) and pdf.startswith(b"%PDF")
    assert len(fake_ask.requests) == 1


def test_grade_offline_gives_what_grade_assignment_gives(graded_assignment, assignment, fake_ask):
    # D2: the same fake Claude through both: the same note (but the time it was written) and the same grade
    for n in ("0001", "0002", "0003"):
        written = grade.read_notes(graded_assignment, n)
        row = grade.read_grades(graded_assignment)[n]
        note, _ = grade.grade_offline(graded_assignment, n, grade.load_context(graded_assignment), ask=fake_ask, model="m")
        got = {k: v for k, v in note.items() if k not in ("graded_at", "grade", "feedback")}
        # rubric_fp (item 21) says which material graded a work of the assignment; grade_offline grades by the context it is
        # given (a draft's), so it writes none and the comparison leaves it out
        assert "rubric_fp" in written and "rubric_fp" not in note, n
        assert got == {k: v for k, v in written.items() if k not in ("graded_at", "rubric_fp")}, n
        assert float(row["grade"]) == note["grade"] and row["feedback"] == note["feedback"], n
        assert row["points"] == ";".join(grade._pts(p) for p in note["points"]), n


def test_grade_offline_takes_the_context_it_is_given(assignment, fake_ask):
    ctx = grade.load_context(assignment)
    ctx.questions[0].points = 40                       # a draft that moves the points (rubric/samples.py) gives its own context
    note, _ = grade.grade_offline(assignment, "0001", ctx, ask=fake_ask, model="m")
    assert note["points"][0] <= 40 and note["grade"] == grade.compute_grade(note["points"], ctx)


def test_grade_offline_scrubs_the_names_of_the_work(assignment, tree_hash):
    talk = FakeGrader(LABELS, say=NAME)                # the work's own page shows its student's name, and Claude repeats it
    note, pdf = grade.grade_offline(assignment, "0002", grade.load_context(assignment), ask=talk, model="m")
    assert NAME in talk(talk.requests[0])              # the fake does say it
    text = json.dumps(note, ensure_ascii=False)
    assert NAME not in text and "Levi" not in text and note["comments"][0]


def test_grade_offline_of_a_number_with_no_file(assignment, fake_ask):
    with pytest.raises(grade.GradingError):
        grade.grade_offline(assignment, "0042", grade.load_context(assignment), ask=fake_ask, model="m")
    assert fake_ask.requests == []


def test_grade_offline_refuses_a_context_with_no_rubric(assignment, fake_ask):
    ctx = grade.load_context(assignment)
    ctx.no_rubric = "במחוון אין ניקוד"
    with pytest.raises(grade.NoRubric):
        grade.grade_offline(assignment, "0001", ctx, ask=fake_ask, model="m")
    assert fake_ask.requests == []


def test_grade_offline_without_an_ask_grades_through_claude(assignment, monkeypatch):
    # the real path: the ask and the zoom pass come from claude_ask, and the note says how it ran
    made = []

    def claude_ask(schema=None, effort=None):
        made.append(schema)
        return FakeGrader(LABELS) if schema is None else (lambda req: json.dumps({"boxes": []}))
    monkeypatch.setattr(grade, "claude_ask", claude_ask)
    monkeypatch.setenv("LOCATE", "off")
    note, _ = grade.grade_offline(assignment, "0001", grade.load_context(assignment), model="m")
    assert note["via"] == "code" and made == [None]                  # LOCATE off: no zoom pass
