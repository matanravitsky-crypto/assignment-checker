"""פתיחת קורס חדש מהאתר: שנה עם שלושה סמסטרים, קורס, מטלות, ושמות שיוצאים אותו דבר בכל שנה."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from moodle import new_folders as nf, paths


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    r = tmp_path / "Exercise Checking System"
    la = r / "2026-2027" / "A" / "Linear Algebra"
    for n in range(7):
        (la / f"Assignment {n}").mkdir(parents=True)
        (la / f"Assignment {n}" / paths.INFO).write_text(
            json.dumps({"id": str(100 + n), "course": "Linear Algebra", "name": f"Assignment {n}",
                        "course_title": "אלגברה לינארית להנדסה"}), encoding="utf-8")
    return r


def names(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir() if p.is_dir())


def test_the_hebrew_name_of_a_year():
    assert [paths.hebrew_year(y) for y in ("2026-2027", "2023-2024", "2028-2029", "2054-2055", "x")] == \
        ['תשפ"ז', 'תשפ"ד', 'תשפ"ט', 'תתט"ו', ""]


def test_a_new_course_in_a_new_year_makes_the_year_with_its_three_semesters(root):
    done = nf.add_course(root, "2027-2028", "B", "Calculus 1", "חדוא 1", 4, start=1)
    assert done == {"course": "2027-2028/B/Calculus 1", "createdYear": True, "createdCourse": True,
                    "created": ["Assignment 1", "Assignment 2", "Assignment 3", "Assignment 4"], "count": 4}
    assert names(root / "2027-2028") == ["A", "B", "C"]
    course = root / "2027-2028" / "B" / "Calculus 1"
    assert names(course) == [f"Assignment {n}" for n in (1, 2, 3, 4)]
    assert json.loads((course / paths.COURSE_INFO).read_text(encoding="utf-8")) == {"title": "חדוא 1", "name": "Calculus 1"}
    one = course / "Assignment 1"
    assert json.loads((one / paths.INFO).read_text(encoding="utf-8")) == {"course": "Calculus 1", "name": "Assignment 1"}
    assert (one / paths.TO_GRADE).is_dir() and (one / paths.MARKED).is_dir() and (one / paths.UPLOAD).is_dir()
    assert (one / paths.README).is_file() and (course / paths.README).is_file()


def test_numbering_starts_where_the_person_chose(root):
    nf.add_course(root, "2026-2027", "B", "Physics", "פיזיקה", 3, start=0)
    assert names(root / "2026-2027" / "B" / "Physics") == ["Assignment 0", "Assignment 1", "Assignment 2"]
    with pytest.raises(nf.NewFolderError, match="0 או ב-1"):
        nf.add_course(root, "2026-2027", "B", "Chemistry", "כימיה", 3)
    with pytest.raises(nf.NewFolderError, match="0 או ב-1"):
        nf.add_course(root, "2026-2027", "B", "Chemistry", "כימיה", 3, start=2)


def test_an_existing_course_can_only_grow_and_continues_from_its_highest_number(root):
    done = nf.add_course(root, "2026-2027", "A", "Linear Algebra", "", 9)
    assert done["created"] == ["Assignment 7", "Assignment 8"] and done["count"] == 9 and not done["createdCourse"]
    assert not (root / "2026-2027" / "A" / "Linear Algebra" / paths.COURSE_INFO).exists()  # הקורס ישן: לא נכתב לו קובץ קורס
    for smaller in (9, 4):
        with pytest.raises(nf.NewFolderError, match="אפשר רק להגדיל"):
            nf.add_course(root, "2026-2027", "A", "Linear Algebra", "", smaller)
    assert len(names(root / "2026-2027" / "A" / "Linear Algebra")) == 9  # שום דבר לא נמחק ולא נוסף


def test_growing_keeps_what_each_assignment_already_has(root):
    one = root / "2026-2027" / "A" / "Linear Algebra" / "Assignment 3"
    (one / paths.TO_GRADE).mkdir()
    (one / paths.TO_GRADE / "0001.pdf").write_bytes(b"x")
    before = (one / paths.INFO).read_bytes()
    nf.add_course(root, "2026-2027", "A", "Linear Algebra", "", 8)
    assert (one / paths.INFO).read_bytes() == before and (one / paths.TO_GRADE / "0001.pdf").read_bytes() == b"x"


def test_the_same_course_in_another_semester_takes_its_hebrew_name_from_the_first(root):
    done = nf.add_course(root, "2026-2027", "B", "Linear Algebra", "", 5, start=1)  # בלי שם בעברית: הוא כבר ידוע
    assert done["createdCourse"]
    info = json.loads((root / "2026-2027" / "B" / "Linear Algebra" / paths.COURSE_INFO).read_text(encoding="utf-8"))
    assert info["title"] == "אלגברה לינארית להנדסה"
    with pytest.raises(nf.NewFolderError, match="שם הקורס בעברית"):
        nf.add_course(root, "2026-2027", "B", "Topology", "", 2, start=1)


def test_a_new_course_name_that_differs_only_in_case_is_refused(root):
    with pytest.raises(nf.NewFolderError, match="Linear Algebra"):
        nf.add_course(root, "2026-2027", "B", "linear algebra", "", 3, start=1)
    assert not (root / "2026-2027" / "B" / "linear algebra").exists()


@pytest.mark.parametrize("name", ["", " ", "חדוא", "Calc/1", "../x", "Calc*", "1 Calculus", "Calculus ", "A", "Calc  1" + "x" * 80])
def test_a_course_name_must_be_a_clean_english_name(root, name):
    if name == "Calculus ":
        assert nf.clean_course_name(name) == "Calculus"  # רווחים בקצוות מתנקים
        return
    with pytest.raises(nf.NewFolderError, match="אותיות באנגלית"):
        nf.add_course(root, "2027-2028", "A", name, "חדוא", 3, start=1)
    assert not (root / "2027-2028").exists()  # בקשה שנדחתה לא משאירה כלום


def test_a_course_name_may_hold_numbers_and_a_dash(root):
    assert nf.clean_course_name("  Calculus   1 ") == "Calculus 1"
    assert nf.clean_course_name("Intro-to Logic 2") == "Intro-to Logic 2"


@pytest.mark.parametrize("year, semester, count", [
    ("2027", "A", 3), ("2027-2029", "A", 3), ("27-28", "A", 3), ("2027-2028", "D", 3), ("2027-2028", "a", 3),
    ("2027-2028", "A", 0), ("2027-2028", "A", 16), ("2027-2028", "A", "x"), ("2027-2028", "A", None),
])
def test_a_bad_year_semester_or_count_is_refused_and_nothing_is_made(root, year, semester, count):
    with pytest.raises(nf.NewFolderError):
        nf.add_course(root, year, semester, "Calculus 1", "חדוא", count, start=1)
    assert names(root) == ["2026-2027"]


def test_the_title_must_be_clean(root):
    with pytest.raises(nf.NewFolderError, match="עד 60 תווים"):
        nf.add_course(root, "2027-2028", "A", "Calculus 1", "חדוא/1", 3, start=1)
    assert nf.clean_title("  חדוא   1 ") == "חדוא 1"
    assert nf.clean_title('חדו"א 1') == 'חדו"א 1'   # gershayim is part of Hebrew names


def test_options_list_years_courses_titles_and_counts(root):
    nf.add_course(root, "2027-2028", "B", "Calculus 1", "חדוא 1", 4, start=1)
    o = nf.options(root, {"Linear Algebra": "אלגברה לינארית"}, today=date(2027, 3, 1))
    assert o["years"] == ["2026-2027", "2027-2028"] and o["nextYear"] == "2028-2029" and o["maxAssignments"] == 15
    assert [s["id"] for s in o["semesters"]] == ["A", "B", "C"]
    assert o["courses"] == [
        {"name": "Calculus 1", "title": "חדוא 1", "counts": {"2027-2028/B": 4}},
        {"name": "Linear Algebra", "title": "אלגברה לינארית להנדסה", "counts": {"2026-2027/A": 7}}]


def test_the_next_year_follows_the_last_one_or_the_current_school_year(tmp_path):
    assert nf.next_year(tmp_path, date(2026, 12, 18)) == "2026-2027"
    assert nf.next_year(tmp_path, date(2027, 3, 1)) == "2026-2027"
    (tmp_path / "2026-2027").mkdir()
    assert nf.next_year(tmp_path, date(2026, 12, 18)) == "2027-2028"


def test_a_missing_semester_of_an_existing_year_is_made_too(root):
    nf.add_course(root, "2026-2027", "C", "Summer Topics", "נושאי קיץ", 2, start=1)
    assert names(root / "2026-2027") == ["A", "B", "C"]


def test_a_known_course_always_keeps_the_same_hebrew_name(root):
    """גם אם הקלידו שם אחר בעברית, קורס שיש לו כבר שם בעברית בשנה אחרת מקבל אותו שם."""
    nf.add_course(root, "2026-2027", "B", "Linear Algebra", "לנארית", 2, start=1)
    info = json.loads((root / "2026-2027" / "B" / "Linear Algebra" / paths.COURSE_INFO).read_text(encoding="utf-8"))
    assert info["title"] == "אלגברה לינארית להנדסה"


def test_a_hebrew_name_that_belongs_to_another_course_is_refused(root):
    with pytest.raises(nf.NewFolderError, match="כבר שייך לקורס Linear Algebra"):
        nf.add_course(root, "2026-2027", "A", "Algebra 2", "אלגברה לינארית להנדסה", 3, start=1)
    assert not (root / "2026-2027" / "A" / "Algebra 2").exists()
    # גם שם מהרשימה הקבועה של האתר (קורס ישן שאין לו שם בעברית בתיקייה)
    (root / "2026-2027" / "A" / "Discrete Mathematics").mkdir()
    with pytest.raises(nf.NewFolderError, match="כבר שייך לקורס Discrete Mathematics"):
        nf.add_course(root, "2026-2027", "A", "Discrete 2", "מתמטיקה בדידה", 3, start=1,
                      fallback_titles={"Discrete Mathematics": "מתמטיקה בדידה"})


def test_open_years_makes_each_year_with_three_semesters_and_keeps_what_exists(root):
    (root / "2028-2029" / "B" / "Keep").mkdir(parents=True)
    made = nf.open_years(root, "2027-2028", "2029-2030")
    assert sorted(made) == sorted(f"{y}-{y + 1}/{s}" for y in (2027, 2028, 2029) for s in "ABC" if (y, s) != (2028, "B"))
    assert (root / "2028-2029" / "B" / "Keep").is_dir()
    assert nf.open_years(root, "2027-2028", "2029-2030") == []   # שוב: אין מה לפתוח
    for first, last in (("2029-2030", "2027-2028"), ("2026-2027", "2060-2061"), ("2027", "2028-2029")):
        with pytest.raises(nf.NewFolderError):
            nf.open_years(root, first, last)


def test_what_was_made_is_read_back_and_a_missing_piece_is_reported(root, monkeypatch):
    real = nf.guide.write_guides

    def lose_a_folder(r):
        out = real(r)
        for p in (r / "2027-2028" / "A" / "Calculus 1" / "Assignment 2" / paths.MARKED).glob("*"):
            p.unlink()
        __import__("shutil").rmtree(r / "2027-2028" / "A" / "Calculus 1" / "Assignment 2" / paths.MARKED)
        return out

    monkeypatch.setattr(nf.guide, "write_guides", lose_a_folder)
    with pytest.raises(RuntimeError, match=r"Assignment 2/2 - Graded with comments"):
        nf.add_course(root, "2027-2028", "A", "Calculus 1", "חדוא 1", 3, start=1)
