"""The course's settings (moodle/course_settings.py): one file per person, the newest one wins."""
import copy
import json

import pytest

from moodle import course_settings as cs
from moodle import paths


def test_nothing_saved_reads_the_default(tmp_path):
    got = cs.read(tmp_path)
    assert got == {**cs.DEFAULT, "at": None, "by": None}
    got["ignore"]["calc"] = True  # a caller changing the result must not change the default
    assert cs.DEFAULT["ignore"]["calc"] is False


def test_the_newest_writer_wins(tmp_path):
    cs.save(tmp_path, "dana", {**cs.DEFAULT, "level": "strict"})
    got = cs.save(tmp_path, "ori", {"level": "lenient"})  # keys left out are filled from the default
    assert got["level"] == "lenient" and got["by"] == "ori" and got["ignore"] == {"calc": False, "copy": False}
    assert cs.read(tmp_path)["level"] == "lenient"
    assert sorted(p.name for p in (tmp_path / paths.COURSE_SETTINGS).iterdir()) == ["dana.json", "ori.json"]


def test_nested_values_are_merged_key_by_key(tmp_path):
    d = tmp_path / paths.COURSE_SETTINGS
    d.mkdir()
    (d / "a.json").write_text(json.dumps({"ignore": {"calc": True}, "at": "2026-12-21T10:00:00+02:00", "by": "a"}),
                              encoding="utf-8")
    got = cs.read(tmp_path)
    assert got["ignore"] == {"calc": True, "copy": False} and got["moodle"] == cs.DEFAULT["moodle"]


def test_a_broken_newest_file_is_skipped(tmp_path):
    cs.save(tmp_path, "dana", {"level": "strict"})
    (tmp_path / paths.COURSE_SETTINGS / "ori.json").write_text("{nope", encoding="utf-8")
    assert cs.read(tmp_path)["level"] == "strict"


@pytest.mark.parametrize("bad", [
    {"level": "harsh"}, {"moodle": {"mode": "fax"}}, {"nope": 1}, {"ignore": {"calc": "yes"}},
    {"ignore": {"x": True}}, {"moodle": {"fixed": 101}}, {"moodle": {"fixed": True}}, {"free": {"text": "x" * 5001}},
    {"learned": [{"text": "x" * 501, "at": "t", "by": "d"}]}, {"learned": [{"text": "x", "at": "t"}]},
    {"learned": [{"text": "x", "at": "t", "by": "d"}] * 201}, "level", {"learned": "x"},
])
def test_a_bad_value_is_refused_in_hebrew(tmp_path, bad):
    before = copy.deepcopy(bad)
    with pytest.raises(ValueError) as e:
        cs.save(tmp_path, "dana", bad)
    assert any("\u05d0" <= c <= "\u05ea" for c in str(e.value))
    assert bad == before and not (tmp_path / paths.COURSE_SETTINGS).exists()


def test_a_good_fixed_grade_is_kept(tmp_path):
    assert cs.save(tmp_path, "dana", {"moodle": {"mode": "fixed", "fixed": 85}})["moodle"]["fixed"] == 85


def test_the_table_is_sorted_and_checked(tmp_path):
    got = cs.save(tmp_path, "dana", {"moodle": {"mode": "table", "table": [{"from": 60, "to": 80}, {"from": 0, "to": 50}]}})
    assert got["moodle"]["table"] == [{"from": 0, "to": 50}, {"from": 60, "to": 80}]
    for bad in ([{"from": -1, "to": 5}], [{"from": 0, "to": 101}], [{"from": 0}], [{"from": 0, "to": 5, "x": 1}],
                [{"from": "a", "to": 5}], "x"):
        with pytest.raises(ValueError):
            cs.save(tmp_path, "dana", {"moodle": {"table": bad}})


def _write(tmp_path, name, level, at):
    d = tmp_path / paths.COURSE_SETTINGS
    d.mkdir(exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps({"level": level, "at": at, "by": name}), encoding="utf-8")


def test_the_later_at_wins_over_the_later_name(tmp_path):
    _write(tmp_path, "zed", "lenient", "2026-12-21T10:00:00+02:00")
    _write(tmp_path, "amy", "strict", "2026-12-21T10:00:01+02:00")  # alphabetically first, but one second later
    got = cs.read(tmp_path)
    assert got["level"] == "strict" and got["by"] == "amy"


def test_times_are_compared_across_offsets(tmp_path):
    """Israel's fall-back hour: 01:10+02:00 is LATER than 01:50+03:00 although it reads earlier as text."""
    _write(tmp_path, "zed", "lenient", "2026-10-25T01:50:00+03:00")
    _write(tmp_path, "amy", "strict", "2026-10-25T01:10:00+02:00")
    assert cs.read(tmp_path)["by"] == "amy"


