"""notelayout: many notes on one page stay in order - no overlap, inside the page, never over the writing."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import notelayout  # noqa: E402


def _page(ink_rows=()):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    for y in ink_rows:  # a line of "writing": words with gaps (a solid line across the page is a grid line)
        for x in range((y // 16 % 2) * 22, 595, 44):  # staggered, like words: no row or column is a grid line
            page.draw_rect(pymupdf.Rect(x, y, x + 20, y + 14), color=(0, 0, 0), fill=(0, 0, 0))
    return doc, page


class LayoutTests(unittest.TestCase):
    def test_many_notes_do_not_overlap_and_avoid_ink(self):
        doc, page = _page(ink_rows=range(60, 500, 40))
        items = [{"box": pymupdf.Rect(60 + 60 * (i % 7), 58 + 40 * (i // 7) * 3, 110 + 60 * (i % 7), 76 + 40 * (i // 7) * 3),
                  "note": f"שגוי: הערה מספר {i}"} for i in range(14)]
        placed = notelayout.layout(page, items)
        rects = [p.rect for p in placed if p.rect is not None]
        e = notelayout.EDGE
        inner = page.rect + (e, e, -e, -e)
        free = notelayout._Free(page)
        for i, r in enumerate(rects):
            self.assertTrue(inner.contains(r))
            self.assertLessEqual(free.ink_share(r), notelayout.INK_OK)
            for b in items:
                self.assertFalse(r.intersects(b["box"]))
            for s in rects[i + 1:]:
                self.assertFalse(r.intersects(s))
        self.assertEqual(len(placed), len(items))

    def test_no_room_gives_a_numbered_list(self):
        doc, page = _page(ink_rows=range(20, 820, 16))  # the whole page written over
        items = [{"box": pymupdf.Rect(100, 300, 160, 316), "note": "שגוי: אין מקום ליד"}]
        p = notelayout.layout(page, items)[0]
        self.assertEqual(p.number, 1)

    def test_a_near_note_has_a_short_line_or_touches(self):
        doc, page = _page()
        items = [{"box": pymupdf.Rect(200, 200, 260, 220), "note": "הערה קצרה"}]
        p = notelayout.layout(page, items)[0]
        self.assertEqual(p.number, 0)
        self.assertLessEqual(notelayout._distance(p.rect, items[0]["box"]), notelayout.NEAR)


if __name__ == "__main__":
    unittest.main()


class GridTests(unittest.TestCase):
    def test_squared_paper_is_free(self):  # hw5 0118: a dark blue grid counted as writing
        doc = pymupdf.open()
        page = doc.new_page(width=595, height=842)
        for y in range(20, 842, 20):
            page.draw_line((0, y), (595, y), color=(0.3, 0.45, 0.8), width=0.8)
        for x in range(20, 595, 20):
            page.draw_line((x, 0), (x, 842), color=(0.3, 0.45, 0.8), width=0.8)
        free = notelayout._Free(page)
        self.assertLessEqual(free.ink_share(pymupdf.Rect(100, 100, 300, 140)), notelayout.INK_OK)

