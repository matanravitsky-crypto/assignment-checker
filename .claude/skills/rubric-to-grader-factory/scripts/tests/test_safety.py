"""Tests of safety.py on PDFs made here (no student work, no system, no API).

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
import safety  # noqa: E402

A4 = (595, 842)


def kinds(found: list[dict]) -> set[str]:
    return {f["kind"] for f in found}


def written_page(doc: pymupdf.Document, size=A4) -> pymupdf.Page:
    """A page with 'handwriting' drawn into its content (dark strokes)."""
    page = doc.new_page(width=size[0], height=size[1])
    for i in range(12):
        y = 80 + i * 40
        page.draw_line((60, y), (size[0] - 60, y + 8), color=(0, 0, 0), width=3)
    return page


def ink_annot_page(doc: pymupdf.Document) -> pymupdf.Page:
    """A blank page whose 'handwriting' lives only in an /Ink annotation (a tablet)."""
    page = doc.new_page(width=A4[0], height=A4[1])
    strokes = [[(60, 80 + i * 40), (530, 88 + i * 40)] for i in range(12)]
    annot = page.add_ink_annot(strokes)
    annot.set_border(width=3)
    annot.set_colors(stroke=(0, 0, 0))
    annot.update()
    return page


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="safety-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def save(self, doc: pymupdf.Document, folder: str, name: str = "work.pdf") -> Path:
        d = self.tmp / folder
        d.mkdir(parents=True, exist_ok=True)
        doc.save(d / name)
        doc.close()
        return d / name


class InputTests(Base):
    def test_a_written_page_is_clean(self):
        doc = pymupdf.open()
        written_page(doc)
        f = self.save(doc, "in")
        pages = safety.student_pages(f.parent)
        self.assertGreaterEqual(pages[0]["ink"], safety.WRITTEN)
        self.assertEqual(safety.input_findings(pages), [])

    def test_a_thin_pen_counts_as_writing(self):
        """The real LA2 tablet work (2026-12-07): a 0.9 pt pen, a few short strokes a line. At the first thresholds
        (36 dpi, cut 110) it measured 35-74 pixels a page and no page counted as written."""
        doc = pymupdf.open()
        page = doc.new_page(width=A4[0], height=A4[1])
        for i in range(10):
            for j in range(8):
                x, y = 80 + j * 55, 100 + i * 60
                page.draw_line((x, y), (x + 25, y + 12), color=(0, 0, 0), width=0.9)
        for k in range(0, 842, 14):  # light squared paper must not count
            page.draw_line((0, k), (595, k), color=(0.85, 0.85, 0.85), width=0.3)
        f = self.save(doc, "in")
        self.assertGreaterEqual(safety.student_pages(f.parent)[0]["ink"], safety.WRITTEN)

    def test_squared_paper_alone_is_not_writing(self):
        doc = pymupdf.open()
        page = doc.new_page(width=A4[0], height=A4[1])
        for k in range(0, 842, 14):
            page.draw_line((0, k), (595, k), color=(0.85, 0.85, 0.85), width=0.3)
            page.draw_line((k, 0), (k, 842), color=(0.85, 0.85, 0.85), width=0.3)
        f = self.save(doc, "in")
        self.assertLess(safety.student_pages(f.parent)[0]["ink"], safety.WRITTEN)

    def test_ink_only_in_annotations_is_reported(self):
        doc = pymupdf.open()
        ink_annot_page(doc)
        f = self.save(doc, "in")
        pages = safety.student_pages(f.parent)
        self.assertEqual(pages[0]["annots"].get("Ink"), 1)
        self.assertLess(pages[0]["ink_without_annots"], safety.WRITTEN)
        self.assertIn("ink_in_annots", kinds(safety.input_findings(pages)))

    def test_inline_annots_are_reported(self):
        doc = pymupdf.open()
        page = doc.new_page(width=A4[0], height=A4[1])
        doc.xref_set_key(page.xref, "Annots",
                         "[<</Type/Annot/Subtype/Ink/Rect[50 50 300 300]/C[0 0 0]/InkList[[60 60 290 290]]>>]")
        f = self.save(doc, "in")
        pages = safety.student_pages(f.parent)
        self.assertTrue(pages[0]["inline_annots"])
        self.assertIn("inline_annots", kinds(safety.input_findings(pages)))

    def test_rotation_cropbox_and_long_page(self):
        doc = pymupdf.open()
        written_page(doc).set_rotation(90)
        p2 = written_page(doc)
        p2.set_cropbox(pymupdf.Rect(0, 0, 400, 600))
        f = self.save(doc, "in")
        found = kinds(safety.input_findings(safety.student_pages(f.parent)))
        self.assertTrue({"rotated_page", "cropbox"} <= found)
        self.assertNotIn("long_page", found)

        doc = pymupdf.open()
        written_page(doc, size=(300, 1500))
        f = self.save(doc, "long")
        self.assertIn("long_page", kinds(safety.input_findings(safety.student_pages(f.parent))))


class InkTests(Base):
    def graded(self, keep_ink: bool) -> Path:
        """A marked PDF: a grade page first (no text layer: as a flattened marked PDF), then the student's page with
        or without its writing, and a red box either way."""
        doc = pymupdf.open()
        doc.new_page(width=A4[0], height=A4[1]).draw_rect((100, 100, 300, 140), color=(0, 0, 0), width=1)
        page = written_page(doc) if keep_ink else doc.new_page(width=A4[0], height=A4[1])
        page.draw_rect((50, 50, 400, 400), color=(1, 0, 0), width=4)
        return self.save(doc, "out", "0001 - graded.pdf")

    def student(self) -> list[dict]:
        doc = pymupdf.open()
        ink_annot_page(doc)
        return safety.student_pages(self.save(doc, "in").parent)

    def test_ink_lost_blocks_the_work(self):
        work = {"grade": 40, "questions": [{"label": "1", "points": 4, "of": 10}]}
        found = safety.ink_findings(self.student(), self.graded(keep_ink=False), work)
        self.assertIn("ink_lost", kinds(found))
        self.assertTrue(safety.blocked(found))

    def test_ink_kept_is_clean_and_red_marks_do_not_count(self):
        work = {"grade": 40, "questions": [{"label": "1", "points": 4, "of": 10}]}
        self.assertEqual(safety.ink_findings(self.student(), self.graded(keep_ink=True), work), [])

    def test_zero_or_not_found_on_a_written_file_blocks(self):
        pages = self.student()
        zero = {"grade": 0, "questions": [{"label": "1", "points": 0, "of": 10}]}
        self.assertIn("zero_with_ink", kinds(safety.ink_findings(pages, None, zero)))
        half = {"grade": 50, "questions": [{"label": "1"}, {"label": "2"}], "not_submitted": ["2"]}
        self.assertIn("not_found_with_ink", kinds(safety.ink_findings(pages, None, half)))

    def test_a_work_not_graded_by_rule_is_not_blocked(self):
        work = {"grade": 0, "not_graded": "long page", "questions": [{"label": "1"}]}
        self.assertEqual(safety.ink_findings(self.student(), None, work), [])


class ImproperTests(Base):
    """hw2 (7.12): four works of one page each, not graded; two clean tablet pages and a dark-mode one were told the
    scan was poor. And a work not graded must still keep its ink."""

    def pages(self, folder: str, dark: bool = False, size=A4) -> list[dict]:
        doc = pymupdf.open()
        page = doc.new_page(width=size[0], height=size[1])
        if dark:
            page.draw_rect(page.rect, color=None, fill=(0, 0, 0))
        for i in range(10):
            page.draw_line((80, 100 + i * 50), (400, 110 + i * 50), color=(1, 1, 1) if dark else (0, 0, 0), width=1.5)
        return safety.student_pages(self.save(doc, folder).parent)

    def test_a_scan_reason_on_a_clean_or_dark_page(self):
        scan = {"not_graded": "העבודה לא נבדקה כי איכות הסריקה וצורת ההגשה אינן מאפשרות בדיקה."}
        clean = self.pages("clean")
        self.assertEqual(safety.paper_kind(clean[0]), "clean")
        self.assertEqual({"improper_scan_on_clean"}, kinds(safety.improper_findings(clean, scan)))
        dark = self.pages("dark", dark=True, size=(300, 1300))
        self.assertEqual(safety.paper_kind(dark[0]), "dark")
        self.assertIn("improper_scan_on_clean", kinds(safety.improper_findings(dark, scan)))

    def test_a_long_page_with_its_own_reason_is_clean(self):
        long_ = {"not_graded": "העבודה לא נבדקה כי הוגשה כדף אחד ארוך ולא לפי כללי ההגשה (כל שאלה בעמוד נפרד)."}
        self.assertEqual(safety.improper_findings(self.pages("long", size=(300, 1300)), long_), [])
        one_page = {"not_graded": "העבודה לא נבדקה כי הוגשה כדף אחד ארוך ולא לפי כללי ההגשה (כל שאלה בעמוד נפרד)."}
        self.assertEqual(safety.improper_findings(self.pages("a4"), one_page), [])   # the team, 7.12: any one page

    def test_the_whole_work_on_one_page_graded_anyway(self):
        two = {"grade": 80, "questions": [{"label": "1"}, {"label": "2"}]}
        self.assertEqual(kinds(safety.improper_findings(self.pages("one"), two)), {"one_page_graded"})
        one = {"grade": 80, "questions": [{"label": "1"}, {"label": "2"}], "not_submitted": ["2"]}
        self.assertEqual(safety.improper_findings(self.pages("one_q"), one), [])

    def test_a_work_not_graded_still_keeps_its_ink(self):
        doc = pymupdf.open()
        ink_annot_page(doc)
        pages = safety.student_pages(self.save(doc, "in").parent)
        out = pymupdf.open()
        out.new_page(width=A4[0], height=A4[1])
        out.new_page(width=A4[0], height=A4[1])
        graded = self.save(out, "out", "g.pdf")
        found = safety.ink_findings(pages, graded, {"grade": 0, "not_graded": "דף ארוך", "questions": [{"label": "1"}]})
        self.assertIn("ink_lost", kinds(found))
        self.assertNotIn("zero_with_ink", kinds(found))


class FlattenTests(Base):
    def test_flatten_burns_in_ink_and_resets_geometry(self):
        doc = pymupdf.open()
        ink_annot_page(doc).set_rotation(90)
        p2 = written_page(doc)
        p2.set_cropbox(pymupdf.Rect(0, 0, 500, 700))
        src = self.save(doc, "original")
        before = safety.student_pages(src.parent)
        dst = safety.flatten(src, self.tmp / "in" / "work.pdf")
        after = safety.student_pages(dst.parent)
        with pymupdf.open(dst) as flat:
            for page in flat:
                self.assertEqual(page.rotation, 0)
                self.assertEqual(list(page.annots()), [])
                self.assertEqual(tuple(page.cropbox), tuple(page.mediabox))
            self.assertEqual(flat[0].rect.width, 842)  # the rotated page keeps its displayed shape
            self.assertEqual(flat[1].rect.width, 500)  # the cropped page keeps its displayed size
        for b, a in zip(before, after):
            self.assertGreater(a["ink_without_annots"], 0.6 * b["ink"])  # the ink is now in the page itself
        self.assertEqual(safety.input_findings(after), [])


class BoxTests(Base):
    def test_box_on_blank_paper(self):
        doc = pymupdf.open()
        doc.new_page(width=A4[0], height=A4[1])  # the grade page
        page = doc.new_page(width=A4[0], height=A4[1])
        page.draw_rect((100, 100, 200, 200), color=(0, 0, 0), fill=(0, 0, 0))
        page.draw_rect((300, 300, 400, 400), color=(1, 0, 0), width=3)  # the grader's red box itself is not writing
        graded = self.save(doc, "out", "g.pdf")
        # thousandths of the page (A4 595x842): the black square, and the grader's own red box with nothing under it
        work = {"marks": [{"page": 1, "x0": 160, "y0": 110, "x1": 345, "y1": 245, "part": "1", "text": "שגוי: x"},
                          {"page": 1, "box": [504, 356, 672, 475], "part": "2", "text": "שגוי: y"},
                          {"page": 5, "box": [0, 0, 10, 10], "part": "3", "text": "שגוי: z"}]}
        found = safety.box_findings(graded, work, n_student=1)
        self.assertEqual([(f["kind"], f["section"]) for f in found], [("box_on_blank", "2"), ("box_off_page", "3")])


class MathTests(unittest.TestCase):
    """The gate uses the team's notation standard (7.12): the detailed cases are in test_notation.py."""

    def test_every_text_the_student_reads(self):
        work = {"marks": [{"part": "1", "text": "שגוי: הערך הוא -3"}],
                "questions": [{"label": "2", "comment": r"$\begin{bmatrix} 1 \end{bmatrix}$"}],
                "feedback": ["שגוי: $x -> 2$"]}
        got = kinds(safety.math_findings(work))
        self.assertTrue({"bare_negative", "bmatrix", "matrix_inline", "ascii_operator"} <= got, got)


