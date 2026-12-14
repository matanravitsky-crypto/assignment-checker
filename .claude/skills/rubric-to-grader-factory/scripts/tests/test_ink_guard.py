"""Tests of ink_guard.py: the bug of the real LA2 tablet work, rebuilt here without any student's page.

    py -3 -m unittest discover -s scripts/tests -v
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ink_guard  # noqa: E402
import safety  # noqa: E402

A4 = (595, 842)


def tablet_page(doc: pymupdf.Document, inline: bool) -> pymupdf.Page:
    """Squared paper in the content; the 'handwriting' only in an Ink annotation (thin pen), written inline in
    /Annots when `inline` (the real work: PDFium, inline /Stamp and /Ink with appearance streams)."""
    page = doc.new_page(width=A4[0], height=A4[1])
    for k in range(0, 842, 14):
        page.draw_line((0, k), (595, k), color=(0.85, 0.85, 0.85), width=0.3)
    strokes = [[(80 + j * 55, 100 + i * 60), (105 + j * 55, 112 + i * 60)] for i in range(10) for j in range(8)]
    annot = page.add_ink_annot(strokes)
    annot.set_border(width=0.9)
    annot.set_colors(stroke=(0, 0, 0))
    annot.update()
    if inline:
        body = doc.xref_object(annot.xref, compressed=True)
        body = body.replace(f"/P {page.xref} 0 R", "")
        doc.xref_set_key(page.xref, "Annots", f"[{body}]")
    return page


def scan_page(doc: pymupdf.Document) -> pymupdf.Page:
    page = doc.new_page(width=A4[0], height=A4[1])
    for i in range(12):
        page.draw_line((60, 80 + i * 40), (530, 88 + i * 40), color=(0, 0, 0), width=2)
    return page


def system_copy(src: Path, dst: Path) -> Path:
    """What the system does today: one PDF with insert_pdf, which drops inline annotations."""
    out = pymupdf.open()
    with pymupdf.open(src) as d:
        out.insert_pdf(d)
    out.save(dst)
    return dst


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="guard-"))
        (self.tmp / "in").mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def work(self, *kinds: str) -> Path:
        doc = pymupdf.open()
        for k in kinds:
            {"inline": lambda: tablet_page(doc, True), "ref": lambda: tablet_page(doc, False),
             "scan": lambda: scan_page(doc), "rotated": lambda: scan_page(doc).set_rotation(90)}[k]()
        f = self.tmp / "in" / "work.pdf"
        doc.save(f)
        doc.close()
        return f

    def test_the_bug_is_real_without_the_guard(self):
        f = self.work("inline")
        with pymupdf.open(f) as d:
            self.assertGreaterEqual(safety.page_ink(d[0], annots=True), safety.WRITTEN)
        with pymupdf.open(system_copy(f, self.tmp / "copy.pdf")) as d:
            self.assertLess(safety.page_ink(d[0], annots=True), safety.WRITTEN)  # blank squared paper

    def test_normalize_keeps_the_ink_through_the_system_copy(self):
        f = self.work("inline", "ref", "scan", "rotated")
        report = ink_guard.normalize([f], self.tmp / "norm.pdf")
        self.assertEqual([r["done"] for r in report], ["flattened", "flattened", "kept", "flattened"])
        with pymupdf.open(system_copy(self.tmp / "norm.pdf", self.tmp / "copy.pdf")) as d, pymupdf.open(f) as o:
            for page, orig in zip(d, o):
                seen = safety.page_ink(orig, annots=True)
                self.assertGreaterEqual(safety.page_ink(page, annots=False), ink_guard.KEEP * seen)
                self.assertEqual(page.rotation, 0)
                self.assertEqual(list(page.annots()), [])
            self.assertEqual(d[3].rect.width, 842)  # the rotated page as the student sees it

    def test_a_clean_scan_is_copied_untouched(self):
        f = self.work("scan")
        report = ink_guard.normalize([f], self.tmp / "norm.pdf")
        self.assertEqual(report[0]["done"], "kept")
        with pymupdf.open(self.tmp / "norm.pdf") as d:
            self.assertEqual(d[0].get_images(), [])  # still vector: not drawn as a picture

    def test_images_are_taken_as_pages(self):
        doc = pymupdf.open()
        scan_page(doc)
        png = self.tmp / "in" / "photo.png"
        doc[0].get_pixmap(dpi=100).save(png)
        report = ink_guard.normalize([png], self.tmp / "norm.pdf")
        self.assertEqual(len(report), 1)
        self.assertGreaterEqual(report[0]["ink_kept"], safety.WRITTEN)

    def test_final_check_blocks_an_empty_return(self):
        f = self.work("inline")
        graded = pymupdf.open()
        graded.new_page(width=A4[0], height=A4[1])  # the grade page
        with pymupdf.open(f) as d:
            graded.insert_pdf(d)  # the ink is lost here
        graded.save(self.tmp / "graded.pdf")
        work = {"grade": 0, "questions": [{"label": "1", "points": 0, "of": 10}], "not_submitted": ["1"]}
        res = ink_guard.final_check(f.parent, self.tmp / "graded.pdf", work)
        self.assertTrue(res["blocked"])
        self.assertTrue({"ink_lost", "zero_with_ink"} <= {x["kind"] for x in res["findings"]})

    def test_final_check_passes_a_good_return(self):
        f = self.work("inline")
        ink_guard.normalize([f], self.tmp / "norm.pdf")
        graded = pymupdf.open()
        graded.new_page(width=A4[0], height=A4[1])
        with pymupdf.open(self.tmp / "norm.pdf") as d:
            graded.insert_pdf(d)
        graded[1].draw_rect((60, 60, 300, 120), color=(1, 0, 0), width=3)
        graded.save(self.tmp / "graded.pdf")
        work = {"grade": 70, "questions": [{"label": "1", "points": 7, "of": 10}]}
        self.assertFalse(ink_guard.final_check(f.parent, self.tmp / "graded.pdf", work)["blocked"])

    def test_a_truly_empty_file_with_zero_is_not_blocked(self):
        doc = pymupdf.open()
        doc.new_page(width=A4[0], height=A4[1])
        f = self.tmp / "in" / "work.pdf"
        doc.save(f)
        work = {"grade": 0, "questions": [{"label": "1", "points": 0, "of": 10}], "not_submitted": ["1"]}
        self.assertFalse(ink_guard.final_check(f.parent, None, work)["blocked"])

    def test_cli_exit_codes(self):
        f = self.work("inline")
        self.assertEqual(ink_guard.main(["normalize", str(self.tmp / "n.pdf"), str(f)]), 0)
        self.assertEqual(ink_guard.main([]), 2)


if __name__ == "__main__":
    unittest.main()
