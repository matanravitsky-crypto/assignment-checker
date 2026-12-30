"""Editing a grade: one function, a required reason, every place updated, and the log says who, when, from, to and why."""
from __future__ import annotations

import pymupdf
import pytest

import activity_log
from grading import grade as grading, grade_edit
from moodle import grades, paths
from tests.grading.test_grade import answer, asg, no_real_claude, root, text  # noqa: F401 (fixtures)

FULL = [20] * 5


def graded(root, n="0001", **kw):
    a = asg(root)
    grading.grade_assignment(a.dir, [n], ask=lambda req: answer(**kw))
    return a


def summary(a, n="0001") -> str:
    with pymupdf.open(a.dir / paths.MARKED / f"{n}.pdf") as doc:
        return text(doc[0])


def test_editing_an_existing_grade_without_a_reason_saves_and_is_logged(root):
    # אורי, 2026-12-16: הסיבה לשינוי רשות. עריכה בלי סיבה נשמרת ונרשמת ביומן עם סיבה ריקה
    a = graded(root)
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", reason="   ")
    assert grading.read_grades(a.dir)["0001"]["grade"] == "100"
    (e,) = activity_log.read(a.dir, "grade_edit")
    assert (e["kind"], e["from"], e["to"], e["reason"]) == ("edit", "85", "100", "")


def test_an_edit_updates_the_pdf_the_grades_file_and_the_log(root):
    a = graded(root)
    out = grading.save_review(a.dir, "0001", FULL, [], "יפה מאוד", by="dana (PC)", reason="ערעור: הנימוק בשאלה 12 נמצא בעמוד 2")
    assert out == {"number": "0001", "grade": 100, "from": "85", "updated": ["marked_pdf", "notes", "grades_csv"]}
    # 2. עמוד הסיכום ב-PDF המסומן
    assert "100 מתוך 100" in summary(a)
    # 3. Grades by <name>.csv של מי שערך, ומשם (הקריאה המאוחדת) הציון עולה למודל
    mine = grades.read_file(grades.own_file(a.dir))["0001"]
    assert mine["grade"] == "100" and mine["approved"].startswith("dana (PC) ") and mine["points"] == "20;20;20;20;20"
    assert grading.read_grades(a.dir)["0001"]["grade"] == "100"
    # היומן: מי, מתי, מאיזה ציון לאיזה ולמה
    (e,) = activity_log.read(a.dir, "grade_edit")  # the grading run itself logs grade_set events now
    assert (e["action"], e["by"], e["number"], e["from"], e["to"], e["kind"]) == ("grade_edit", "dana (PC)", "0001", "85", "100", "edit")
    assert e["reason"] == "ערעור: הנימוק בשאלה 12 נמצא בעמוד 2" and e["at"]
    assert e["points_from"] == "20;15;20;20;10" and e["points_to"] == "20;20;20;20;20"
    assert e["updated"] == ["marked_pdf", "notes", "grades_csv"]  # database, moodle_table, stats_db: only when connected
    assert grade_edit.history(a.dir, "1") == [e]


def test_a_second_edit_logs_from_the_edited_grade(root):
    a = graded(root)
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", reason="ערעור")
    grading.save_review(a.dir, "0001", [20, 20, 20, 20, 0], [], "", by="ori (LAPTOP)", reason="טעות שלי בעריכה")
    assert [(e["from"], e["to"], e["by"]) for e in grade_edit.history(a.dir, "0001")] == [
        ("85", "100", "dana (PC)"), ("100", "80", "ori (LAPTOP)")]
    assert grading.read_grades(a.dir)["0001"]["grade"] == "80" and "80 מתוך 100" in summary(a)


def test_approving_from_the_review_queue_needs_no_reason_but_is_logged(root):
    a = graded(root, review="לא בטוח בשאלה 12")
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)")
    (e,) = grade_edit.history(a.dir, "0001")
    assert (e["kind"], e["from"], e["to"], e["reason"]) == ("review", "85", "100", "")
    # אחרי האישור זו כבר עריכה, וגם היא נשמרת בלי סיבה
    grading.save_review(a.dir, "0001", [20, 20, 20, 20, 0], [], "", by="dana (PC)")
    assert grading.read_grades(a.dir)["0001"]["grade"] == "80"


