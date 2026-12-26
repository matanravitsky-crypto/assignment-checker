"""grades.to_moodle and grades.course_policy under the course's Moodle-grade setting (moodle/course_settings.py)."""
import json
from pathlib import Path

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
    out = grades.to_moodle(Path("."), grades.read(Path(".")))
    assert out["0002"]["grade"] == "90"


@pytest.mark.parametrize("settings, expect", [
    ({"moodle": {"mode": "fixed", "fixed": 90}}, "90"),
    ({"moodle": {"mode": "table", "table": [{"from": 0, "to": 80}]}}, "80"),
])
def test_out_of_range_grades_are_not_converted(tmp_path, settings, expect):
    a = make(tmp_path, {}, rows={"0001": "150", "0002": "-5", "0003": "70", "0004": "100.5"}, settings=settings)
    assert sent(a) == {"0001": "150", "0002": "-5", "0003": expect, "0004": "100.5"}
    # a smaller max_grade of the assignment is the limit
    b = make(tmp_path / "b", {"max_grade": 50}, rows={"0001": "60", "0002": "40"}, settings=settings)
    assert sent(b) == {"0001": "60", "0002": expect}


def test_the_table_still_holds_back_an_out_of_range_grade_under_fixed(tmp_path):
    from moodle import moodle_table
    a = make(tmp_path, {}, rows={"0001": "150", "0002": "70"}, settings={"moodle": {"mode": "fixed", "fixed": 90}})
    (a / paths.KEY).write_text("number,participant_id,original_folder\n0001,11,a_11_assignsubmission_file\n0002,12,b_12_assignsubmission_file\n",
                               encoding="utf-8")
    rows, left = moodle_table.compute(a)
    assert [(r["number"], r["grade"]) for r in rows] == [("0002", "90")]
    assert left == {"invalid_grade": ["0001"]}


def test_a_row_graded_before_the_course_moved_to_share_has_its_own_reason(tmp_path):
    from moodle import moodle_table
    a = make(tmp_path, {}, settings={"moodle": {"mode": "share"}})
    r = grades.read(a)
    grades.write_file(a / paths.GRADES, {**r, "0002": {**r["0002"], "course_grade": ""}, "0003": {**r["0003"], "course_grade": "abc"}})
    (a / paths.KEY).write_text("number,participant_id,original_folder\n" + "".join(
        f"000{i},1{i},s_1{i}_assignsubmission_file\n" for i in range(1, 6)), encoding="utf-8")
    rows, left = moodle_table.compute(a)
    assert left == {"before_share": ["0002"], "invalid_grade": ["0003"]}
    assert {r["number"] for r in rows} == {"0001", "0004", "0005"}


def test_an_assignment_policy_of_its_own_keeps_invalid_grade_for_a_missing_course_grade(tmp_path):
    from moodle import moodle_table
    a = make(tmp_path, {"moodle_grade": SUBMISSION}, rows={"0002": "55"}, settings={"moodle": {"mode": "share"}})
    r = grades.read(a)
    grades.write_file(a / paths.GRADES, {**r, "0002": {**r["0002"], "course_grade": ""}})
    (a / paths.KEY).write_text("number,participant_id,original_folder\n0002,12,b_12_assignsubmission_file\n", encoding="utf-8")
    assert moodle_table.compute(a)[1] == {"invalid_grade": ["0002"]}


# ---- "none": only comments, no grade (Task 6c) ----
NONE = {"moodle": {"mode": "none"}}


def test_none_sends_no_grade_for_any_row(tmp_path):
    a = make(tmp_path, {}, rows={"0001": "0", "0002": "55", "0003": "100", "0004": "", "0005": "abc"}, settings=NONE)
    assert sent(a) == {"0001": "", "0002": "", "0003": "", "0004": "", "0005": ""}
    assert grades.read(a)["0002"]["grade"] == "55"          # the grades files keep the rubric's grade
    assert grades.course_policy({}, cs.read(a.parent)) is None
    assert grades.feedback_only({}, cs.read(a.parent)) is True and grades.course_feedback_only(a) is True


def test_none_gives_way_to_an_assignment_moodle_grade_of_its_own(tmp_path):
    a = make(tmp_path, {"moodle_grade": SUBMISSION}, settings=NONE)
    assert sent(a) == {"0001": "40", "0002": "40", "0003": "40", "0004": "40", "0005": "40"}
    b = make(tmp_path / "b", {"moodle_grade": {"basis": "rubric"}}, settings=NONE)
    assert sent(b)["0002"] == "55"
    assert grades.feedback_only({"moodle_grade": {"basis": "rubric"}}, cs.read(b.parent)) is False
    assert grades.course_feedback_only(a) is False and grades.course_feedback_only(b) is False


def test_feedback_only_is_false_for_every_other_mode_and_for_no_settings(tmp_path):
    for mode in ({"mode": "grade"}, {"mode": "fixed", "fixed": 90}, {"mode": "share"},
                 {"mode": "table", "table": [{"from": 0, "to": 50}]}):
        assert grades.feedback_only({}, {"moodle": mode}) is False
    assert grades.feedback_only({}, None) is False and grades.feedback_only(None, {}) is False
    assert grades.course_feedback_only(make(tmp_path, {})) is False


def test_back_from_none_to_grade_sends_exactly_what_no_settings_sends(tmp_path):
    plain = make(tmp_path / "plain", {})
    a = make(tmp_path / "a", {}, settings=NONE)
    cs.save(a.parent, "dana", {"moodle": {"mode": "grade"}})
    rows = grades.read(a)
    assert grades.to_moodle(a, rows) is rows and sent(a) == sent(plain)


def test_the_table_leaves_out_every_row_of_a_none_course_and_reports_none_of_them(tmp_path):
    from moodle import moodle_table
    a = make(tmp_path, {}, settings=NONE)
    (a / paths.KEY).write_text("number,participant_id,original_folder\n" + "".join(
        f"000{i},1{i},s_1{i}_assignsubmission_file\n" for i in range(1, 6)), encoding="utf-8")
    assert moodle_table.compute(a) == ([], {})   # nothing is an error: the course gives no grade
    # the same rows in mode grade: all five go
    cs.save(a.parent, "dana", {"moodle": {"mode": "grade"}})
    assert [r["number"] for r in moodle_table.compute(a)[0]] == ["0001", "0002", "0003", "0004", "0005"]
