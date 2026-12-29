"""Calculus notation in the notes (grading/mathbox.py) and equalities that stay on one line: Noa's remarks on the first
notes of Calculus 1, 2026-12-29."""
import math

import pymupdf
import pytest

from grading import grade, mathbox, rtl


def shape(text: str) -> str:
    """The text as drawn, every box as Name[its parts]."""
    out = []
    for c in rtl._with_matrices(grade.plain(text)):
        o = rtl._MAT.get(c)
        if o is None:
            out.append(c)
        elif isinstance(o, (mathbox.Frac, rtl.Fraction)):
            out.append(f"{o.sign}frac[{deep(o.num)}|{deep(o.den)}]")
        elif isinstance(o, mathbox.Script):
            out.append(f"{'sup' if o.up else 'sub'}[{deep(o.body)}]")
        elif isinstance(o, mathbox.Root):
            out.append(f"root{o.index}[{deep(o.body)}]")
        elif isinstance(o, mathbox.Name):
            out.append(o.body)
        elif isinstance(o, mathbox.Tall):
            out.append(f"tall[{deep(o.body)}]")
        elif isinstance(o, mathbox.Big):
            out.append(f"{o.op}[{deep(o.low)}|{deep(o.high)}]")
        else:
            out.append("?")
    return "".join(out)


def deep(s: str) -> str:
    return "".join(shape_of(c) for c in s)


def shape_of(c: str) -> str:
    return shape(c) if c in rtl._MAT else c


@pytest.mark.parametrize("text, drawn", [
    # an exponent that is a whole expression
    ("e^(2x+1)", "esup[2x+1]"), ("e^{2x+1}", "esup[2x+1]"), ("e^-x", "esup[-x]"), ("x^(1/2)", "xsup[frac[1|2]]"),
    ("e^(x^2)", "esup[x²]"), ("2^(n+1)", "2sup[n+1]"), ("1/(x-1)^(n+1)", "frac[1|(x-1)sup[n+1]]"), ("a_(n+1)", "asub[n+1]"), ("(1+1/n)^(n+1)", "tall[1+frac[1|n]]sup[n+1]"),
    # a fraction of expressions
    ("(√(x+1)-2)/(x-3)", "frac[root[x+1]-2|x-3]"), ("sin(x)/x", "frac[sin(x)|x]"), ("1/(x-1)^2", "frac[1|(x-1)²]"),
    ("(f(2+h)-f(2))/h", "frac[f(2+h)-f(2)|h]"), ("n(n+1)/2", "frac[n(n+1)|2]"), ("|x-1|/(x-1)", "frac[|x-1||x-1]"),
    ("ו-sin(x)/x", "ו-frac[sin(x)|x]"),                                   # the prefix's hyphen is not a minus
    # roots, limits, derivatives, integrals and sums
    ("∛(x+1)", "root3[x+1]"), ("sqrt[3](x)", "root3[x]"), ("√2", "root[2]"),
    ("lim_(x→1) f(x)", "lim[x→1|]f(x)"), ("lim x→1 f(x)", "lim[x→1|]f(x)"), ("lim_{x->1} f(x)", "lim[x→1|]f(x)"),
    ("f'(x)", "f′(x)"), ("f''(x)", "f″(x)"), ("(x^2)'=2x", "(x²)′=2x"),
    ("∫_(0)^(1) x^2 dx", "∫[0|1]x² dx"), ("∫_0^1 x dx", "∫[0|1]x dx"), ("Σ_(n=1)^(∞) 1/n^2", "∑[n=1|∞]frac[1|n²]"),
])
def test_calculus_notation_is_drawn(text, drawn):
    assert shape(text) == drawn


