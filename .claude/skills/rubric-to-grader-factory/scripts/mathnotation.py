"""The team's math notation standard (`references/math-notation.md`, 7.12.2026), checked on a note by rule.

A note is Hebrew text with math in `$...$` (inline) and `$$...$$` (a display block of its own). `check(note)` returns
`[(severity, kind)]` for every breach the standard names, and `segments(note)` splits a note the way the renderer
draws it. No Claude, no system; used by `safety.math_findings` (the gate) and by `mathrender`.
"""
from __future__ import annotations

import re

HEBREW = re.compile(r"[\u0590-\u05FF]")
ENVS = ("pmatrix", "vmatrix", "array", "cases")
ALLOWED = set("""
frac xrightarrow substack operatorname mathbb left right begin end text
to leftrightarrow implies iff Rightarrow Leftrightarrow rightarrow cdot times neq ne le ge leq geq in notin subseteq
subset cup cap emptyset forall exists infty pm langle rangle dots ldots cdots det dim ker lambda alpha beta gamma
delta mu theta sum quad
""".split())


def segments(note: str) -> list[tuple[str, str]]:
    """[(kind, text)] with kind "text", "inline" or "display", in reading order. An unclosed $ stays text."""
    out: list[tuple[str, str]] = []
    pos = 0
    for m in re.finditer(r"\$\$(.+?)\$\$|\$(.+?)\$", note, flags=re.S):
        if m.start() > pos:
            out.append(("text", note[pos:m.start()]))
        out.append(("display", m.group(1).strip()) if m.group(1) is not None else ("inline", m.group(2).strip()))
        pos = m.end()
    if pos < len(note):
        out.append(("text", note[pos:]))
    return out


# A row operation the course writes R2−R1→R2: the arrow points at the row that changes. "R_2 \to R_2 - 2R_1" (the
# changed row first) is the same operation written backwards: the row on the left of the arrow appears again on its
# right. The right side ends at a row break (\\), a closing brace or the end of the math.
ROW = r"R_\{?(\d)\}?"
# Only a row alone on the left: "5R_1 → R_1" (scaling) and "2R_1+R_2 → R_2" point at the changed row already (hw5
# 0632 15ב and 0691 8א, 2026-12-08: both were reported as written backwards)
REVERSED = re.compile(r"(" + ROW + r")\s*(?:\\to|\\rightarrow|\\leftarrow|\\gets)\s*((?:\\frac\{[^{}]*\}\{[^{}]*\}|R_\{\d+\}|[^\\{}$])+)")


# A matrix on one line: "(1,2; 3,4)", or the hw5 grader's "(0 -1; 1 0)" (rows by ";", columns by spaces or commas)
CELL = r"[-−]?[\w./]{1,6}(?:[-−+·][\w./]{1,6}){0,2}"  # the grader writes a real minus too: "(d −b; −c a)" (hw5 0118, 7.12)
FLAT = re.compile(r"\(\s*" + CELL + r"(?:\s*,\s*|\s+)" + CELL + r"[^()]*;")


def flat_matrices(s: str) -> list[tuple[re.Match, list[list[str]]]]:
    """Every one-line matrix that is surely a matrix (hw5's patch, 7.12): 2-6 rows of the same length, cells of up to
    10 characters with no Hebrew. "(1, 2)" or "(a b)" is not one."""
    out = []
    for m in re.finditer(r"\[\s*\[(.+?)\]\s*\]|\(([^()]*;[^()]*)\)", s):
        if m.group(1) is not None:
            rows = [re.split(r"\s*,\s*", r.strip()) for r in re.split(r"\]\s*,\s*\[", m.group(1))]
        else:  # an augmented matrix keeps its bar: "(1 1 | 8 ; 0 0 | 3)" (hw2 0131)
            rows = [re.split(r"\s*,\s*|\s+", r.replace("|", " | ").strip()) for r in m.group(2).split(";")]
        bars = {tuple(i for i, c in enumerate(r) if c == "|") for r in rows}
        if (2 <= len(rows) <= 6 and len({len(r) for r in rows}) == 1 and len(rows[0]) >= 1 and len(bars) == 1
                and all((c == "|" or re.fullmatch(CELL, c)) and not HEBREW.search(c) for r in rows for c in r)):
            out.append((m, rows))
    return out


