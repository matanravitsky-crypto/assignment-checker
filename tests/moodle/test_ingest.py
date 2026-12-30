import json
import os
import tempfile
import time
import zipfile
from pathlib import Path

import pytest

from moodle import ingest, paths
from moodle.ingest import assignment_folder, find_download, name_from_zip, wait_for_download
from tests.layout import DISCRETE_ID, LINEAR, LINEAR_ID, PERIOD


def test_find_download_picks_newest_zip_for_the_assignment():
    with tempfile.TemporaryDirectory() as tmp:
        downloads = Path(tmp)
        old = downloads / "קורס-הגשה 0-3438636.zip"
        new = downloads / "קורס-הגשה 0-3438636 (1).zip"
        other = downloads / "קורס-הגשה 1-3453769.zip"
        partial = downloads / "לא מאושר 877766.crdownload"
        for path in (old, new, other, partial):
            path.write_bytes(b"")
        # "(1)" copies do not end in the id, so they are not picked by mistake
        os.utime(old, (time.time() - 60, time.time() - 60))

        assert find_download("3438636", downloads) == old


def test_find_download_reports_missing_zip():
    with tempfile.TemporaryDirectory() as tmp:
        try:
            find_download("3438636", Path(tmp))
        except FileNotFoundError:
            return
    raise AssertionError("expected FileNotFoundError")


def test_name_from_zip_keeps_dashes_in_the_assignment_name():
    zip_path = Path("214193210120271-הגשה 0 - קבוצות ומרוכבים-3438636.zip")
    assert name_from_zip(zip_path, "3438636") == "הגשה 0 - קבוצות ומרוכבים"


def test_new_assignment_gets_a_named_folder_and_is_found_again():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["ASSIGNMENT_DATA"] = tmp
        try:
            zip_path = Path("214193210120271-הגשה 1 - וקטורים-3438638.zip")
            folder = assignment_folder("3438638", zip_path, LINEAR_ID, "Assignment 1 - Vectors")

            assert folder == Path(tmp) / LINEAR_ID / "Assignment 1 - Vectors"
            info = json.loads((folder / paths.INFO).read_text(encoding="utf-8"))
            assert info == {"id": "3438638", "course": LINEAR, "name": "Assignment 1 - Vectors",
                            "title": "הגשה 1 - וקטורים"}
            # The next download finds it by id, with no names needed
            assert assignment_folder("3438638", zip_path, None, None) == folder
        finally:
            del os.environ["ASSIGNMENT_DATA"]


def test_a_pull_takes_the_folder_the_site_opened_ahead_instead_of_making_a_second_one(tmp_path, monkeypatch):
    """הכפתור "הוספה" פותח תיקיית מטלה בלי מזהה מודל. המשיכה הראשונה (גם בשם עם מילים אחרי המספר) נכנסת אליה."""
    from moodle import new_folders
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path))
    new_folders.add_course(tmp_path, "2026-2027", "A", "Linear Algebra", "אלגברה", 3, start=1)
    course = tmp_path / LINEAR_ID
    zip_path = Path("214193210120271-הגשה 2 - מטריצות-3438640.zip")
    folder = assignment_folder("3438640", zip_path, LINEAR_ID, "Assignment 2 - Matrices")
    assert folder == course / "Assignment 2"
    assert sorted(p.name for p in course.iterdir() if p.name.startswith("Assignment")) == [
        "Assignment 1", "Assignment 2", "Assignment 3"]
    assert json.loads((folder / paths.INFO).read_text(encoding="utf-8")) == {
        "course": "Linear Algebra", "name": "Assignment 2", "id": "3438640", "title": "הגשה 2 - מטריצות"}
    assert assignment_folder("3438640", zip_path, None, None) == folder  # אחר כך נמצאת לפי המזהה
    # תיקייה שכבר שייכת למטלה אחרת במודל לא נלקחת
    with pytest.raises(ValueError, match="already belongs"):
        assignment_folder("3438999", Path("x-הגשה 2-3438999.zip"), LINEAR_ID, "Assignment 2")


