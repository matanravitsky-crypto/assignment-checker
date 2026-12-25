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


def _details(a, **change):
    import json
    d = json.loads((a / paths.INFO).read_text(encoding="utf-8"))
    d.update(change)
    (a / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def test_the_code_of_this_checkout_does_not_change_it(assignment, monkeypatch):
    # ruling T14-fp-material: only the folder's material counts. A new default option, a reworded universal rule and a
    # reworded course-rules text (all in code) leave it as it was
    import json
    from grading import course_rules, options
    d = json.loads((assignment / paths.INFO).read_text(encoding="utf-8"))
    _details(assignment, grading_options={"ink_guard": True}, rubric={**d["rubric"], "notes": "הערות המחוון"})
    before = grade.context_fingerprint(assignment)
    monkeypatch.setattr(options, "DEFAULTS", {**options.DEFAULTS, "a_new_option_of_main": 1})
    assert grade.context_fingerprint(assignment) == before
    real = grade.with_universal_rules
    monkeypatch.setattr(grade, "with_universal_rules", lambda text: real(text) + "\nכלל חדש בקוד")
    assert grade.context_fingerprint(assignment) == before
    assert "כלל חדש בקוד" in grade.load_context(assignment).rubric_text      # the patch is real: grading sees it, the fingerprint does not
    course_settings.save(assignment.parent, "בודקת", {"level": "strict"})
    strict = grade.context_fingerprint(assignment)
    monkeypatch.setattr(course_rules, "text", lambda *a, **k: "ניסוח אחר של הכללים")
    assert grade.context_fingerprint(assignment) == strict


def test_the_details_of_the_folder_do_change_it(assignment):
    seen = {grade.context_fingerprint(assignment)}
    changes = ({"grading_options": {"ink_guard": True}}, {"submission_rules": ["קובץ אחד"]},
               {"grading_instructions": "תעדיפו דרך אחרת"}, {"max_grade": 90})
    for i, change in enumerate(changes, start=2):
        _details(assignment, **change)
        seen.add(grade.context_fingerprint(assignment))
        assert len(seen) == i, change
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


def _details(a, **change):
    import json
    d = json.loads((a / paths.INFO).read_text(encoding="utf-8"))
    d.update(change)
    (a / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def test_the_code_of_this_checkout_does_not_change_it(assignment, monkeypatch):
    # ruling T14-fp-material: only the folder's material counts. A new default option, a reworded universal rule and a
    # reworded course-rules text (all in code) leave it as it was
    import json
    from grading import course_rules, options
    d = json.loads((assignment / paths.INFO).read_text(encoding="utf-8"))
    _details(assignment, grading_options={"ink_guard": True}, rubric={**d["rubric"], "notes": "הערות המחוון"})
    before = grade.context_fingerprint(assignment)
    monkeypatch.setattr(options, "DEFAULTS", {**options.DEFAULTS, "a_new_option_of_main": 1})
    assert grade.context_fingerprint(assignment) == before
    real = grade.with_universal_rules
    monkeypatch.setattr(grade, "with_universal_rules", lambda text: real(text) + "\nכלל חדש בקוד")
    assert grade.context_fingerprint(assignment) == before
    assert "כלל חדש בקוד" in grade.load_context(assignment).rubric_text      # the patch is real: grading sees it, the fingerprint does not
    course_settings.save(assignment.parent, "בודקת", {"level": "strict"})
    strict = grade.context_fingerprint(assignment)
    monkeypatch.setattr(course_rules, "text", lambda *a, **k: "ניסוח אחר של הכללים")
    assert grade.context_fingerprint(assignment) == strict


def test_the_details_of_the_folder_do_change_it(assignment):
    seen = {grade.context_fingerprint(assignment)}
    for change in ({"grading_options": {"ink_guard": True}}, {"submission_rules": ["קובץ אחד"]},
                   {"grading_instructions": "תעדיפו דרך אחרת"}, {"max_grade": 90}):
        _details(assignment, **change)
        seen.add(grade.context_fingerprint(assignment))
        assert len(seen) > 1 and len(seen) == 2 + list(({"grading_options": 0, "submission_rules": 1, "grading_instructions": 2, "max_grade": 3})).index(next(iter(change))), change
    assert len(seen) == 5
    (assignment / paths.OFFICIAL_KEY_TEXT).write_text("מכוון", encoding="utf-8")
    seen.add(grade.context_fingerprint(assignment))
    assert len(seen) == 6


def test_an_unreadable_file_leaves_the_notes_unknown_and_never_fails_the_run(assignment, fake_ask, monkeypatch):
    def boom(a):
        raise PermissionError("locked by OneDrive")
    monkeypatch.setattr(grade, "context_fingerprint", boom)
    note = graded(assignment, fake_ask)
    assert "rubric_fp" not in note and note["points"]


def test_the_course_settings_count_as_stored_not_as_the_code_defaults_them(assignment, monkeypatch):
    # ruling T14-settings: a new course-setting key added to the code's DEFAULT does not move it, a stored change does
    before = grade.context_fingerprint(assignment)
    monkeypatch.setattr(course_settings, "DEFAULT", {**course_settings.DEFAULT, "a_new_setting_of_main": 1})
    assert grade.context_fingerprint(assignment) == before
    course_settings.save(assignment.parent, "בודקת", {"level": "strict"})
    stored = grade.context_fingerprint(assignment)
    assert stored != before
    monkeypatch.setattr(course_settings, "DEFAULT", {**course_settings.DEFAULT, "another_new_setting": 2})
    assert grade.context_fingerprint(assignment) == stored
    course_settings.save(assignment.parent, "בודקת", {"level": "normal"})
    assert grade.context_fingerprint(assignment) not in (before, stored), "a stored change, even back to the default level, is a change"
