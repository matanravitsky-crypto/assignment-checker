"""✗ beside the wrong line and ✓ beside the right answer of one part, in a course of comments only; notes on the page
while it has room; several notes of one part in one line (Noa, 2026-12-29). Made-up work."""
import json

import pymupdf
import pytest

from grading import grade, locate, summary

LINES = [("1a)", 80), ("= lim (x-1)", 130), ("= 1 + 1 = 2", 180), ("1b)", 300), ("f(x) = 7", 350)]


def work() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    for text, y in LINES:
        page.insert_text((100, y), text, fontsize=16)
    return doc.tobytes()


def box(k: int) -> dict:
    y = LINES[k][1]
    return {"page": 1, "x0": 155, "y0": (y - 16) / 0.792, "x1": 340, "y1": (y + 6) / 0.792}


def ctx(only: bool = True) -> grade.Context:
    return grade.Context("הגשה 7", "קורס", [grade.Question("1א", 10), grade.Question("1ב", 10)], feedback_only=only)


def answer(points=(5, 10), right=True) -> str:
    return json.dumps({
        "questions": [{"label": lab, "points": p, "comment": "הערה", "mistakes": [], "unsure": False, **box(k), "first": "",
                       "submitted": True, "points_low": p, "points_high": p} for lab, p, k in zip(("1א", "1ב"), points, (0, 3))],
        "feedback": "טוב", "typed": False, "needs_review": False, "review_reason": "", "review_kind": "",
        "annotations": [{**box(1), "text": "שגוי: צריך x+1", "part": "1א", "deduct": 10 - points[0]}],
        "right_lines": [{**box(2), "part": "1א", "text": "=1+1=2"}] if right else []})


def badges(monkeypatch, g, c) -> list[tuple[str, float]]:
    """(kind, height on the page) of every sign of the final drawing."""
    seen, real, start = [], grade._badge, grade._place_checks

    def fresh(*a, **k):
        seen.clear()
        return start(*a, **k)
    monkeypatch.setattr(grade, "_place_checks", fresh)
    monkeypatch.setattr(grade, "_badge", lambda page, x, y, d, kind, *a, **k: (seen.append((kind, y + d / 2)), real(page, x, y, d, kind, *a, **k))[1])
    grade.mark_pdf(work(), g, c)
    return seen


def test_the_wrong_line_gets_a_cross_and_the_right_answer_a_check(monkeypatch):
    got = badges(monkeypatch, grade.parse_answer(answer(), ctx(), 1), ctx())
    assert [k for k, _ in got] == ["half", "check", "cross", "check"]      # the two parts' own signs, then the lines'
    assert abs(got[2][1] - 125) < 12 and abs(got[3][1] - 175) < 12


@pytest.mark.parametrize("points", [(0, 10), (10, 10)])
def test_a_part_with_one_sign_for_all_of_it_gets_no_more(monkeypatch, points):
    assert len(badges(monkeypatch, grade.parse_answer(answer(points), ctx(), 1), ctx())) == 2


def test_a_missing_step_is_not_a_wrong_line(monkeypatch):
    g = grade.parse_answer(answer(right=False), ctx(), 1)
    g.marks[0].text = "חסר נימוק"
    assert len(badges(monkeypatch, g, ctx())) == 2


def test_a_course_with_grades_is_as_before(monkeypatch):
    c = ctx(only=False)
    g = grade.parse_answer(answer(), c, 1)
    assert g.right_lines == [] and "right_lines" not in grade.graded_notes(g, "m")
    assert len(badges(monkeypatch, g, c)) == 2


def test_the_right_lines_are_zoomed_kept_in_the_notes_and_keep_their_part(monkeypatch):
    g = grade.parse_answer(answer(), ctx(), 1)

    def moved(pdf, marks, places, firsts, ask, make):
        assert [m.text for m in marks] == ["שגוי: צריך x+1", "נכון: =1+1=2"]
        return [make(m.page, m.x0 + 1, m.y0, m.x1, m.y1, m.text) for m in marks], places
    monkeypatch.setattr(locate, "relocate_all", moved)
    grade.zoom_marks(b"", g, None)
    assert len(g.marks) == 1 and g.right_lines[0].x0 == 156 and g.right_lines[0].part == "1א"
    note = grade.graded_notes(g, "m")["right_lines"]
    assert note == [{"page": 1, "x0": 156, "y0": note[0]["y0"], "x1": 340, "y1": note[0]["y1"], "part": "1א"}]


def test_a_note_stays_on_the_page_when_it_has_room_though_the_page_got_a_margin(monkeypatch):
    monkeypatch.setattr(grade, "_crowded", lambda *a: {1})
    g = grade.parse_answer(answer(), ctx(), 1)
    grade.mark_pdf(work(), g, ctx())
    assert g.margins and g.marks[0].note[2] <= 1000 / (1 + grade.MARGIN)


def test_several_notes_of_a_part_are_joined_with_no_period_before_the_semicolon():
    assert summary._joined(["חסר נימוק.", "כדאי לציין יחידות.", "חסר נימוק."]) == "חסר נימוק; כדאי לציין יחידות."
    assert summary._joined(["אחת"]) == "אחת"
