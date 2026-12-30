"""Who went over which work (moodle/reviewed.py): one file per person, everyone reads them all."""
import json

import pytest

from moodle import grades, paths, reviewed


def test_two_people_write_their_own_files_and_both_are_read(tmp_path):
    reviewed.set_seen(tmp_path, "dana", ["0001", "0002"], True)
    reviewed.set_seen(tmp_path, "ori", ["0002"], True)
    assert reviewed.read_all(tmp_path) == {"0001": ["dana"], "0002": ["dana", "ori"]}
    assert sorted(p.name for p in (tmp_path / paths.REVIEWED).iterdir()) == ["dana.json", "ori.json"]
    assert reviewed.mine(tmp_path, "ori") == {"0002"}


def test_unseen_removes_only_mine(tmp_path):
    reviewed.set_seen(tmp_path, "dana", ["0001", "0002"], True)
    reviewed.set_seen(tmp_path, "ori", ["0002"], True)
    assert reviewed.set_seen(tmp_path, "dana", ["0002", "0009"], False) == {"0001"}
    assert reviewed.read_all(tmp_path) == {"0001": ["dana"], "0002": ["ori"]}
    assert reviewed.set_seen(tmp_path, "dana", ["0001"], False) == set()
    path = tmp_path / paths.REVIEWED / "dana.json"
    assert json.loads(path.read_text(encoding="utf-8")) == {}  # the file stays, empty


def test_seeing_again_keeps_the_first_time(tmp_path):
    reviewed.set_seen(tmp_path, "dana", ["0001"], True)
    path = tmp_path / paths.REVIEWED / "dana.json"
    before = path.read_bytes()
    reviewed.set_seen(tmp_path, "dana", ["0001"], True)
    assert path.read_bytes() == before


def test_a_bad_number_is_refused(tmp_path):
    with pytest.raises(ValueError):
        reviewed.set_seen(tmp_path, "dana", ["../1"], True)
    assert not (tmp_path / paths.REVIEWED).exists()


def test_a_broken_file_is_skipped_not_fatal(tmp_path):
    reviewed.set_seen(tmp_path, "dana", ["0001"], True)
    (tmp_path / paths.REVIEWED / "ori.json").write_text("{not json", encoding="utf-8")
    (tmp_path / paths.REVIEWED / "lee.json").write_text("[1]", encoding="utf-8")
    assert reviewed.read_all(tmp_path) == {"0001": ["dana"]}
    assert reviewed.read_all(tmp_path / "nothing") == {}
    assert reviewed.mine(tmp_path, "ori") == set()


def _grade(a_dir, n, at, approved=""):
    grades.update_own(a_dir, n, {"grade": "90", "feedback": "", "points": "", "approved": approved, "graded_at": at}, who="dana")


def test_a_work_graded_again_after_the_mark_waits_for_a_person_again(tmp_path):
    _grade(tmp_path, "0001", "2020-01-01T10:00:00")
    _grade(tmp_path, "0002", "2020-01-01T10:00:00")
    reviewed.set_seen(tmp_path, "dana", ["0001", "0002"], True)
    assert reviewed.mine(tmp_path, "dana") == {"0001", "0002"}
    _grade(tmp_path, "0001", "2999-01-01T10:00:00")          # Claude graded it again
    assert reviewed.mine(tmp_path, "dana") == {"0002"}
    assert reviewed.read_all(tmp_path) == {"0002": ["dana"]}


def test_marking_a_work_graded_again_counts_for_the_new_grade(tmp_path):
    path = tmp_path / paths.REVIEWED / "dana.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"0001": "2020-01-01T10:00:00", "0002": "2020-01-01T10:00:00"}), encoding="utf-8")
    _grade(tmp_path, "0001", "2020-01-02T10:00:00")
    assert reviewed.mine(tmp_path, "dana") == {"0002"}
    reviewed.set_seen(tmp_path, "dana", ["0001", "0002"], True)
    assert reviewed.mine(tmp_path, "dana") == {"0001", "0002"}
    assert json.loads(path.read_text(encoding="utf-8"))["0002"] == "2020-01-01T10:00:00"   # still counted: its first time stays