def test_new_assignment_needs_english_names():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["ASSIGNMENT_DATA"] = tmp
        try:
            assignment_folder("3438638", Path("x-הגשה 1-3438638.zip"), LINEAR_ID, None)
        except ValueError:
            return
        finally:
            del os.environ["ASSIGNMENT_DATA"]
    raise AssertionError("expected ValueError")



class Clock:
    """A fake clock for wait_for_download: every sleep moves time forward and may run a step (Chrome at work)."""

    def __init__(self, steps=()):
        self.now, self.steps = 0.0, list(steps)

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        if self.steps:
            self.steps.pop(0)()


def test_wait_for_download_returns_the_new_zip_once_it_is_whole(tmp_path):
    since = time.time()
    old = tmp_path / "קורס-הגשה 0-3438636.zip"
    old.write_bytes(b"an old download")
    os.utime(old, (since - 600, since - 600))  # was there before the download was asked for: not it
    new = tmp_path / "קורס-הגשה 0-3438636.zip"
    partial = tmp_path / "Unconfirmed 1.crdownload"
    steps = [lambda: partial.write_bytes(b"PK"),
             # Chrome renames it when done (the old one was moved away by an earlier ingest)
             lambda: (partial.unlink(), old.unlink(), new.write_bytes(b"PK whole"))]
    clock = Clock(steps)
    got = wait_for_download("3438636", since, tmp_path, poll_s=1, clock=clock, sleep=clock.sleep)
    assert got == new and got.read_bytes() == b"PK whole"


def test_wait_for_download_gives_up_when_nothing_starts(tmp_path):
    clock = Clock()
    with pytest.raises(TimeoutError, match="did not start"):
        wait_for_download("3438636", time.time(), tmp_path, start_s=10, poll_s=1, clock=clock, sleep=clock.sleep)
    assert clock.now <= 12


def test_wait_for_download_keeps_waiting_while_chrome_downloads(tmp_path):
    (tmp_path / "x-3438636.zip.crdownload").write_bytes(b"PK")
    clock = Clock()
    with pytest.raises(TimeoutError, match="did not finish"):
        wait_for_download("3438636", time.time(), tmp_path, start_s=10, total_s=100, poll_s=5, clock=clock, sleep=clock.sleep)
    assert clock.now > 100


if __name__ == "__main__":
    test_find_download_picks_newest_zip_for_the_assignment()
    test_find_download_reports_missing_zip()
    test_name_from_zip_keeps_dashes_in_the_assignment_name()
    test_new_assignment_gets_a_named_folder_and_is_found_again()
    test_new_assignment_needs_english_names()
    print("All tests passed.")


def _seven_zip_or_skip():
    try:
        return ingest.seven_zip()
    except FileNotFoundError:
        pytest.skip("7-Zip is not installed")


def test_check_whole_passes_a_whole_zip_and_sets_aside_a_cut_one(tmp_path):
    """Moodle can end a big download early, and Chrome still saves it as a .zip (2026-10-23)."""
    _seven_zip_or_skip()
    whole = tmp_path / "214193210120271-הגשה 0-3438636.zip"
    with zipfile.ZipFile(whole, "w", zipfile.ZIP_STORED) as z:
        z.writestr("a_1_assignsubmission_file/x.pdf", os.urandom(200_000))
    ingest.check_whole(whole)  # no error, left where it was
    assert whole.exists()

    whole.write_bytes(whole.read_bytes()[:120_000])  # what a download cut in the middle looks like
    with pytest.raises(ValueError, match=ingest.INCOMPLETE):
        ingest.check_whole(whole)
    assert not whole.exists()
    with pytest.raises(FileNotFoundError):  # the next pull does not take it again
        find_download("3438636", tmp_path)


def test_wait_for_download_reports_how_much_arrived(tmp_path):
    since = time.time()
    partial = tmp_path / "Unconfirmed 1.crdownload"
    new = tmp_path / "קורס-הגשה 0-3438636.zip"
    steps = [lambda: partial.write_bytes(b"P" * 1000),
             lambda: (partial.unlink(), new.write_bytes(b"P" * 3000))]
    sizes = []
    clock = Clock(steps)
    wait_for_download("3438636", since, tmp_path, poll_s=1, clock=clock, sleep=clock.sleep, on_size=sizes.append)
    assert sizes[0] == 0 and 1000 in sizes and sizes[-1] == 3000


