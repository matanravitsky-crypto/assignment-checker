"""A course of "only comments, no grade" (Noa, 2026-12-29): no grade is computed at all, not only hidden or kept from
Moodle. The work still counts as checked everywhere: the site, the statistics, the ledger, an edit by a person."""
from __future__ import annotations

import csv
import json

from activity_log import read as read_log
from dashboard import actions
from datastore import doctor, ledger
from grading import grade as grading, grade_edit
from moodle import course_settings, grades, moodle_table, schema
from moodle.schema import NO_GRADE
from tests.grading.test_grade import COURSE, FakeClaude, asg, root  # noqa: F401
import stats

FULL = [20, 20, 20, 20, 20]


def checked(root, mode="none"):  # noqa: F811
    a = asg(root)
    course_settings.save(a.dir.parent, "דנה", {"moodle": {"mode": mode}})
    rep = grading.grade_assignment(a.dir, ask=FakeClaude(), parallel=1)
    assert len(rep.graded) == 3 and not rep.failed
    return a


def test_no_grade_is_computed_or_written_anywhere(root):  # noqa: F811
    a = checked(root)
    assert grading.compute_grade(FULL, grading.load_context(a.dir)) is None
    rows = grading.read_grades(a.dir)
    assert {r["grade"] for r in rows.values()} == {NO_GRADE} and not any(r["course_grade"] for r in rows.values())
    assert {e["grade"] for e in read_log(a.dir, "grade_set")} == {NO_GRADE}
    assert not any("grade" in grading.read_notes(a.dir, n) for n in rows)
    assert {r["grade"] for r in grades.to_moodle(a.dir, rows).values()} == {""}
    assert moodle_table.compute(a.dir) == ([], {})


def test_the_works_still_count_as_checked(root):  # noqa: F811
    a = checked(root)
    assert grading.pending(a.dir) == []
    subs, _ = actions._subs(root, actions.find_assignment(root, COURSE, a.dir.name), set())
    assert [(s["status"], s["score"], len(s["q"])) for s in subs] == [("graded", NO_GRADE, 5)] * 3
    s = stats.compute_assignment(a.dir)
    assert s["counts"]["graded"] == 3 and s["grade"]["n"] == 0 and s["grade"]["mean"] is None and not s["grade"]["out_of_range"]
    assert [q["graded"] for q in s["per_question"]] == [3] * 5
    assert ledger.compare(a.dir) == []
    assert not [p for p in doctor.check(a.dir).problems if "grade" in str(getattr(p, "code", ""))]


def test_a_lost_row_comes_back_from_the_ledger_with_no_grade(root):  # noqa: F811
    a = checked(root)
    own = grades.own_file(a.dir)
    rows = grades.read_file(own)
    rows.pop("0002")
    grades.write_file(own, rows)
    ledger.replay(a.dir, dry_run=False, max_grade=100)
    assert grading.read_grades(a.dir)["0002"]["grade"] == NO_GRADE


def test_an_edit_by_a_person_computes_none_either(root):  # noqa: F811
    a = checked(root)
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)")
    row = grading.read_grades(a.dir)["0001"]
    assert row["grade"] == NO_GRADE == out["grade"] and grading.is_approved(row) and row["points"] == "20;20;20;20;20"
    (e,) = grade_edit.history(a.dir, "0001")
    assert (e["kind"], e["to"]) == ("edit", NO_GRADE)


def test_a_course_with_grades_is_as_before_and_never_sends_the_word(root):  # noqa: F811
    a = checked(root, "grade")
    assert {r["grade"] for r in grading.read_grades(a.dir).values()} == {"85"}
    # the course goes back to grades: a work checked without one is held back and reported, not sent
    course_settings.save(a.dir.parent, "דנה", {"moodle": {"mode": "none"}})
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)")
    course_settings.save(a.dir.parent, "דנה", {"moodle": {"mode": "grade"}})
    assert schema.valid_grade(grades.to_moodle(a.dir, grading.read_grades(a.dir))["0001"], 100) is None
