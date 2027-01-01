"""The check after an upload (moodle/moodle_verify.py): what the script read from Moodle against what was sent, by
number and participant id. Every case here is something Moodle did on a real run, or something that must never pass
quietly: a file with another student, a file Moodle left out, a filter that hid most of the table."""
import csv
import hashlib
import json

import pytest

from moodle import moodle_verify, paths, send_grades, upload_log
from moodle.moodle_verify import CannotVerify, check, mark_missing, read, report_text, summary, write

STUDENTS = {"0001": "101", "0002": "102", "0003": "103", "0004": "104"}  # number -> participant id


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def marked(n: str) -> bytes:
    return b"%PDF marked " + n.encode()


def handed_in(n: str) -> bytes:
    return b"%PDF handed in by " + n.encode()


@pytest.fixture
def a(tmp_path):
    """An assignment whose four marked files and four grades went up, as the logs say."""
    d = tmp_path / "A"
    for sub in (paths.TO_GRADE, paths.MARKED, paths.UPLOAD):
        (d / sub).mkdir(parents=True)
    with (d / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["number", "anon_file", "participant_id", "original_folder", "original_file"])
        w.writeheader()
        for n, pid in STUDENTS.items():
            (d / paths.TO_GRADE / f"{n}.pdf").write_bytes(handed_in(n))
            w.writerow({"number": n, "anon_file": f"{n}.pdf", "participant_id": pid,
                        "original_folder": f"x_{pid}_assignsubmission_file", "original_file": "hw.pdf"})
    with (d / paths.UPLOAD / upload_log.LOG_FILE).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=upload_log.LOG_FIELDS)
        w.writeheader()
        for n in STUDENTS:
            w.writerow({"number": n, "file": f"{n}.pdf", "sha256": sha(marked(n)), "zip": "Graded - part 01.zip",
                        "uploaded_at": "2026-12-21T10:00:00", "by": "me (PC)"})
    send_grades.append_log(d, [{"number": n, "grade": str(60 + 10 * i), "feedback_sha256": "", "uploaded_at": "2026-12-21T10:05:00",
                                "by": "me (PC)"} for i, n in enumerate(STUDENTS)])
    return d


def moodle(a, change=lambda rows, grades: None, header=("Identifier", "Full name", "Email address", "Grade")):
    """What the script brings from a Moodle where everything went right: (the worksheet's path, the table's rows)."""
    rows = {n: {"email": f"s{pid}@post.example", "feedback": [{"sha256": sha(marked(n)), "size": len(marked(n))}],
                "submission": [{"sha256": sha(handed_in(n)), "size": len(handed_in(n))}]} for n, pid in STUDENTS.items()}
    grades = {n: f"{60 + 10 * i}.00" for i, n in enumerate(STUDENTS)}
    change(rows, grades)
    sheet = a / "worksheet.csv"
    with sheet.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for n, pid in STUDENTS.items():
            if n in grades:  # a student who left the assignment is not in the worksheet at all
                w.writerow([f"Participant {pid}", "x", f"s{pid}@post.example", grades[n]])
    return sheet, [r for r in rows.values() if r is not None]


def test_everything_in_its_place_is_ok_and_complete(a):
    rep = check(a, *moodle(a))
    assert rep["ok"] is True and rep["complete"] is True
    assert rep["files"]["ok"] == rep["grades"]["ok"] == rep["submissions"]["same"] == ["0001", "0002", "0003", "0004"]
    assert rep["moodle_rows"] == 4 and rep["worksheet_rows"] == 4 and rep["wrong_student"] == [] and rep["table_view"] == ""
    assert "אין חריגות" in summary(rep)


def test_a_file_moodle_left_out_is_missing_and_never_complete(a):
    # BGU, 21.12: 3 of 1000 files were not there after imports that said they took everything
    def change(rows, grades):
        rows["0003"]["feedback"] = []
    rep = check(a, *moodle(a, change))
    assert rep["files"]["missing"] == ["0003"] and rep["files"]["ok"] == ["0001", "0002", "0004"]
    assert rep["ok"] is True and rep["complete"] is False  # nothing is with a wrong student, and not everything is there
    assert "קובץ משוב שמודל לא קיבל: 1" in summary(rep) and "0003" in report_text(rep)


def test_a_missing_file_goes_back_to_waiting_for_upload(a):
    def change(rows, grades):
        rows["0003"]["feedback"] = []
    rep = check(a, *moodle(a, change))
    assert mark_missing(a, rep) == 1
    now = upload_log.last_hashes(a)
    assert now["0003.pdf"] == "" and now["0001.pdf"] == sha(marked("0001"))  # only that one is "not uploaded" again
    assert mark_missing(a, rep) == 0  # asked twice: taken back once


