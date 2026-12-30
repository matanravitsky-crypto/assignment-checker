"""White margins only when the page has no room for a note beside its question (the TAs, 2026-12-29, LA7 0054)."""
from __future__ import annotations

import pymupdf

from grading import grade as g


def _page(left: float, rows: int = 40) -> bytes:
    """A page written in `rows` dense lines from x=left to the right edge."""
    with pymupdf.open() as doc:
        page = doc.new_page(width=595, height=842)
        for i in range(rows):
            y = 20 + i * 20
            for x in range(int(left), 585, 6):
                page.draw_line((x, y), (x + 4, y - 12), width=1.5)
        return doc.tobytes()


def _graded(notes: int) -> g.Graded:
    marks = [g.Mark(page=1, x0=880, y0=200 + 90 * i, x1=960, y1=215 + 90 * i, text="חסר: נימוק מלא לתשובה", part=f"{i + 1}")
             for i in range(notes)]
    out = g.Graded.__new__(g.Graded)
    from dataclasses import MISSING, fields
    for f in fields(g.Graded):
        default = f.default if f.default is not MISSING else f.default_factory() if f.default_factory is not MISSING else None
        setattr(out, f.name, default)
    out.marks, out.places = marks, []
    return out


def _crowded(pdf: bytes, notes: int, monkeypatch) -> set[int]:
    monkeypatch.setattr(g, "_dividers", lambda *a: {})
    monkeypatch.setattr(g, "_place_checks", lambda *a: {})
    monkeypatch.setattr(g, "deduct_tags", lambda *a: {})
    monkeypatch.setattr(g, "half_parts", lambda *a: set())
    monkeypatch.setattr(g, "_work_tool", lambda *a: None)
    return g._crowded(pdf, _graded(notes), None, g._archive())


def test_no_margin_when_half_the_page_is_empty(monkeypatch):
    assert _crowded(_page(330), 4, monkeypatch) == set()


def test_margin_when_the_page_is_full(monkeypatch):
    assert _crowded(_page(10), 1, monkeypatch) == {1}


def test_a_pair_of_greek_letters_is_one_expression():
    """hw7 0054: "(α,β)=αe₁+βe₂" was cut after the α, and its two halves came out in the wrong order."""
    from grading import rtl
    assert rtl.segments("הערה: (α,β)=αe₁+βe₂, צירוף ולא זוג") == [
        ("הערה: ", False), ("(α,β)=αe₁+βe₂", True), (", צירוף ולא זוג", False)]
