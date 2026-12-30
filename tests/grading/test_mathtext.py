"""Math notation in the notes (Nadav, 2026-12-05): A^-1 -> A⁻¹, I_2 -> I₂, drawn with real glyphs, never boxes."""
import pymupdf
import pytest

from grading import grade, locate, mathtext, rtl


@pytest.mark.parametrize("before, after", [
    ("שגוי: A^-1 לא קיימת", "שגוי: A⁻¹ לא קיימת"),
    ("A^{-1}, A^T, x^2+1", "A⁻¹, Aᵀ, x²+1"),
    ("A^TA", "AᵀA"),
    ("2^n", "2ⁿ"),
    ("ב-ℝ^3", "ב-ℝ³"),
    ("(AB)^-1", "(AB)⁻¹"),
    ("I_2, I_3, a_ij", "I₂, I₃, aᵢⱼ"),
    ("R_2-R_1→R_2", "R₂-R₁→R₂"),
    ("R_{12}", "R₁₂"),
    ("λ_1 ≤ λ_2", "λ₁ ≤ λ₂"),
    # 2026-12-06: the grader wrote the math minus (U+2212), and "A^−1" stayed on the page
    ("הערה: A^−1 אינו שווה למכפלה A^−1·A", "הערה: A⁻¹ אינו שווה למכפלה A⁻¹·A"),
    ("A^–1, A^{−1}", "A⁻¹, A⁻¹"),
    ("A^(-1), (AB)^(−1), A^(T)", "A⁻¹, (AB)⁻¹, Aᵀ"),
])
def test_exponents_and_indices_become_math(before, after, monkeypatch):
    # the table itself, whatever fonts this machine has (a Mac's fonts have no ᵢ or ⱼ: see the test below)
    monkeypatch.setattr(rtl, "drawable", lambda c: True)
    assert mathtext.symbols(before) == after


def test_an_index_the_fonts_cannot_draw_stays_as_written(monkeypatch):
    # CI on macOS, 2026-12-05: no font there has ᵢ or ⱼ, so a_ij must stay a_ij (never a box), while I_2 still converts
    monkeypatch.setattr(rtl, "drawable", lambda c: c not in "ᵢⱼ")
    assert mathtext.symbols("I_2, I_3, a_ij") == "I₂, I₃, a_ij"


@pytest.mark.parametrize("text", [
    "a_{i,j}",            # no subscript comma in Unicode: all or nothing
    "e^ix",               # one letter followed by another: not an exponent we can tell
    "x_max_b",            # b has no subscript form
    "my_var",
    "{(2+(-1+i)t, t) | t∈ℂ}",
    "det(A)=0, 1+8=-7",
    "שגוי: ^ לבד",
    "",
])
def test_what_cannot_be_converted_stays_as_written(text):
    assert mathtext.symbols(text) == text


def test_plain_converts_the_notes_comments_and_feedback():
    assert grade.plain("שגוי: A^-1 של I_2") == "שגוי: A⁻¹ של I₂"


def test_the_close_up_reads_both_forms_as_the_same():
    assert mathtext.flat("A⁻¹ I₂ A^{-1} I_2 A^−1") == "A-1 I2 A-1 I2 A-1"
    assert locate.matches('שגוי: "A⁻¹B"', "A^-1B", least=0.95)


def test_every_converted_character_is_drawn_with_a_real_glyph():
    """Nadav's check: no dots or boxes. Every character of the table has a font here that holds it."""
    if rtl._fonts().regular.name.lower().startswith("helv"):
        pytest.skip("no TrueType font on this machine")
    note = mathtext.symbols("צריך I_2 A^-1 A^T a_ij ℝ^3 λ_1 ≤ λ_2, det(A) ≠ 0")
    for c in note:
        assert rtl.drawable(c), c   # converted only to what a font here holds
    page = pymupdf.open().new_page(width=500, height=80)
    rtl.draw(page, pymupdf.Rect(10, 10, 490, 70), note, 20, shrink=False)
    # the fonts of a Mac have no ᵢⱼ: there a_ij stays in the text, and mathbox draws "ij" small and low, without the "_"
    assert " ".join(page.get_text().split()) == note.replace("a_ij", "aij")


def test_a_matrix_size_is_a_subscript_as_a_whole(monkeypatch):
    # hw5, 2026-12-08: "A∈M_3x3(ℝ)" was drawn "A∈M₃x3(ℝ)": only the first digit went down. The fonts of a Mac runner
    # have no ₙ, and there M_nxn rightly stays as written: what fonts a computer has is another test's question
    from grading import mathtext
    monkeypatch.setattr(rtl, "drawable", lambda c: True)
    for raw in ("A∈M_3x3(ℝ)", "A∈M_{3x3}(ℝ)", "A∈M_3×3(ℝ)", "A∈M₃x3(ℝ)", "A∈M₃×3(ℝ)"):
        assert mathtext.symbols(raw) == "A∈M₃ₓ₃(ℝ)", raw
    assert mathtext.symbols("M_nxn") == "Mₙₓₙ"
    assert mathtext.symbols("x₁x2") == "x₁x2"  # not a matrix space: left as written
    assert mathtext.symbols("I_2 a_ij") == "I₂ aᵢⱼ"
    assert mathtext.flat("M₃ₓ₃") == "M3x3"


def test_a_row_operation_gets_its_subscripts():
    # hw5 0250, 2026-12-08: "למשל R3-R2→R3" was drawn as written
    from grading import mathtext
    assert mathtext.symbols("למשל R3-R2→R3") == "למשל R₃-R₂→R₃"
    assert mathtext.symbols("R2-2R1→R2") == "R₂-2R₁→R₂"
    assert mathtext.symbols("R3←R3-R2") == "R₃←R₃-R₂"
    for text in ("ב-ℝ3 ובשאלה 3", "R3 לבד", "R2+R1"):  # no arrow, no row operation: left as written
        assert mathtext.symbols(text) == text


def test_a_row_operation_at_the_end_of_a_sentence():
    assert mathtext.symbols("כותבים עם חץ: R3+R1→R3.") == "כותבים עם חץ: R₃+R₁→R₃."


def test_a_sum_in_an_exponent():
    # hw5 0480 (8.12): "(-1)^(3+2)" stayed as written on a note
    assert mathtext.symbols("(-1)^(3+2)=-1") == "(-1)³⁺²=-1"
    assert mathtext.symbols("A^(-1)") == "A⁻¹"
