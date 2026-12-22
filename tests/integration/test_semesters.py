"""The data folder is <year>/<semester>/<course>/<assignment>: the same course in two semesters is two courses.

Linear Algebra comes back every semester. Its statistics, its key tables and who pulls what must never mix between
2026-2027/A and 2026-2027/B, and a Moodle id still leads to exactly one assignment (moodle/paths.py, stats, moodle/claims.py).
"""
from __future__ import annotations

import csv
import json

import pytest

import stats
from dashboard import actions
from moodle import claims, grades, ingest, paths
from tests.layout import LINEAR

SEM_A, SEM_B = "2026-2027/A", "2026-2027/B"
HW = "Assignment 1 - Vectors"


def _make(root, period, moodle_id, pid, grade):
    """The same course and the same assignment folder name in one semester, with its own student, key and grade."""
    a = root / period / LINEAR / HW
    for sub in (paths.TO_GRADE, paths.MARKED, paths.NOTES):
        (a / sub).mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({
        "id": moodle_id, "course": LINEAR, "name": HW, "title": "הגשה 1",
        "rubric": {"questions": [{"label": "שאלה 1", "points": 100}]}}, ensure_ascii=False), encoding="utf-8")
    with (a / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["number", "anon_file", "participant_id", "original_folder", "original_file"])
        w.writeheader()
        w.writerow({"number": "0001", "anon_file": "0001.pdf", "participant_id": pid,
                    "original_folder": f"x_{pid}_assignsubmission_file", "original_file": "hw.pdf"})
    (a / paths.TO_GRADE / "0001.pdf").write_bytes(b"%PDF-1.4 fake")
    grades.write_file(a / paths.GRADES_BY.format("אורי"), {"0001": {
        "number": "0001", "grade": str(grade), "feedback": "", "points": str(grade), "approved": "", "review": "",
        "graded_at": "2026-11-01T10:00:00", "graded_by": "אורי"}})
    return a


@pytest.fixture
def two(tmp_path, monkeypatch):
    root = tmp_path / "Exercise Checking System"
    a = _make(root, SEM_A, "111", "1001", 80)
    b = _make(root, SEM_B, "222", "2002", 60)
    monkeypatch.setenv("ASSIGNMENT_DATA", str(root))
    monkeypatch.setenv("GRADER_NAME", "אורי")
    return root, a, b


def test_the_same_course_in_two_semesters_is_two_courses(two):
    root, a, b = two
    assert paths.course_id_of(a) == f"{SEM_A}/{LINEAR}" and paths.course_id_of(b) == f"{SEM_B}/{LINEAR}"
    assert paths.course_of(a) == paths.course_of(b) == LINEAR
    assert paths.period_of(a) == ("2026-2027", "A") and paths.period_of(b) == ("2026-2027", "B")
    assert paths.root_of(a) == paths.root_of(b) == root
    assert paths.assignment_dirs() == [a, b]
    assert paths.is_course(a, f"{SEM_A}/{LINEAR}") and not paths.is_course(a, f"{SEM_B}/{LINEAR}")


def test_find_assignment_finds_each_semester_by_its_moodle_id(two):
    _, a, b = two
    assert paths.find_assignment("111") == a and paths.find_assignment("222") == b
    assert paths.find_assignment("333") is None


def test_each_semester_keeps_its_own_statistics(two):
    root, a, b = two
    sa, sb = stats.build(a), stats.build(b)
    fa = root / paths.STATISTICS / SEM_A / LINEAR / "Assignment 1.json"
    fb = root / paths.STATISTICS / SEM_B / LINEAR / "Assignment 1.json"
    assert fa.is_file() and fb.is_file() and fa != fb
    assert sa["key"] == f"{SEM_A}/{LINEAR}/Assignment 1" and sb["key"] == f"{SEM_B}/{LINEAR}/Assignment 1"
    assert json.loads(fa.read_text(encoding="utf-8"))["grade"]["mean"] == 80
    assert json.loads(fb.read_text(encoding="utf-8"))["grade"]["mean"] == 60
    assert stats.file_for(a) == fa and stats.file_for(b) == fb
    # reading one course by its id never brings the other semester's numbers
    assert [s["grade"]["mean"] for s in stats.read_all(root, f"{SEM_A}/{LINEAR}")] == [80]
    assert [s["grade"]["mean"] for s in stats.read_all(root, f"{SEM_B}/{LINEAR}")] == [60]
    assert sorted(s["key"] for s in stats.rebuild(root)) == [sa["key"], sb["key"]]


