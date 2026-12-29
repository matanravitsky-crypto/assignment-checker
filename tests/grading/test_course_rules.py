"""The course's settings from the new interface reach the grader (grading/course_rules.py): a block of lines that
load_context adds to the instructions, between the assignment's grading_instructions and the run's own. A course with
no settings, or with only the defaults, grades exactly as before: the same SYSTEM and the same request, byte for byte.
A skill package carries its own frozen copy (Course settings.json in its assignment folder), and that copy wins."""
from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path

import pytest

from grading import course_rules, grade, one_submission
from moodle import course_settings, paths

# the block, word for word (the plan's Task 12)
TITLE = "הגדרות הקורס (נקבעו באתר וחלות על כל מטלה בקורס; כשהן סותרות את המחוון בכמה מורידים, הן קובעות):"
STRICT = ('- רמת בדיקה מחמירה: כל ניכוי הוא עמודת "מחמיר" של המחוון, כלומר הניכוי של "רגיל" ועוד נקודה, '
          'ולא יותר מהניקוד של הסעיף.')
LENIENT = ('- רמת בדיקה מקלה: כל ניכוי הוא הניכוי של "רגיל" פחות נקודה, ולא פחות מ-0. '
           'טעות שהניכוי שלה יורד ל-0 עדיין מסומנת במקומה עם הערה.')
CALC = ("- טעות חישוב (טעות חשבון באמצע דרך נכונה, למשל 3·4=13) לא מורידה נקודות: מסמנים אותה במקומה עם הערה "
        "ו-deduct 0, וממשיכים לבדוק לפי מה שהסטודנט קיבל.")
COPY = ("- נתון שהועתק לא נכון מהשאלה: בודקים לפי מה שהסטודנט העתיק. ההעתקה עצמה לא מורידה נקודות: "
        "מסמנים אותה עם הערה ו-deduct 0.")
LEARNED = "- כללים שהצוות קבע לקורס:"
FREE = "- מה שהצוות כתב על הקורס במילים שלו:"
# "רק הערות, בלי ציון" (Moodle mode "none", Task 6c ruling): the student gets the comments only, so no text Claude writes
# for them names points; the points themselves are given as always (the team sees them)
NO_POINTS = ('- בקורס הזה הסטודנטים מקבלים רק את ההערות, בלי ציון: ב-comment וב-mistakes של כל סעיף, ב-text של כל '
             'הערה וב-feedback לא מזכירים נקודות, ניכויים או ציון (לא "-2", לא "ירדו 3 נקודות", לא "ציון", לא "מתוך 10"). '
             'לא מחושב ציון לעבודה: points ו-deduct הם רק סימון פנימי של מה תקין ומה לתקן בכל סעיף.')
NONE = {"mode": "none", "fixed": None, "table": []}
OTHER_MODES = [{"mode": "grade", "fixed": None, "table": []}, {"mode": "fixed", "fixed": 100, "table": []},
               {"mode": "share", "fixed": None, "table": []},
               {"mode": "table", "fixed": None, "table": [{"from": 0, "to": 50}, {"from": 60, "to": 100}]}]

COURSE, HW = "Linear Algebra", "Assignment 1 - Vectors"


def settings(**over) -> dict:
    s = copy.deepcopy(course_settings.DEFAULT)
    s.update(over)
    return s


def rule(text) -> dict:
    return {"text": text, "at": "2026-12-21T10:00:00+02:00", "by": "נועה"}


@pytest.fixture
def course(tmp_path) -> Path:
    """A course folder with one assignment of the site (its submissions folder), with a rubric and its own
    grading_instructions."""
    a = tmp_path / COURSE / HW
    (a / paths.TO_GRADE).mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({
        "id": "3438638", "title": "הגשה 1 - וקטורים", "grading_instructions": "הנחיה של המטלה",
        "rubric": {"questions": [{"label": "שאלה 8", "points": 50}, {"label": "שאלה 11", "points": 50}],
                   "notes": "מחוון: וקטור מנורמל מתקבל"}}, ensure_ascii=False), encoding="utf-8")
    return tmp_path / COURSE


def hw(course: Path) -> Path:
    return course / HW


def not_of_the_site(course: Path) -> Path:
    """A folder that grading reads like an assignment but the site doesn't (no submissions folder): a skill package's
    assignment folder, or a rubric brought for a draft. Here right inside the course, so a frozen copy has a course
    above it to win over."""
    folder = course / "Brought rubric"
    folder.mkdir()
    (folder / paths.INFO).write_bytes((hw(course) / paths.INFO).read_bytes())
    return folder