def reversed_row_ops(math: str) -> list[re.Match]:
    out = []
    for m in REVERSED.finditer(math):
        if re.search(r"[\w}.)+\-−·*/]$", math[:m.start()].rstrip()):  # a coefficient or another row before it
            continue
        right = m.group(3)
        if re.search(r"R_\{?" + m.group(2) + r"\}?(?!\d)", right):
            out.append(m)
    return out


NEGATIVE = re.compile(r"(?<![^\s:])[−-]\d+(?:\.\d+)?(?=$|[\s,.;:])")


def standalone_negatives(text: str) -> list[re.Match]:
    """A negative number standing alone in a Hebrew sentence ("הערך הוא -3"): it must go into $...$, or the minus
    jumps to the other side. One inside brackets ("(1 0 | 3 -1)", "(-1/α)") is part of an expression that is drawn
    left to right as a whole (hw4 0884, 7.12: a $ there cut the expression in two)."""
    out, depth, last = [], 0, 0
    for m in NEGATIVE.finditer(text):
        seg = text[last:m.start()]
        depth += seg.count("(") + seg.count("[") - seg.count(")") - seg.count("]")
        last = m.start()
        if depth <= 0:
            out.append(m)
    return out


def check(note: str) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []

    def add(sev: int, kind: str) -> None:
        if (sev, kind) not in found:
            found.append((sev, kind))

    segs = segments(note)
    for kind, s in segs:
        if kind == "text":
            if "$" in s:
                add(2, "unbalanced_dollar")
            if re.search(r"\\[A-Za-z]+", s):
                add(2, "latex_outside_math")
            if standalone_negatives(s):
                add(2, "bare_negative")
            if re.search(r"<=>|=>|->|!=|<=|>=", s):
                add(2, "ascii_operator")
            if re.search(r"\[\s*\[", s) or FLAT.search(s):
                add(2, "flat_matrix")
            if re.search(r"\b[A-Za-z]_\{?\w|\w\^\{?[-\w]|\d\s*/\s*\d|\b[A-Z]\d\b", s):
                add(1, "math_outside_dollar")
            continue
        if HEBREW.search(s):
            add(2, "hebrew_in_math")
        if "bmatrix" in s or "Bmatrix" in s:
            add(2, "bmatrix")
        if re.search(r"\[\s*\[", s) or FLAT.search(s):
            add(2, "flat_matrix")
        if re.search(r"<=>|=>|->|!=|<=|>=|\*", s):
            add(2, "ascii_operator")
        if re.search(r"(?<![\w}])\d+\s*/\s*\d+", s):
            add(1, "slash_fraction")
        if re.search(r"(?<![\\\w])[A-Z]\d+(?![\d.])", re.sub(r"\\[A-Za-z]+", " ", s)):
            add(1, "index_without_underscore")  # hw5 (7.12): "M3(ℝ)", "iI3" came out as M3 and il3: M_3, I_3
        if kind == "inline" and re.search(r"\\begin\{(?:[pbvB]?matrix|array|cases)\}", s):
            add(2, "matrix_inline")
        if re.search(r"\\end\{[pv]?matrix\}\s*=\s*\\begin\{pmatrix\}|\\right\)\s*=\s*\\left\(", s):
            add(2, "equals_between_matrices")
        for cmd in re.findall(r"\\([A-Za-z]+)", s):
            if cmd not in ALLOWED:
                add(2, "unsupported_command")
                break
        if reversed_row_ops(s):
            add(2, "reversed_row_op")
        bare = re.sub(r"\\[{}]", "", s)  # \{ and \} are a set's braces, not LaTeX grouping
        if bare.count("{") != bare.count("}"):
            add(2, "unbalanced_braces")
    return found
