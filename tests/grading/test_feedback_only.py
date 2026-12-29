"""A course of "only comments, no grade" (course_settings mode "none", Task 6c): the marked PDF the student gets has
no grade and no points, on its first page and on the work itself; the grader is asked as in any other mode, with one
line more in the course's block (course_rules.NO_POINTS: no points in the texts it writes; the coordinator's ruling).
Every other mode, and a course with no settings, draws and asks exactly as before."""
from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path

import pymupdf
import pytest

from grading import course_rules, grade, options
from moodle import course_settings, paths
from tests.sample_files import homework_pdf

COURSE, HW = "Linear Algebra", "Assignment 1 - Vectors"
LABELS = ["שאלה 1", "שאלה 2"]


@pytest.fixture
def course(tmp_path) -> Path:
    a = tmp_path / COURSE / HW
    (a / paths.TO_GRADE).mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({
        "id": "3438638", "title": "הגשה 1 - וקטורים", "grading_instructions": "הנחיה של המטלה",
        "rubric": {"questions": [{"label": l, "points": 10} for l in LABELS]}}, ensure_ascii=False), encoding="utf-8")
    return tmp_path / COURSE


def text(page) -> str:
    return " ".join(page.get_text().replace("\xa0", " ").split())


def graded() -> grade.Graded:
    """7 of 10 in question 1 (a note that took 3), full marks in question 2 with a remark that took nothing."""
    return grade.Graded(
        [7, 10], ["חסר נימוק למעבר השני", "נכון"], 85, "עבודה מסודרת.\nמה לתקן:\n- לנמק כל מעבר",
        [grade.Mark(1, 520, 166, 900, 187, "חסר נימוק", part="שאלה 1", deduct=3),
         grade.Mark(1, 570, 203, 900, 228, "כדאי לכתוב את היחידות", part="שאלה 2")],
        places=[grade.Mark(1, 860, 166, 914, 187, "שאלה 1"), grade.Mark(1, 860, 203, 914, 228, "שאלה 2")])


def marked(ctx: grade.Context) -> tuple[str, str]:
    """The text of the summary page and of the first page of the work."""
    with pymupdf.open(stream=grade.mark_pdf(homework_pdf("x", "t", pages=1), graded(), ctx), filetype="pdf") as out:
        return text(out[0]), text(out[1])


def ctx_of(feedback_only: bool) -> grade.Context:
    return grade.Context("הגשה 1", "אלגברה לינארית", [grade.Question(l, 10) for l in LABELS], feedback_only=feedback_only)


# ---------- the flag ----------
def test_the_flag_is_off_by_default():
    assert grade.Context("מטלה", "קורס", [grade.Question("שאלה 1", 10)]).feedback_only is False


@pytest.mark.parametrize("moodle, expect", [
    (None, False), ({"mode": "grade"}, False), ({"mode": "fixed", "fixed": 100}, False), ({"mode": "share"}, False),
    ({"mode": "table", "table": [{"from": 0, "to": 50}]}, False), ({"mode": "none"}, True),
])
def test_load_context_reads_the_course_mode_once_for_the_run(course, moodle, expect):
    if moodle is not None:
        course_settings.save(course, "נועה", {"moodle": moodle})
    assert grade.load_context(course / HW).feedback_only is expect


def test_an_assignment_with_a_moodle_grade_of_its_own_is_graded_as_it_says(course):
    course_settings.save(course, "נועה", {"moodle": {"mode": "none"}})
    info = course / HW / paths.INFO
    for own in ({"basis": "rubric"}, {"basis": "submission"}):
        info.write_text(json.dumps({**json.loads(info.read_text(encoding="utf-8")), "moodle_grade": own},
                                   ensure_ascii=False), encoding="utf-8")
        assert grade.load_context(course / HW).feedback_only is False


def test_a_skill_package_reads_its_frozen_copy(course):
    """The package grades by the settings it was built with, not by the course as it is now."""
    package = course / "Brought rubric"
    package.mkdir()
    (package / paths.INFO).write_bytes((course / HW / paths.INFO).read_bytes())
    frozen = package / course_rules.FROZEN
    frozen.write_text(json.dumps({**course_settings.DEFAULT, "moodle": {"mode": "none", "fixed": None, "table": []}}),
                      encoding="utf-8")
    assert grade.load_context(package).feedback_only is True
    course_settings.save(course, "נועה", {"moodle": {"mode": "none"}})
    frozen.write_text(json.dumps(course_settings.DEFAULT), encoding="utf-8")
    assert grade.load_context(package).feedback_only is False
    assert grade.load_context(course / HW).feedback_only is True


def test_the_grader_is_asked_as_in_mode_grade_with_the_rules_of_comments_only(course):
    course_settings.save(course, "נועה", {"moodle": {"mode": "grade"}})
    plain = grade.load_context(course / HW, "הנחיה של הריצה")
    course_settings.save(course, "נועה", {"moodle": {"mode": "none"}})
    none = grade.load_context(course / HW, "הנחיה של הריצה")
    assert none.feedback_only and not plain.feedback_only
    assert grade.system_for(plain) == grade.SYSTEM and grade.schema_for(plain) == grade.SCHEMA
    # and the rules of a course of comments only, with the right lines in the answer (Noa, 2026-12-29)
    assert grade.system_for(none) == grade.SYSTEM + "\n" + course_rules.COMMENTS_ONLY
    assert "right_lines" in grade.schema_for(none)["required"]
    assert none.instructions == "\n".join(["הנחיה של המטלה", course_rules.TITLE, course_rules.NO_POINTS,
                                            "הנחיה של הריצה"])
    # everything else is the same request, byte for byte
    same = dataclasses.replace(none, instructions=plain.instructions, feedback_only=False)
    assert grade.context_text(same) == grade.context_text(plain)
    assert json.dumps(grade.build_request(same, []), ensure_ascii=False) == \
        json.dumps(grade.build_request(plain, []), ensure_ascii=False)