def test_a_first_grade_for_work_that_failed_needs_no_reason(root):
    a = asg(root)
    grading.save_review(a.dir, "0002", FULL, [], "", by="x")
    (e,) = grade_edit.history(a.dir, "0002")
    assert (e["kind"], e["from"], e["to"]) == ("first", None, "100")


def test_the_reason_never_keeps_a_student_name(root):
    a = graded(root)
    grading.save_review(a.dir, "0001", FULL, [], "", by="x", reason="נועה כהן ערערה")
    assert "נועה" not in grade_edit.history(a.dir, "0001")[0]["reason"]


def test_a_new_place_to_update_is_one_more_target(root):
    """מקום חדש לעדכן בו ציון = יעד חדש ברשימה. הפונקציה לא משתנה."""
    a = graded(root)
    seen = []

    class Sheet:
        name, label = "sheet", "גיליון"

        def enabled(self):
            return True

        def apply(self, edit):
            seen.append((edit.number, edit.old_grade, edit.new_grade, edit.reason, edit.by))

    out = grade_edit.edit_grade(a.dir, "0001", FULL, [], "", by="x", reason="ערעור",
                                targets=[*grade_edit.TARGETS, Sheet()])
    assert seen == [("0001", "85", "100", "ערעור", "x")] and out["updated"][-1] == "sheet"


def test_the_database_is_off_until_connected_and_then_updated_first(root):
    a = graded(root)
    (db,) = [t for t in grade_edit.TARGETS if isinstance(t, grade_edit.DatabaseTarget)]
    assert not db.enabled() and grade_edit.TARGETS[0] is db

    class Store:
        def __init__(self):
            self.saved = []

        def save_grade(self, edit):
            self.saved.append((edit.number, edit.new_grade, edit.reason))

    store = Store()
    grade_edit.connect_database(store)
    try:
        out = grading.save_review(a.dir, "0001", FULL, [], "", by="x", reason="ערעור")
    finally:
        grade_edit.connect_database(None)
    assert store.saved == [("0001", "100", "ערעור")] and out["updated"][0] == "database"
    assert not db.enabled()


def test_a_failing_place_stops_says_what_was_updated_and_is_logged(root):
    a = graded(root)

    class Broken:
        name, label = "broken", "מקום שבור"

        def enabled(self):
            return True

        def apply(self, edit):
            raise OSError("OneDrive נעל את הקובץ")

    pdf, csv_ = grade_edit.MarkedPdfTarget(), grade_edit.GradesCsvTarget()
    with pytest.raises(grade_edit.EditIncomplete) as e:
        grade_edit.edit_grade(a.dir, "0001", FULL, [], "", by="x", reason="ערעור", targets=[pdf, Broken(), csv_])
    assert e.value.updated == ["marked_pdf"] and e.value.failed == "broken"
    assert "מקום שבור" in str(e.value) and "עמוד הסיכום" in str(e.value)
    assert grading.read_grades(a.dir)["0001"]["grade"] == "85"  # הקובץ שאחרי השבור לא עודכן
    (entry,) = grade_edit.history(a.dir, "0001")
    assert entry["action"] == "grade_edit_failed" and entry["failed"] == "broken" and "OneDrive" in entry["error"]


