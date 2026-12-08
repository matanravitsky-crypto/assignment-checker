"""The release checklist: what stops a work, and what must not (real cases of 7.12)."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import checklist  # noqa: E402

RED = (0.85, 0, 0)


def _work(**kw):
    w = {"questions": [{"label": "1", "points": 3, "of": 4}], "marks": []}
    w.update(kw)
    return w


class PointsTests(unittest.TestCase):
    def test_unmarked_and_mismatch(self):
        kinds = [f["kind"] for f in checklist.point_findings(_work())]
        self.assertEqual(kinds, ["unmarked_deduction"])
        w = _work(marks=[{"part": "1", "deduct": 2, "text": "שגוי: x"}])
        self.assertEqual([f["kind"] for f in checklist.point_findings(w)], ["deduct_mismatch"])
        w = _work(marks=[{"part": "1", "deduct": 1, "text": "שגוי: x"}])
        self.assertEqual(checklist.point_findings(w), [])

    def test_not_submitted_is_not_a_missing_mark(self):  # hw4 0884: a partial submission
        self.assertEqual(checklist.point_findings(_work(not_submitted=["1"])), [])


class NeededTests(unittest.TestCase):
    def test_advice_on_a_correct_section(self):
        w = {"questions": [{"label": "2", "points": 4, "of": 4}],
             "marks": [{"part": "2", "deduct": 0, "text": "הערה: מומלץ לכתוב את ההסבר המלא"}]}
        self.assertEqual([f["kind"] for f in checklist.needed_findings(w)], ["advice_note"])

    def test_repeated_note_is_a_warning(self):
        w = {"questions": [], "marks": [{"part": "1", "text": "חסר: מטריצת המקדמים"}] * 4}
        f = checklist.needed_findings(w)
        self.assertEqual((f[0]["kind"], f[0]["severity"]), ("repeated_note", 1))


class DrawnTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "in").mkdir()
        src = pymupdf.open()
        p = src.new_page(width=595, height=842)
        p.draw_rect(pymupdf.Rect(100, 100, 300, 140), color=(0, 0, 0), fill=(0, 0, 0))  # the student's writing
        src.save(self.tmp / "in" / "0001.pdf")
        self.src = self.tmp / "in" / "0001.pdf"

    def _graded(self, note_at, box):
        doc = pymupdf.open(self.src)
        page = doc[0]
        page.draw_rect(box, color=RED, width=1)
        page.insert_text(note_at, "note: a long note on the page", fontsize=10, color=RED, fontname="helv")
        out = self.tmp / "graded.pdf"
        doc.save(out)
        return out

    def test_note_over_writing_stops_and_beside_does_not(self):
        g = self._graded((110, 125), pymupdf.Rect(100, 100, 300, 140))
        self.assertTrue(any(f["kind"] == "note_over_writing" for f in checklist.note_places(self.tmp / "in", g, 1)))
        g = self._graded((110, 400), pymupdf.Rect(100, 100, 300, 140))
        self.assertEqual(checklist.note_places(self.tmp / "in", g, 1), [])

    def test_tiny_box_on_blank_paper(self):  # hw5 0034 6א: 13x15 next to the student's frame
        g = self._graded((110, 400), pymupdf.Rect(400, 500, 413, 515))
        m = {"page": 1, "part": "6א", "text": "חסר: בדיקה", "x0": 400 / 595 * 1000, "y0": 500 / 842 * 1000,
             "x1": 413 / 595 * 1000, "y1": 515 / 842 * 1000}
        self.assertEqual([f["kind"] for f in checklist.tiny_boxes(g, {"marks": [m]}, 1)], ["box_tiny"])
        m.update(x0=100 / 595 * 1000, y0=110 / 842 * 1000, x1=113 / 595 * 1000, y1=125 / 842 * 1000)  # on writing
        self.assertEqual(checklist.tiny_boxes(g, {"marks": [m]}, 1), [])


if __name__ == "__main__":
    unittest.main()
