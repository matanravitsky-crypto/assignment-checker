"""Fixtures of the rubric part's tests: a made-up assignment, the work folder, a valid rubric.json. Nothing above grading."""
import json
import os
from pathlib import Path

import pymupdf
import pytest

PEDAGOGY = "פדגוגי"
LABELS = ("קבוצות 11", "קבוצות 12")


def _pdf(path: Path, pages: int = 1, text: str = "x") -> None:
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 72), f"{text} {i}")
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    doc.close()


@pytest.fixture
def assignment(tmp_path, monkeypatch):
    """`2026-2027/A/Linear Algebra/Assignment 0` with 6 one-page submissions, the sheet and the official solution."""
    data = tmp_path / "data"
    monkeypatch.setenv("ASSIGNMENT_DATA", str(data))
    a = data / "2026-2027" / "A" / "Linear Algebra" / "Assignment 0"
    (a / "1 - Submissions to grade").mkdir(parents=True)
    (a / "Assignment details.json").write_text(json.dumps({
        "id": "99000001", "questions": [{"sheet": "קבוצות", "numbers": [11, 12]}], "max_grade": 100,
        "rubric": {"questions": [{"label": LABELS[0], "points": 50}, {"label": LABELS[1], "points": 50}]}},
        ensure_ascii=False), encoding="utf-8")
    for n in range(1, 7):
        _pdf(a / "1 - Submissions to grade" / f"{n:04d}.pdf", 1, f"work {n}")
    _pdf(a / PEDAGOGY / "Exercise sheet 1.pdf", 2, "sheet")
    _pdf(a / PEDAGOGY / "Official solution.pdf", 2, "solution")
    return a


@pytest.fixture
def work_root() -> Path:
    """The local work folder of this test (tests/conftest.py points RUBRIC_WORK at a temp folder for every test)."""
    root = Path(os.environ["RUBRIC_WORK"])
    root.mkdir(parents=True, exist_ok=True)
    return root


def _section(label: str) -> dict:
    return {"letter": "א", "points": 50, "title": "חיתוך קבוצות", "answer": "$A \\cap B = \\{1\\}$",
            "steps": [{"desc": "מוצא את האיברים המשותפים", "points": 30}, {"desc": "כותב את התשובה בסימון נכון", "points": 20}],
            "errors": [{"desc": "מחסיר איבר משותף", "type": "חישוב", "regular": "5", "strict": "6"},
                       {"desc": "כותב איחוד במקום חיתוך", "type": "הבנה", "regular": "20", "strict": "21"}]}


@pytest.fixture
def rubric_json() -> dict:
    """A made-up rubric.json for the two labels of `assignment`, one section a question, 50 points each; strict = regular + 1."""
    return {"course": "אלגברה לינארית", "max_grade": 100,
            "questions": [{"n": label, "points": 50, "sections": [_section(label)]} for label in LABELS]}
