"""Who went over which work (moodle/reviewed.py): one file per person, everyone reads them all."""
import json

import pytest

from moodle import paths, reviewed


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
