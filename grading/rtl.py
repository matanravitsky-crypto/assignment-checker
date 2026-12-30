"""עברית עם מתמטיקה על PDF, בלי ה-bidi של MuPDF: השורות נשברות ומסודרות כאן, וכל קטע מצויר במקום שלו.

למה: insert_htmlbox (Story של MuPDF) מפעיל את אלגוריתם ה-bidi, אבל מתעלם מכל סימן כיוון מפורש (LRE/PDF, LRI,
LRM, <bdo>, dir=ltr, unicode-bidi). הסטודנטים ראו "yi-" במקום "-yi", "7-=1+8" במקום "1+8=-7" ו-"(1-,1)" (נבדק
2026-11-13/14). תיקון של סימן שמוצג הפוך הוא תיקון שגוי.

איך:
- הטקסט מתחלק לקטעים (segments): קטע מתמטי (אותו ביטוי רגולרי וכללי קצוות כמו grade._ltr) מצויר משמאל לימין בדיוק
  כמו שנכתב. קטע עברי מצויר מימין לשמאל, אות אחרי אות, עם סוגריים במראה. בתוך עברית, רצף של סימנים "חזקים" משמאל
  לימין (ℝ², λ, ≠) נשאר בסדר שלו.
- מילה (בין רווחים) לא נשברת, גם כשהיא עברית ומתמטיקה צמודות ("ל-+yi,"). ביטוי מתמטי לא נשבר באמצע, אלא אם הוא
  רחב מהשורה: אז הוא נשבר ברווחים שבתוכו, וחלקיו באותה שורה עדיין נקראים משמאל לימין.
- שורה מסודרת מימין לשמאל ומיושרת לימין (או למרכז/לשמאל). פסיק ונקודה אחרי ביטוי נשארים בצד השמאלי שלו.
- כל אות נכתבת ב-TextWriter בסדר הלוגי (מימין לשמאל בעברית), כדי ש-get_text יחזיר את הטקסט קריא. אות שאין
  בגופן העברי (∉, ℝ, ✓) נלקחת מגופן סמלים של המערכת, והרוחב שלה נמדד באותו גופן.
"""
from __future__ import annotations

import re
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from . import mathbox

# אותו ביטוי כמו grade._MATH (tests/grading/test_rtl.py בודקת שהם זהים). "| t∈ℂ" בתחילת ביטוי שייך לו:
# בלי זה ה-"|" נשאר בצד העברי, ו-"נשמט התחום \"| t∈ℂ\"" הוצג כ-t∈ℂ" |" (2026-11-16, 0093)
MATH = re.compile(r"(?:[\"'«]?\| ?)?[^\u0590-\u05FF\s,;:]*[A-Za-z0-9∅α-ωΑ-Ω\U000F0000-\U000FFFFF][^\u0590-\u05FF]*")
_HEB = re.compile(r"[\u0590-\u05FF]")
_MIRROR = str.maketrans("()[]{}<>", ")(][}{><")
_OPEN, _CLOSE = "([{", ")]}"
# חץ שעומד בין מילים בעברית מצביע לכיוון הקריאה, כמו סוגריים: "הפיכה ⇒ רק x=0" נקרא מימין לשמאל, ולכן החץ מצויר ⇐.
# עד 2026-12-01 הוא צויר כמו שנכתב, והצביע חזרה אל מה שלפניו: הטענה נקראה הפוך (המרצה, על הערות של הגשה 4).
# חץ בתוך ביטוי מתמטי ("R2-R1→R2", "x=0 ⇒ y=1") נשאר כמו שהוא: הביטוי נקרא משמאל לימין
ARROWS = "⇒⇐→←⟹⟸⟶⟵↦↤⇔↔⟺⟷"
_ARROW_MIRROR = str.maketrans("⇒⇐→←⟹⟸⟶⟵↦↤", "⇐⇒←→⟸⟹⟵⟶↤↦")
_ARROWS_ONLY = re.compile(f"[{ARROWS}]+")
# קבוצה בסוגריים מסולסלים שאין בה עברית היא ביטוי אחד, משמאל לימין, גם כשהיא מתחילה בשלוש נקודות: "{ … | t∈ℝ}"
# צוירה "{| t∈ℝ … }" (814 הערות בהגשה 3: הביטוי התחיל רק מהאות הראשונה, והסוגר הפותח נשאר בעברית)
_SET = re.compile(r"\{[^{}\u0590-\u05FF]*\}")
# התווית שפותחת הערה: מודגשת, וכל מה שאחריה מתחיל באותו טור
LABELS = ("שגוי:", "נכון:", "חסר:", "הערה:", "צריך:")
# בין מילים החץ הקצר של הגופן קטן ודק ליד האותיות; החץ הארוך נקרא טוב יותר. רק כשיש לו גליף בגופנים של המחשב
_ARROW_LONG = {"⇐": "⟸", "⇒": "⟹", "⇔": "⟺"}


def _flow_arrow(island: str, bold: bool) -> str:
    """An arrow standing between Hebrew words, as it is drawn: pointing the way the sentence is read, and long."""
    F = _fonts()
    out = island.translate(_ARROW_MIRROR)[::-1]
    fonts = [F.bold if bold else F.regular, F.regular, *F.fallbacks]
    return "".join(_ARROW_LONG[c] if c in _ARROW_LONG and any(f.has_glyph(ord(_ARROW_LONG[c])) for f in fonts) else c
                   for c in out)
# בתוך עברית: רצף של תווים שאינם עברית, רווח או פיסוק נשאר משמאל לימין (ℝ², λ, ≠, ✓)
_ISLAND = re.compile(r"[^\u0590-\u05FF\s.,;:!?()\[\]{}<>\"'\-–־/]+")
_ALNUM = re.compile(r"[A-Za-z0-9∅α-ωΑ-Ω\U000F0000-\U000FFFFF]")  # a drawn fraction or matrix (_MAT) is math too (hw5 0480: "=-|..|" came out reversed)

