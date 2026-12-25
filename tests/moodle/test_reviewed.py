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