def test_the_file_of_one_student_with_another_is_never_ok(a):
    def change(rows, grades):
        rows["0001"]["feedback"], rows["0002"]["feedback"] = rows["0002"]["feedback"], rows["0001"]["feedback"]
    rep = check(a, *moodle(a, change))
    assert rep["ok"] is False and rep["complete"] is False
    assert sorted(rep["wrong_student"]) == [["0001", "0002"], ["0002", "0001"]]  # whose file, with whom
    assert rep["files"]["different"] == ["0001", "0002"]
    assert "קובץ אצל סטודנט אחר: 2" in summary(rep) and "לא תקין" in report_text(rep)


def test_a_second_file_of_someone_else_next_to_the_right_one_is_caught(a):
    def change(rows, grades):
        rows["0004"]["feedback"] = rows["0004"]["feedback"] + rows["0001"]["feedback"]
    rep = check(a, *moodle(a, change))
    assert rep["files"]["ok"] == ["0001", "0002", "0003", "0004"]  # each has their own
    assert rep["wrong_student"] == [["0001", "0004"]] and rep["ok"] is False  # and one also holds another's


def test_other_bytes_than_what_was_sent_is_different(a):
    def change(rows, grades):
        rows["0002"]["feedback"] = [{"sha256": sha(b"an older feedback"), "size": 17}]
    rep = check(a, *moodle(a, change))
    assert rep["files"]["different"] == ["0002"] and rep["ok"] is False and rep["wrong_student"] == []


def test_a_filter_left_on_the_table_is_not_seen_and_says_how_many_rows(a):
    # BGU, 21.12: with "requires grading" on, the table showed 8 of 1122 students, and nothing looked wrong
    def change(rows, grades):
        rows["0002"] = rows["0003"] = rows["0004"] = None
    sheet, rows = moodle(a, change)
    rep = check(a, sheet, rows, view='{"filter":"requiregrading"}')
    assert rep["files"]["not_seen"] == ["0002", "0003", "0004"] and rep["files"]["missing"] == []
    assert rep["complete"] is False and rep["moodle_rows"] == 1 and rep["worksheet_rows"] == 4
    assert rep["table_view"] == '{"filter":"requiregrading"}'
    assert "הציגה רק 1 מתוך 4" in summary(rep) and "requiregrading" in summary(rep)
    assert mark_missing(a, rep) == 0  # not seen is not missing: nothing goes up twice because of a filter


def test_a_file_that_could_not_be_read_is_unread_not_missing(a):
    def change(rows, grades):
        rows["0002"]["feedback"] = [{"error": True}]
        rows["0003"]["submission"] = [{"error": True}]
    rep = check(a, *moodle(a, change))
    assert rep["files"]["unread"] == ["0002"] and rep["files"]["missing"] == [] and rep["complete"] is False
    assert rep["submissions"]["unread"] == ["0003"] and rep["submissions"]["changed"] == []


def test_a_grade_that_differs_or_did_not_register(a):
    def change(rows, grades):
        grades["0001"] = "61.00"
        grades["0002"] = ""
        grades["0003"] = "80,00"  # a comma for the decimal point is the same grade
        grades["0004"] = "-"
    rep = check(a, *moodle(a, change))
    assert rep["grades"]["different"] == ["0001"] and rep["grades"]["empty"] == ["0002", "0004"] and rep["grades"]["ok"] == ["0003"]
    assert rep["ok"] is False and "ציון שונה: 1" in summary(rep) and "ציון שלא נקלט: 2" in summary(rep)


def test_grades_that_did_not_register_alone_are_not_complete(a):
    def change(rows, grades):
        grades["0002"] = ""
    rep = check(a, *moodle(a, change))
    assert rep["ok"] is True and rep["complete"] is False


def test_a_student_who_left_the_assignment_is_named_as_such(a):
    def change(rows, grades):
        rows["0004"] = None
        del grades["0004"]
    rep = check(a, *moodle(a, change))
    assert rep["files"]["not_in_moodle"] == ["0004"] and rep["grades"]["not_in_moodle"] == ["0004"]
    assert rep["files"]["not_seen"] == [] and rep["ok"] is True and rep["complete"] is True  # nothing more can be done


def test_a_submission_that_changed_since_the_pull_is_for_a_person(a):
    # LA6, 21.12: one work (0219) held another submission in Moodle than the one that was graded
    def change(rows, grades):
        rows["0002"]["submission"] = [{"sha256": sha(b"handed in again"), "size": 15}]
        rows["0003"]["submission"] = []
    rep = check(a, *moodle(a, change))
    assert rep["submissions"]["changed"] == ["0002"] and rep["submissions"]["none_in_moodle"] == ["0003"]
    assert rep["submissions"]["same"] == ["0001", "0004"] and "הגשה שהשתנתה מאז המשיכה: 1" in summary(rep)
    assert "0002" in report_text(rep)


def test_a_work_of_two_files_needs_both_in_moodle(a):
    (a / paths.TO_GRADE / "0001-2.pdf").write_bytes(b"%PDF second file")
    with (a / paths.KEY).open("a", encoding="utf-8-sig", newline="") as fh:
        csv.writer(fh).writerow(["0001", "0001-2.pdf", "101", "x_101_assignsubmission_file", "b.pdf"])
    rep = check(a, *moodle(a))
    assert "0001" in rep["submissions"]["changed"]  # Moodle shows one file of the two that were graded

    def change(rows, grades):
        rows["0001"]["submission"].append({"sha256": sha(b"%PDF second file"), "size": 16})
    assert "0001" in check(a, *moodle(a, change))["submissions"]["same"]


