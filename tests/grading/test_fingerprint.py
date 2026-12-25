"""rubric_fp: a note's record of which material graded it (grade.context_fingerprint), written by every grading run."""
from __future__ import annotations

import re

from grading import grade
from moodle import course_settings, paths


def graded(a, fake_ask, **kw):
    rep = grade.grade_assignment(a, ["0001"], ask=fake_ask, model="m", who="בודקת", **kw)
    assert rep.graded == ["0001"], rep
    return grade.read_notes(a, "0001")


def test_the_fingerprint_follows_the_material(assignment):
    fp = grade.context_fingerprint(assignment)
    assert re.fullmatch(r"[0-9a-f]{16}", fp)
    assert fp == grade.context_fingerprint(assignment)
    seen = {fp}
    ped = assignment / paths.PEDAGOGY[1]
    ped.mkdir(parents=True, exist_ok=True)
    (ped / "Rubric.md").write_text("# מחוון\nהורדה של 5 על חסר נימוק\n", encoding="utf-8")
    seen.add(grade.context_fingerprint(assignment))
    assert len(seen) == 2, "a new Rubric.md"
    (ped / "Rubric.md").write_text("# מחוון\nהורדה של 6 על חסר נימוק\n", encoding="utf-8")
    seen.add(grade.context_fingerprint(assignment))
    assert len(seen) == 3, "an edited Rubric.md"
    (assignment / paths.OFFICIAL_KEY_TEXT).write_text("המכוון: תשובה 7", encoding="utf-8")
    seen.add(grade.context_fingerprint(assignment))
    assert len(seen) == 4, "an Official key.txt"
    course_settings.save(assignment.parent, "בודקת", {"level": "strict"})
    seen.add(grade.context_fingerprint(assignment))
    assert len(seen) == 5, "course settings level strict"


def test_the_questions_points_and_options_are_in_it(assignment):
    import json
    before = grade.context_fingerprint(assignment)
    d = json.loads((assignment / paths.INFO).read_text(encoding="utf-8"))
    d["rubric"]["questions"][0]["points"] = 60
    (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    assert grade.context_fingerprint(assignment) != before


def test_run_instructions_do_not_change_it(assignment, fake_ask):
    plain = graded(assignment, fake_ask)["rubric_fp"]
    with_instructions = graded(assignment, fake_ask, instructions="x")["rubric_fp"]
    assert plain == with_instructions == grade.context_fingerprint(assignment)


def test_every_graded_note_has_it(graded_assignment):
    fp = grade.context_fingerprint(graded_assignment)
    for n in ("0001", "0002", "0003"):
        assert grade.read_notes(graded_assignment, n)["rubric_fp"] == fp, n


def test_graded_notes_without_a_fingerprint_are_as_before(assignment, fake_ask):
    graded(assignment, fake_ask)
    g = grade.Graded(points=[50.0, 50.0], comments=["", ""], grade=100.0, feedback="f", marks=[],
                     mistakes=[[], []], unsure=[False, False])
    plain = grade.graded_notes(g, "m", "code")
    assert "rubric_fp" not in plain and "rubric_fp" not in grade.graded_notes(g, "m", "code", "")
    stamped = grade.graded_notes(g, "m", "code", "ab12cd34ab12cd34")
    assert stamped["rubric_fp"] == "ab12cd34ab12cd34"
    assert set(stamped) - {"rubric_fp"} == set(plain)