def test_anyone_may_edit_a_work_that_someone_else_graded_and_approved(root, monkeypatch):
    """פתוח לכולם (מתן, 2026-11-07): כל אחד בצוות עורך כל עבודה, גם כשמישהו אחר לקח אותה, בדק ואישר."""
    a = asg(root)
    monkeypatch.setenv("GRADER_NAME", "דנה")
    grading.grade_assignment(a.dir, ["0001"], ask=lambda req: answer())
    grading.save_review(a.dir, "0001", [20, 15, 20, 20, 15], [], "", by="dana (PC1)", reason="תיקון")
    monkeypatch.setenv("GRADER_NAME", "אורי")
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="ori (LAPTOP)", reason="ערעור")
    assert out["from"] == "90" and out["grade"] == 100
    assert grades.read_file(grades.own_file(a.dir, "דנה"))["0001"]["grade"] == "90"  # הקובץ של דנה לא נגעו בו
    assert grading.read_grades(a.dir)["0001"]["grade"] == "100"  # והציון שעולה למודל הוא של העריכה האחרונה
    assert "100 מתוך 100" in summary(a)


class Table:
    """Stands in for moodle_table.build: grading never imports moodle_table, the system connects it (connect_moodle_table)."""

    def __init__(self, fail: str = ""):
        self.built, self.fail = [], fail

    def __call__(self, assignment_dir):
        if self.fail:
            raise OSError(self.fail)
        self.built.append((assignment_dir, grading.read_grades(assignment_dir).get("0001", {}).get("grade")))


@pytest.fixture
def table():
    t = Table()
    grade_edit.connect_moodle_table(t)
    yield t
    grade_edit.connect_moodle_table(None)


def test_the_moodle_table_is_off_until_connected(root):
    """grading alone (the exercise-grader skill, `python -m grading`) does not build Grades for Moodle.csv: every upload
    builds it again before it fills Moodle's worksheet (tests/integration/test_moodle_table_after_grading.py)."""
    (t,) = [t for t in grade_edit.TARGETS if isinstance(t, grade_edit.MoodleTableTarget)]
    assert not t.enabled() and grade_edit.moodle_table_builder() is None
    a = graded(root)
    assert not (a.dir / paths.MOODLE_TABLE).exists()
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="x", reason="ערעור")
    assert "moodle_table" not in out["updated"] and not (a.dir / paths.MOODLE_TABLE).exists()


def test_once_connected_the_moodle_table_is_built_after_a_run_and_after_each_edit(root, table):
    a = graded(root)
    assert table.built == [(a.dir, "85")]  # at the end of the grading run
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", reason="ערעור")
    # after the grades file: the table is built from the edited grade, and before the statistics
    assert out["updated"] == ["marked_pdf", "notes", "grades_csv", "moodle_table"]
    assert table.built[-1] == (a.dir, "100")
    names = [t.name for t in grade_edit.TARGETS]
    assert names.index("grades_csv") < names.index("moodle_table") < names.index("stats_db")


def test_a_connected_moodle_table_is_not_optional_an_edit_that_misses_it_fails(root):
    """A stale table would send the old grade to Moodle: unlike the statistics, a failure stops the edit and says so."""
    a = graded(root)
    grade_edit.connect_moodle_table(Table(fail="OneDrive נעל את הקובץ"))
    try:
        with pytest.raises(grade_edit.EditIncomplete) as e:
            grading.save_review(a.dir, "0001", FULL, [], "", by="x", reason="ערעור")
        # a grading run is not stopped by it: the table is derived, and the upload builds it again
        rep = grading.grade_assignment(a.dir, ["0001", "0003"], ask=lambda req: answer())
    finally:
        grade_edit.connect_moodle_table(None)
    assert e.value.failed == "moodle_table" and e.value.updated == ["marked_pdf", "notes", "grades_csv"]
    assert "Grades for Moodle.csv" in str(e.value) and "אפשר לשמור שוב" in str(e.value)
    (entry,) = grade_edit.history(a.dir, "0001")
    assert entry["action"] == "grade_edit_failed" and entry["failed"] == "moodle_table"
    assert rep.graded == ["0003"]


# ---------- a person moved a mark on the page (the manual review screen) ----------
def boxes(a, n="0001"):
    return [[m[k] for k in ("x0", "y0", "x1", "y1")] for m in grading.read_notes(a.dir, n)["marks"]]