def test_ingest_reports_check_extract_and_numbering(tmp_path, monkeypatch):
    """The dashboard's progress bar: the ZIP check and the extraction in percent, then every student folder."""
    _seven_zip_or_skip()
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("ASSIGNMENT_WORK", str(tmp_path / "work"))
    zip_path = tmp_path / "214193210120271-הגשה 0-3438636.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED) as z:
        for pid in ("1001", "1002", "1003"):
            z.writestr(f"Student {pid}_{pid}_assignsubmission_file/hw.pdf", os.urandom(50_000))
    seen = []
    rows = ingest.ingest("3438636", zip_path, LINEAR_ID, "Assignment 0", on_progress=lambda *a: seen.append(a))
    assert len(rows) == 3
    phases = [p for p, *_ in seen]
    assert phases.index("check") < phases.index("extract") < phases.index("number")
    assert ("extract", 100, 100) in seen or seen[phases.index("number") - 1][0] == "extract"
    assert [d for p, d, _ in seen if p == "number"] == [0, 1, 2] and all(t == 3 for p, _, t in seen if p == "number")



STEM = "214193210120271-הגשה 0-3438636"


def _parts(downloads, students_per_part, failed=(), sizes=None):
    """What moodle/download_parts.js leaves in Downloads: a ZIP per part, then the list of parts."""
    files = []
    for i, students in enumerate(students_per_part, 1):
        name = f"{STEM} part {i:03} of {len(students_per_part):03}.zip"
        with zipfile.ZipFile(downloads / name, "w") as z:
            for s in students:
                z.writestr(f"{s}_assignsubmission_file/x.pdf", b"%PDF " + s.encode())
        files.append({"name": name, "size": (downloads / name).stat().st_size})
    for f, size in zip(files, sizes or []):
        f["size"] = size
    listed = {"users": 2, "parts": len(files), "empty": [], "failed": list(failed), "files": files}
    (downloads / f"{STEM}.json").write_text(json.dumps(listed), encoding="utf-8")
    return downloads / f"{STEM}.json"


def test_gather_parts_gives_every_listed_part_in_order(tmp_path):
    listed = _parts(tmp_path, [["a_1"], ["b_2"]])
    assert [p.name for p in ingest.gather_parts(listed)] == [f"{STEM} part 001 of 002.zip", f"{STEM} part 002 of 002.zip"]
    assert find_download("3438636", tmp_path) == listed  # the list is what a pull takes
    assert ingest.parts_arrived("3438636", 0, tmp_path) == 2
    assert ingest.parts_progress("3438636", 0, tmp_path) == (2, 2)  # "of 002": the bar knows the total


def test_parts_progress_takes_the_highest_planned_count(tmp_path):
    """A part Moodle cut is asked for again in two halves, so later parts say "of" a bigger number."""
    for name in ["part 001 of 015", "part 002 of 016", "part 003 of 016 (1)"]:
        (tmp_path / f"{STEM} {name}.zip").write_bytes(b"x")
    (tmp_path / "other-999 part 001 of 040.zip").write_bytes(b"x")  # another assignment
    assert ingest.parts_progress("3438636", 0, tmp_path) == (3, 16)
    assert ingest.parts_progress("3438636", time.time() + 60, tmp_path) == (0, 0)  # from an earlier download


def test_gather_parts_finds_a_part_chrome_renamed(tmp_path):
    listed = _parts(tmp_path, [["a_1"]])
    part = tmp_path / f"{STEM} part 001 of 001.zip"
    part.rename(tmp_path / f"{STEM} part 001 of 001 (1).zip")  # the name was taken by an older download
    assert [p.name for p in ingest.gather_parts(listed)] == [f"{STEM} part 001 of 001 (1).zip"]


