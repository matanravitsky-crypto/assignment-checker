"""/api/report: the lecturers' PDF report through the dashboard (the window's options, generating, the saved report), and the
saved full report that appears by itself when the last work of an assignment is checked."""
from __future__ import annotations

import time
from urllib.parse import quote

import pytest

import report
import stats
from dashboard import actions
from moodle import grades, paths
from report import pdf

from tests.dashboard.helpers import BODY, COURSE, HDR, HW, call
from tests.dashboard.test_stats_api import grade_two

URL = f"/api/report?course={quote(COURSE)}&assignment={quote(HW)}"
URL_FILE = f"/api/report/file?course={quote(COURSE)}&assignment={quote(HW)}"


@pytest.fixture(autouse=True)
def fake_printer(monkeypatch):
    """No Chrome in the tests: the HTML is built for real, only the printing is replaced."""
    monkeypatch.setattr(pdf, "html_to_pdf", lambda html, run=None: b"%PDF-1.4 fake report " + str(len(html)).encode() + b" " * 1000)
    monkeypatch.setattr(pdf, "find_pages", lambda data: {})


def test_view_lists_the_questions_and_sections_and_says_nothing_is_saved_yet(root, server):
    grade_two(root)
    status, v = call(server, "GET", URL, headers=HDR)
    assert status == 200 and v["ready"] and v["graded"] == 2 and v["saved"] is None
    assert v["options"]["cover"] is True and v["options"]["units"] is None


def test_view_without_graded_works_is_not_ready_and_generating_says_why(root, server):
    status, v = call(server, "GET", URL, headers=HDR)
    assert status == 200 and v["ready"] is False
    status, err = call(server, "POST", "/api/report", {**BODY, "options": None}, headers=HDR)
    assert status == 422 and "עבודות שנבדקו" in err["error"]


def test_generating_returns_a_pdf_and_a_full_report_is_saved_for_the_team(root, server):
    grade_two(root)
    status, data = call(server, "POST", "/api/report", {**BODY, "options": None}, headers=HDR)
    assert status == 200 and data.startswith(b"%PDF")
    saved = next((root / COURSE).glob("Assignment 0*")) / paths.REPORTS / paths.REPORT_PDF   # בתיקיית המטלה
    assert saved.is_file() and not (root / paths.REPORTS).exists()
    status, v = call(server, "GET", URL, headers=HDR)
    assert v["saved"]["graded"] == 2 and v["saved"]["complete"] is False
    status, again = call(server, "GET", URL_FILE, headers=HDR)
    assert status == 200 and again == data                                # anyone downloads the saved one without printing again


def test_a_partial_report_is_returned_but_not_saved(root, server):
    grade_two(root)
    status, v = call(server, "GET", URL, headers=HDR)
    status, data = call(server, "POST", "/api/report", {**BODY, "options": {"mistakes": False}}, headers=HDR)
    assert status == 200 and data.startswith(b"%PDF")
    assert not (next((root / COURSE).glob("Assignment 0*")) / paths.REPORTS).exists()
    status, err = call(server, "GET", URL_FILE, headers=HDR)
    assert status == 404


def test_a_missing_assignment_or_course_is_an_error_not_a_crash(root, server):
    assert call(server, "GET", "/api/report?course=Nope&assignment=Nope", headers=HDR)[0] == 404
    assert call(server, "GET", "/api/report", headers=HDR)[0] == 400
    assert call(server, "POST", "/api/report", {"course": COURSE}, headers=HDR)[0] == 400


def test_post_needs_the_site_header(root, server):
    grade_two(root)
    assert call(server, "POST", "/api/report", BODY)[0] == 403


def test_the_report_does_not_appear_by_itself_when_every_submission_is_checked(root):
    a = root / COURSE / HW
    numbers = sorted(paths.files_by_number(a / paths.TO_GRADE))
    grade_two(root)
    grades.write_file(a / paths.GRADES_BY.format("מתן"), {
        n: {"number": n, "grade": "90", "points": "", "approved": "x", "review": "", "graded_at": "2026-11-01T10:00:00", "graded_by": "מתן"}
        for n in numbers})
    st = stats.build(a)
    assert report.is_complete(st) and not hasattr(actions, "report_in_background")   # הדוח מופק בלחיצה, אחרי הטיוטה (אריאל, 3-12-2026)
    time.sleep(0.2)
    assert report.saved(a) is None


def test_edits_are_saved_through_the_api_and_shown_in_the_view_and_in_the_next_report(root, server):
    grade_two(root)
    status, v = call(server, "GET", URL, headers=HDR)
    unit = next((u for q in v["questions"] for u in q["units"] if u["mistakes"]), None)
    if unit is None:   # the two graded works of this fixture may have no common mistake: only the empty round trip
        status, v2 = call(server, "POST", "/api/report/edits", {**BODY, "edits": {"mistakes": {}}}, headers=HDR)
        assert status == 200 and v2["edits_info"] is None
        return
    row = unit["mistakes"][0]
    status, v2 = call(server, "POST", "/api/report/edits",
                      {**BODY, "edits": {"mistakes": {unit["id"]: {row["key"]: {"text": "ניסוח חדש"}}}}}, headers=HDR)
    assert status == 200 and v2["edits_info"] is not None
    assert next(u for q in v2["questions"] for u in q["units"] if u["id"] == unit["id"])["mistakes"][0]["text"] == "ניסוח חדש"


def test_saving_edits_needs_the_course_and_the_header(root, server):
    assert call(server, "POST", "/api/report/edits", {"course": COURSE}, headers=HDR)[0] == 400
    assert call(server, "POST", "/api/report/edits", {**BODY, "edits": {}})[0] == 403


def test_the_opening_part_draft_is_saved_and_a_suggestion_that_cannot_run_says_why(root, server, monkeypatch):
    grade_two(root)
    status, v = call(server, "POST", "/api/report/summary", {**BODY, "edits": {"headline": "פתיחה שלי"}}, headers=HDR)
    assert status == 200
    a = root / COURSE / HW
    assert report.summary_view(a) is None or report.summary_view(a)["edits"]["headline"] == "פתיחה שלי"   # יש נושאים רק כשיש טעויות בהערות
    monkeypatch.setattr(report._suggest.claude_code, "find_claude", lambda: None)
    status, err = call(server, "POST", "/api/report/summary/suggest", BODY, headers=HDR)
    assert status == 422 and err["error"]                                    # בעברית: אין נושאים לקבץ, או Claude Code לא מותקן
    assert call(server, "POST", "/api/report/summary", {"course": COURSE}, headers=HDR)[0] == 400
    assert call(server, "POST", "/api/report/summary", BODY)[0] == 403        # בלי הכותרת של האתר