def test_a_mark_a_person_moved_is_saved_as_fixed_and_drawn_exactly_there(root):
    a = graded(root)
    before = grading.read_notes(a.dir, "0001")["marks"][0]
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", reason="הסימון לא היה על הטעות",
                              marks=[{"i": 0, "x0": 200, "y0": 400, "x1": 600, "y1": 470}])
    assert out["marks_moved"] == 1
    now = grading.read_notes(a.dir, "0001")["marks"][0]
    assert [now[k] for k in ("x0", "y0", "x1", "y1")] == [200, 400, 600, 470] and now["fixed"] is True
    assert now["text"] == before["text"] and now["page"] == before["page"]      # only the place changed
    (e,) = activity_log.read(a.dir, "grade_edit")
    assert e["marks_moved"] == 1
    # the marked PDF has the rectangle exactly where the person put it: no snapping to the handwriting
    with pymupdf.open(a.dir / paths.MARKED / "0001.pdf") as doc:
        page = doc[now["page"]]                                                  # page 0 is the summary page
        w, h = page.rect.width, page.rect.height
        want = pymupdf.Rect(200 / 1000 * w, 400 / 1000 * h, 600 / 1000 * w, 470 / 1000 * h)
        assert any(abs(d["rect"].x0 - want.x0) < 1.5 and abs(d["rect"].y0 - want.y0) < 1.5
                   and abs(d["rect"].x1 - want.x1) < 1.5 and abs(d["rect"].y1 - want.y1) < 1.5
                   for d in page.get_drawings() if d.get("dashes") and d["dashes"] != "[] 0")
    # a second edit that moves nothing keeps the fixed place
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", reason="עוד תיקון")
    assert boxes(a) == [[200, 400, 600, 470]]


def test_a_mark_sent_back_in_its_own_place_is_not_a_move(root):
    a = graded(root)
    (box,) = boxes(a)
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", reason="ערעור",
                              marks=[{"i": 0, "x0": box[0], "y0": box[1], "x1": box[2], "y1": box[3]}])
    assert out["marks_moved"] == 0 and "fixed" not in grading.read_notes(a.dir, "0001")["marks"][0]
    assert "marks_moved" not in activity_log.read(a.dir, "grade_edit")[0]


@pytest.mark.parametrize("bad", [
    [{"i": 5, "x0": 1, "y0": 1, "x1": 100, "y1": 100}],          # no such mark
    [{"i": 0, "x0": 500, "y0": 100, "x1": 501, "y1": 200}],      # no width
    [{"i": 0, "x0": "a", "y0": 1, "x1": 100, "y1": 100}],
    [{"x0": 1, "y0": 1, "x1": 100, "y1": 100}],
    "not a list",
    [{"i": 0, "x0": float("nan"), "y0": 400, "x1": 600, "y1": 470}],   # json.loads reads NaN; max(0.0, nan) is 0.0
    [{"i": 0, "x0": "200", "y0": 400, "x1": 600, "y1": 470}],          # a string is not a place
    [{"i": 0, "x0": True, "y0": 400, "x1": 600, "y1": 470}],
    [{"i": 0, "x0": 10 ** 400, "y0": 400, "x1": 600, "y1": 470}],
    [{"i": 0, "x0": 200, "y0": 400, "x1": 600, "y1": 470}] * 2,        # the same mark twice
    [7],
    # the page showed this mark somewhere else: the work changed since, so the place in the list is another mark's
    [{"i": 0, "x0": 200, "y0": 400, "x1": 600, "y1": 470, "was": [1, 2, 3, 4]}],
])
def test_marks_that_do_not_hold_together_are_refused_and_nothing_is_saved(root, bad):
    a = graded(root)
    was = boxes(a)
    with pytest.raises(grading.GradingError):
        grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", reason="ערעור", marks=bad)
    assert boxes(a) == was and grading.read_grades(a.dir)["0001"]["grade"] == "85"
    assert activity_log.read(a.dir, "grade_edit") == []