class StyleTests(unittest.TestCase):
    def test_ai_tells(self):
        cases = {
            "שגוי: הדטרמיננטה — לא 0": {"long_dash"},
            "שגוי: 3 – 5": {"long_dash"},
            "הערה: חשוב לציין שהמטריצה הפיכה": {"stock_phrase"},
            "נכון: כל הכבוד! 👍": {"stock_phrase", "exclamations", "emoji"},
            "הערה: “הפיכה”": {"curly_quotes"},
            "חסר: הנימוק…": {"ellipsis_char"},
        }
        for text, want in cases.items():
            self.assertEqual({k for _, k in safety.style_issues(text)}, want, text)

    def test_plain_notes_pass(self):
        for text in ("שגוי: R2-R1→R2, לא R2-R1=R2", "חסר: יש להראות ש-det(A)≠0", "שגוי: x=−3, צריך x=3"):
            self.assertEqual(safety.style_issues(text), [], text)


class ReviewRateTests(unittest.TestCase):
    def test_rate_and_reasons(self):
        works = {f"{i:04d}": {"review": False, "questions": []} for i in range(18)}
        works["0100"] = {"review": "העתקה ודאית", "questions": []}
        works["0101"] = {"review": "9א: 2 או 6", "questions": [{"label": "9א", "range": [2, 6]}]}
        rr = safety.review_rate(works)
        self.assertEqual((rr["works"], rr["sent"], rr["rate"]), (20, 2, 0.1))
        self.assertTrue(rr["over"])
        self.assertEqual(rr["by_reason"], {"copy": 1, "doubt": 1})
        self.assertEqual(rr["doubt_sections"], {"9א": 1})


