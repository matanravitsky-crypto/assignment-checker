"""The team's math notation standard (7.12.2026): the check, the normalizer, and the renderer that draws it."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mathnotation  # noqa: E402
import mathrender  # noqa: E402
import notetext  # noqa: E402

GOOD = [
    r"שגוי: הערך הנכון הוא $-3$, לא $3$.",
    r"שגוי: בפעולה $R_2 - 2R_1 \to R_2$ התקבלה שורה שגויה.",
    "חסר: המטריצה המורחבת:\n" + r"$$\left(\begin{array}{cc|c} 1 & -2 & 4 \\ 0 & 1 & -3 \end{array}\right)$$",
    r"שגוי: $$\begin{vmatrix} 1 & 2 \\ 3 & 4 \end{vmatrix} = -2$$",
    r"$$\begin{pmatrix} 1 & 2 \\ 2 & 5 \end{pmatrix} \xrightarrow{\substack{R_2 - 2R_1 \to R_2 \\ R_3 + R_1 \to R_3}} \begin{pmatrix} 1 & 2 \\ 0 & 1 \end{pmatrix}$$",
    r"חסר: $$\begin{cases} x + 2y = 5 \\ 3x - y = 1 \end{cases}$$",
    r"נכון: $v \in \operatorname{Span}\{v_1, v_2\}$ ו-$\dim(V) = 3$, $A^{-1}$, $M_{m \times n}(\mathbb{R})$.",
    r"הערה: הפעולה שבוצעה היא $5R_{1} \to R_{1}$ ו-$5R_{2} \to R_{2}$.",  # hw5 0632 15ב: scaling is not backwards
    r"שגוי: $2R_1 + R_2 \to R_2$",
]


class CheckTests(unittest.TestCase):
    def test_the_standards_own_examples_pass(self):
        for note in GOOD:
            self.assertEqual(mathnotation.check(note), [], note)

    def test_every_red_flag(self):
        cases = {
            "שגוי: הערך הוא -3": "bare_negative",
            r"שגוי: $\text{לכן} x = 2$": "hebrew_in_math",
            r"$$\begin{bmatrix} 1 & 2 \end{bmatrix}$$": "bmatrix",
            "שגוי: [[1,2],[3,4]]": "flat_matrix",
            "שגוי: $(1,2; 3,4)$": "flat_matrix",
            "שגוי: $x -> 2$": "ascii_operator",
            "שגוי: $2 * 3$": "ascii_operator",
            "שגוי: $a != b$": "ascii_operator",
            r"שגוי: $\begin{pmatrix} 1 \end{pmatrix}$": "matrix_inline",
            r"$$\begin{pmatrix} 1 \end{pmatrix} = \begin{pmatrix} 2 \end{pmatrix}$$": "equals_between_matrices",
            r"שגוי: $\mathcal{A}$": "unsupported_command",
            r"שגוי: R_2 \to R_1": "latex_outside_math",
            "שגוי: $x = 1/2$": "slash_fraction",
            r"שגוי: $x = 2": "unbalanced_dollar",
            r"שגוי: $R_2 \to R_2 - 2R_1$": "reversed_row_op",
            r"$$\begin{pmatrix} 1 \end{pmatrix} \xrightarrow{R_3 \to \frac{1}{2}R_3} \begin{pmatrix} 2 \end{pmatrix}$$": "reversed_row_op",
            r"שגוי: $\frac{1}{2$": "unbalanced_braces",
        }
        for note, kind in cases.items():
            self.assertIn(kind, [k for _, k in mathnotation.check(note)], note)


class NormalizeTests(unittest.TestCase):
    def test_what_can_be_fixed_without_guessing(self):
        cases = {
            "שגוי: הערך הוא -3": "שגוי: הערך הוא $-3$",
            "שגוי: $x -> 2$": r"שגוי: $x \to 2$",
            "שגוי: $a != b$ ו-$a <= c$": r"שגוי: $a \neq b$ ו-$a \le c$",
            "שגוי: $2 * 3$": r"שגוי: $2 \cdot 3$",
            r"$$\begin{bmatrix} 1 \end{bmatrix}$$": r"$$\begin{pmatrix} 1 \end{pmatrix}$$",
            "שגוי: הדטרמיננטה — לא 0": "שגוי: הדטרמיננטה - לא 0",
            r"שגוי: $R_2 \to R_2 - 2R_1$": r"שגוי: $R_2 - 2R_1 \to R_2$",
            r"שגוי: $R_{3} \to \frac{1}{2}R_{3}$": r"שגוי: $\frac{1}{2}R_{3} \to R_{3}$",
            r"$$\xrightarrow{\substack{R_2 \to R_2 - 2R_1 \\ R_3 \to R_3 + R_1}}$$": r"$$\xrightarrow{\substack{R_2 - 2R_1 \to R_2 \\ R_3 + R_1 \to R_3}}$$",
            r"שגוי: $R_1 \leftrightarrow R_2$": r"שגוי: $R_1 \leftrightarrow R_2$",
        }
        for raw, want in cases.items():
            self.assertEqual(notetext.normalize(raw), want, raw)

    def test_a_good_note_is_left_as_it_is(self):
        for note in GOOD:
            self.assertEqual(notetext.normalize(note), note.strip(), note)


class RenderTests(unittest.TestCase):
    def ink(self, page, rect):
        pix = page.get_pixmap(clip=rect, dpi=100, alpha=False)
        a = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3).astype(int)
        return int(((a[:, :, 0] - a[:, :, 1]) > 80).sum())   # red ink

    def test_every_example_is_drawn_inside_its_rect(self):
        for note in GOOD:
            doc = pymupdf.open()
            page = doc.new_page(width=560, height=300)
            w, h = mathrender.measure_note(note, 11)
            rect = pymupdf.Rect(20, 20, 540, 20 + h + 2)
            used = mathrender.draw_note(page, note, rect, size=11)
            self.assertIsNotNone(used, note)
            self.assertGreater(self.ink(page, rect), 50, note)
            outside = self.ink(page, page.rect) - self.ink(page, rect + (-2, -2, 2, 2))
            self.assertLessEqual(outside, 2, note)          # nothing drawn outside its place

    def test_a_note_that_does_not_fit_is_refused(self):
        doc = pymupdf.open()
        page = doc.new_page(width=300, height=100)
        self.assertIsNone(mathrender.draw_note(page, GOOD[4], (10, 10, 80, 30), size=11))

    def test_a_matrix_is_taller_than_a_line(self):
        _, h_line = mathrender.measure_note(GOOD[0], 11)
        _, h_matrix = mathrender.measure_note(GOOD[3], 11)
        self.assertGreater(h_matrix, 2 * h_line)

    def test_a_negative_number_stays_one_left_to_right_piece(self):
        row = mathrender._lines(GOOD[0], 11)[0][1]
        drawn = [b for b in row.items]
        # drawing order left to right: ".", 3, ", לא" reversed, -3, the rest reversed
        texts = ["".join(getattr(x, "s", "") for x in getattr(b, "items", [b])) for b in drawn]
        self.assertIn("−3", texts)  # a minus sign in math, as KaTeX draws it
        self.assertLess(texts.index("3"), texts.index("−3"))


if __name__ == "__main__":
    unittest.main()


class Hw5Tests(unittest.TestCase):
    """hw5 (7.12): the grader's one-line matrices, an index with no _, the row operation in its other forms."""

    def test_one_line_matrices_become_pmatrix_blocks(self):
        self.assertEqual(notetext.normalize("שגוי: A = (0 -1; 1 0)"),
                         r"שגוי: A = $$\begin{pmatrix} 0 & -1 \\ 1 & 0 \end{pmatrix}$$")
        self.assertEqual(notetext.normalize("שגוי: $[[1,2],[3,4]]$"),
                         r"שגוי: $$\begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix}$$")
        for keep in ["נכון: (1, 2)", "נכון: (a b)", "נכון: (סעיף א; סעיף ב)"]:
            self.assertEqual(notetext.normalize(keep), keep)
        self.assertIn("flat_matrix", [k for _, k in mathnotation.check("שגוי: A = (0 -1; 1 0)")])

    def test_index_without_underscore(self):
        self.assertIn("index_without_underscore", [k for _, k in mathnotation.check(r"שגוי: $A \in M3(\mathbb{R})$")])
        self.assertNotIn("index_without_underscore", [k for _, k in mathnotation.check(r"נכון: $A \in M_3(\mathbb{R})$")])

    def test_row_operation_in_other_forms(self):
        self.assertEqual(notetext.normalize(r"$R_2 \leftarrow R_2 - 2R_1$"), r"$R_2 - 2R_1 \to R_2$")
        self.assertEqual(notetext.normalize(r"$R_2 \to R_3$"), r"$R_2 \to R_3$")   # not the same row: left as it is