def test_each_semester_keeps_its_own_key(two):
    from dashboard import folder_view
    _, a, b = two
    ka, kb = folder_view.Assignment(a).key_rows(), folder_view.Assignment(b).key_rows()
    assert [r["participant_id"] for r in ka] == ["1001"] and [r["participant_id"] for r in kb] == ["2002"]
    # the same number 0001 is a different student in each: nothing is shared between the folders
    assert a / paths.KEY != b / paths.KEY and ka[0]["number"] == kb[0]["number"] == "0001"


def test_who_pulls_is_kept_per_semester(two):
    root, a, b = two
    key = claims.task_key(HW, "pull")
    claims.set_task(a.parent, key, True, who="מתן")
    assert claims.task_owners(a.parent)[key]["who"] == "מתן"
    assert key not in claims.task_owners(b.parent)  # the same course name and slot in the other semester: nobody's
    claims.set_task(b.parent, key, True, who="נועה")
    assert claims.task_owners(a.parent)[key]["who"] == "מתן" and claims.task_owners(b.parent)[key]["who"] == "נועה"
    assert (a.parent / paths.TASKS).is_dir() and (b.parent / paths.TASKS).is_dir()


def test_the_site_lists_both_semesters_as_separate_courses(two, monkeypatch):
    root, a, b = two
    st = actions.state(root)
    ids = [c["folder"] for c in st["courses"]]
    assert f"{SEM_A}/{LINEAR}" in ids and f"{SEM_B}/{LINEAR}" in ids
    mine = {x["courseFolder"]: x for x in st["assignments"] if x["folder"] == HW}
    assert mine[f"{SEM_A}/{LINEAR}"]["moodleId"] == "111" and mine[f"{SEM_B}/{LINEAR}"]["moodleId"] == "222"


# ---------- the layout's edges ----------
def test_assignment_dirs_ignores_the_old_layout_and_a_folder_with_no_details(tmp_path, monkeypatch):
    root = tmp_path / "Exercise Checking System"
    monkeypatch.setenv("ASSIGNMENT_DATA", str(root))
    good = root / SEM_A / LINEAR / "Assignment 0"
    (good).mkdir(parents=True)
    (good / paths.INFO).write_text(json.dumps({"id": "1"}), encoding="utf-8")
    old = root / LINEAR / "Assignment 9"                       # <course>/<assignment>, the layout before semesters
    old.mkdir(parents=True)
    (old / paths.INFO).write_text(json.dumps({"id": "9"}), encoding="utf-8")
    bare = root / SEM_A / LINEAR / "Assignment 5"              # in the right place but no details file
    bare.mkdir(parents=True)
    other = root / "not-a-year" / "A" / LINEAR / "Assignment 3"  # a folder that is not a year
    other.mkdir(parents=True)
    (other / paths.INFO).write_text(json.dumps({"id": "3"}), encoding="utf-8")
    nosem = root / "2026-2027" / "D" / LINEAR / "Assignment 4"   # a semester that does not exist
    nosem.mkdir(parents=True)
    (nosem / paths.INFO).write_text(json.dumps({"id": "4"}), encoding="utf-8")
    assert paths.assignment_dirs() == [good] and paths.assignment_dirs(root) == [good]
    assert paths.find_assignment("1") == good
    for missing in ("9", "3", "4"):
        assert paths.find_assignment(missing) is None


@pytest.mark.parametrize("course", [
    "Linear Algebra",                         # the old form: no year and no semester
    "A/Linear Algebra",                       # no year
    "2026-2027/Linear Algebra",               # no semester
    "2026-2027/D/Linear Algebra",             # a semester that does not exist
    "2026/A/Linear Algebra",                  # not a year range
    "2026-2027/A/Linear Algebra/Extra",       # too deep
    "2026-2027/A/",                           # no course
])
def test_ingest_rejects_a_course_without_year_and_semester(tmp_path, monkeypatch, course):
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path))
    with pytest.raises(ValueError):  # (a bare "Linear Algebra" fails in the unpacking, with a less helpful message than the rest)
        ingest.assignment_folder("3438638", tmp_path / "x-הגשה 1-3438638.zip", course, "Assignment 1 - Vectors")
    assert not any(tmp_path.iterdir())          # nothing was created