def test_a_mark_is_moved_when_the_page_showed_it_where_it_is(root):
    a = graded(root)
    (box,) = boxes(a)
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", reason="הסימון לא במקום",
                              marks=[{"i": 0, "x0": 200, "y0": 400, "x1": 600, "y1": 470, "was": list(box)}])
    assert out["marks_moved"] == 1 and boxes(a) == [[200, 400, 600, 470]]


# ---------- a person rewrote or deleted a note on the page (Noa, 2026-12-20) ----------
def test_a_note_a_person_rewrote_is_saved_and_drawn_in_the_marked_pdf(root):
    a = graded(root)
    (box,) = boxes(a)
    place = dict(zip(("x0", "y0", "x1", "y1"), box))
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)",
                              marks=[{"i": 0, **place, "was": list(box), "text": "  הנימוק נמצא,\nחסרה רק המסקנה "}])
    assert out["marks_moved"] == 1
    (now,) = grading.read_notes(a.dir, "0001")["marks"]
    assert now["text"] == "הנימוק נמצא, חסרה רק המסקנה" and "fixed" not in now      # the words changed, not the place
    assert boxes(a) == [box]
    with pymupdf.open(a.dir / paths.MARKED / "0001.pdf") as doc:
        assert "המסקנה" in text(doc[now["page"]]) and "חסר נימוק" not in text(doc[now["page"]])
    # the same words sent again are not a change
    again = grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)",
                                marks=[{"i": 0, **place, "text": "הנימוק נמצא, חסרה רק המסקנה"}])
    assert again["marks_moved"] == 0


def test_a_note_a_person_deleted_leaves_the_work(root):
    two = [{"page": 1, "x0": 100, "y0": 100, "x1": 900, "y1": 160, "text": "חסר נימוק"},
           {"page": 1, "x0": 100, "y0": 300, "x1": 900, "y1": 360, "text": "טעות חישוב"}]
    a = graded(root, marks=two)
    first, second = boxes(a)
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)",
                              marks=[{"i": 0, **dict(zip(("x0", "y0", "x1", "y1"), first)), "remove": True}])
    assert out["marks_moved"] == 1
    (left,) = grading.read_notes(a.dir, "0001")["marks"]
    assert left["text"] == "טעות חישוב" and boxes(a) == [second]
    with pymupdf.open(a.dir / paths.MARKED / "0001.pdf") as doc:
        assert "חסר נימוק" not in text(doc[1]) and "טעות חישוב" in text(doc[1])


@pytest.mark.parametrize("extra", [{"text": ""}, {"text": "   "}, {"text": 7}, {"remove": "yes"}])
def test_a_note_edit_that_is_not_one_is_refused_and_nothing_is_saved(root, extra):
    a = graded(root)
    (box,) = boxes(a)
    with pytest.raises(grading.GradingError):
        grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)",
                            marks=[{"i": 0, **dict(zip(("x0", "y0", "x1", "y1"), box)), **extra}])
    assert grading.read_notes(a.dir, "0001")["marks"][0]["text"] == "חסר נימוק"
    assert activity_log.read(a.dir, "grade_edit") == []


# ---------- a grade from a person for a work the ink guard would not grade ----------
def test_a_person_can_grade_a_work_whose_ink_the_guard_could_not_keep(root, monkeypatch):
    """LA6 0053 and 0697, 2026-12-20: "דיו שלא ניתן לשמר" sent the work to a person, and then the save of the person's
    grade failed on the same guard, so the work could never get a grade (not even 0)."""
    a = asg(root)
    real, guards = grading.submission_pdf, []

    def guarded(files, guard=False):
        guards.append(guard)
        if len(guards) == 1:
            raise grading.InkLost("דיו שלא ניתן לשמר (page 1)")
        return real(files, guard=guard)
    monkeypatch.setattr(grading, "submission_pdf", guarded)
    out = grading.save_review(a.dir, "0002", [0] * 5, [], "ההגשה לא תקינה", by="noa (PC)")
    assert out["grade"] == 0 and guards[-1] is False and len(guards) == 2      # drawn again, without the guard
    assert grading.read_grades(a.dir)["0002"]["grade"] == "0"
    assert (a.dir / paths.MARKED / "0002.pdf").is_file()


