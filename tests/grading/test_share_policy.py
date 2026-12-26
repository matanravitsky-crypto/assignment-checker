"""The course's Moodle-grade mode "share" reaches grading as the assignment policy (load_context -> Context.policy),
from the folder's frozen copy first (a skill package), else from its course. No settings or another mode: as before."""
import json

import pytest

from grading import course_rules, grade
from moodle import course_settings, paths

SUBMISSION = {"basis": "submission"}


@pytest.fixture
def hw(tmp_path):
    a = tmp_path / "Linear Algebra" / "Assignment 1 - Vectors"
    a.mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({"id": "1", "title": "t", "rubric": {"questions": [
        {"label": "שאלה 1", "points": 50}, {"label": "שאלה 2", "points": 50}]}}, ensure_ascii=False), encoding="utf-8")
    return a


def test_no_settings_and_other_modes_have_no_policy(hw):
    assert grade.load_context(hw).policy is None
    for mode in ("grade", "fixed", "table"):
        course_settings.save(hw.parent, "dana", {"moodle": {"mode": mode, "fixed": 80}})
        assert grade.load_context(hw).policy is None


def test_share_in_the_course_is_the_submission_policy(hw):
    course_settings.save(hw.parent, "dana", {"moodle": {"mode": "share"}})
    assert grade.load_context(hw).policy == SUBMISSION


def test_the_frozen_copy_decides_in_a_package(hw):
    course_settings.save(hw.parent, "dana", {"moodle": {"mode": "share"}})
    (hw / course_rules.FROZEN).write_text(json.dumps(course_settings.DEFAULT), encoding="utf-8")
    assert grade.load_context(hw).policy is None
    (hw / course_rules.FROZEN).write_text(json.dumps({**course_settings.DEFAULT, "moodle": {
        "mode": "share", "fixed": None, "table": []}}), encoding="utf-8")
    assert grade.load_context(hw).policy == SUBMISSION


def test_an_assignment_policy_of_its_own_wins(hw):
    d = json.loads((hw / paths.INFO).read_text(encoding="utf-8"))
    (hw / paths.INFO).write_text(json.dumps({**d, "moodle_grade": {"basis": "submission", "per_question": "any"}}),
                                 encoding="utf-8")
    course_settings.save(hw.parent, "dana", {"moodle": {"mode": "share"}})
    assert grade.load_context(hw).policy == {"basis": "submission", "per_question": "any"}