_BOLD_NAMES = ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "NotoSansHebrew-Bold.ttf", "FreeSansBold.ttf"]
# לתווים שאין בגופן העברי: Segoe UI Symbol ב-Windows, DejaVu/Noto ב-Linux, Apple Symbols ב-macOS
_FALLBACKS = [
    Path("C:/Windows/Fonts/seguisym.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSansMath-Regular.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSansSymbols-Regular.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSansSymbols2-Regular.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    Path("/Library/Fonts/Arial Unicode.ttf"),
    Path("/System/Library/Fonts/Apple Symbols.ttf"),
]


_HEB_ANY = re.compile(r"[֐-׿]")


def _heb(c: str) -> bool:
    return bool(_HEB.match(c))


# ---------- קטעים ----------
# Only while a sheet with instructions of its own is drawn (calculus.py, facts_apart): √x, ∞ and π are math also with no letter
# or digit beside them, and facts one after the other follow the Hebrew. Every other assignment is laid out as before.
_MATH_WIDE = re.compile(r"(?:[\"'«]?\| ?)?[^\u0590-\u05FF\s,;:]*[A-Za-z0-9∅∞√∛α-ωΑ-Ω\U000F0000-\U000FFFFF][^\u0590-\u05FF]*")
_ALNUM_WIDE = re.compile(r"[A-Za-z0-9∅∞√∛α-ωΑ-Ω\U000F0000-\U000FFFFF]")
_mode = threading.local()


@contextmanager
def facts_apart():
    was, _mode.wide = getattr(_mode, "wide", False), True
    try:
        yield
    finally:
        _mode.wide = was


_FACT = re.compile(r"[=<>≤≥≠∈∉]|^\s*[\[(]|[^\W\d_][\w₀-₉'′″]*\(")


def _facts(core: str) -> list[str]:
    """Separate facts of a Hebrew sentence written one after the other, "[−π,0], g(−π)<0": each is an expression of its
    own, and they follow each other from right to left like the sentence. As one expression the second came before the
    first (the lecturer, 2026-12-29, 0049 130ב), and in "f'(x)>0: sin x≤1" broken after the colon, the colon came before
    f' (0177, 30.12). A list of plain names, "x₁, x₂, x₃", stays one expression."""
    parts, start, depth = [], 0, 0
    for m in re.finditer(r"[(\[{]|[)\]}]|[,:] +", core):
        c = m.group(0)
        if c[0] in ",:":
            if depth == 0:
                parts += [core[start:m.start()], c]
                start = m.end()
        else:
            depth += 1 if c in _OPEN else -1
    parts.append(core[start:])
    return parts if len(parts) > 1 and all(_FACT.search(x) and _ALNUM_WIDE.search(x) for x in parts[::2]) else [core]


def _depth(s: str) -> int:
    return sum(c in _OPEN for c in s) - sum(c in _CLOSE for c in s)


def segments(text: str, math: bool = True) -> list[tuple[str, bool]]:
    """הטקסט בסדר הלוגי, כקטעים (טקסט, מתמטי?). כללי הקצוות של grade._ltr: מקף אחרי אות עברית ("ל-A"), מקף של
    משפט ("הגשה 0 - ...") וסוגר פותח בסוף ("0 (הערה)") שייכים לעברית; "7-" בסוף ביטוי הוא "-7". ובנוסף: סוגר
    שאין לו זוג בקצה הביטוי ("(ראו 3)") שייך לעברית שסביבו."""
    out: list[tuple[str, bool]] = []

    def add(s: str, m: bool) -> None:
        if not s:
            return
        if out and m == out[-1][1]:   # צמודים ומאותו סוג: קטע אחד ("A=" ואחריו "{ … }" הם ביטוי אחד)
            out[-1] = (out[-1][0] + s, m)
        else:
            out.append((s, m))

    pos, wide = 0, getattr(_mode, "wide", False)
    math_re, alnum = (_MATH_WIDE, _ALNUM_WIDE) if wide else (MATH, _ALNUM)
    if math:
        sets = [(m.start(), m.end()) for m in _SET.finditer(text) if not alnum.search(m.group(0)) or "…" in m.group(0)
                or "..." in m.group(0)]
        for mt in sorted(list(math_re.finditer(text)) + list(_SET.finditer(text)), key=lambda m: (m.start(), -m.end())):
            start, run = mt.start(), mt.group(0)
            if start < pos:
                continue  # בתוך קטע שכבר נלקח
            whole = next(((a, b) for a, b in sets if a <= start < b), None)
            if whole:     # כל הקבוצה, מהסוגר הפותח עד הסוגר הסוגר
                add(text[pos:whole[0]], False)
                add(text[whole[0]:whole[1]], True)
                pos = whole[1]
                continue
            if run.startswith("-") and start > 0 and _heb(text[start - 1]):
                start, run = start + 1, run[1:]
            core = re.sub(r"\s+[-–]\s*$", "", run).rstrip(" ,;:.?!([{" if wide else " ,;:.([{")
            # a trailing arrow leads to the Hebrew after it ("רק x=0 ⇒ הפיכה"): it belongs to the sentence, not to x=0
            core = core.rstrip(ARROWS + " ").rstrip(" ,;:.([{") if core.rstrip()[-1:] in ARROWS else core
            lead = 0
            while core and core[0] in _OPEN and _depth(core) > 0:
                core, lead = core[1:], lead + 1
            while core and core[-1] in _CLOSE and _depth(core) < 0:
                core = core[:-1]
            # "נדרוש רציפות ב-x=1": a quote without its pair closes (or opens) the Hebrew sentence, not the x=1
            if wide and core.count('"') % 2:
                if core.endswith('"'):
                    core = core[:-1]
                elif core.startswith('"'):
                    core, lead = core[1:], lead + 1
            if not alnum.search(core):
                continue
            start += lead
            add(text[pos:start], False)
            # "6, 7, 8א": a list of plain numbers is Hebrew text with numbers in it, not one left-to-right expression,
            # or it reads "8, 7, 6" (critic of 2026-11-28, a summary line); each number stands alone
            if re.fullmatch(r"\d+(?:\s*,\s*\d+)+", core):
                for k, piece in enumerate(re.split(r"(\s*,\s*)", core)):
                    add(piece, k % 2 == 0)
                pos = start + len(core)
                continue
            # "x=..." / "A∩B=…": dots right after an open expression belong to it, or they show on its far side
            tail = re.match(r"(?:\.\.\.|…)", text[start + len(core):])
            if tail and core[-1:] in "=+-,(":
                core += tail.group(0)
            pos = start + len(core)
            for k, piece in enumerate(_facts(core) if wide else [core]):
                add(re.sub(r"(\d+(?:[./]\d+)?)-$", r"-\1", piece) if k % 2 == 0 else piece, k % 2 == 0)
    add(text[pos:], False)
    return out


# ---------- matrices ----------
# A matrix the grader writes in a line, "(1 0; 0 1)", "[1 2 | 3; 4 5 | 6]", "det(1 1; 2 3)", is drawn as a matrix: its
# rows one above the other in brackets, the line as tall as it needs (the team, 2026-12-08: "a matrix in a note is not
# written as a matrix"). Rows are split by ";", entries by spaces (or commas); a "|" in the same place in every row is
# the bar of an augmented matrix. Anything else in brackets stays text.
_MATRIX = re.compile(r"([(\[])\s*([^()\[\]\u0590-\u05FF;\n]+(?:;[^()\[\]\u0590-\u05FF;\n]+)+)\s*([)\]])")
MAT_ENTRY = 0.82   # the entries' size, of the note's size
MAT_PITCH = 1.05   # rows apart, in the entries' size
MAT_GAP = 0.75     # between columns, in the entries' size
MAT_BRACKET = 0.3  # a bracket's width, of the note's size
MAT_AXIS = 0.3     # the middle of a matrix sits this far above the baseline (of the note's size), like "="


@dataclass
class Matrix:
    rows: list[list[str]]
    bar: int | None     # the augmented bar comes before this column
    square: bool        # [ ] (else ( ))
    det: bool = False   # a determinant: between vertical lines, "|1 2; 3 4|" or "det(1 2; 3 4)"

    def cols(self) -> int:
        return len(self.rows[0])

    def col_widths(self, F: "_Fonts") -> list[float]:   # at size 1 of the entries
        return [max(F.width(r[j], False) for r in self.rows) for j in range(self.cols())]

    def width(self, F: "_Fonts") -> float:   # at size 1 of the note
        inner = (sum(self.col_widths(F)) + MAT_GAP * (self.cols() - 1 + (self.bar is not None))) * MAT_ENTRY
        return inner + 2 * (MAT_BRACKET + 0.12)

    def height(self) -> float:   # at size 1 of the note
        return len(self.rows) * MAT_PITCH * MAT_ENTRY + 0.2

    def ext(self) -> tuple[float, float]:   # above and below the baseline
        return self.height() / 2 + MAT_AXIS, self.height() / 2 - MAT_AXIS


# a single row with an augmented bar, numbers and letters only: "(0 -1 5 | 4)"
_ROW = re.compile(r"(\()\s*((?:-?[\w.²]+\s+)*-?[\w.²]+\s*\|\s*-?[\w.²]+)\s*(\))")

_MAT_BY_SRC: dict[str, str] = {}
_MAT: dict[str, Matrix] = {}
_MAT_LOCK = threading.Lock()


def _parse_matrix(open_: str, body: str, close: str) -> Matrix | None:
    if open_ == "|" or open_.startswith("det"):   # a determinant: no augmented bar inside it
        # |...| or det(...), never "|3; 2)" cut out of a bracket (the user, 9.12: "(1 0; 0 1 | 3; 2)" drew a determinant)
        if "|" in body or (open_ == "|") != (close == "|"):
            return None
        mat = _parse_matrix("(", body, ")")
        if mat is not None:
            mat.det = True
        return mat
    if (open_ == "(") != (close == ")"):
        return None
    rows = []
    for r in body.split(";"):
        r = r.strip()
        cells = r.split() if " " in r else [c.strip() for c in r.split(",")]
        rows.append([c for c in cells if c])
    bars = [r.index("|") if "|" in r else None for r in rows]
    bar = bars[0] if bars[0] is not None and len(set(bars)) == 1 else None
    if bar is not None:
        rows = [[c for c in r if c != "|"] for r in rows]
    n = len(rows[0])
    # one row is a matrix only with its augmented bar: "(0 -1 5 | 4)", a row of an augmented matrix (the user, 9.12,
    # hw5 0390 15ב: drawn as words, the row read backwards, "(4 | 5 -1 0)")
    if (len(rows) < 2 and bar is None) or n < 1 or any(len(r) != n for r in rows) or len(rows) * n > 36:
        return None
    if any(len(c) > 8 or "|" in c or not all(drawable(ch) for ch in c) for r in rows for c in r):
        return None
    return Matrix(rows, bar, open_ == "[")


# A determinant is written between vertical lines (the course, 2026-12-08: "נכון: 4·det(1 α; α 1)" was drawn as a
# matrix in round brackets after "det", hw5 0691 10ד): "det(1 α; α 1)" and "|1 α; α 1|" are both drawn |1 α; α 1|
_DET = re.compile(r"(det\s*\(|\|)\s*([^()\[\]|\u0590-\u05FF;\n]+(?:;[^()\[\]|\u0590-\u05FF;\n]+)+)\s*(\)|\|)")

# ---------- fractions ----------
# "α/(α-1)", "(t²-2)/t", "1/(ad-bc)" are drawn as fractions: the numerator over a bar over the denominator (the team,
# 2026-12-08, hw5 0777 15א: "α/(α-1), צריך α/(1-α)" read as one run of slashes and brackets). A side is a group in
# round brackets (drawn without them) or one run of letters and digits; "-" and "+" end it, so "-2/t" is minus 2/t.
# An arrow or ~ ends it too (the user, 9.12, hw5 0962 15ב: "R₂/3→R₂" was drawn as R₂ over "3→R₂").
_SIDE = r"(?:\(([^()\u0590-\u05FF/\n]{1,16})\)|([^\s/()\[\]{}|\u0590-\u05FF.,;:=+\-−<>≠≤≥·*→←⇒⇔↔~\U000F0000-\U000FFFFF]{1,10}))"
# never a piece of a longer one: "f'(x)/g'(x)", "e^(2x)/3", "√(x)/2" are mathbox's (2026-12-29)
# a minus right before it (not after a number: "0-2/t") goes with it, or it shows on the fraction's far side in Hebrew
_FRACTION = re.compile(r"(?:(?<![\w)\]])([-−]))?(?<![/\w)'′″√∛∜^_\]])" + _SIDE + r"/" + _SIDE + r"(?![\w(/'′″^_])")
FRAC_SIZE = 0.78   # the numerator and the denominator, of the note's size
FRAC_GAP = 0.12    # between the bar and each of them, of the note's size


@dataclass
class Fraction:
    num: str
    den: str
    sign: str = ""   # a minus before it, drawn on its left

    def width(self, F: "_Fonts") -> float:   # at size 1 of the note
        return max(F.width(self.num, False), F.width(self.den, False)) * FRAC_SIZE + 0.24 + F.width(self.sign, False)

    def height(self) -> float:   # at size 1 of the note
        return 2 * (FRAC_SIZE * 0.95 + FRAC_GAP)

    def ext(self) -> tuple[float, float]:   # above and below the baseline
        return self.height() / 2 + MAT_AXIS, self.height() / 2 - MAT_AXIS


def box_ext(c: str) -> tuple[float, float]:
    """How far the box of this private character goes above and below the baseline, at size 1."""
    return _MAT[c].ext()


def _register(src: str, make) -> str:
    with _MAT_LOCK:
        ch = _MAT_BY_SRC.get(src)
        if ch is None:
            obj = make()
            if obj is None:
                return src
            n = len(_MAT)
            if n >= 65000:
                return src
            ch = chr(0xF0000 + n)
            _MAT_BY_SRC[src], _MAT[ch] = ch, obj
    return ch


def _parse_fraction(m: re.Match) -> "Fraction | None":
    num = (m.group(2) or m.group(3) or "").strip()
    den = (m.group(4) or m.group(5) or "").strip()
    if not num or not den or not all(drawable(c) for c in num + den):
        return None
    if re.search(r"[\^_√∛∜'\"״]", num + den):   # "e^x/2": mathbox reads both sides; "0/0" in quotation marks is a name
        return None
    if re.fullmatch(r"\d+", num) and re.fullmatch(r"\d{3,}", den):   # a date or a number like 1/2026 stays text
        return None
    return Fraction(num, den, "-" if m.group(1) else "")


def _with_matrices(text: str) -> str:
    """The text with every matrix, determinant and fraction replaced by its own private character (the same source,
    the same character)."""
    def sub(m: re.Match) -> str:
        return _register(m.group(0), lambda: _parse_matrix(m.group(1), m.group(2), m.group(3)))
    if ";" in text:
        text = _DET.sub(sub, text)
        text = _MATRIX.sub(sub, text)
    if "|" in text:
        text = _ROW.sub(sub, text)
    if "/" in text:
        text = _FRACTION.sub(_fraction_sub, text)
    return mathbox.build(text, _register)


# A number over a number and then a letter: "1/3w₁", "2/3w₁-1/3w₂" is the coefficient 1/3 times w₁, as students and
# graders write it, not 1 over 3w₁ (hw6 0146 7ב, 16.12: "u₁=1/3w₁+1/3w₂" was drawn as 1/(3w₁), a false formula)
_COEFF_DEN = re.compile(r"(\d+)(\D.*)")


def _fraction_sub(m: re.Match) -> str:
    bare_den = m.group(5)
    if bare_den and not m.group(4) and re.fullmatch(r"\d+", (m.group(2) or m.group(3) or "").strip()):
        split = _COEFF_DEN.fullmatch(bare_den)
        if split:
            rest = split.group(2)
            src = m.group(0)[:len(m.group(0)) - len(rest)]
            num = (m.group(2) or m.group(3)).strip()
            frac = Fraction(num, split.group(1), "-" if m.group(1) else "")
            return _register(src, lambda: frac) + rest
    return _register(m.group(0), lambda: _parse_fraction(m))


def line_ext(line, lh: float) -> tuple[float, float]:
    """How far a line of a layout goes above and below its baseline, at size 1: the text's own line height, and more
    where a matrix, a fraction or another box needs it."""
    F = _fonts()
    up = (lh - (F.asc - F.desc)) / 2 + F.asc
    down = lh - up
    for c in (c for w in line for p in w for c in p.text if c in _MAT):
        u, d = _MAT[c].ext()
        room = 0.225 if isinstance(_MAT[c], (Matrix, Fraction)) else 0.12
        if u + room > up or d + room > down:   # an exponent that fits in the line leaves it as it is
            up, down = max(up, u + room), max(down, d + room)
    return up, down


def line_height(line, size: float, lh: float) -> float:
    return sum(line_ext(line, lh)) * size


def height(lay: "Layout", size: float, lh: float = 1.25) -> float:
    """The height (points) a layout takes at this size: a line with a matrix is as tall as the matrix."""
    return sum(line_height(line, size, lh) for line in lay.lines)


# ---------- גופנים ----------
class _Fonts:
    """הגופנים של חוט אחד (הבדיקה מסמנת כמה עבודות במקביל, ואובייקט Font של MuPDF לא משותף בין חוטים)."""

    def __init__(self):
        from .grade import _FONT
        self.regular = pymupdf.Font(fontfile=str(_FONT)) if _FONT else pymupdf.Font("helv")
        bold = next((_FONT.parent / n for n in _BOLD_NAMES if _FONT and (_FONT.parent / n).is_file()), None)
        self.bold = pymupdf.Font(fontfile=str(bold)) if bold else self.regular
        self.fallbacks = [pymupdf.Font(fontfile=str(p)) for p in _FALLBACKS if p.is_file()][:2]
        self.asc = self.regular.ascender
        self.desc = self.regular.descender
        self._cache: dict[tuple[str, bool], tuple[pymupdf.Font, float]] = {}

    def glyph(self, c: str, bold: bool) -> tuple[pymupdf.Font, float]:
        """הגופן שמצייר את התו, והרוחב שלו בגודל 1."""
        if c in _MAT:  # a matrix (see above): its width, and no font
            return None, _MAT[c].width(self)
        key = (c, bold)
        hit = self._cache.get(key)
        if hit is None:
            order = [self.bold, self.regular] if bold else [self.regular]
            font = next((f for f in order + self.fallbacks if f.has_glyph(ord(c))), order[0])
            hit = self._cache[key] = (font, font.text_length(c, fontsize=1))
        return hit

    def width(self, s: str, bold: bool) -> float:
        return sum(self.glyph(c, bold)[1] for c in s)


_local = threading.local()


def _fonts() -> _Fonts:
    f = getattr(_local, "fonts", None)
    if f is None:
        f = _local.fonts = _Fonts()
    return f


def drawable(c: str) -> bool:
    """Whether a font on this computer has the character (glyph falls back to the Hebrew font, which draws a box)."""
    F = _fonts()
    return c in _MAT or any(f.has_glyph(ord(c)) for f in [F.regular] + F.fallbacks)


# ---------- פריסה ----------
@dataclass
class Piece:
    text: str
    ltr: bool
    w: float          # רוחב בגודל גופן 1
    run: int = -1     # מספר הביטוי המתמטי (כדי לחבר מחדש חלקים של ביטוי שנשבר ושנפלו באותה שורה)
    bold: bool = False  # התווית שפותחת הערה ("שגוי:"): מודגשת גם כשההערה לא


@dataclass
class Layout:
    lines: list[list[list[Piece]]] = field(default_factory=list)   # שורה = מילים (בסדר הלוגי), מילה = חלקים
    indents: list[float] = field(default_factory=list)             # כמה כל שורה מוזחת מהקצה הימני (שורת המשך של הערה עם תווית)
    widths: list[float] = field(default_factory=list)              # רוחב כל שורה, בגודל 1
    space: float = 0.0
    broken: bool = False   # an equality was cut between lines: it is wider than the whole line


def _words(par: str, bold: bool, math: bool) -> list[list[Piece]]:
    F = _fonts()
    words: list[list[Piece]] = []
    cur: list[Piece] = []

    def piece(s: str, ltr: bool, run: int = -1) -> None:
        cur.append(Piece(s, ltr, F.width(s, bold), run))

    segs = segments(par, math)
    for i, (seg, is_math) in enumerate(segs):
        if is_math:
            # a sign at the formula's end, right before Hebrew, belongs between them in the sentence: "A=(מורחבת)" is
            # read A, =, (מורחבת), and drawn "=A" before this (the user, 9.12, hw5 0856 15א: "the notes get mixed up")
            nxt = segs[i + 1][0] if i + 1 < len(segs) else ""
            tail = re.search(r"[=+·≠≤≥<>]+$", seg) if _HEB_ANY.search(nxt[:3]) and not nxt[:1].isspace() else None
            if tail and tail.start() > 0:
                piece(seg[:tail.start()], True, i)
                piece(tail.group(0), False)
            else:
                piece(seg, True, i)
            continue
        depth = 0  # a space inside a formula's open bracket, "det(Aᵗ A)", does not end the word (the user, 9.12, hw5 0856 8ד)
        for tok in re.split(r"(\s+)", seg):
            if not tok:
                continue
            if tok.isspace():
                if depth > 0 and cur and cur[-1].ltr and "\n" not in tok:
                    piece(" ", True)
                    continue
                if cur:
                    words.append(cur)
                    cur = []
                continue
            # only a bracket of letters ("det(", "(det"): a row of numbers "(0 -1 5 | 4)" stays words, as before
            depth = (max(depth + tok.count("(") - tok.count(")"), 0)
                     if not _HEB_ANY.search(tok) and "|" not in tok and (depth or re.search(r"[A-Za-z]\(|\([A-Za-z]", tok))
                     else 0)
            pos = 0
            for m in _ISLAND.finditer(tok):
                if m.start() > pos:
                    piece(tok[pos:m.start()], False)
                island = m.group(0)
                # a sign at the island's end, right before Hebrew in the same word, is the sentence's ("A=(מורחבת)":
                # the "=" goes between A and the Hebrew, not on A's far side; the user, 9.12, hw5 0856 15א)
                rest = tok[m.end():]
                tail = re.search(r"[=+·≠≤≥<>]+$", island) if rest and _HEB_ANY.search(rest[:3]) else None
                if tail and tail.start() > 0:
                    head = island[:tail.start()]
                    piece(_flow_arrow(head, bold) if _ARROWS_ONLY.fullmatch(head) else head, True)
                    piece(tail.group(0), False)
                else:
                    piece(_flow_arrow(island, bold) if _ARROWS_ONLY.fullmatch(island) else island, True)
                pos = m.end()
            if pos < len(tok):
                piece(tok[pos:], False)
    if cur:
        words.append(cur)
    return words


_RELATION = "=≠≤≥<>≈≡→"
_SIGN = _RELATION + "+-−·×/∙"


def _math_breaks(s: str, hard: bool = False) -> list[str]:
    """A formula's pieces for wrapping, never inside a bracket (the user, 9.12, hw5 0856 8ד: "det(AᵗA)=det(Aᵗ)det(A)=
    (det A)²" wrapped as "(det" / "A)²"). An equality stays on one line (Noa, 2026-12-29, Calculus 1): the formula breaks
    at a space after a comma, a semicolon or an implication, and at any other space only when neither of its sides has a
    sign beside it and nothing in it is an equality. hard: also at its spaces and after its "=" signs, for an equality
    wider than a whole line at the smallest size."""
    out, cur, depth = [], "", 0
    single = not any(c in "=≠≤≥<>≈≡" for c in s)
    for i, c in enumerate(s):
        depth = max(depth + (c in "([{") - (c in ")]}"), 0)
        if c == " " and depth == 0 and not re.search(r"(?:^|[^A-Za-z])dim$", cur):   # "dim Ker(T)" stays whole
            left, right = s[:i].rstrip()[-1:], s[i:].lstrip()[:1]
            if hard or left in ",;⇒⟹⇔" or right in "⇒⟹⇔" or single and left not in _SIGN and right not in _SIGN:
                out.append(cur)
                cur = ""
                continue
        cur += c
        if hard and c == "=" and depth == 0:
            out.append(cur)
            cur = ""
    out.append(cur)
    return [x for x in out if x]


def _split(word: list[Piece], bold: bool, hard: bool = False) -> list[list[Piece]]:
    """מילה רחבה מהשורה: נשברת ברווחים שבתוך הביטויים המתמטיים שלה."""
    F = _fonts()
    out: list[list[Piece]] = []
    cur: list[Piece] = []
    for p in word:
        parts = _math_breaks(p.text, hard) if p.ltr and p.run >= 0 else [p.text]
        for j, s in enumerate(parts):
            if j:
                out.append(cur)
                cur = []
            cur.append(Piece(s, p.ltr, F.width(s, bold), p.run))
    out.append(cur)
    return [w for w in out if w]


def _join(line: list[list[Piece]], space: float) -> list[list[Piece]]:
    """חלקים של אותו ביטוי מתמטי שנשבר ונפלו באותה שורה: חלק אחד, משמאל לימין, עם רווח ביניהם."""
    out: list[list[Piece]] = []
    for word in line:
        if out and word[0].run >= 0 and out[-1][-1].run == word[0].run:
            a, b = out[-1][-1], word[0]
            out[-1] = out[-1][:-1] + [Piece(a.text + " " + b.text, True, a.w + space + b.w, a.run)] + word[1:]
        else:
            out.append(list(word))
    return out


def _carry(line: list[list[Piece]], word: list[Piece], space: float, room: float) -> list[list[Piece]]:
    """The last word of the line when it is one side of an equality whose sign opens the next word, or when the line
    ends with the sign itself; [] when nothing should go down with `word`."""
    if len(line) < 2:
        return []
    last = line[-1]
    if last[0].bold or not (word[0].text[:1] and word[0].text[0] in _RELATION or last[-1].text[-1:] in _RELATION):
        return []
    n = 2 if len(line) > 2 and "".join(p.text for p in last) in _RELATION and not line[-2][0].bold else 1
    total = sum(p.w for w in line[-n:] for p in w) + sum(p.w for p in word) + n * space
    return line[-n:] if total <= room else []


def equality_width(text: str, size: float, bold: bool = False) -> float:
    """The narrowest width (points) that keeps every equality of the text on one line; 0 when it has none."""
    text = _with_matrices(str(text))
    best = 0.0
    for par in text.split("\n"):
        for word in _words(par, bold, True):
            parts = _split(word, bold)
            for part in parts:
                if any(c in p.text for p in part for c in "=≠≤≥<>≈≡"):
                    best = max(best, sum(p.w for p in part))
    return best * size + 0.5 if best else 0.0


def _label_width(text: str, labels: bool) -> float:
    """The width of the widest label that opens a line of this text (in bold), so every line's text starts in one
    column: "שגוי:" is wider than "נכון:". 0 when no line opens with a label."""
    if not labels:
        return 0.0
    F = _fonts()
    found = [w for par in str(text).split("\n") for w in [par.split(" ", 1)[0]] if w in LABELS and par.strip() != w]
    return max((F.width(w, True) for w in found), default=0.0)


def layout(text: str, width: float, bold: bool = False, math: bool = True, labels: bool = False) -> Layout:
    """שבירת שורות חמדנית לפי רוחב (ביחידות של גודל גופן 1: width = רוחב בנקודות / גודל הגופן).
    labels: הערה על עבודה. התווית שפותחת שורה ("שגוי:", "נכון:", "חסר:", "הערה:") מודגשת, והתוויות באותו רוחב, כך
    שהטקסט שאחרי "שגוי:" והטקסט שאחרי "נכון:" מתחילים באותו מקום."""
    F = _fonts()
    text = _with_matrices(str(text))
    space = F.glyph(" ", bold)[1]
    out = Layout(space=space)
    label_w = _label_width(text, labels)
    for par in str(text).split("\n"):
        queue = _words(par, bold, math)
        hang = 0.0
        if label_w and queue and len(queue) > 1 and len(queue[0]) == 1 and queue[0][0].text in LABELS:
            queue[0] = [Piece(queue[0][0].text, False, label_w, bold=True)]
            # שורת המשך לא מוזחת מתחת לטקסט: ההזחה גזלה רוחב, הערות של שלוש שורות נעשו ארבע וכיסו יותר מהעבודה
            # (נבדק על גלריה של הערות אמיתיות, 2026-12-01). התוויות ברוחב אחד, וזה מה שמיישר את הטקסט שאחריהן
        lines: list[list[list[Piece]]] = []
        cur: list[list[Piece]] = []
        cw = 0.0
        while queue:
            word = queue.pop(0)
            ww = sum(p.w for p in word)
            room = width - (hang if lines else 0.0)   # שורת המשך צרה יותר: היא מוזחת מתחת לטקסט
            if cur and cw + space + ww > room + 1e-6:
                # "הגבול = 3": the side in Hebrew goes down with its "=", when the two fit in a line together
                carry = _carry(cur, word, space, width - hang)
                lines.append(cur[:len(cur) - len(carry)])
                cur, cw = [], 0.0
                queue[:0] = [*carry, word]
                if carry:
                    word = queue.pop(0)
                    cur, cw = [word], sum(p.w for p in word)
                    continue
                queue.pop(0)
                room = width - hang
            if not cur and ww > room + 1e-6:
                parts = _split(word, bold)
                if len(parts) < 2:   # an equality wider than a whole line
                    parts = _split(word, bold, hard=True)
                    out.broken = out.broken or len(parts) > 1
                if len(parts) > 1:
                    queue[:0] = parts
                    continue
            cw += ww + (space if cur else 0)
            cur.append(word)
        lines.append(cur)   # פסקה ריקה היא שורה ריקה
        for k, line in enumerate(lines):
            line = _join(line, space)
            out.lines.append(line)
            indent = hang if k else 0.0
            out.indents.append(indent)
            out.widths.append(indent + sum(p.w for w in line for p in w) + space * max(len(line) - 1, 0))
    return out


def opening(text: str) -> float:
    """The width (size 1) that keeps a label and the formula right after it on one line: "נכון: T(x,y)=..."."""
    F, need = _fonts(), 0.0
    lab = _label_width(text, True)
    for par in _with_matrices(str(text)).split("\n"):
        words = _words(par, False, True)
        if len(words) > 1 and len(words[0]) == 1 and words[0][0].text in LABELS:
            need = max(need, lab + F.glyph(" ", False)[1] + sum(p.w for p in words[1]))
    return need


def width(text: str, size: float, bold: bool = False, math: bool = True) -> float:
    """הרוחב של הטקסט בשורה אחת, בנקודות."""
    lay = layout(text, float("inf"), bold, math)
    return max(lay.widths, default=0.0) * size


def measure(text: str, width: float, size: float, bold: bool = False, lh: float = 1.25, math: bool = True,
            labels: bool = False) -> float:
    """הגובה (נקודות) שהטקסט צריך ברוחב width ובגודל size."""
    return height(layout(text, width / size, bold, math, labels), size, lh)


def fit(text: str, rect: pymupdf.Rect, size: float, bold: bool = False, lh: float = 1.25, math: bool = True,
        min_size: float = 4.0, labels: bool = False) -> tuple[float, Layout] | None:
    """הגודל הגדול ביותר (עד size) שבו הטקסט נכנס למלבן, והפריסה שלו. None אם גם min_size לא נכנס."""
    s = size
    cut = None   # the biggest size that fits only by cutting an equality: used when no smaller readable one keeps it whole
    while s >= min_size:
        lay = layout(text, rect.width / s, bold, math, labels)
        if height(lay, s, lh) <= rect.height + 0.01 and max(lay.widths, default=0) * s <= rect.width + 0.01:
            if not lay.broken:
                return s, lay
            cut = cut or (s, lay)
        if cut and s < 0.75 * size:
            break
        s *= 0.93
    return cut


def balance(text: str, width: float, size: float, bold: bool = False, math: bool = True, labels: bool = False) -> Layout:
    """אותו מספר שורות כמו בשבירה החמדנית ברוחב width (נקודות), אבל ברוחב הקטן ביותר שמחזיק אותן: השורות יוצאות
    שוות בערך, בלי מילה אחת לבד בשורה האחרונה ("חסרה בדיקה שהנקודה (1,-1) נמצאת על" ואז "L2", 2026-11-14)."""
    lay = layout(text, width / size, bold, math, labels)
    n = len(lay.lines)
    if n < 2:
        return lay
    lo, hi = 0.3 * width, width
    for _ in range(14):
        mid = (lo + hi) / 2
        got = layout(text, mid / size, bold, math, labels)
        if len(got.lines) <= n and (lay.broken or not got.broken):   # never cuts an equality to even the lines
            hi = mid
        else:
            lo = mid
    return layout(text, hi / size, bold, math, labels)


def _rgb(color) -> tuple[float, float, float]:
    if isinstance(color, str):
        return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return tuple(color)


def draw(page: pymupdf.Page, rect, text: str, size: float, color="#000000", *, bold: bool = False,
         align: str = "right", lh: float = 1.25, math: bool = True, shrink: bool = True,
         min_size: float = 4.0) -> float | None:
    """כותב את הטקסט במלבן (בקואורדינטות של העמוד כפי שהוא מוצג, גם כשהעמוד מסובב), מלמעלה, מיושר ל-align.
    shrink: מקטין עד שהכול נכנס (כמו scale_low=0 של insert_htmlbox), ו-None כשגם min_size לא נכנס.
    בלי shrink: כותב בגודל size גם אם זה חורג. מחזיר את הגובה שנכתב."""
    rect = pymupdf.Rect(rect)
    if rect.is_empty or rect.width <= 0 or rect.height <= 0 or not str(text).strip():
        return None if rect.is_empty or rect.width <= 0 or rect.height <= 0 else 0.0
    if shrink:
        got = fit(text, rect, size, bold, lh, math, min_size)
        if got is None:
            return None
        size, lay = got
    else:
        lay = layout(text, rect.width / size, bold, math)
    write(page, rect, lay, size, color, bold=bold, align=align, lh=lh)
    return height(lay, size, lh)


def write(page: pymupdf.Page, rect: pymupdf.Rect, lay: Layout, size: float, color, *, bold: bool = False,
          align: str = "right", lh: float = 1.25) -> None:
    """מצייר פריסה מוכנה. כל אות לחוד, בסדר הלוגי: בעברית מימין לשמאל, בקטע מתמטי משמאל לימין."""
    F = _fonts()
    rot = page.rotation
    tw = pymupdf.TextWriter(page.rect)
    if rot:   # פורסים כאילו העמוד לא מסובב, ומסובבים את כל הטקסט סביב הפינה של המלבן
        fix_d = rect.tl
        fix_u = fix_d * page.derotation_matrix

        def at(x: float, y: float) -> pymupdf.Point:
            return pymupdf.Point(fix_u.x + x - fix_d.x, fix_u.y + y - fix_d.y)
    else:
        def at(x: float, y: float) -> pymupdf.Point:
            return pymupdf.Point(x, y)

    strokes: list[tuple] = []   # the brackets and bars of the matrices, in the page as shown

    def matrix(x: float, y: float, mat: Matrix, size: float) -> float:
        es = size * MAT_ENTRY
        w, h = mat.width(F) * size, mat.height() * size
        top, bot = y - MAT_AXIS * size - h / 2, y - MAT_AXIS * size + h / 2
        b, pad = MAT_BRACKET * size, 0.12 * size
        x0, x1 = x + pad, x + w - pad
        if mat.det:
            strokes.append((size, "poly", [(x0 + b * 0.5, top), (x0 + b * 0.5, bot)]))
            strokes.append((size, "poly", [(x1 - b * 0.5, top), (x1 - b * 0.5, bot)]))
        elif mat.square:
            strokes.append((size, "poly", [(x0 + b * 0.7, top), (x0, top), (x0, bot), (x0 + b * 0.7, bot)]))
            strokes.append((size, "poly", [(x1 - b * 0.7, top), (x1, top), (x1, bot), (x1 - b * 0.7, bot)]))
        else:
            strokes.append((size, "curve", (x0 + b, top), (x0 - b * 0.15, top + h * 0.25), (x0 - b * 0.15, bot - h * 0.25), (x0 + b, bot)))
            strokes.append((size, "curve", (x1 - b, top), (x1 + b * 0.15, top + h * 0.25), (x1 + b * 0.15, bot - h * 0.25), (x1 - b, bot)))
        cols = mat.col_widths(F)
        cx = x0 + b
        for j, cw in enumerate(cols):
            if mat.bar == j and j:
                strokes.append((size, "poly", [(cx, top + 0.1 * size), (cx, bot - 0.1 * size)]))  # in the middle of two gaps
                cx += MAT_GAP * es
            for i, row in enumerate(mat.rows):
                cell = row[j]
                cy = top + (0.1 + (i + 0.5) * MAT_PITCH * MAT_ENTRY) * size + 0.36 * es
                xx = cx + (cw * es - F.width(cell, False) * es) / 2
                for c in cell:
                    font, gw = F.glyph(c, False)
                    tw.append(at(xx, cy), c, font=font, fontsize=es)
                    xx += gw * es
            cx += cw * es + MAT_GAP * es
        return w

    def fraction(x: float, y: float, fr: Fraction, size: float) -> float:
        fs = size * FRAC_SIZE
        w = fr.width(F) * size
        if fr.sign:
            font, gw = F.glyph(fr.sign, False)
            tw.append(at(x, y), fr.sign, font=font, fontsize=size)
            x, w = x + gw * size, w - gw * size
        axis = y - MAT_AXIS * size
        strokes.append((size, "poly", [(x + 0.08 * size, axis), (x + w - 0.08 * size, axis)]))
        for part, base in ((fr.num, axis - FRAC_GAP * size + F.desc * fs),
                           (fr.den, axis + FRAC_GAP * size + 0.72 * fs)):
            xx = x + (w - F.width(part, False) * fs) / 2
            for c in part:
                font, gw = F.glyph(c, False)
                tw.append(at(xx, base), c, font=font, fontsize=fs)
                xx += gw * fs
        return fr.width(F) * size

    class pen:   # what a box of mathbox draws with
        @staticmethod
        def text(x: float, y: float, s: str, size: float) -> None:
            for c in s:
                x += put(x, y, c, size=size)

        @staticmethod
        def line(points: list, size: float) -> None:
            strokes.append((size, "poly", points))

        @staticmethod
        def curve(points: list, size: float) -> None:
            strokes.append((size, "curve", *points))

    def put(x: float, y: float, c: str, heavy: bool = False, size: float = size) -> float:
        if c in _MAT:
            obj = _MAT[c]
            if isinstance(obj, Fraction):
                return fraction(x, y, obj, size)
            if isinstance(obj, Matrix):
                return matrix(x, y, obj, size)
            obj.draw(pen, F, x, y, size)
            return obj.width(F) * size
        font, w = F.glyph(c, bold or heavy)
        tw.append(at(x, y), c, font=font, fontsize=size)
        return w * size

    top = rect.y0
    for k, (line, w1) in enumerate(zip(lay.lines, lay.widths)):
        up, down = line_ext(line, lh)
        base = top + up * size
        top += (up + down) * size
        w = w1 * size
        x = rect.x1 if align == "right" else rect.x0 + w if align == "left" else (rect.x0 + rect.x1 + w) / 2
        x -= (lay.indents[k] if k < len(lay.indents) else 0.0) * size
        for j, word in enumerate(line):
            if j:
                x -= put(x - lay.space * size, base, " ")
            for p in word:
                pw = p.w * size
                x -= pw
                if p.ltr:
                    xx = x
                    for c in p.text:
                        xx += put(xx, base, c, p.bold)
                else:
                    xx = x + pw
                    for c in p.text:
                        c = c.translate(_MIRROR)
                        xx -= F.glyph(c, bold or p.bold)[1] * size
                        put(xx, base, c, p.bold)
    if rot:
        m = page.derotation_matrix
        tw.write_text(page, color=_rgb(color), morph=(fix_u, pymupdf.Matrix(m.a, -m.b, -m.c, m.d, 0, 0)))
    else:
        tw.write_text(page, color=_rgb(color))
    d = page.derotation_matrix
    for thick, *st in strokes:
        pts = [pymupdf.Point(*q) * d for q in (st[1] if st[0] == "poly" else st[1:])]
        if st[0] == "poly":
            page.draw_polyline(pts, color=_rgb(color), width=0.07 * thick, overlay=True)
        else:
            page.draw_bezier(*pts, color=_rgb(color), width=0.07 * thick, overlay=True)
