import os
import time

import pytest

from rubric import work

DAY = 86400


def _file(path, age_days, now):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    os.utime(path, (now - age_days * DAY, now - age_days * DAY))


def _fill(moodle_id, age_days, now):
    base = work.folder(moodle_id)
    _file(base / "inputs" / "submissions" / "pages" / "0001_p01.jpg", age_days, now)
    _file(base / "inputs" / "Solutions.md", age_days, now)
    _file(base / "agents" / "solver.md", age_days, now)


def test_sweep_deletes_only_idle_pages(work_root):
    now = time.time()
    _fill("1", 15, now)
    _fill("2", 13, now)
    _fill("3", 15, now)
    assert work.sweep(now, active=frozenset({"3"})) == ["1"]
    assert not work.pages_dir("1").exists() and (work_root / "1" / "agents" / "solver.md").exists()
    assert (work_root / "1" / "inputs" / "Solutions.md").exists()      # only the student pages go
    assert work.pages_dir("2").exists() and work.pages_dir("3").exists()
    assert work.sweep(now, active=frozenset({"3"})) == []              # nothing left to delete there


def test_the_default_now_is_the_clock(work_root):
    _fill("1", 15, time.time())
    assert work.sweep(active=frozenset({"3"})) == ["1"]


def test_one_new_file_anywhere_keeps_the_pages(work_root):
    now = time.time()
    _fill("1", 15, now)
    _file(work.folder("1") / "agents" / "ta.md", 2, now)       # a report written two days ago: the run is alive
    assert work.sweep(now) == []
    assert work.pages_dir("1").exists()


def test_a_work_folder_is_a_moodle_id_only():
    for bad in ("../x", "a/b", "", "12ab", "..", "1 2"):
        with pytest.raises(ValueError):
            work.folder(bad)
    assert work.folder("99000001").name == "99000001"


def test_the_folder_is_under_the_root_of_this_test(work_root):
    assert work.root() == work_root
    assert work.folder("5").parent == work_root and work.pages_dir("5") == work_root / "5" / "inputs" / "submissions"


def test_root_is_the_home_folder_when_nothing_overrides_it(monkeypatch):
    monkeypatch.delenv("RUBRIC_WORK")
    assert work.root() == work.ROOT and work.ROOT.name == ".rubric-work-site"   # never the skill's ~/.rubric-work


def test_delete_pages_says_whether_there_was_anything(work_root):
    now = time.time()
    _fill("7", 1, now)
    assert work.delete_pages("7") is True and not work.pages_dir("7").exists()
    assert work.delete_pages("7") is False
    assert (work_root / "7" / "agents" / "solver.md").exists()


def test_a_read_only_page_is_deleted_too(work_root):
    now = time.time()
    _fill("8", 1, now)
    page = work.pages_dir("8") / "pages" / "0001_p01.jpg"
    page.chmod(0o444)
    assert work.delete_pages("8") is True and not work.pages_dir("8").exists()


def test_deletes_on_says_the_day_the_pages_go(work_root):
    now = time.time()
    assert work.deletes_on("9") is None                  # no folder
    _fill("9", 3, now)
    expected = time.strftime("%Y-%m-%d", time.localtime(now - 3 * DAY + work.IDLE_DAYS * DAY))
    assert work.deletes_on("9") == expected
    work.delete_pages("9")
    assert work.deletes_on("9") is None                  # no pages left to delete


def test_sweep_skips_things_that_are_not_a_moodle_id_folder(work_root):
    now = time.time()
    _file(work_root / "notes.txt", 30, now)
    _file(work_root / "not-an-id" / "inputs" / "submissions" / "a.jpg", 30, now)
    assert work.sweep(now) == [] and (work_root / "not-an-id" / "inputs" / "submissions").exists()
