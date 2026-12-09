"""Tests of the stage C drop-ins: placement.tighten and notetext.clean (no student work, no system)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import notetext  # noqa: E402
import placement  # noqa: E402
import safety  # noqa: E402


def page_with_two_lines() -> pymupdf.Page:
    """Two lines of 'handwriting': an expression at y≈100 (x 100-220) and another at y≈160."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    for x in range(100, 220, 5):  # strokes 5 pt apart, like letters in a word: one expression
        page.draw_line((x, 92), (x + 2, 108), color=(0, 0, 0), width=1)
    for x in range(100, 300, 5):
        page.draw_line((x, 152), (x + 2, 168), color=(0, 0, 0), width=1)
    page.draw_rect((400, 400, 500, 450), color=(1, 0, 0), width=3)  # a red mark: not writing
    return page


class PlacementTests(unittest.TestCase):
    def test_a_box_beside_the_writing_moves_onto_it(self):
        page = page_with_two_lines()
        box, how = placement.tighten(page, (150, 85, 260, 112))  # half on the expression, half on blank paper
        self.assertEqual(how, "tightened")
        self.assertLess(box.x0, 101)          # the whole expression, from its first stroke
        self.assertLess(box.x1, 232)          # not the blank paper after it
        self.assertGreater(box.y0, 85)
        self.assertLess(box.y1, 115)          # not the next line

    def test_blank_paper_and_red_marks_are_not_writing(self):
        page = page_with_two_lines()
        self.assertEqual(placement.tighten(page, (100, 300, 200, 340))[1], "blank")
        self.assertEqual(placement.tighten(page, (400, 400, 500, 450))[1], "blank")

    def test_a_box_between_two_lines_is_not_moved(self):
        page = page_with_two_lines()
        box, how = placement.tighten(page, (215, 100, 225, 160))  # a sliver touching both lines
        self.assertEqual(how, "kept")  # it only grazes each line: which one is a guess, so nothing moves
        self.assertEqual(tuple(box), (215, 100, 225, 160))

    def test_a_box_over_a_whole_block_is_kept(self):
        page = page_with_two_lines()
        rough = (95, 85, 120, 175)  # covers the start of both lines on purpose
        box, how = placement.tighten(page, rough)
        self.assertEqual(how, "kept")
        self.assertEqual(tuple(box), rough)

    def test_never_off_the_page(self):
        page = page_with_two_lines()
        self.assertEqual(placement.tighten(page, (700, 900, 800, 950))[1], "off_page")


class NoteTextTests(unittest.TestCase):
    def test_latex_becomes_what_a_hand_writes(self):
        cases = {
            r"שגוי: R_2 \to R_2 - R_1": "שגוי: R_2 → R_2 - R_1",
            r"נכון: $\det(A) \neq 0$": "נכון: det(A) ≠ 0",
            r"חסר: x \in \mathbb{R}^3": "חסר: x ∈ ℝ^3",
            r"שגוי: \frac{1}{2}": "שגוי: 1/2",
            r"שגוי: \frac{a+b}{c-1}": "שגוי: (a+b)/(c-1)",
            r"הערה: \begin{pmatrix}1&2\\3&4\end{pmatrix}": "הערה: (1 2 ; 3 4)",
            r"שגוי: \lambda = 2 \Rightarrow A": "שגוי: λ = 2 ⇒ A",
            r"הערה: \begin{pmatrix}1&2\3&4\end{pmatrix}": "הערה: (1 2 ; 3 4)",  # one backslash, after JSON
            r"שגוי: \frac{1}{2}x_1 + x_2": "שגוי: (1/2)x_1 + x_2",
            r"שגוי: \frac{1}{2} + x": "שגוי: 1/2 + x",
            r"חסר: a_{i,j} = 0": "חסר: aᵢ,ⱼ = 0",
            r"חסר: a_{i,y} = 0": "חסר: a_{i,y} = 0",  # y has no subscript: left as it is, the gate reports it
            r"שגוי: \sqrt{x+1}": "שגוי: √(x+1)",
            r"חסר: \{ x \mid t \}": "חסר: { x \\mid t }",  # unknown commands stay: the gate reports them
        }
        for raw, want in cases.items():
            self.assertEqual(notetext.clean(raw), want, raw)

    def test_arrows_and_minus(self):
        self.assertEqual(notetext.clean("הערה: x -> 2"), "הערה: x → 2")
        self.assertEqual(notetext.clean("הערה: הפיכה <=> det≠0"), "הערה: הפיכה ⇔ det≠0")
        self.assertEqual(notetext.clean("שגוי: x=-3, צריך x=3"), "שגוי: x=-3, צריך x=3")

    def test_ai_style_becomes_plain(self):
        cases = {
            "שגוי: הדטרמיננטה — לא 0": "שגוי: הדטרמיננטה - לא 0",
            "הערה: A – לא הפיכה": "הערה: A, לא הפיכה",
            "הערה: (-1)³⁺¹·1 — צ\"ל (-1)³⁺¹·(-1)": "הערה: (-1)³⁺¹·1, צ\"ל (-1)³⁺¹·(-1)",  # math ending in a digit (hw5 0691)  # math beside a sentence dash: a comma, a hyphen reads as minus (hw5 8.12)
            "הערה: חשוב לציין שהמטריצה הפיכה": "הערה: המטריצה הפיכה",
            "נכון: כל השלבים נכונים!": "נכון: כל השלבים נכונים.",
            "חסר: הנימוק…": "חסר: הנימוק...",
            "שגוי: בסעיפים 3–5": "שגוי: בסעיפים 3-5",  # the gate counts – as a long dash (7.12)
        }
        for raw, want in cases.items():
            self.assertEqual(notetext.clean(raw), want, raw)

    def test_what_is_already_right_is_left_alone(self):
        for text in ("שגוי: A^-1 לא קיימת", "הערה: R2-R1→R2", "חסר: { (1,t) | t∈ℝ }", "שגוי: a_{ij}=0"):
            self.assertEqual(notetext.clean(text), text)

    def test_the_gate_finds_nothing_after_normalize(self):
        dirty = ["שגוי: הערך הוא -3 — כמובן!", "הערה: $x -> 2$ ו-$a != b$", r"שגוי: $\begin{bmatrix}1\end{bmatrix}$"]
        for text in dirty:
            self.assertTrue(safety.math_issues(text) or safety.style_issues(text), text)
            fixed = notetext.normalize(text)
            left = [k for _, k in safety.math_issues(fixed) + safety.style_issues(fixed) if k != "matrix_inline"]
            self.assertEqual(left, [], fixed)


if __name__ == "__main__":
    unittest.main()
