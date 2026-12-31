"""Calculus 1, assignment 7: no grade, only comments, and Moodle still gets the 100 or 0 that is written on the work's first
page (Noa, 2026-12-31: "the 100 or 0 must be in sync with the recommendation on the first page")."""
import itertools
import json

import pytest

from grading import calculus, calculus_rules, grade
from moodle import course_settings, grades, moodle_table, paths, schema

SHEET = "3504546"


def note(submitted=(True, False), typed=False, not_graded="", **more):
    return {"submitted": list(submitted), "typed": typed, "points": [0, 0], **({"not_graded": not_graded} if not_graded else {}), **more}


@pytest.fixture
def home(tmp_path):
    a = tmp_path / "Calculus 1" / "Assignment 7"
    (a / paths.NOTES).mkdir(parents=True)
    course_settings.save(a.parent, "dana", {"moodle": {"mode": "none"}})
    (a / paths.INFO).write_text(json.dumps({"id": SHEET}), encoding="utf-8")
    return a


def put(a, works, approved=()):
    for n, x in works.items():
        if x is not None:
            (a / paths.NOTES / f"{n}.json").write_text(json.dumps(x, ensure_ascii=False), encoding="utf-8")
    grades.write_file(a / paths.GRADES, {n: {"number": n, "grade": schema.NO_GRADE, "approved": "dana" if n in approved else ""}
                                         for n in works})


def sent(a):
    return {n: r["grade"] for n, r in grades.to_moodle(a, grades.read(a)).items()}


def test_the_same_assignments_as_the_ones_with_instructions_of_their_own():
    assert grades.HAND_IN == set(calculus_rules.SHEETS)


def test_moodle_gets_the_number_on_the_first_page_in_every_case(home):
    works, page = {}, {}
    cases = itertools.product(("", calculus.PRINTED, "העבודה הוגשה כדף אחד ארוך"), (False, True), ((True, False), (False, False)))
    for i, (why, typed, done) in enumerate(cases, 1):
        n = f"{i:04d}"
        works[n] = note(done, typed, why)
        g = grade.Graded(points=[0, 0], comments=["", ""], mistakes=[[], []], unsure=[False] * 2, feedback="", marks=[], grade=None)
        g.submitted, g.typed, g.not_graded = list(done), typed, why
        page[n] = calculus.recommendation(g).split("המלצה: ")[1].split(".")[0]
    put(home, works, approved=works)
    assert sent(home) == page and set(page.values()) == {"0", "100"}


def test_a_zero_waits_for_a_person_and_a_work_without_notes_is_not_sent(home):
    put(home, {"0001": note(), "0002": note((False, False)), "0003": None})
    assert sent(home) == {"0001": "100", "0002": "", "0003": ""}
    assert moodle_table.compute(home)[1]["zero_waits"] == ["0002"]
    put(home, {"0002": note((False, False))}, approved=["0002"])
    assert sent(home) == {"0002": "0"}


def test_a_changed_note_is_read_again_and_a_person_who_graded_the_work_makes_it_100(home):
    typed = note(typed=True, not_graded=calculus.PRINTED)
    put(home, {"0001": typed}, approved=["0001"])
    assert sent(home) == {"0001": "0"}
    put(home, {"0001": {**typed, "reviewed": {"by": "dana", "points": [5, 0]}}}, approved=["0001"])
    assert sent(home) == {"0001": "100"}


def test_another_assignment_of_the_course_still_sends_nothing(home):
    put(home, {"0001": note()})
    (home / paths.INFO).write_text(json.dumps({"id": "999"}), encoding="utf-8")
    assert sent(home) == {"0001": ""} and moodle_table.compute(home) == ([], {})