# ---------- the block ----------
def test_default_settings_add_nothing():
    assert course_rules.text(course_settings.DEFAULT) == ""
    assert course_rules.text({**course_settings.DEFAULT, "at": None, "by": None}) == ""
    # what goes to Moodle is not the grader's, and a blank free text is no text
    assert course_rules.text(settings(moodle={"mode": "fixed", "fixed": 100, "table": []}, free={"text": " \n\t\n"},
                                      learned=[rule("   ")])) == ""


def test_strict_and_ignore_calc_lines():
    assert course_rules.text(settings(level="strict", ignore={"calc": True, "copy": False})) == "\n".join(
        [TITLE, STRICT, CALC])


def test_lenient_and_ignore_copy_lines():
    assert course_rules.text(settings(level="lenient", ignore={"calc": False, "copy": True})) == "\n".join(
        [TITLE, LENIENT, COPY])


def test_learned_and_free_text():
    s = settings(learned=[rule("לא מורידים על כתיב של ℝ"), rule("  "), rule("  תשובה סופית בלי מסגרת: בלי ניכוי  ")],
                 free={"text": "\n\nהקורס בשבוע הראשון.\nסטודנטים רבים כותבים בעיפרון.\n\n"})
    assert course_rules.text(s) == "\n".join([
        TITLE, LEARNED, "  - לא מורידים על כתיב של ℝ", "  - תשובה סופית בלי מסגרת: בלי ניכוי",
        FREE, "  הקורס בשבוע הראשון.", "  סטודנטים רבים כותבים בעיפרון."])


def test_every_line_in_its_order():
    s = settings(level="strict", ignore={"calc": True, "copy": True}, learned=[rule("כלל")], free={"text": "מילים"})
    assert course_rules.text(s) == "\n".join([TITLE, STRICT, CALC, COPY, LEARNED, "  - כלל", FREE, "  מילים"])


def test_text_with_more_than_one_line_stays_under_its_heading():
    s = settings(learned=[rule("שורה אחת\nושורה שנייה")], free={"text": "פסקה א\r\n\r\nפסקה ב"})
    assert course_rules.text(s) == "\n".join([
        TITLE, LEARNED, "  - שורה אחת", "    ושורה שנייה", FREE, "  פסקה א", "", "  פסקה ב"])


@pytest.mark.parametrize("bad", [
    {"level": "bogus"}, {"level": None}, {"level": ["strict"]},
    {"learned": "x"}, {"learned": None}, {"learned": {"text": "כלל"}},
    {"learned": ["כלל", 5, None, {"text": 7}, {"text": None}, {"no": "text"}, {"text": ["כלל"]}]},
    {"free": {"text": 7}}, {"free": {"text": None}}, {"free": "מילים"}, {"free": None},
    {"ignore": {"calc": "yes", "copy": 1}}, {"ignore": {"calc": "true", "copy": [True]}}, {"ignore": "calc"},
    {"ignore": None},
])
def test_a_value_read_does_not_validate_counts_as_its_default(bad):
    """course_settings.read lays a file over DEFAULT without validating it (a hand edit, an old file): a value grading
    can't use is its default, never a crash and never a rule the team did not set."""
    assert course_rules.text(settings(**bad)) == ""


def test_the_good_values_still_count_next_to_bad_ones():
    s = settings(level="strict", ignore={"calc": 1, "copy": True}, learned=[5, rule("כלל"), {"text": 3}], free="x")
    assert course_rules.text(s) == "\n".join([TITLE, STRICT, COPY, LEARNED, "  - כלל"])


def test_not_settings_at_all_add_nothing():
    for bad in (None, [], "strict", 3, {}):
        assert course_rules.text(bad) == ""


# ---------- "רק הערות, בלי ציון" (mode none) ----------
def test_a_course_of_only_comments_tells_the_grader_to_write_no_points():
    assert course_rules.text(settings(moodle=NONE)) == "\n".join([TITLE, NO_POINTS])


def test_the_no_points_line_comes_after_the_settings_and_before_the_teams_words():
    s = settings(level="strict", ignore={"calc": True, "copy": True}, learned=[rule("כלל")], free={"text": "מילים"},
                 moodle=NONE)
    assert course_rules.text(s) == "\n".join([TITLE, STRICT, CALC, COPY, NO_POINTS, LEARNED, "  - כלל", FREE, "  מילים"])


@pytest.mark.parametrize("moodle", OTHER_MODES + [{"mode": "bogus"}, {"mode": None}, "none", None])
def test_every_other_mode_gives_exactly_the_block_of_before(moodle):
    """Any mode but exactly "none" (a broken one too) adds nothing: the block, and so the request, byte for byte."""
    full = dict(level="strict", ignore={"calc": True, "copy": False}, learned=[rule("כלל")], free={"text": "מילים"})
    assert course_rules.text(settings(**full, moodle=moodle)) == "\n".join(
        [TITLE, STRICT, CALC, LEARNED, "  - כלל", FREE, "  מילים"])
    assert course_rules.text(settings(moodle=moodle)) == ""