def test_a_bad_time_is_the_oldest_and_equal_times_go_by_name(tmp_path):
    _write(tmp_path, "zed", "lenient", "not a time")
    _write(tmp_path, "amy", "strict", "2026-12-21T10:00:00")  # naive = local time
    assert cs.read(tmp_path)["by"] == "amy"
    _write(tmp_path, "bob", "normal", "2026-12-21T10:00:00")
    assert cs.read(tmp_path)["by"] == "bob"


# ---- moodle_grade: what Moodle gets under the course's setting ----
def _m(mode, fixed=None, table=()):
    return {**cs.DEFAULT, "moodle": {"mode": mode, "fixed": fixed, "table": list(table)}}


def test_moodle_grade_grade_mode_and_default_pass_the_grade_through():
    assert cs.moodle_grade(_m("grade"), 77.5) == 77.5
    assert cs.moodle_grade(cs.DEFAULT, 0) == 0


def test_moodle_grade_fixed_gives_the_number_for_any_positive_grade_and_zero_for_zero():
    s = _m("fixed", 90)
    assert cs.moodle_grade(s, 0.5) == 90 and cs.moodle_grade(s, 100) == 90
    assert cs.moodle_grade(s, 0) == 0


def test_moodle_grade_table_takes_the_row_with_the_largest_from_not_above_the_grade():
    s = _m("table", table=[{"from": 0, "to": 50}, {"from": 60, "to": 80}, {"from": 90, "to": 100}])
    assert cs.moodle_grade(s, 0) == 50
    assert cs.moodle_grade(s, 59.9) == 50
    assert cs.moodle_grade(s, 60) == 80          # an edge belongs to the row that starts there
    assert cs.moodle_grade(s, 89) == 80
    assert cs.moodle_grade(s, 90) == 100 and cs.moodle_grade(s, 100) == 100


def test_moodle_grade_table_with_no_row_that_fits_keeps_the_grade():
    s = _m("table", table=[{"from": 50, "to": 70}])
    assert cs.moodle_grade(s, 49) == 49
    assert cs.moodle_grade(_m("table"), 33) == 33


def test_moodle_grade_share_is_not_computed_here():
    assert cs.moodle_grade(_m("share"), 80) is None


@pytest.mark.parametrize("settings", [
    None, {}, {"moodle": None}, {"moodle": {"mode": "bogus", "fixed": 50}}, {"moodle": {"mode": 7}},
    {"moodle": {"mode": "fixed", "fixed": "90"}}, {"moodle": {"mode": "fixed", "fixed": None}},
    {"moodle": {"mode": "fixed", "fixed": True}}, {"moodle": {"mode": "fixed", "fixed": float("nan")}},
    {"moodle": {"mode": "table", "table": "x"}}, {"moodle": {"mode": "table", "table": None}},
])
def test_moodle_grade_tolerates_a_broken_file_by_keeping_the_grade(settings):
    assert cs.moodle_grade(settings, 64) == 64


def test_moodle_grade_skips_table_rows_that_are_not_numeric_pairs():
    s = _m("table", table=["x", None, {"from": 0}, {"from": "a", "to": 5}, {"from": 0, "to": True},
                           {"from": 10, "to": 20}])
    assert cs.moodle_grade(s, 15) == 20
    assert cs.moodle_grade(s, 5) == 5            # the only good row starts at 10


# ---- "none": only comments, no grade (Task 6c) ----
def test_none_is_a_mode_that_saves_and_reads_back(tmp_path):
    got = cs.save(tmp_path, "dana", {"moodle": {"mode": "none"}})
    assert got["moodle"]["mode"] == "none" and cs.read(tmp_path)["moodle"]["mode"] == "none"
    assert "none" in cs.MODES and cs.MODES[:4] == ("grade", "fixed", "share", "table")


def test_moodle_grade_none_gives_no_grade_for_any_grade():
    for g in (0, 0.5, 64, 100):
        assert cs.moodle_grade(_m("none"), g) is None


def test_feedback_only_is_true_only_for_the_mode_none():
    assert cs.feedback_only(_m("none")) is True
    for s in (_m("grade"), _m("fixed", 90), _m("share"), _m("table", table=[{"from": 0, "to": 50}]), cs.DEFAULT,
              None, {}, {"moodle": None}, {"moodle": {"mode": "None"}}, {"moodle": {"mode": 0}}, "none"):
        assert cs.feedback_only(s) is False, s