def test_without_submissions_only_files_and_grades_are_compared(a):
    rep = check(a, *moodle(a), submissions=False)
    assert rep["submissions"] is None and rep["ok"] is True and "זהות להגשה" not in summary(rep)
    assert "ההגשה עצמה" not in report_text(rep)


def test_two_students_with_one_email_are_tied_to_nobody(a):
    sheet, rows = moodle(a)
    text = sheet.read_text(encoding="utf-8-sig").replace("s102@post.example", "s101@post.example")
    sheet.write_text(text, encoding="utf-8-sig")
    rep = check(a, sheet, rows)
    assert rep["shared_emails"] == 1 and rep["files"]["not_seen"] == ["0001", "0002"]  # never a guess between the two
    assert rep["files"]["ok"] == ["0003", "0004"] and rep["complete"] is False and rep["wrong_student"] == []


def test_rows_with_no_email_or_twice_the_same_are_counted_and_not_used(a):
    def change(rows, grades):
        rows["0001"]["email"] = None
        rows["0005"] = dict(rows["0002"])
    rep = check(a, *moodle(a, change))
    assert rep["rows_not_tied"] == 2 and rep["files"]["not_seen"] == ["0001"] and rep["moodle_rows"] == 3


def test_emails_are_matched_whatever_their_case(a):
    def change(rows, grades):
        rows["0001"]["email"] = "S101@Post.Example"
    assert check(a, *moodle(a, change))["complete"] is True


def test_a_hebrew_worksheet_is_read_by_its_columns(a):
    header = ("מזהה", "שם מלא", "כתובת דואר אלקטרוני", "ציון")
    assert check(a, *moodle(a, header=header))["complete"] is True


@pytest.mark.parametrize("sheet", ["", "Identifier,Full name,Grade\r\nParticipant 101,x,70\r\n"])
def test_a_worksheet_that_cannot_tie_rows_to_students_is_not_a_pass(a, sheet):
    path, rows = moodle(a)
    path.write_text(sheet, encoding="utf-8-sig")
    with pytest.raises(CannotVerify):
        check(a, path, rows)


@pytest.mark.parametrize("rows", [[], None, "x", [None, 7, {"email": "nobody@post.example"}]])
def test_a_table_with_nothing_usable_is_not_a_pass(a, rows):
    with pytest.raises(CannotVerify):
        check(a, moodle(a)[0], rows)


def test_junk_instead_of_hashes_never_counts_as_a_file(a):
    def change(rows, grades):
        rows["0001"]["feedback"] = [{"sha256": "x" * 64, "size": 1}, "text", None]
        rows["0002"]["feedback"] = "not a list of files"
    rep = check(a, *moodle(a, change))
    assert "0001" not in rep["files"]["ok"] and "0002" not in rep["files"]["ok"] and rep["complete"] is False


def test_the_saved_report_holds_numbers_only(a):
    rep = check(a, *moodle(a))
    write(a, rep)
    saved = (a / paths.UPLOAD_VERIFICATION).read_text(encoding="utf-8") + (a / paths.UPLOAD_VERIFICATION_REPORT).read_text(encoding="utf-8")
    assert "@" not in saved and "post.example" not in saved and "Participant" not in saved
    assert read(a)["files"]["ok"] == rep["files"]["ok"] and json.loads((a / paths.UPLOAD_VERIFICATION).read_text(encoding="utf-8"))["ok"] is True


def test_no_report_yet_reads_as_none(a):
    assert read(a) is None
    (a / paths.UPLOAD_VERIFICATION).write_text("{ cut", encoding="utf-8")
    assert read(a) is None


def test_a_file_uploaded_twice_is_compared_with_its_last_upload(a):
    with (a / paths.UPLOAD / upload_log.LOG_FILE).open("a", encoding="utf-8-sig", newline="") as fh:
        csv.DictWriter(fh, fieldnames=upload_log.LOG_FIELDS).writerow(
            {"number": "0001", "file": "0001.pdf", "sha256": sha(b"the corrected file"), "zip": "Graded - part 01.zip",
             "uploaded_at": "2026-12-22T09:00:00", "by": "me (PC)"})
    rep = check(a, *moodle(a))
    assert rep["files"]["different"] == ["0001"]  # Moodle still holds the first one

    def change(rows, grades):
        rows["0001"]["feedback"] = [{"sha256": sha(b"the corrected file"), "size": 18}]
    assert check(a, *moodle(a, change))["complete"] is True


def test_what_counts_as_an_email(a):
    assert moodle_verify.EMAIL.match("a.b+c@post.bgu.ac.il") and not moodle_verify.EMAIL.match("a b@x")
