"""Grades for Moodle.csv: each grade next to the Moodle participant id, only when it is safe, and the upload uses it."""
import csv
from pathlib import Path

from moodle import moodle_table, paths
from moodle.upload import GRADES_FOR_MOODLE, prepare_upload

KEY = [
    ["number", "anon_file", "participant_id", "original_folder", "original_file"],
    ["0001", "0001.pdf", "100", "אב_100_assignsubmission_file", "a.pdf"],
    ["0002", "0002.pdf", "200", "בת_200_assignsubmission_file", "b.pdf"],
    ["0003", "0003.pdf", "300", "גד_300_assignsubmission_file", "c.pdf"],
]


def write_csv(path: Path, rows: list[list[str]]) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)


def table(a: Path) -> dict[str, dict]:
    return {r["number"]: r for r in moodle_table.read(a)}


def test_each_grade_sits_next_to_its_moodle_participant(tmp_path):
    write_csv(tmp_path / paths.KEY, KEY)
    write_csv(tmp_path / paths.GRADES, [["number", "grade", "feedback", "approved"],
                                        ["2", "90", "טוב", "dana 2026-11-10 10:00"], ["0001", "70.5", "", ""]])
    rep = moodle_table.build(tmp_path)
    assert rep["rows"] == 2 and rep["left_out"] == {} and rep["written"]
    t = table(tmp_path)
    assert t["0002"]["participant_id"] == "200" and t["0002"]["moodle_identifier"] == "Participant 200"
    assert (t["0002"]["grade"], t["0002"]["feedback"], t["0002"]["max_grade"]) == ("90", "טוב", "100")
    assert t["0002"]["approved"].startswith("dana") and t["0001"]["grade"] == "70.5"
    assert "0003" not in t  # not graded yet
    # nothing changed: the file is not written again
    assert not moodle_table.build(tmp_path)["written"]


def test_the_table_follows_the_merged_grades_an_edit_wins(tmp_path):
    write_csv(tmp_path / paths.KEY, KEY)
    write_csv(tmp_path / paths.GRADES_BY.format("a"), [["number", "grade", "graded_at"], ["0001", "60", "2026-11-10T10:00:00"]])
    write_csv(tmp_path / paths.GRADES_BY.format("b"), [["number", "grade", "graded_at", "approved"],
                                                       ["0001", "95", "2026-11-10T11:00:00", "b 2026-11-10 11:00"]])
    moodle_table.build(tmp_path)
    assert table(tmp_path)["0001"]["grade"] == "95"


def test_what_cannot_be_tied_to_one_student_never_goes_in(tmp_path):
    bad_key = KEY + [["0002", "0002-2.pdf", "999", "בת_999_assignsubmission_file", "b2.pdf"]]  # 0002 with two participants
    write_csv(tmp_path / paths.KEY, bad_key)
    write_csv(tmp_path / paths.GRADES, [["number", "grade"], ["0001", "80"], ["0002", "90"], ["0003", "130"], ["0009", "50"]])
    rep = moodle_table.build(tmp_path)
    assert set(table(tmp_path)) == {"0001"}
    assert rep["left_out"] == {"key_problem": ["0002"], "invalid_grade": ["0003"], "no_participant": ["0009"]}


def test_the_max_grade_comes_from_the_assignment(tmp_path):
    write_csv(tmp_path / paths.KEY, KEY)
    (tmp_path / paths.INFO).write_text('{"max_grade": 10}', encoding="utf-8")
    write_csv(tmp_path / paths.GRADES, [["number", "grade"], ["0001", "9"], ["0002", "11"]])
    rep = moodle_table.build(tmp_path)
    assert table(tmp_path)["0001"]["max_grade"] == "10" and rep["left_out"] == {"invalid_grade": ["0002"]}


def test_a_conflict_copy_of_the_table_is_removed(tmp_path):
    write_csv(tmp_path / paths.KEY, KEY)
    write_csv(tmp_path / paths.GRADES, [["number", "grade"], ["0001", "80"]])
    (tmp_path / "Grades for Moodle-DESKTOP-ABC.csv").write_text("old", encoding="utf-8")
    moodle_table.build(tmp_path)
    assert not (tmp_path / "Grades for Moodle-DESKTOP-ABC.csv").exists() and (tmp_path / paths.MOODLE_TABLE).exists()


