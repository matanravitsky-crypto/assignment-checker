"""The permissions folder next to the courses (moodle/access.py) is never taken for a course."""
from dashboard import folder_view
from moodle import access


def test_the_access_folder_is_not_a_course(tmp_path, monkeypatch):
    monkeypatch.setenv("BODEK_LOCK_DIR", str(tmp_path / "locks"))
    root = tmp_path / "data"
    access.init(root, "admin@post.bgu.ac.il")
    (root / "2026-2027" / "A" / "Linear Algebra").mkdir(parents=True)   # a course sits in its semester
    assert [p.name for p in folder_view.courses(root)] == ["Linear Algebra"]