# ---------- what was handed in: the course grade of an assignment graded by submission ----------
def by_submission(a):
    import json
    d = json.loads((a.dir / paths.INFO).read_text(encoding="utf-8"))
    (a.dir / paths.INFO).write_text(json.dumps({**d, "moodle_grade": {"basis": "submission", "per_question": "any"}},
                                               ensure_ascii=False), encoding="utf-8")


def test_a_person_says_what_was_handed_in_and_the_course_grade_follows(root):
    a = asg(root)
    by_submission(a)
    graded(root)
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="noa (PC)", submitted=[True, True, False, False, False])
    assert out["course_grade"] == 40                                           # 2 of 5 questions, 100 / 5 each
    assert grading.read_grades(a.dir)["0001"]["course_grade"] == "40"
    note = grading.read_notes(a.dir, "0001")
    assert note["submitted"] == [True, True, False, False, False] and note["course_grade"] == 40
    assert activity_log.read(a.dir, "grade_edit")[-1]["course_to"] == 40
    assert grades.to_moodle(a.dir, grades.read(a.dir))["0001"]["grade"] == "40"  # this is what Moodle gets
    # an edit that says nothing about it keeps the person's course grade
    grading.save_review(a.dir, "0001", [20, 20, 20, 20, 10], [], "", by="noa (PC)")
    assert grading.read_grades(a.dir)["0001"]["course_grade"] == "40"
    # a submission that is not one: nothing handed in, 0 in Moodle
    zero = grading.save_review(a.dir, "0001", [0] * 5, [], "ההגשה לא תקינה", by="noa (PC)", submitted=[False] * 5)
    assert zero["course_grade"] == 0 and zero["grade"] == 0
    assert grades.to_moodle(a.dir, grades.read(a.dir))["0001"]["grade"] == "0"


def test_a_first_grade_from_a_person_gets_a_course_grade_too(root):
    """A work whose grading failed had no course grade, so under this policy its grade never reached Moodle."""
    a = asg(root)
    by_submission(a)
    out = grading.save_review(a.dir, "0002", FULL, [], "", by="noa (PC)", submitted=[True] * 5)
    assert out["course_grade"] == 100 and grading.read_grades(a.dir)["0002"]["course_grade"] == "100"


@pytest.mark.parametrize("bad", [[True, True], [1, 1, 1, 1, 1], "all", [True, True, True, True, None]])
def test_a_handed_in_list_that_does_not_fit_the_rubric_is_refused(root, bad):
    a = asg(root)
    by_submission(a)
    graded(root)
    with pytest.raises(grading.GradingError):
        grading.save_review(a.dir, "0001", FULL, [], "", by="noa (PC)", submitted=bad)
    assert activity_log.read(a.dir, "grade_edit") == []


def test_without_the_policy_what_was_handed_in_changes_nothing(root):
    a = graded(root)
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="noa (PC)", submitted=[False] * 5)
    assert "course_grade" not in out and not grading.read_grades(a.dir)["0001"].get("course_grade")


def box0(a) -> dict:
    m = grading.read_notes(a.dir, "0001")["marks"][0]
    return {k: m[k] for k in ("x0", "y0", "x1", "y1")}


def test_a_note_can_get_a_new_deduction(root):
    a = graded(root)  # its note has marks from answer()
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", marks=[{"i": 0, **box0(a), "deduct": 2}])
    assert grading.read_notes(a.dir, "0001")["marks"][0]["deduct"] == 2