def test_the_upload_fills_moodles_worksheet_from_the_table(tmp_path):
    write_csv(tmp_path / paths.KEY, KEY)
    write_csv(tmp_path / paths.GRADES, [["number", "grade", "feedback"], ["0001", "70", "א"], ["0002", "90", "ב"], ["0003", "150", ""]])
    write_csv(tmp_path / "worksheet.csv", [["מזהה", "שם מלא", "ציון", "ציון מירבי", "הערות למשוב"],
                                           ["משתתף 200", "x", "", "100", ""], ["משתתף 300", "y", "", "100", ""],
                                           ["משתתף 100", "z", "", "100", ""]])
    rep = prepare_upload(tmp_path, tmp_path / "worksheet.csv")
    assert rep["moodle_table"]["rows"] == 2 and rep["grades_filled"] == 2 and rep["grades_skipped_invalid"] == ["0003"]
    with open(tmp_path / paths.UPLOAD / GRADES_FOR_MOODLE, encoding="utf-8-sig") as f:
        rows = {r[0]: r for r in csv.reader(f)}
    assert rows["משתתף 200"][2:5:2] == ["90", ""]  # grades only: the feedback column stays as Moodle gave it (LA5, 2026-12-13) and rows["משתתף 100"][2] == "70" and rows["משתתף 300"][2] == ""
    assert table(tmp_path)["0002"]["grade"] == "90"  # the table was built by the upload


SHEET = [["Identifier", "Full name", "Email address", "ID number", "Status", "Grade", "Maximum grade",
          "Grade can be changed", "Last modified (grade)", "Feedback comments"],
         ["Participant 200", "בת כהן", "bat@post.bgu.ac.il", "123456789", "Submitted", "", "100", "Yes", "-", ""],
         ["Participant 100", "אב לוי", "av@post.bgu.ac.il", "987654321", "Submitted", "", "100", "Yes", "-", ""],
         ["Participant 300", "גד", "gad@post.bgu.ac.il", "111111111", "No submission", "", "100", "Yes", "-", ""]]


def test_the_worksheet_from_the_pull_keeps_nothing_that_identifies_a_person_and_fills_from_the_grades(tmp_path):
    write_csv(tmp_path / paths.KEY, KEY)
    write_csv(tmp_path / paths.GRADES, [["number", "grade", "feedback"], ["0002", "90", "טוב"]])
    downloaded = tmp_path / "Grading worksheet-1.csv"
    write_csv(downloaded, SHEET)
    rep = moodle_table.save_worksheet(tmp_path, downloaded)
    assert rep["rows"] == 3
    text = moodle_table.worksheet_path(tmp_path).read_text(encoding="utf-8-sig")
    for private in ("בת כהן", "bat@", "123456789", "av@", "987654321", "גד"):
        assert private not in text
    rows = {r[0]: r for r in csv.reader(text.splitlines())}
    assert rows["Identifier"] == SHEET[0]  # Moodle's columns stay, in Moodle's order
    assert rows["Participant 200"][5] == "90" and rows["Participant 200"][9] == "טוב" and rows["Participant 200"][8] == "-"
    assert rows["Participant 100"][5] == ""  # no grade yet
    # every grade fills it again
    write_csv(tmp_path / paths.GRADES, [["number", "grade", "feedback"], ["0002", "95", "טוב מאוד"], ["0001", "70", ""]])
    assert moodle_table.build(tmp_path)["worksheet"] == 2
    rows = {r[0]: r for r in csv.reader(moodle_table.worksheet_path(tmp_path).read_text(encoding="utf-8-sig").splitlines())}
    assert (rows["Participant 200"][5], rows["Participant 200"][9], rows["Participant 100"][5]) == ("95", "טוב מאוד", "70")


def test_a_file_that_is_not_a_worksheet_is_refused(tmp_path):
    bad = tmp_path / "x.csv"
    write_csv(bad, [["Name", "Grade"], ["בת כהן", "90"]])
    import pytest
    with pytest.raises(ValueError):
        moodle_table.save_worksheet(tmp_path, bad)
    assert not moodle_table.worksheet_path(tmp_path).exists()