class RealNotesTests(unittest.TestCase):
    """Three works graded by the installed graders (7.12): notes in plain Unicode, as the old rules write them."""

    def drawn(self, note):
        row = mathrender._lines(notetext.normalize(note), 10)[0][1]
        return ["".join(getattr(x, "s", "") for x in getattr(b, "items", [b])) for b in row.items]

    def test_an_expression_is_one_left_to_right_piece(self):
        self.assertIn("(1 0 -1 | 1 -1)", self.drawn("שגוי: (1 0 0 | 3 -1); צריך (1 0 -1 | 1 -1)"))
        for t in ["שגוי: 1/α ו-(-α)", "R1-R2/α→R1"]:
            d = mathrender._lines(t, 10)[0][1]   # without normalize: the plain text alone is one island
            texts = ["".join(getattr(x, "s", "") for x in getattr(b, "items", [b])) for b in d.items]
            self.assertTrue(any(p in texts for p in ["1/α", "R1-R2/α→R1"]), texts)

    def test_plain_math_becomes_latex(self):
        cases = {
            "שגוי: 1/α+α/(α-1) ו-(-α/(α-1))": r"שגוי: $\frac{1}{α}+\frac{α}{α-1}$ ו-$(-\frac{α}{α-1})$",
            "הערה: הטעות אחרי R1-R2/α→R1 נמשכת": r"הערה: הטעות אחרי $R_{1}-\frac{R_{2}}{α} \to R_{1}$ נמשכת",
            "שגוי: 2·0+4·1=6": r"שגוי: $2 \cdot 0+4 \cdot 1=6$",
            "הערה: הומוגנית היא המערכת, לא המטריצה": "הערה: הומוגנית היא המערכת, לא המטריצה",
        }
        for raw, want in cases.items():
            self.assertEqual(notetext.normalize(raw), want, raw)
            self.assertEqual(mathnotation.check(notetext.normalize(raw)), [], raw)

    def test_a_negative_in_brackets_is_not_cut(self):
        self.assertEqual(notetext.normalize("שגוי: (1 0 0 | 3 -1)"), "שגוי: (1 0 0 | 3 -1)")
        self.assertEqual(mathnotation.check("שגוי: (1 0 0 | 3 -1)"), [])
        self.assertEqual(notetext.normalize("שגוי: הערך -2, לא 2"), "שגוי: הערך $-2$, לא 2")

    def test_an_exponent_outside_dollar_goes_into_math(self):
        self.assertEqual(notetext.normalize("חסר: A^-1 עבור הערכים"), "חסר: $A^{-1}$ עבור הערכים")