@pytest.mark.parametrize("kind", ["failed", "missing", "wrong size", "a path"])
def test_gather_parts_sets_aside_a_download_that_is_not_whole(tmp_path, kind):
    listed = _parts(tmp_path, [["a_1"], ["b_2"]], failed=[2] if kind == "failed" else (),
                    sizes=[1, 1] if kind == "wrong size" else None)
    if kind == "missing":
        (tmp_path / f"{STEM} part 002 of 002.zip").unlink()
    if kind == "a path":  # a name in the list never reaches outside Downloads
        data = json.loads(listed.read_text(encoding="utf-8"))
        data["files"][0]["name"] = "../" + data["files"][0]["name"]
        (tmp_path.parent / data["files"][0]["name"].removeprefix("../")).write_bytes(b"")
        data["files"][0]["name"] = "elsewhere/nothing.zip"
        listed.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match=ingest.INCOMPLETE):
        ingest.gather_parts(listed)
    assert not listed.exists() and (tmp_path / f"{STEM} ({ingest.INCOMPLETE}).json").exists()
    with pytest.raises(FileNotFoundError):
        find_download("3438636", tmp_path)


def test_check_whole_refuses_a_zip_without_a_folder_per_student(tmp_path):
    """Moodle's folders option was off for two parts on 2026-10-23: loose files have no participant id."""
    _seven_zip_or_skip()
    flat = tmp_path / "x-3438636.zip"
    with zipfile.ZipFile(flat, "w") as z:
        z.writestr("a_1_assignsubmission_file/x.pdf", b"%PDF in a folder")
        z.writestr("b_2_assignsubmission_file_x.pdf", b"%PDF loose")
    with pytest.raises(ValueError, match=ingest.NO_FOLDERS):
        ingest.check_whole(flat)
    assert ingest.files_without_folder(tmp_path / f"x-3438636 ({ingest.INCOMPLETE}).zip") == 1


def test_one_moodle_id_in_two_folders_is_refused(tmp_path, monkeypatch):
    """A copied assignment folder: the pull must not guess which of the two gets the submissions."""
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path))
    for course, name in [(LINEAR_ID, "Assignment 0"), (DISCRETE_ID, "Assignment 1")]:
        d = tmp_path / course / name
        d.mkdir(parents=True)
        (d / paths.INFO).write_text(json.dumps({"id": "3438636"}), encoding="utf-8")
    with pytest.raises(paths.TwoFolders, match="2 assignment folders"):
        paths.find_assignment("3438636")
    (tmp_path / DISCRETE_ID / "Assignment 1" / paths.INFO).write_text(json.dumps({"id": "3500001"}), encoding="utf-8")
    assert paths.find_assignment("3438636") == tmp_path / LINEAR_ID / "Assignment 0"
    assert paths.find_assignment("3500001") == tmp_path / DISCRETE_ID / "Assignment 1"


# ---------- a pull by hand: a person downloads, the code takes every ZIP that waits ----------
def _hand_zip(path, pids):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        for pid in pids:
            z.writestr(f"Student {pid}_{pid}_assignsubmission_file/hw.pdf", b"%PDF " + pid.encode())


def test_find_downloads_takes_every_zip_downloaded_by_hand_oldest_first(tmp_path):
    """Moodle names every "download selected" ZIP the same, so Chrome adds " (1)", " (2)"... A ZIP set aside as
    incomplete, a ZIP of another assignment, and the parts of the site's own download are not taken."""
    names = [f"{STEM}.zip", f"{STEM} (1).zip", f"{STEM} (2).zip"]
    for i, name in enumerate(names):
        _hand_zip(tmp_path / name, [str(1000 + i)])
        os.utime(tmp_path / name, (1_700_000_000 + i, 1_700_000_000 + i))
    _hand_zip(tmp_path / f"{STEM} ({ingest.INCOMPLETE}).zip", ["1"])
    _hand_zip(tmp_path / "214193210120271-הגשה 1-3438638.zip", ["2"])
    _hand_zip(tmp_path / f"{STEM} part 001 of 002.zip", ["3"])
    assert [p.name for p in ingest.find_downloads("3438636", tmp_path)] == names
    assert ingest.name_from_zip(tmp_path / names[2], "3438636") == "הגשה 0"


def test_find_downloads_prefers_the_sites_list_of_parts(tmp_path):
    _hand_zip(tmp_path / f"{STEM}.zip", ["1"])
    listed = _parts(tmp_path, [["a_1"]])
    assert ingest.find_downloads("3438636", tmp_path) == [listed]
    with pytest.raises(FileNotFoundError):
        ingest.find_downloads("3500000", tmp_path)


