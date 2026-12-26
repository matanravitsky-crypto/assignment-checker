import csv
import hashlib
import json
from pathlib import Path

import pymupdf
import pytest

from moodle import paths

LABELS = ("קבוצות 11", "קבוצות 12")
NAME = "Dana Levi"                                     # made up: the name in the key table of work 0002


@pytest.fixture(autouse=True)
def _data_dir(tmp_path, monkeypatch):
    """Grading tests never write into the real shared data folder (usage log)."""
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path / "data"))
    (tmp_path / "data").mkdir()


def _pdf(path: Path, text: str) -> None:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), text)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    doc.close()


@pytest.fixture
def assignment(tmp_path) -> Path:
    """A small made-up assignment in the data folder: two questions of 50 points, three one-page works, a key table (made-up
    names and ids). Its grading options are the defaults (no ink guard, no release checklist)."""
    a = tmp_path / "data" / "2026-2027" / "A" / "Linear Algebra" / "Assignment 0"
    (a / paths.TO_GRADE).mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({
        "id": "99000001", "questions": [{"sheet": "קבוצות", "numbers": [11, 12]}], "max_grade": 100,
        "rubric": {"questions": [{"label": LABELS[0], "points": 50}, {"label": LABELS[1], "points": 50}]}},
        ensure_ascii=False), encoding="utf-8")
    rows = []
    for i, name in enumerate(("Noa Cohen", NAME, "Itai Mizrahi"), start=1):
        n = f"{i:04d}"
        _pdf(a / paths.TO_GRADE / f"{n}.pdf", f"work {n}: A = {{1, 2}}")
        rows.append({"number": n, "anon_file": f"{n}.pdf", "participant_id": str(500 + i),
                     "original_folder": f"{name}_{500 + i}_assignsubmission_file", "original_file": "hw.pdf"})
    with (a / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return a


@pytest.fixture
def fake_ask():
    """A fake grading Claude (tests/fakes.py FakeGrader) for the two questions of `assignment`; it records every request."""
    from tests.fakes import FakeGrader
    return FakeGrader(LABELS)


@pytest.fixture
def graded_assignment(assignment, fake_ask) -> Path:
    """`assignment` after a real grading run (`grade_assignment`) with `fake_ask`: grade rows, notes, marked PDFs, claims."""
    from grading import grade
    rep = grade.grade_assignment(assignment, ask=fake_ask, model="m", who="בודקת")
    assert sorted(rep.graded) == ["0001", "0002", "0003"], rep
    return assignment


@pytest.fixture
def tree_hash():
    """A function: the hash of every file under a folder (relative path and bytes). Equal before and after = nothing written."""
    def run(folder: Path) -> str:
        h = hashlib.sha256()
        for p in sorted(Path(folder).rglob("*")):
            if p.is_file():
                h.update(p.relative_to(folder).as_posix().encode("utf-8") + b"\0" + p.read_bytes() + b"\0")
        return h.hexdigest()
    return run