class Hw2RedrawTests(unittest.TestCase):
    """hw2 0389 and 0131, redrawn 7.12: Unicode indices, a bracket around Hebrew, an augmented matrix."""

    def test_unicode_indices_become_latex(self):
        self.assertIn(r"R_{2}-R_{1} \to R_{2}", notetext.normalize("פעולת שורה R₂−R₁→R₂ נכונה"))
        self.assertIn("$A^{-1}$", notetext.normalize("A⁻¹ לא קיימת"))

    def test_bracket_around_hebrew_is_not_math(self):
        pieces = mathrender._line_pieces([("text", "חסר: מטריצת המקדמים (המטריצה ללא עמודת הקבועים)")], 9)
        self.assertEqual(len([p for p in pieces if hasattr(p, "s")]), 1)

    def test_augmented_flat_matrix_keeps_its_bar(self):
        out = notetext.normalize("נכון: (1 1 | 8 ; 0 0 | 3) ומקדמים (1 1 ; 0 0)")
        self.assertIn(r"\begin{array}{cc|c}", out)
        self.assertIn(r"\begin{pmatrix}", out)
        self.assertEqual(mathnotation.check(out), [])


class Hw5ArrowTests(unittest.TestCase):
    def test_arrow_next_to_hebrew_points_at_the_conclusion(self):
        """hw5 0034 (7.12): "det(A)=0 ⇒ קולינאריים" - the arrow is the Hebrew sentence's, drawn mirrored (⇐)."""
        pieces = [getattr(p, "s", "") for p in mathrender._line_pieces([("text", "בכיוון det(A)=0 ⇒ קולינאריים")], 9)]
        self.assertIn("det(A)=0", pieces)
        self.assertIn("⇐", pieces[0])


class Hw5Work0118Tests(unittest.TestCase):
    def test_real_minus_matrix_with_its_factor_is_one_block(self):
        out = notetext.normalize("בנוסחה מחליפים את איברי האלכסון: 1/(ad−bc)·(d −b; −c a).")
        self.assertIn(r"$$\frac{1}{ad-bc} \cdot \begin{pmatrix} d & -b \\ -c & a \end{pmatrix}$$".replace("\\\\\\\\", "\\\\"), out)
        self.assertEqual(mathnotation.check(out), [])

    def test_range_of_sections_gets_a_short_hyphen(self):
        self.assertEqual(notetext.normalize("8ב–8ה: לא נמצאו בהגשה."), "8ב-8ה: לא נמצאו בהגשה.")
