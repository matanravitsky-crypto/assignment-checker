"""A rubric of comments only, with no points (Noa, 2026-12-28): in a course of "only comments, no grade" (course_settings mode
"none") it is enough to grade by. Every question gets the same hidden scale and Claude is told its three levels. With no
rubric at all, with the empty template, or in any other course, grading still refuses."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from grading import course_rules, grade
from moodle import course_settings, paths

RUBRIC = "# מחוון הערות\n\nשאלה 1: חסר נימוק למעבר, כותבים \"חסר נימוק\".\n"
TEMPLATE = "# מחוון\n\nטיוטה מתבנית: תבנית ריקה, ממלאים כאן.\n"


def assignment(tmp_path: Path, rubric_md: str | None = None, mode: str = "none", **details) -> Path:
    course = tmp_path / "Calculus 1"
    a = course / "Assignment 7"
    (a / paths.TO_GRADE).mkdir(parents=True)
    info = {"id": "1", "title": "הגשה 7", "questions": [{"sheet": "דף", "numbers": [1, 2]}], **details}
    (a / paths.INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    if rubric_md is not None:
        (a / paths.PEDAGOGY[1]).mkdir()
        (a / paths.PEDAGOGY[1] / "Rubric.md").write_text(rubric_md, encoding="utf-8")
    course_settings.save(course, "דנה", {"moodle": {"mode": mode}})
    return a


def test_a_rubric_with_no_points_is_enough(tmp_path):
    ctx = grade.load_context(assignment(tmp_path, RUBRIC))
    grade.require_rubric(ctx)
    assert ctx.feedback_only and [q.label for q in ctx.questions] == ["דף 1", "דף 2"]
    assert {q.points for q in ctx.questions} == {course_rules.LEVEL_POINTS}
    assert course_rules.LEVELS in ctx.instructions and course_rules.NO_POINTS in ctx.instructions
    assert "חסר נימוק" in ctx.rubric_text
    assert ctx.options["manual_review"] == "unreadable"


def test_known_mistakes_in_the_details_are_a_rubric_too(tmp_path):
    a = assignment(tmp_path, rubric={"questions": [{"label": "שאלה 1", "deductions": ["חסר נימוק"]}]})
    assert grade.load_context(a).no_rubric == ""


@pytest.mark.parametrize("md, why", [(None, "עוד אין מחוון הערות"), (TEMPLATE, "תבנית ריקה")])
def test_with_no_real_rubric_grading_refuses_and_the_questions_keep_no_points(tmp_path, md, why):
    ctx = grade.load_context(assignment(tmp_path, md))
    assert why in ctx.no_rubric and course_rules.LEVELS not in ctx.instructions
    assert not any(q.points for q in ctx.questions)
    with pytest.raises(grade.NoRubric):
        grade.require_rubric(ctx)


def test_the_list_of_questions_is_still_needed(tmp_path):
    assert "רשימת השאלות" in grade.load_context(assignment(tmp_path, RUBRIC, questions=[])).no_rubric


def test_a_course_with_grades_still_needs_points(tmp_path):
    ctx = grade.load_context(assignment(tmp_path, RUBRIC, mode="grade"))
    assert ctx.no_rubric and not ctx.feedback_only and course_rules.LEVELS not in ctx.instructions