# ---------- the marked PDF ----------
def test_the_summary_page_has_no_grade_and_no_points():
    summary, work = marked(ctx_of(True))
    for gone in ("85", "מתוך", "/10", "-3", "הניקוד בכל שאלה", "איפה איבדתם נקודות", "הורדת נקודות", "ציון לשקלול",
                 "ניקוד מלא"):
        assert gone not in summary, gone
    # the only numbers left are the questions' own names
    assert set(re.findall(r"\d+", summary)) <= {"1", "2"}
    # what the student should read is all there: the comments, the remark with no deduction, the feedback
    for kept in ("הגשה 1", "חסר נימוק למעבר השני", "כדאי לכתוב את היחידות", "עבודה מסודרת", "לנמק כל מעבר",
                 "שאלה 1", "שאלה 2", "מה לתקן", "שימו לב", "משוב"):
        assert kept in summary, kept


def test_the_work_itself_has_no_points_either():
    _, work = marked(ctx_of(True))
    assert "7/10" not in work and "-3" not in work
    assert "חסר נימוק" in work and "כדאי לכתוב את היחידות" in work  # the notes are on the work as always


def test_any_other_course_draws_the_grade_and_the_points_as_before():
    summary, work = marked(ctx_of(False))
    assert "85" in summary and "מתוך 100" in summary and "הניקוד בכל שאלה" in summary and "איפה איבדתם נקודות" in summary
    assert "7/10" in work and "-3" in work


@pytest.mark.parametrize("moodle", [{"mode": "grade"}, {"mode": "fixed", "fixed": 100},
                                    {"mode": "table", "table": [{"from": 0, "to": 50}]}])
def test_the_pages_of_every_other_mode_are_those_of_a_course_with_no_settings(course, moodle):
    before = marked(grade.load_context(course / HW))
    course_settings.save(course, "נועה", {"moodle": moodle})
    assert marked(grade.load_context(course / HW)) == before


def test_a_work_that_was_not_graded_says_so_with_no_grade():
    g = graded()
    g.not_graded = "העבודה היא דף אחד ארוך, ולכן לא נבדקה."
    doc = pymupdf.open()
    from grading import summary
    summary.summary_page(doc, g, ctx_of(True), grade._archive())
    t = text(doc[0])
    assert "דף אחד ארוך" in t and "85" not in t and "מתוך" not in t and "חסר נימוק למעבר השני" not in t


# the reasons grading writes for a work it did not grade (grading/options.py), and what a course of only comments
# prints of them: the reason, without its grade (the coordinator's ruling, fix round 1 of Task 6c)
KEPT = {
    "NOT_GRADED_LONG_PAGE": "העבודה הוגשה כדף אחד ארוך בניגוד להנחיות ההגשה.",
    "NOT_GRADED_TYPED": ("רוב הפתרון הוגש כצילום של פתרון שהסטודנט לא כתב בעצמו, ולא בכתב ידו כנדרש בכללי "
                         "ההגשה, ולכן העבודה אינה נבדקת."),
}
EVERY_REASON = sorted({getattr(options, n) for n in dir(options) if n.startswith("NOT_GRADED_") and isinstance(getattr(options, n), str)}
                      | set(options.NOT_GRADED_WHY.values()))


def squeezed(page_text: str) -> str:
    """The page's text with no spaces, and its parentheses the right way round: the extraction of a right-to-left
    line puts a space before a "." after a digit and mirrors "(" and ")"."""
    return "".join(page_text.split()).translate(str.maketrans("()", ")("))


def not_graded_first_page(why: str, feedback_only: bool) -> str:
    """The first page the student gets for a work grading did not grade, for this reason (set_not_graded + mark_pdf)."""
    g, ctx = graded(), ctx_of(feedback_only)
    grade.set_not_graded(g, ctx, why)
    with pymupdf.open(stream=grade.mark_pdf(homework_pdf("x", "t", pages=1), g, ctx), filetype="pdf") as out:
        return text(out[0])


def test_the_real_reasons_still_carry_their_grade_so_the_test_means_something():
    assert "ולכן הציון הוא 0" in options.NOT_GRADED_LONG_PAGE and "(ציון 0)" in options.NOT_GRADED_TYPED


@pytest.mark.parametrize("name", sorted(KEPT))
def test_only_comments_keeps_the_reason_for_not_grading_and_drops_its_grade(name):
    t = not_graded_first_page(getattr(options, name), True)
    assert "".join(KEPT[name].split()) in squeezed(t)
    assert "ציון" not in t and "נקוד" not in t and "0" not in t
    assert "העבודה לא נבדקה." in t


@pytest.mark.parametrize("name", sorted(KEPT))
def test_mode_grade_prints_the_reason_exactly_as_today(name):
    assert "".join(getattr(options, name).split()) in squeezed(not_graded_first_page(getattr(options, name), False))


@pytest.mark.parametrize("why", EVERY_REASON)
def test_no_reason_grading_writes_names_a_grade_or_points_in_a_course_of_only_comments(why):
    t = not_graded_first_page(why, True)
    assert "ציון" not in t and "נקוד" not in t and "0" not in t