def test_ingest_takes_several_zips_downloaded_by_hand_and_numbers_once(tmp_path, monkeypatch):
    """Three pages of the grading table, downloaded one by one; a student who is on two pages (the table moved
    between downloads) is numbered once. All three ZIPs are kept together, and the next pull keeps every number."""
    _seven_zip_or_skip()
    monkeypatch.setenv("KEEP_DOWNLOADS", "on")
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("ASSIGNMENT_WORK", str(tmp_path / "work"))
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    pages = [["1001", "1002"], ["1002", "1003"], ["1004"]]
    for i, pids in enumerate(pages):
        _hand_zip(downloads / (f"{STEM}.zip" if i == 0 else f"{STEM} ({i}).zip"), pids)
    monkeypatch.setattr(ingest, "downloads_dir", lambda: downloads)
    rows = ingest.ingest("3438636", None, LINEAR_ID, "Assignment 0")
    assert sorted(r["participant_id"] for r in rows) == ["1001", "1002", "1003", "1004"]
    assert len({r["number"] for r in rows}) == 4
    assert not list(downloads.glob("*.zip"))  # taken, not copied
    target = paths.assignment_dir("3438636")
    kept = [p for p in paths.backup_dir(target).iterdir() if p.is_dir()]
    assert len(kept) == 1 and sorted(p.name for p in kept[0].iterdir()) == ["part 001.zip", "part 002.zip", "part 003.zip"]
    log = (target / paths.PULL_LOG).read_text(encoding="utf-8-sig").splitlines()
    assert log[-1].split(",")[2:6] == ["4", "4", "4", "3"]  # students, new, files, parts
    numbers = {r["participant_id"]: r["number"] for r in rows}

    # the next pull by hand brings one page again plus a new student: nobody changes number
    _hand_zip(downloads / f"{STEM}.zip", ["1003", "1005"])
    rows = ingest.ingest("3438636", None)
    again = {r["participant_id"]: r["number"] for r in rows}
    assert {p: again[p] for p in numbers} == numbers and set(again) == set(numbers) | {"1005"}


def test_the_pull_report_compares_with_what_moodle_showed(tmp_path, monkeypatch):
    _seven_zip_or_skip()
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("ASSIGNMENT_WORK", str(tmp_path / "work"))
    z = tmp_path / f"{STEM}.zip"
    _hand_zip(z, ["1001", "1002", "1003"])
    ingest.ingest("3438636", z, LINEAR_ID, "Assignment 0", expected=5)
    target = paths.assignment_dir("3438636")
    text = (target / paths.PULL_REPORT).read_text(encoding="utf-8-sig")
    assert "חסרים 2" in text and "3 סטודנטים" in text
    assert (target / paths.PULL_CHECK).exists() and "Student" not in text
    _hand_zip(tmp_path / f"{STEM}.zip", ["1004", "1005"])
    ingest.ingest("3438636", tmp_path / f"{STEM}.zip", expected=5)
    assert "תואם" in (target / paths.PULL_REPORT).read_text(encoding="utf-8-sig")


def test_pulled_by_says_who_brought_how_many_new_works(tmp_path):
    assert ingest.pulled_by(tmp_path) == []
    (tmp_path / paths.PULL_LOG).write_text(
        "pulled_at,by,students,new,files,parts,partial\n"
        "2026-12-28T09:08:31,yossi34 (LAPTOP),668,468,668,29,\n"
        "2026-12-28T07:25:55,dana (MacBook.local),200,200,200,5,200\n"
        "2026-12-29T00:06:00,yossi34 (LAPTOP),668,,668,0,\n", encoding="utf-8-sig")
    assert ingest.pulled_by(tmp_path) == [
        {"at": "2026-12-28T07:25:55", "who": "dana", "mine": False, "new": 200},
        {"at": "2026-12-28T09:08:31", "who": "yossi34", "mine": False, "new": 468},
        {"at": "2026-12-29T00:06:00", "who": "yossi34", "mine": False, "new": 0}]
    ingest.log_pull(tmp_path, [{"number": "0001"}, {"number": "0002"}], {1}, 1)
    assert [(r["mine"], r["new"]) for r in ingest.pulled_by(tmp_path) if r["mine"]] == [(True, 1)]
