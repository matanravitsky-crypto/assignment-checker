"""grades.to_moodle and grades.course_policy under the course's Moodle-grade setting (moodle/course_settings.py)."""
import json

import pytest

from moodle import course_settings as cs
from moodle import grades, paths

SUBMISSION = {"basis": "submission"}


def make(tmp_path, details=None, rows=None, settings=None, raw_settings=None):
    course = tmp_path / "course"
    a = course / "Assignment 1"
    a.mkdir(parents=True)
    if details is not None:
        (a / paths.INFO).write_text(json.dumps(details), encoding="utf-8")
    rows = rows if rows is not None else {"0001": "0", "0002": "55", "0003": "60", "0004": "88.5", "0005": "100"}
    grades.write_file(a / paths.GRADES, {n: {"number": n, "grade": g, "course_grade": "40"} for n, g in rows.items()})
    if settings is not None:
        cs.save(course, "dana", settings)
    if raw_settings is not None:
        d = course / paths.COURSE_SETTINGS
        d.mkdir(parents=True, exist_ok=True)
        (d / "x.json").write_text(raw_settings, encoding="utf-8")
    return a


def sent(a):
    return {n: r["grade"] for n, r in grades.to_moodle(a, grades.read(a)).items()}


def test_to_moodle_unchanged_without_settings(tmp_path):
    a = make(tmp_path, {})
    rows = grades.read(a)
    assert grades.to_moodle(a, rows) is rows               # the very same object, as today
    assert sent(a) == {"0001": "0", "0002": "55", "0003": "60", "0004": "88.5", "0005": "100"}


@pytest.mark.parametrize("settings, raw", [
    ({"moodle": {"mode": "grade"}}, None),
    (None, "not json at all {"),
    (None, json.dumps({"moodle": {"mode": "weird", "fixed": 10}, "at": "2026-12-21T10:00:00+02:00"})),
    (None, json.dumps({"moodle": {"mode": "fixed", "fixed": "ninety"}, "at": "2026-12-21T10:00:00+02:00"})),
    (None, json.dumps({"moodle": {"mode": "fixed"}, "at": "2026-12-21T10:00:00+02:00"})),
    (None, json.dumps({"moodle": "table", "at": "2026-12-21T10:00:00+02:00"})),
])
def test_grade_mode_or_a_broken_file_changes_nothing(tmp_path, settings, raw):
    a = make(tmp_path, {}, settings=settings, raw_settings=raw)
    rows = grades.read(a)
    assert grades.to_moodle(a, rows) is rows
    assert grades.course_policy({}, cs.read(a.parent)) is None


def test_to_moodle_fixed_and_table(tmp_path):
    a = make(tmp_path, {}, settings={"moodle": {"mode": "fixed", "fixed": 90}})
    assert sent(a) == {"0001": "0", "0002": "90", "0003": "90", "0004": "90", "0005": "90"}
    a = make(tmp_path / "t", {}, settings={"moodle": {"mode": "table", "table": [
        {"from": 0, "to": 40}, {"from": 60, "to": 75.5}, {"from": 100, "to": 100}]}})
    # the same writing as the other grades: a whole number without ".0", a fraction as it is
    assert sent(a) == {"0001": "40", "0002": "40", "0003": "75.5", "0004": "75.5", "0005": "100"}


def test_to_moodle_leaves_ungraded_and_unreadable_rows_alone(tmp_path):
    a = make(tmp_path, {}, rows={"0001": "", "0002": "abc", "0003": "70"},
             settings={"moodle": {"mode": "fixed", "fixed": 90}})
    assert sent(a) == {"0001": "", "0002": "abc", "0003": "90"}


def test_the_grades_files_keep_the_rubrics_grade(tmp_path):
    a = make(tmp_path, {}, settings={"moodle": {"mode": "fixed", "fixed": 90}})
    sent(a)
    assert grades.read(a)["0002"]["grade"] == "55"


def test_an_assignment_policy_wins_over_the_course(tmp_path):
    a = make(tmp_path, {"moodle_grade": SUBMISSION}, settings={"moodle": {"mode": "fixed", "fixed": 90}})
    assert sent(a) == {"0001": "40", "0002": "40", "0003": "40", "0004": "40", "0005": "40"}   # course_grade, not 90
    b = make(tmp_path / "b", {"moodle_grade": {"basis": "submission", "per_question": "any"}},
             settings={"moodle": {"mode": "table", "table": [{"from": 0, "to": 10}]}})
    assert sent(b)["0002"] == "40"
    assert grades.course_policy({"moodle_grade": {"basis": "submission", "per_question": "any"}}, cs.read(b.parent)) == \
        {"basis": "submission", "per_question": "any"}


def test_an_assignment_with_a_moodle_grade_of_its_own_is_not_converted(tmp_path):
    a = make(tmp_path, {"moodle_grade": {"basis": "rubric"}}, settings={"moodle": {"mode": "fixed", "fixed": 90}})
    assert sent(a)["0002"] == "55"


def test_share_is_the_submission_policy(tmp_path):
    a = make(tmp_path, {}, settings={"moodle": {"mode": "share"}})
    assert grades.course_policy({}, cs.read(a.parent)) == grades.course_policy({"moodle_grade": SUBMISSION}) == SUBMISSION
    assert grades.course_policy(None, cs.read(a.parent)) == SUBMISSION
    # to_moodle then gives the row's course_grade (40 in these rows), never the rubric's grade
    assert sent(a) == {"0001": "40", "0002": "40", "0003": "40", "0004": "40", "0005": "40"}


def test_course_policy_without_a_course_is_as_today():
    assert grades.course_policy({}) is None and grades.course_policy(None) is None
    assert grades.course_policy({"moodle_grade": SUBMISSION}) == SUBMISSION


def test_course_policy_reads_a_settings_dict_and_tolerates_a_bad_one():
    assert grades.course_policy({}, {"moodle": {"mode": "share"}}) == SUBMISSION
    for bad in (None, {}, {"moodle": "share"}, {"moodle": {"mode": "fixed"}}, "share", []):
        assert grades.course_policy({}, bad) is None


def test_to_moodle_finds_the_course_from_a_relative_path(tmp_path, monkeypatch):
    a = make(tmp_path, {}, settings={"moodle": {"mode": "fixed", "fixed": 90}})
    monkeypatch.chdir(a)
    out = grades.to_moodle(__import__("pathlib").Path("."), grades.read(__import__("pathlib").Path(".")))
    assert out["0002"]["grade"] == "90"
