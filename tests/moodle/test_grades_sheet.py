"""`python -m moodle grades`: Moodle's grading worksheet filled on its own, in the format BGU Moodle read (LA5, 2026-12-13)."""
import csv

import pytest

from moodle import grades_sheet, paths, upload

KEY = [["number", "participant_id", "original_folder"],
       ["0001", "100", "a_100_assignsubmission_file"],
       ["0002", "200", "b_200_assignsubmission_file"],
       ["0003", "300", "c_300_assignsubmission_file"]]
HEADER = ["מזהה", "שם מלא", "מספר זיהוי", 'דוא"ל', "מצב", "ציונים", "ציון מירבי", "הציון ניתן לשינוי",
          "עדכון אחרון (הגשה)", "עדכון אחרון (ציון)", "הערות למשוב"]


def _write(path, rows, **kw):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f, **kw).writerows(rows)


def _row(pid, name):
    return [f"משתתף:{pid}", name, "123", "x@y", "הוגש למתן ציון", "", "100.00", "כן",
            "יום שני, 7 דצמבר 2026, 9:12 PM", "יום שני, 7 דצמבר 2026, 9:12 PM", ""]


@pytest.fixture
def assignment(tmp_path):
    a = tmp_path / "Assignment 5"
    a.mkdir()
    (a / paths.INFO).write_text('{"id": 3488631, "course": "Linear Algebra", "name": "Assignment 5"}', encoding="utf-8")
    _write(a / paths.KEY, KEY)
    _write(a / paths.GRADES, [["number", "grade", "feedback"],
                              ["0001", "86", "חסר כיוון אחד\nבשאלה 9."], ["0002", "100", "יפה"], ["0003", "150", ""]])
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    # Moodle's own file: a student with no submission too (row 4), quotes only where needed, LF line ends
    sheet = downloads / "ציונים-2141-הגשה 5 - דטרמיננטות-3488631.csv"
    _write(sheet, [HEADER, _row(200, "ב"), _row(100, "א"), _row(300, "ג"), _row(400, "ד")], lineterminator="\n")
    return a, sheet


def _read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def test_the_sheet_is_filled_by_participant_in_the_format_moodle_read(assignment):
    a, sheet = assignment
    rep = grades_sheet.prepare(a, sheet)
    out = rep["out"]
    assert out.parent == sheet.parent and out.name == "Grades for Moodle - 3488631 - ready to upload.csv"
    raw = out.read_bytes()
    assert raw.startswith("﻿מזהה,".encode("utf-8"))      # BOM, then the first header without quotes
    assert raw.count(b"\n") == raw.count(b"\r\n") == 5          # CRLF, one line per row
    rows = {r[0]: r for r in _read(out)}
    assert rows["משתתף:100"][5] == "86" and rows["משתתף:200"][5] == "100"
    assert rows["משתתף:300"][5] == "" and rows["משתתף:400"][5] == ""   # 150 is not a grade; 400 has none of ours
    assert all(r[10] == "" for k, r in rows.items() if k != "מזהה")      # grades only by default
    assert (rep["filled"], rep["grade_changes"], rep["skipped"]) == (2, 2, ["0003"])


def test_with_feedback_it_goes_on_one_line(assignment):
    a, sheet = assignment
    rep = grades_sheet.prepare(a, sheet, feedback=True)
    rows = {r[0]: r for r in _read(rep["out"])}
    assert rows["משתתף:100"][10] == "חסר כיוון אחד בשאלה 9."
    assert rep["out"].read_bytes().count(b"\n") == 5


def test_a_sheet_moodle_would_not_take_is_caught_and_removed(assignment, monkeypatch):
    a, sheet = assignment
    real = upload.write_sheet

    def quoted(path, rows):   # what the hand-made fix of 13.12 wrote: every cell in quotes
        real(path, rows)
        _write(path, _read(path), quoting=csv.QUOTE_ALL)

    monkeypatch.setattr(upload, "write_sheet", quoted)
    with pytest.raises(grades_sheet.SheetBroken, match="quotes"):
        grades_sheet.prepare(a, sheet)
    assert not grades_sheet.ready_path(sheet, "3488631").exists()


def test_a_grade_that_landed_on_another_student_is_caught(assignment, monkeypatch):
    a, sheet = assignment
    real = upload.write_sheet

    def shifted(path, rows):  # the grades one row off: the mistake that would give students each other's grades
        grades = [r[5] for r in rows[1:]]
        rows = [rows[0]] + [r[:5] + [g] + r[6:] for r, g in zip(rows[1:], grades[1:] + grades[:1])]
        real(path, rows)

    monkeypatch.setattr(upload, "write_sheet", shifted)
    with pytest.raises(grades_sheet.SheetBroken, match="grade"):
        grades_sheet.prepare(a, sheet)


def test_no_names_are_left_in_the_assignment_folder(assignment):
    a, sheet = assignment
    grades_sheet.prepare(a, sheet)
    kept = (a / paths.MOODLE_WORKSHEET).read_text(encoding="utf-8-sig")
    assert "משתתף:100" in kept and not any(n in kept for n in ("x@y", ",א,", ",ב,"))
    assert not (a / paths.UPLOAD / upload.GRADES_FOR_MOODLE).exists()


def test_done_deletes_both_sheets_and_nothing_else(assignment):
    a, sheet = assignment
    rep = grades_sheet.prepare(a, sheet)
    other = sheet.parent / "ציונים-2141-הגשה 4-3485323.csv"
    other.write_text("x", encoding="utf-8")
    gone = grades_sheet.done("3488631", sheet.parent)
    assert sorted(gone) == sorted([sheet.name, rep["out"].name])
    assert not sheet.exists() and not rep["out"].exists() and other.exists()


def test_the_steps_say_to_tick_the_box_and_how_many_changes_to_expect(assignment):
    a, sheet = assignment
    text = "\n".join(grades_sheet.steps(grades_sheet.prepare(a, sheet), "3488631"))
    assert grades_sheet.IGNORE_MODIFIED_BOX in text
    assert "מספר השינויים בציון הוא 2" in text and "--done" in text