@pytest.mark.parametrize("text, formula", [
    ("( )', צריך להיות lim", "( )′"), ("כתבת ()' כאן", "()′"), ("הנגזרת ( )'' שגויה", "( )″"), ("כתבת (...)' כאן", "(...)′"),
    ("כתבת [ ]' כאן", "[ ]′"), ("שגוי: ( )' = cosx כאן", "( )′ = cosx"), ("שגוי: ( )'=(-x·sinx)/x", "( )′="),
])
def test_the_prime_of_empty_brackets_is_on_their_right(text, formula):
    """Noa, 2026-12-29: "( )'" in a note was drawn with its ′ on the left."""
    first = next(s for s, math in rtl.segments(rtl._with_matrices(grade.plain(text))) if math)
    assert "".join(getattr(rtl._MAT.get(c), "body", c) for c in first).startswith(formula)


@pytest.mark.parametrize("text", ["ו/או", "8/12/2026", "a/b/c", "1/2(x+1)", "'x' ולא 'y'", "המסלול א/ב", "f(x"])
def test_what_is_not_clear_stays_as_it_was_written(text):
    assert shape(text) == text


def test_the_boxes_are_drawn_with_no_code_left_and_inside_the_place_measured_for_them():
    text = grade.plain("שגוי: lim_(x→1) (x^2-1)/(x-1)=e^(2x+1), ∛(x+1), ∫_(0)^(1) x dx, Σ_(n=1)^(∞) (1/2)^n")
    doc = pymupdf.open()
    page = doc.new_page()
    h = rtl.draw(page, pymupdf.Rect(100, 100, 500, 400), text, 14)
    got = page.get_text()
    assert not any(c in got for c in "^_/√∛") and page.get_drawings()
    for w in page.get_text("words"):
        assert 99 <= w[0] and w[2] <= 501
    pix = page.get_pixmap(dpi=72)
    dark = [y for y in range(pix.height) if any(min(pix.pixel(x, y)) < 128 for x in range(pix.width))]
    assert dark[0] >= 99 and dark[-1] <= 101 + h


# ---------- an equality stays on one line ----------
EQ = "f'(2)=lim_(h→0) (f(2+h)-f(2))/h=3x^2+6x+12"


def in_lines(lay, sign: str = "=") -> list[int]:
    return [sum(p.text.count(sign) for w in line for p in w) for line in lay.lines]


@pytest.mark.parametrize("width", [190, 230, 260])
def test_an_equality_is_never_cut_between_lines(width):
    size, lay = rtl.fit(grade.plain(f"שגוי: כתבת {EQ} וזה לא נכון"), pymupdf.Rect(0, 0, width, 300), 14, min_size=8)
    assert not lay.broken and [n for n in in_lines(lay) if n] == [2]


def test_the_hebrew_side_goes_down_with_its_sign():
    # from the width that holds the word with its equality: the fonts of Windows, Linux and the Mac differ in it
    least = math.ceil(rtl.width("שהגבול = 3", 12)) + 2
    for width in range(least, 200, 7):
        for line in rtl.layout("קיבלת כאן שהגבול = 3 וזה נכון", width / 12).lines:
            first = line[0][0].text if line else ""
            assert not first.startswith("="), width


def test_an_equality_wider_than_any_line_is_cut_and_not_lost():
    size, lay = rtl.fit("a+b+c+d+e+f=g+h+i+j+k+l=m+n+o+p", pymupdf.Rect(0, 0, 100, 300), 14, min_size=11)
    assert lay.broken and max(lay.widths) * size <= 100.01
    assert sum(in_lines(lay)) == 2


def test_an_indeterminate_form_is_written_in_quotation_marks():
    assert grade.plain("מתקבל 0/0, ולכן") == 'מתקבל "0/0", ולכן'
    assert grade.plain('מתקבל "0/0"') == 'מתקבל "0/0"'
    assert grade.plain("lim=0/0.") == 'lim="0/0".' and grade.plain("∞/∞") == '"∞/∞"'
    for text in ("10/0", "0/0.5", "0/01", "30/0/0"):
        assert '"' not in grade.plain(text)
    assert shape('מתקבל 0/0') == 'מתקבל "0/0"'       # a name in the text, not a fraction over a bar
    line = rtl.layout(grade.plain("אי אפשר לכתוב =0/0=1 כאן"), 100).lines[0]
    assert ["=", "=1"] == [t for w in line for p in w if p.ltr for t in rtl.re.split("[\U000F0000-\U000FFFFF]", p.text)]