class TriageTests(unittest.TestCase):
    Q = [{"label": "9א", "range": [5, 6]}, {"label": "9ב", "range": [3, 4]}]

    def test_limit_is_three(self):
        self.assertEqual(safety.DOUBT_LIMIT, 3)

    def test_sent_for_a_small_doubt(self):
        found = safety.triage_findings({"review": "ספק בשאלה 9", "questions": self.Q})
        self.assertEqual(kinds(found), {"review_below_limit", "review_without_section"})

    def test_exactly_three_is_not_sent(self):
        q = [{"label": "9א", "range": [4, 7]}]
        self.assertIn("review_below_limit", kinds(safety.triage_findings({"review": "9א: 4 או 7", "questions": q})))
        self.assertEqual(safety.triage_findings({"review": False, "questions": q}), [])

    def test_big_doubt_not_sent(self):
        q = [{"label": "9א", "range": [2, 6]}]
        self.assertEqual(kinds(safety.triage_findings({"review": False, "questions": q})), {"doubt_not_sent"})

    def test_legitimate_reviews(self):
        q = [{"label": "9א", "range": [2, 6]}]
        self.assertEqual(safety.triage_findings({"review": "9א, עמ' 3: 2 או 6", "questions": q}), [])
        self.assertEqual(safety.triage_findings({"review": "העתקה ודאית מעבודה 0412", "questions": []}), [])
        self.assertEqual(safety.triage_findings({"review": "הבדיקה נכשלה", "questions": []}), [])


class DuplicateTests(Base):
    def test_identical_files_between_works(self):
        doc = pymupdf.open()
        written_page(doc)
        first = self.save(doc, "0001")
        (self.tmp / "0002").mkdir()
        shutil.copyfile(first, self.tmp / "0002" / "other name.pdf")  # the same bytes under another name
        doc = pymupdf.open()
        ink_annot_page(doc)
        written_page(doc, size=(500, 700))
        self.save(doc, "0003")
        prints = {n: safety.fingerprints(self.tmp / n) for n in ("0001", "0002", "0003")}
        out = safety.duplicate_findings(prints)
        self.assertIn("identical_file", kinds(out["0001"]))
        self.assertIn("identical_file", kinds(out["0002"]))
        self.assertNotIn("identical_file", kinds(out["0003"]))


if __name__ == "__main__":
    unittest.main()