def test_an_assignment_graded_on_submission_sends_the_course_grade_and_keeps_the_rubrics_in_the_files(tmp_path):
    # The assignment's policy ("מדיניות ציון - PDF ומודל", Matan 2026-11-18): Moodle gets the grade by the parts handed
    # in (course_grade, written by grading), 0 for a work identical to another's; the student sees the rubric's grade
    # in the PDF. On 2026-11-18 main still sent the rubric's grade (LA Assignment 0: 566 of 619 grades differ)
    import json
    from moodle import grades
    from moodle.upload import read_results
    write_csv(tmp_path / paths.KEY, KEY)
    (tmp_path / paths.INFO).write_text('{"max_grade": 100, "moodle_grade": {"basis": "submission"}}', encoding="utf-8")
    write_csv(tmp_path / paths.GRADES, [["number", "grade", "feedback", "course_grade"], ["0001", "81", "טוב", "80"],
                                        ["0002", "40", "", "100"], ["0003", ""], ["0004", "90", "", ""]])
    moodle_table.build(tmp_path)
    t = table(tmp_path)
    assert (t["0001"]["grade"], t["0002"]["grade"]) == ("80", "100") and "0003" not in t  # 0003: not graded yet
    assert "0004" not in t  # graded before the policy, no course grade: left out, never the rubric's 90 instead
    sent = read_results(tmp_path)
    assert sent["0001"]["grade"] == "80" and sent["0001"]["feedback"] == "טוב" and not sent["0003"]["grade"]
    assert not sent["0004"]["grade"]
    assert grades.read(tmp_path)["0001"]["grade"] == "81"  # the grades files keep the rubric's grade
    # the copying check found 0001 and 0002 identical (the same pages): both get 0
    (tmp_path / paths.COPYING).write_text(json.dumps({"pairs": [
        {"a": "0001", "b": "0002", "level": "strong", "reasons": [{"kind": "page", "pages": [[1, 1, 0]]}]},
        {"a": "0001", "b": "0004", "level": "weak", "reasons": [{"kind": "author"}]}]}), encoding="utf-8")
    moodle_table.build(tmp_path)
    assert (table(tmp_path)["0001"]["grade"], table(tmp_path)["0002"]["grade"]) == ("0", "0")
    assert read_results(tmp_path)["0002"]["grade"] == "0" and grades.identical(tmp_path) == {"0001": ["0002"], "0002": ["0001"]}
    (tmp_path / paths.INFO).write_text('{"max_grade": 100}', encoding="utf-8")  # without the policy: the rubric's grade
    moodle_table.build(tmp_path)
    assert table(tmp_path)["0001"]["grade"] == "81" and read_results(tmp_path)["0001"]["grade"] == "81"


def test_the_grade_column_named_tziyunim_is_found():
    """LA4's worksheet (2026-12-03) calls the grade column "ציונים": every grade edit failed to update the table."""
    from moodle import upload
    header = ["מזהה", "שם מלא", "מצב", "ציונים", "ציון מירבי", "הערות למשוב"]
    assert upload.find_column(header, upload.GRADE_HEADERS) == 3


def test_the_cli_prints_only_the_kinds_left_out_that_have_works(tmp_path, monkeypatch, capsys):
    """python -m moodle table: a course with no settings prints exactly what it printed before the course settings
    (no line for "before_share", nor for any kind with nobody in it)."""
    import json
    import sys

    from moodle import __main__ as cli
    from tests.layout import PERIOD
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path))
    a = tmp_path / PERIOD / "Course" / "Assignment 1"  # the layout of #201: commands find assignments only in a semester
    a.mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({"id": "3438636", "title": "הגשה 1"}, ensure_ascii=False), encoding="utf-8")
    write_csv(a / paths.KEY, KEY)
    write_csv(a / paths.GRADES, [["number", "grade", "feedback", "approved"], ["0001", "80", "", ""], ["0002", "90", "", ""]])
    monkeypatch.setattr(sys, "argv", ["moodle", "table", "3438636"])
    cli.main()
    assert capsys.readouterr().out.splitlines() == [f"{paths.MOODLE_TABLE}: 2 ציונים, כל אחד ליד מזהה המשתתף שלו במודל"]
    write_csv(a / paths.GRADES, [["number", "grade", "feedback", "approved"], ["0001", "80", "", ""], ["0009", "70", "", ""]])
    cli.main()
    assert capsys.readouterr().out.splitlines() == [f"{paths.MOODLE_TABLE}: 1 ציונים, כל אחד ליד מזהה המשתתף שלו במודל",
                                                    "לא נכנסו (אין להם מזהה משתתף בטבלת המפתח): 0009"]