def test_the_caller_may_say_it_without_the_settings():
    """for_assignment says it for an assignment (its own moodle_grade wins over the course): no_points decides."""
    assert course_rules.text(settings(moodle=NONE), no_points=False) == ""
    assert course_rules.text(settings(level="strict"), no_points=True) == "\n".join([TITLE, STRICT, NO_POINTS])
    assert course_rules.text(None, no_points=True) == ""   # not settings at all: nothing, as before


# ---------- load_context ----------
@pytest.mark.parametrize("state", ["no folder", "empty folder", "defaults saved", "broken file", "moodle only"])
def test_a_course_without_settings_grades_exactly_as_today(course, monkeypatch, state):
    if state == "empty folder":
        (course / paths.COURSE_SETTINGS).mkdir()
    elif state == "defaults saved":
        course_settings.save(course, "נועה", {})
    elif state == "broken file":
        (course / paths.COURSE_SETTINGS).mkdir()
        (course / paths.COURSE_SETTINGS / "נועה.json").write_text("{half a file", encoding="utf-8")
    elif state == "moodle only":
        course_settings.save(course, "נועה", {"moodle": {"mode": "fixed", "fixed": 100, "table": []}})
    now = grade.load_context(hw(course), "הנחיה של הריצה")
    monkeypatch.setattr(course_rules, "for_assignment", lambda assignment_dir: "")
    before = grade.load_context(hw(course), "הנחיה של הריצה")
    assert now.instructions == before.instructions == "הנחיה של המטלה\nהנחיה של הריצה"
    assert now.rubric_text == before.rubric_text
    assert grade.system_for(now) == grade.system_for(before) == grade.SYSTEM
    assert grade.context_text(now) == grade.context_text(before)
    assert json.dumps(grade.build_request(now, []), ensure_ascii=False) == \
        json.dumps(grade.build_request(before, []), ensure_ascii=False)


def test_no_instructions_at_all_stay_none(course):
    info = hw(course) / paths.INFO
    d = json.loads(info.read_text(encoding="utf-8"))
    del d["grading_instructions"]
    info.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    assert grade.load_context(hw(course)).instructions == ""
    course_settings.save(course, "נועה", {"ignore": {"calc": True}})
    assert grade.load_context(hw(course)).instructions == "\n".join([TITLE, CALC])


def test_the_block_reaches_the_request(course):
    course_settings.save(course, "נועה", {"level": "strict", "learned": [rule("לא מורידים על כתיב של ℝ")]})
    ctx = grade.load_context(hw(course), "הנחיה של הריצה")
    # after the assignment's grading_instructions and before the run's own
    assert ctx.instructions == "\n".join(["הנחיה של המטלה", TITLE, STRICT, LEARNED, "  - לא מורידים על כתיב של ℝ",
                                          "הנחיה של הריצה"])
    system = grade.build_request(ctx, [])["system"]
    assert TITLE in system[1]["text"] and STRICT in system[1]["text"]
    assert system[0]["text"] == grade.SYSTEM  # the grading rules themselves are untouched
    # the newest save wins, the same as everywhere the settings are read
    course_settings.save(course, "נועה", {"level": "lenient"})
    assert LENIENT in grade.load_context(hw(course)).instructions


def test_a_frozen_copy_wins(course):
    course_settings.save(course, "נועה", {"level": "strict"})
    package = not_of_the_site(course)
    frozen = package / course_rules.FROZEN
    frozen.write_text(json.dumps(settings(level="lenient", ignore={"calc": True, "copy": False}), ensure_ascii=False),
                      encoding="utf-8")
    assert course_rules.for_assignment(package) == "\n".join([TITLE, LENIENT, CALC])
    assert STRICT not in grade.load_context(package).instructions
    # a frozen copy of no settings wins too: the package grades as it was built, not as the course is now
    frozen.write_text(json.dumps({**course_settings.DEFAULT, "at": None, "by": None}), encoding="utf-8")
    assert course_rules.for_assignment(package) == ""
    assert grade.load_context(package).instructions == "הנחיה של המטלה"


def test_only_comments_reaches_the_request_and_the_grading_rules_stay(course):
    course_settings.save(course, "נועה", {"moodle": NONE})
    ctx = grade.load_context(hw(course), "הנחיה של הריצה")
    assert course_rules.for_assignment(hw(course)) == "\n".join([TITLE, NO_POINTS])
    assert ctx.instructions == "\n".join(["הנחיה של המטלה", TITLE, NO_POINTS, "הנחיה של הריצה"])
    system = grade.build_request(ctx, [])["system"]
    assert NO_POINTS in system[1]["text"]
    assert system[0]["text"] == grade.system_for(ctx) == grade.SYSTEM + "\n" + course_rules.COMMENTS_ONLY