def test_a_person_can_add_a_note_of_their_own(root):
    a = graded(root)
    before = len(grading.read_notes(a.dir, "0001")["marks"])
    new = {"add": True, "page": 1, "x0": 100, "y0": 100, "x1": 300, "y1": 160, "text": "הערה חדשה של אדם", "part": "11", "deduct": 3}
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", marks=[new])
    marks = grading.read_notes(a.dir, "0001")["marks"]
    assert len(marks) == before + 1 and marks[-1]["text"] == "הערה חדשה של אדם" and marks[-1]["deduct"] == 3
    with pymupdf.open(a.dir / paths.MARKED / "0001.pdf") as doc:  # the redrawn marked PDF carries it on page 1 of the work
        assert any("הערה חדשה של אדם" in text(p) for p in doc), "note not drawn"
    assert set(marks[-1]) - {"note", "link"} == {"page", "x0", "y0", "x1", "y1", "text", "part", "deduct", "fixed"} and marks[-1]["fixed"] is True
    assert len(marks[-1]["note"]) == 4                       # and where it stands on the marked page


# ---------- the note itself moves, and the note file says where every note stands on the marked PDF ----------
def test_a_save_writes_where_every_note_was_drawn(root):
    a = graded(root)
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)")
    note = grading.read_notes(a.dir, "0001")
    assert note["drawn_at"] == note["reviewed"]["at"]
    (m,) = note["marks"]
    assert len(m["note"]) == 4 and 0 <= m["note"][0] < m["note"][2] <= 1000 and "at" not in m


def test_a_person_moves_the_note_itself(root):
    a = graded(root)
    put = [500, 800, 900, 860]
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", marks=[{"i": 0, **box0(a), "at": put}])
    assert out["marks_moved"] == 1
    note = grading.read_notes(a.dir, "0001")
    (m,) = note["marks"]
    share = float((note.get("margins") or {}).get("1", 1))
    assert m["at"] == put and "fixed" not in m                                # the box stays where it was
    assert abs(m["note"][2] - 900 * share) < 6 and abs(m["note"][1] - 800) < 6  # by its top right corner
    # the next edit keeps it there, and [] gives it back to the system
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)")
    assert grading.read_notes(a.dir, "0001")["marks"][0]["at"] == put
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", marks=[{"i": 0, **box0(a), "at": []}])
    assert out["marks_moved"] == 1 and "at" not in grading.read_notes(a.dir, "0001")["marks"][0]


def test_a_note_put_in_the_margin_gets_a_margin(root):
    a = graded(root)
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", marks=[{"i": 0, **box0(a), "at": [1040, 300, 1380, 360]}])
    note = grading.read_notes(a.dir, "0001")
    share = note["margins"]["1"]
    assert share < 1 and note["marks"][0]["note"][0] >= 1000 * share           # beside the student's page, not on it
    assert note["marks"][0]["at"] == [1040, 300, 1380, 360]


def test_a_moved_note_with_new_words_gets_the_height_they_need(root):
    a = graded(root)
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", marks=[{"i": 0, **box0(a), "at": [500, 300, 900, 320]}])
    before = grading.read_notes(a.dir, "0001")["marks"][0]["note"]
    long = "כאן חסר כל ההסבר על המעבר מהשורה הראשונה לשנייה, " * 4
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", marks=[{"i": 0, **box0(a), "text": long}])
    m = grading.read_notes(a.dir, "0001")["marks"][0]
    assert m["at"] == [500, 300, 900, 300] and m["note"][3] - m["note"][1] > before[3] - before[1]


@pytest.mark.parametrize("bad", ["here", [1, 2, 3], [1, 2, 3, "4"], [500, 300, 505, 400], [500, 400, 900, 300], [True, 2, 300, 4]])
def test_a_place_that_is_not_one_saves_nothing(root, bad):
    a = graded(root)
    before = grading.read_notes(a.dir, "0001")
    with pytest.raises(grading.GradingError):
        grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", marks=[{"i": 0, **box0(a), "at": bad}])
    assert grading.read_notes(a.dir, "0001") == before