def test_a_persons_own_edit_keeps_the_mark(tmp_path):
    _grade(tmp_path, "0001", "2020-01-01T10:00:00")
    reviewed.set_seen(tmp_path, "dana", ["0001"], True)
    _grade(tmp_path, "0001", "2999-01-01T10:00:00.000001", approved="dana (PC) 2999-01-01")
    assert reviewed.mine(tmp_path, "dana") == {"0001"}


# ---------- the sections of a work ----------
def sections_file(a_dir, who="dana"):
    return a_dir / paths.REVIEWED / paths.REVIEWED_SECTIONS / f"{who}.json"


def test_the_sections_of_a_work_are_marked_one_by_one(tmp_path):
    reviewed.set_sections(tmp_path, "dana", "0001", ["2א"], True)
    reviewed.set_sections(tmp_path, "dana", "0001", ["3ב", "2ב"], True)
    reviewed.set_sections(tmp_path, "dana", "0002", ["2א"], True)
    reviewed.set_sections(tmp_path, "ori", "0001", ["7"], True)
    assert {n: sorted(x) for n, x in reviewed.my_sections(tmp_path, "dana").items()} == {"0001": ["2א", "2ב", "3ב"], "0002": ["2א"]}
    assert reviewed.my_sections(tmp_path, "ori") == {"0001": ["7"]}
    reviewed.set_sections(tmp_path, "dana", "0001", ["2ב", "3ב", "לא היה"], False)
    assert reviewed.my_sections(tmp_path, "dana") == {"0001": ["2א"], "0002": ["2א"]}
    reviewed.set_sections(tmp_path, "dana", "0002", ["2א"], False)
    assert "0002" not in json.loads(sections_file(tmp_path).read_text(encoding="utf-8"))
    # the whole work is another mark: neither changes the other, and an older system sees only the whole works
    assert reviewed.mine(tmp_path, "dana") == set() and reviewed.read_all(tmp_path) == {}


def test_marking_a_section_again_keeps_the_first_time(tmp_path):
    reviewed.set_sections(tmp_path, "dana", "0001", ["2א"], True)
    before = sections_file(tmp_path).read_bytes()
    reviewed.set_sections(tmp_path, "dana", "0001", ["2א"], True)
    assert sections_file(tmp_path).read_bytes() == before


def test_a_new_grading_takes_the_sections_back(tmp_path, monkeypatch):
    reviewed.set_sections(tmp_path, "dana", "0001", ["2א"], True)
    rows = {"0001": {"graded_at": "2999-01-01T00:00:00", "approved": ""}}
    monkeypatch.setattr(grades, "read", lambda a_dir: rows)
    assert reviewed.my_sections(tmp_path, "dana") == {}
    rows["0001"]["approved"] = "dana (PC) 2999-01-02"      # a person's own save never takes marks away
    assert reviewed.my_sections(tmp_path, "dana") == {"0001": ["2א"]}


def test_quick_clicks_lose_no_section(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    labels = [f"{i}א" for i in range(12)]
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda x: reviewed.set_sections(tmp_path, "dana", "0001", [x], True), labels))
    assert sorted(reviewed.my_sections(tmp_path, "dana")["0001"]) == sorted(labels)


def test_bad_section_files_and_numbers(tmp_path):
    with pytest.raises(ValueError):
        reviewed.set_sections(tmp_path, "dana", "../1", ["2א"], True)
    assert not (tmp_path / paths.REVIEWED).exists()
    path = sections_file(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text("[1]", encoding="utf-8")
    assert reviewed.my_sections(tmp_path, "dana") == {}
    with pytest.raises(ValueError):
        reviewed.set_sections(tmp_path, "dana", "0001", ["2א"], True)
    assert path.read_text(encoding="utf-8") == "[1]"       # a broken file is never written over
