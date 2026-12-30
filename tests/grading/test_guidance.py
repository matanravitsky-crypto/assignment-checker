"""What the team wrote about one assignment on the site reaches the grader, and an assignment without it is graded as before."""
from __future__ import annotations

import json

import pytest

from grading import grade, guidance
from moodle import course_settings, paths
from tests.grading.test_course_rules import course, hw, settings  # noqa: F401 - a fixture

TEXT = "דרך נכונה מספיקה.\nעל סימון לא מורידים."


def _write(a_dir, **g):
    info = a_dir / paths.INFO
    d = json.loads(info.read_text(encoding="utf-8"))
    d["guidance"] = g
    info.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def test_the_words_come_first_and_win(course):
    a = hw(course)
    before = grade.load_context(a, "הנחיה של הריצה").instructions
    _write(a, text=TEXT, level="", by="מתן", at="2026-12-30T23:00:00")
    after = grade.load_context(a, "הנחיה של הריצה").instructions
    assert after == "\n".join([guidance.TITLE, "  דרך נכונה מספיקה.", "  על סימון לא מורידים.", before])
    assert "מתן" not in after


@pytest.mark.parametrize("g", [None, {}, {"text": "  ", "level": ""}, {"text": 5, "level": "soft"}, "text"])
def test_nothing_written_changes_nothing(course, g):
    a = hw(course)
    before, print_before = grade.load_context(a).instructions, grade.context_fingerprint(a)
    info = a / paths.INFO
    d = json.loads(info.read_text(encoding="utf-8"))
    info.write_text(json.dumps({**d, "guidance": g}, ensure_ascii=False), encoding="utf-8")
    assert grade.load_context(a).instructions == before and grade.context_fingerprint(a) == print_before


def test_the_assignments_level_replaces_the_courses(course):
    a = hw(course)
    course_settings.save(course, "נועה", settings(level="strict"))
    assert "מחמירה" in grade.load_context(a).instructions
    _write(a, text="", level="lenient")
    got = grade.load_context(a).instructions
    assert guidance.LEVEL["lenient"] in got and "רמת בדיקה מחמירה" not in got
    _write(a, text="", level="normal")
    got = grade.load_context(a).instructions
    assert guidance.LEVEL["normal"] in got and "רמת בדיקה מחמירה" not in got


def test_no_level_where_only_comments_are_given():
    assert guidance.block({"guidance": {"text": "", "level": "strict"}}, True) == ""
    assert "מחמיר" not in guidance.block({"guidance": {"text": TEXT, "level": "strict"}}, True)


def test_the_fingerprint_changes_with_the_words_and_not_with_who_or_when(course):
    a = hw(course)
    _write(a, text=TEXT, level="", by="מתן", at="2026-12-30T23:00:00")
    first = grade.context_fingerprint(a)
    _write(a, text=TEXT, level="", by="שירה", at="2026-12-31T10:00:00")
    assert grade.context_fingerprint(a) == first
    _write(a, text=TEXT, level="lenient")
    assert grade.context_fingerprint(a) != first