def test_the_pages_of_a_new_note_are_counted_before_the_write_lock(root, monkeypatch):
    """Building the work's PDF to count its pages takes a while: it is done before the lock, so other saves and the
    grading run don't wait for it (the new interface's final review, 2026-12-21). The result is the same."""
    a = graded(root)
    real, held = grade_edit._pages_for, []

    def counting(marks, files):
        held.append(grading._write_lock.locked())
        return real(marks, files)
    monkeypatch.setattr(grade_edit, "_pages_for", counting)
    new = {"add": True, "page": 1, "x0": 100, "y0": 100, "x1": 300, "y1": 160, "text": "הערה חדשה", "part": "11", "deduct": 1}
    out = grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", marks=[new])
    assert held == [False]
    assert out["grade"] == 100 and grading.read_notes(a.dir, "0001")["marks"][-1]["text"] == "הערה חדשה"


def test_a_work_whose_files_cant_be_read_has_no_page_limit_for_a_new_note(root, monkeypatch):
    """A file that can't be read (OneDrive, permissions: OSError) is like one that can't be opened: no upper limit on
    the page, and the save goes on as before."""
    a = graded(root)
    files = grading.submission_files(a.dir)["0001"]

    def unreadable(files, guard=False):
        raise PermissionError("the file is locked")
    with monkeypatch.context() as m:
        m.setattr(grading, "submission_pdf", unreadable)
        assert grade_edit._pages_for([{"add": True}], files) is None
    assert grade_edit._pages_for([{"add": True}], files) == 2  # the test submission: two pages
    assert grade_edit._pages_for([{"i": 0, "x0": 1, "y0": 1, "x1": 90, "y1": 90}], files) is None  # no new note: not needed


@pytest.mark.parametrize("bad", [{"add": True, "page": 1, "x0": 0, "y0": 0, "x1": 2, "y1": 2, "text": "x", "deduct": 1},
                                 {"add": True, "page": 0, "x0": 1, "y0": 1, "x1": 90, "y1": 90, "text": "x", "deduct": 1},
                                 {"add": True, "page": 99, "x0": 1, "y0": 1, "x1": 90, "y1": 90, "text": "x", "deduct": 1},
                                 {"add": True, "page": 1, "x0": 1, "y0": 1, "x1": 90, "y1": 90, "text": " ", "deduct": 1},
                                 {"add": True, "page": -1, "x0": 1, "y0": 1, "x1": 90, "y1": 90, "text": "x", "deduct": 1},
                                 {"add": True, "page": 1, "x0": 1, "y0": 1, "x1": 90, "y1": 90, "text": "x", "deduct": -1}])
def test_a_bad_new_note_saves_nothing(root, bad):
    a = graded(root)
    with pytest.raises(grading.GradingError):
        grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", marks=[bad])


def test_an_edit_keeps_the_rubric_fingerprint(root):
    # item 21: an edit changes the points, not the material that graded the work: the note still says which one it was
    a = graded(root)
    fp = grading.read_notes(a.dir, "0001")["rubric_fp"]
    assert fp == grading.context_fingerprint(a.dir)
    grading.save_review(a.dir, "0001", FULL, [], "יפה מאוד", by="dana (PC)", reason="ערעור")
    note = grading.read_notes(a.dir, "0001")
    assert note["rubric_fp"] == fp and note["reviewed"]["by"] == "dana (PC)"


def test_the_steps_done_right_stay_through_an_edit(root, monkeypatch):
    # 0177, 2026-12-30: they are saved without a text, so moving one box took every "טוב מאוד" off the work
    a = graded(root)
    step = {"page": 1, "x0": 100.0, "y0": 200.0, "x1": 400.0, "y1": 240.0, "part": "11"}
    grading.write_notes(a.dir, "0001", {**grading.read_notes(a.dir, "0001"), "right_lines": [step]})
    drawn, real = [], grading.mark_pdf
    monkeypatch.setattr(grading, "mark_pdf", lambda pdf, g, ctx, *x, **k: drawn.append(list(g.right_lines)) or real(pdf, g, ctx, *x, **k))
    for _ in range(2):   # and through a second edit as well
        grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)")
    assert [[(m.page, m.x0, m.y0, m.x1, m.y1, m.part) for m in d] for d in drawn] == [[tuple(step.values())]] * 2
    assert grading.read_notes(a.dir, "0001")["right_lines"] == [step]