@pytest.mark.parametrize("moodle", OTHER_MODES)
def test_any_other_mode_grades_exactly_as_with_no_settings(course, moodle):
    plain = grade.load_context(hw(course), "הנחיה של הריצה")
    course_settings.save(course, "נועה", {"moodle": moodle})
    now = grade.load_context(hw(course), "הנחיה של הריצה")
    assert course_rules.for_assignment(hw(course)) == ""
    assert now.instructions == plain.instructions == "הנחיה של המטלה\nהנחיה של הריצה"
    assert json.dumps(grade.build_request(now, []), ensure_ascii=False) == \
        json.dumps(grade.build_request(plain, []), ensure_ascii=False)


def test_an_assignment_with_a_moodle_grade_of_its_own_writes_as_before(course):
    """Its own moodle_grade wins over the course's mode, as for the PDF and Moodle (grades.feedback_only): its students
    get a grade, so nothing is asked of the comments."""
    course_settings.save(course, "נועה", {"moodle": NONE})
    info = hw(course) / paths.INFO
    info.write_text(json.dumps({**json.loads(info.read_text(encoding="utf-8")), "moodle_grade": {"basis": "submission"}},
                               ensure_ascii=False), encoding="utf-8")
    assert course_rules.for_assignment(hw(course)) == ""
    assert NO_POINTS not in grade.load_context(hw(course)).instructions


def test_a_frozen_package_says_it_by_its_own_copy(course):
    package = not_of_the_site(course)
    frozen = package / course_rules.FROZEN
    frozen.write_text(json.dumps(settings(moodle=NONE), ensure_ascii=False), encoding="utf-8")
    assert course_rules.for_assignment(package) == "\n".join([TITLE, NO_POINTS])
    # built before the course became "only comments": the package grades as it was built
    course_settings.save(course, "נועה", {"moodle": NONE})
    frozen.write_text(json.dumps(settings(level="strict"), ensure_ascii=False), encoding="utf-8")
    assert course_rules.for_assignment(package) == "\n".join([TITLE, STRICT])
    assert course_rules.for_assignment(hw(course)) == "\n".join([TITLE, NO_POINTS])


def test_a_copy_in_an_assignment_folder_of_the_site_is_ignored(course):
    """The site shows the course's settings for every assignment, so its grading follows them: a Course settings.json
    in an assignment folder of the site (one with a submissions folder: a copy put there by hand) is never read,
    valid or broken, and never stops the site (/api/state reads load_context of every assignment)."""
    course_settings.save(course, "נועה", {"level": "strict"})
    frozen = hw(course) / course_rules.FROZEN
    frozen.write_text(json.dumps(settings(level="lenient"), ensure_ascii=False), encoding="utf-8")
    assert course_rules.for_assignment(hw(course)) == "\n".join([TITLE, STRICT])
    for bad in ("{half a file", "[]"):
        frozen.write_text(bad, encoding="utf-8")
        assert course_rules.for_assignment(hw(course)) == "\n".join([TITLE, STRICT])
        assert STRICT in grade.load_context(hw(course)).instructions


def test_a_frozen_copy_that_cannot_be_read_stops_grading(course):
    """Only `build` writes it, as a JSON object. Anything else is a broken package: grading it without the course's
    rules would be silently wrong, so it says so, as a GradingError like a bad grading_options (the skill's commands
    print it; rebuild the package)."""
    package = not_of_the_site(course)
    for bad in ("{half a file", "[]", '"strict"'):
        (package / course_rules.FROZEN).write_text(bad, encoding="utf-8")
        with pytest.raises(grade.GradingError, match=course_rules.FROZEN):
            grade.load_context(package)


def test_a_relative_path_finds_the_course(course, monkeypatch):
    course_settings.save(course, "נועה", {"level": "strict"})
    monkeypatch.chdir(hw(course))
    assert course_rules.for_assignment(Path(".")) == "\n".join([TITLE, STRICT])
    assert STRICT in grade.load_context(Path(".")).instructions


def test_a_rubric_file_alone_reads_no_course(tmp_path, monkeypatch):
    """exercise-grader with a rubric.json (no assignment folder): it is read through a temporary folder, and no
    course's settings may leak into it from wherever that folder happens to be."""
    temp = tmp_path / "temp"
    temp.mkdir()
    course_settings.save(temp, "נועה", {"level": "strict"})  # a "course" right where the temporary folders go
    monkeypatch.setattr(tempfile, "tempdir", str(temp))
    rubric = tmp_path / "rubric.json"
    rubric.write_text(json.dumps({"title": "תרגיל", "questions": [{"label": "1", "points": 10}]}, ensure_ascii=False),
                      encoding="utf-8")
    assert TITLE not in one_submission.rubric(rubric)["context"]
