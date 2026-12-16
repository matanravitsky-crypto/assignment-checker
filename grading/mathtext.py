"""Math notation in the notes on the page: A^-1 -> A⁻¹, A^T -> Aᵀ, I_2 -> I₂, a_ij -> aᵢⱼ (Nadav, 2026-12-05).

The grader writes math in plain text (grade.SYSTEM: "A^-1", "I_2"). Before a note is drawn, `symbols` turns an
exponent or an index into the real superscript or subscript characters, the way a student reads it in the course.
A conversion is all or nothing: when one character of the exponent or index has no superscript or subscript form
in Unicode (there is no subscript b, c, d, y, z or comma, so a_{i,j} stays as written), or the fonts on this computer
cannot draw it, that exponent or index stays as it was. Nothing else in the text changes.

The notes are drawn by rtl.write (TextWriter, Arial plus a symbols font for what Arial lacks, Segoe UI Symbol on
Windows), which draws all of these; checked on 2026-12-05 with Nadav's test line "I₂ A⁻¹ Aᵀ aᵢⱼ ℝ³ λ₁ ≤ λ₂ ≠".
`flat` is the other way, for comparing a note with what was read on the page (locate.matches).
"""
from __future__ import annotations

import re

SUP = dict(zip("0123456789+-=()niTt", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱᵀᵗ"))
SUB = dict(zip("0123456789+-=()aeijklmnoprstuvx", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ"))
_BACK = str.maketrans({v: k for d in (SUP, SUB) for k, v in d.items()} | {"−": "-", "–": "-"})
# the grader also writes the math minus (U+2212) and the en dash: A^−1 is A⁻¹ too (2026-12-06: "A^−1" stayed on a note)
_MINUS = "-−–"
SUP.update({"−": "⁻", "–": "⁻"})
SUB.update({"−": "₋", "–": "₋", "×": "ₓ"})  # M_3x3 and M_3×3 alike: M₃ₓ₃ (2026-12-08, hw5)

# what an exponent or an index can follow: a letter, a digit, a closing bracket, ℝ and the like, a prime
_BASE = r"(?<=[A-Za-z0-9)\]}|'′ℝℂℕℤℚα-ωΑ-Ω∅])"
# ^{...}, ^(-1), ^-1, ^2, ^T, ^n: a braced group, a (negative) number in brackets or not, or one letter not followed
# by another letter. T and t (transpose) also before a letter: A^TA is AᵀA
_SUP_RE = re.compile(_BASE + rf"\^(?:\{{([^{{}}\s]{{1,6}})\}}|\(([{_MINUS}]?[\dni]{{1,3}}(?:[+{_MINUS}][\dni]{{1,3}})?|[Tt])\)|([{_MINUS}]?\d{{1,3}})|([Tt])"
                     r"|([ni])(?![A-Za-z]))")
# _{...}, _3x3, _nxn, _2, _12, _ij: a braced group, a matrix size (the whole of it, not only its first digit:
# M_3x3 was drawn M₃x3, 2026-12-08), a number, or one or two small letters not followed by another letter
_SUB_RE = re.compile(_BASE + r"_(?:\{([^{}\s]{1,6})\}|(\d{1,2}[x×]\d{1,2}|[a-z][x×][a-z](?![A-Za-z]))|(\d{1,3})"
                     r"|([a-z]{1,2})(?![A-Za-z]))")


def _drawable(s: str) -> bool:
    try:
        from . import rtl
        return all(rtl.drawable(c) for c in s)
    except Exception:  # no PyMuPDF or no font: keep the text as written
        return False


def _convert(m: re.Match, table: dict[str, str]) -> str:
    body = next(g for g in m.groups() if g is not None)
    if any(c not in table for c in body):
        return m.group(0)
    out = "".join(table[c] for c in body)
    return out if _drawable(out) else m.group(0)


# a size half written as a subscript already: M₃x3, M₃×3 (the second half stayed on the line, 2026-12-08)
_HALF_SIZE_RE = re.compile(r"(?<=M)([₀-₉]{1,2})[x×ₓ](\d{1,2})(?!\d)")


# a row operation written without "_": R3-R2→R3, R2+2R1→R2, R3←R3-R2 (2026-12-08, hw5 0250: drawn as written). Only
# inside a whole row operation (rows joined by + - and an arrow), so ℝ3 or an R3 in words is never touched
_ROW = r"\d*R\d(?!\d|\.\d)"  # "R3." at the end of a sentence too (hw5 0600, 8.12)
_ROW_OP_RE = re.compile(rf"(?<![A-Za-z]){_ROW}(?:\s*[-+−]\s*{_ROW})*\s*[→←]\s*{_ROW}(?:\s*[-+−]\s*{_ROW})*")


def _row_op(m: re.Match) -> str:
    out = re.sub(r"R(\d)", lambda r: "R" + SUB[r.group(1)], m.group(0))
    return out if _drawable(out) else m.group(0)


def symbols(text: str) -> str:
    """A^-1 -> A⁻¹, A^{-1} -> A⁻¹, A^T -> Aᵀ, x^2 -> x², I_2 -> I₂, a_ij -> aᵢⱼ, R_{12} -> R₁₂, M_3x3 -> M₃ₓ₃. Text without ^ or _
    comes back as it is."""
    text = str(text or "")
    if "→" in text or "←" in text:
        text = _ROW_OP_RE.sub(_row_op, text)
    text = _HALF_SIZE_RE.sub(lambda m: m.group(1) + "ₓ" + "".join(SUB[c] for c in m.group(2))
                             if _drawable("ₓ" + m.group(2).translate(str.maketrans(SUB))) else m.group(0), text)
    if "^" not in text and "_" not in text:
        return text
    text = _SUP_RE.sub(lambda m: _convert(m, SUP), text)
    return _SUB_RE.sub(lambda m: _convert(m, SUB), text)


def flat(text: str) -> str:
    """For comparing: superscripts and subscripts as plain characters, without ^, _ and braces (A⁻¹ and A^-1 and
    A^{-1} are all "A-1")."""
    return re.sub(r"[\^_{}]", "", str(text or "").translate(_BACK))
