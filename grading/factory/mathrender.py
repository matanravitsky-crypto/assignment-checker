"""Draw a note written in the team's notation (`references/math-notation.md`) on a PDF page: Hebrew lines with
inline math, and display blocks (matrices, augmented matrices, determinants, systems, row-reduction chains).

A drop-in for the system's engine (work order 3, `references/system-work-orders.md`); not connected. Only PyMuPDF
and the fonts the notes already use (Arial, Segoe UI Symbol for what Arial lacks): nothing new to install on a
teammate's computer. It draws exactly the commands the standard lists; `mathnotation.check` reports any other.

    draw_note(page, note, rect, size=10, color=(0.85, 0, 0)) -> the rect actually used (None: it did not fit)
    measure_note(note, width, size) -> (width, height) without drawing

A line of text is laid out right to left: Hebrew runs right to left, and every `$...$`, number or Latin word inside
it as a left-to-right island (so "-3" never becomes "3-"). A `$$...$$` block is drawn on its own lines, centred.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from . import mathnotation

FONT_DIR = Path("C:/Windows/Fonts")
_FONTS: dict[str, pymupdf.Font] = {}


def _font(name: str) -> pymupdf.Font:
    if name not in _FONTS:
        f = FONT_DIR / name
        _FONTS[name] = pymupdf.Font(fontfile=str(f)) if f.is_file() else pymupdf.Font("helv")
    return _FONTS[name]


def font_for(ch: str) -> pymupdf.Font:
    a = _font("arial.ttf")
    return a if a.has_glyph(ord(ch)) else _font("seguisym.ttf")


SYMBOLS = {
    "to": "→", "rightarrow": "→", "leftrightarrow": "↔", "implies": "⇒", "Rightarrow": "⇒", "iff": "⇔",
    "Leftrightarrow": "⇔", "cdot": "·", "times": "×", "neq": "≠", "ne": "≠", "le": "≤", "leq": "≤", "ge": "≥",
    "geq": "≥", "in": "∈", "notin": "∉", "subseteq": "⊆", "subset": "⊂", "cup": "∪", "cap": "∩", "emptyset": "∅",
    "forall": "∀", "exists": "∃", "infty": "∞", "pm": "±", "langle": "⟨", "rangle": "⟩", "dots": "…", "ldots": "…",
    "cdots": "⋯", "det": "det", "dim": "dim", "ker": "ker", "lambda": "λ", "alpha": "α", "beta": "β", "gamma": "γ",
    "delta": "δ", "mu": "μ", "theta": "θ", "sum": "Σ",
}
RELATIONS = set("=→↔⇒⇔≠≤≥∈∉⊆⊂")
BB = {"R": "ℝ", "C": "ℂ", "N": "ℕ", "Z": "ℤ", "Q": "ℚ", "F": "𝔽"}
AXIS = 0.27   # the math axis (fraction bars, the middle of a matrix), as a share of the font size above the baseline


# ---------------------------------------------------------------- boxes

@dataclass
class Box:
    w: float = 0.0
    a: float = 0.0   # above the baseline
    d: float = 0.0   # below the baseline

    def draw(self, ctx: "Ctx", x: float, y: float) -> None:  # y = baseline
        pass


@dataclass
class Text(Box):
    s: str = ""
    size: float = 10.0
    pad: float = 0.0

    def __post_init__(self):
        self.w = sum(font_for(c).text_length(c, fontsize=self.size) for c in self.s) + 2 * self.pad
        self.a, self.d = self.size * 0.75, self.size * 0.22

    def draw(self, ctx, x, y):
        x += self.pad
        for c in self.s:
            f = font_for(c)
            ctx.tw.append((x, y), c, font=f, fontsize=self.size)
            x += f.text_length(c, fontsize=self.size)


@dataclass
class Row(Box):
    items: list = field(default_factory=list)

    def __post_init__(self):
        self.w = sum(b.w for b in self.items)
        self.a = max([b.a for b in self.items] or [0])
        self.d = max([b.d for b in self.items] or [0])

    def draw(self, ctx, x, y):
        for b in self.items:
            b.draw(ctx, x, y)
            x += b.w


@dataclass
class Scripts(Box):
    base: Box = None
    sup: Box | None = None
    sub: Box | None = None
    size: float = 10.0

    def __post_init__(self):
        sw = max(self.sup.w if self.sup else 0, self.sub.w if self.sub else 0)
        self.w = self.base.w + sw + 0.5
        self.a = max(self.base.a, (self.sup.a + self.size * 0.38) if self.sup else 0)
        self.d = max(self.base.d, (self.sub.d + self.size * 0.2) if self.sub else 0)

    def draw(self, ctx, x, y):
        self.base.draw(ctx, x, y)
        if self.sup:
            self.sup.draw(ctx, x + self.base.w + 0.5, y - self.size * 0.38)
        if self.sub:
            self.sub.draw(ctx, x + self.base.w + 0.5, y + self.size * 0.2)


@dataclass
class Frac(Box):
    num: Box = None
    den: Box = None
    size: float = 10.0

    def __post_init__(self):
        self.w = max(self.num.w, self.den.w) + 4
        axis = self.size * AXIS
        self.a = axis + 1.5 + self.num.a + self.num.d
        self.d = max(0.0, self.den.a + self.den.d + 1.5 - axis)

    def draw(self, ctx, x, y):
        axis = y - self.size * AXIS
        ctx.line((x + 1, axis), (x + self.w - 1, axis), 0.6)
        self.num.draw(ctx, x + (self.w - self.num.w) / 2, axis - 1.5 - self.num.d)
        self.den.draw(ctx, x + (self.w - self.den.w) / 2, axis + 1.5 + self.den.a)


@dataclass
class Stack(Box):
    lines: list = field(default_factory=list)
    gap: float = 1.5

    def __post_init__(self):
        self.w = max([b.w for b in self.lines] or [0])
        h = sum(b.a + b.d for b in self.lines) + self.gap * (len(self.lines) - 1)
        self.a, self.d = h, 0.0   # sits on the baseline it is given (used above an arrow)

    def draw(self, ctx, x, y):
        top = y - self.a
        for b in self.lines:
            b.draw(ctx, x + (self.w - b.w) / 2, top + b.a)
            top += b.a + b.d + self.gap


@dataclass
class Arrow(Box):
    label: Box | None = None
    size: float = 10.0

    def __post_init__(self):
        self.w = max(self.size * 2.2, (self.label.w if self.label else 0) + 8) + 6
        self.a = self.size * AXIS + 2 + (self.label.a + self.label.d if self.label else 0)
        self.d = self.size * 0.1

    def draw(self, ctx, x, y):
        axis = y - self.size * AXIS
        x0, x1 = x + 3, x + self.w - 3
        ctx.line((x0, axis), (x1, axis), 0.7)
        h = self.size * 0.22
        ctx.line((x1 - h * 1.4, axis - h), (x1, axis), 0.7)
        ctx.line((x1 - h * 1.4, axis + h), (x1, axis), 0.7)
        if self.label:
            self.label.draw(ctx, x + (self.w - self.label.w) / 2, axis - 2 - self.label.d)


@dataclass
class Grid(Box):
    """pmatrix, vmatrix, cases, array{cc|c}: the cells, and the delimiters drawn as lines, never as glyphs."""
    rows: list = field(default_factory=list)
    left: str = "("      # "(", "|", "{" or ""
    right: str = ")"     # ")", "|" or ""
    bars: tuple = ()     # vertical bars after these column indexes (array)
    align: str = "c"     # "c" centred cells, "l" left (cases)
    size: float = 10.0

    def __post_init__(self):
        ncol = max(len(r) for r in self.rows)
        self.cols = [max((r[c].w for r in self.rows if c < len(r)), default=0) for c in range(ncol)]
        self.heights = [(max(b.a for b in r), max(b.d for b in r)) for r in self.rows]
        self.cgap, self.rgap, self.dw = self.size * 0.9, self.size * 0.3, self.size * 0.45
        inner = sum(self.cols) + self.cgap * (ncol - 1)
        self.w = inner + (self.dw + 2 if self.left else 0) + (self.dw + 2 if self.right else 0)
        self.h = sum(a + d for a, d in self.heights) + self.rgap * (len(self.rows) - 1) + 3
        axis = self.size * AXIS
        self.a, self.d = self.h / 2 + axis, self.h / 2 - axis

    def draw(self, ctx, x, y):
        top = y - self.a
        bottom = top + self.h
        cx = x + (self.dw + 2 if self.left else 0)
        ctx.delim(self.left, x, top, bottom, self.dw, side="left")
        if self.right:
            ctx.delim(self.right, x + self.w - self.dw, top, bottom, self.dw, side="right")
        rt = top + 1.5
        for r, (ra, rd) in zip(self.rows, self.heights):
            xx = cx
            for c, b in enumerate(r):
                off = 0 if self.align == "l" else (self.cols[c] - b.w) / 2
                b.draw(ctx, xx + off, rt + ra)
                xx += self.cols[c] + self.cgap
            rt += ra + rd + self.rgap
        xx = cx
        for c, wcol in enumerate(self.cols):
            xx += wcol
            if c in self.bars:
                bx = xx + self.cgap / 2
                ctx.line((bx, top + 1), (bx, bottom - 1), 0.6)
            xx += self.cgap


@dataclass
class Delimited(Box):
    """\\left( ... \\right): parentheses as tall as what they hold."""
    inner: Box = None
    size: float = 10.0

    def __post_init__(self):
        self.dw = self.size * 0.45
        self.w = self.inner.w + 2 * (self.dw + 2)
        self.a, self.d = self.inner.a + 1, self.inner.d + 1

    def draw(self, ctx, x, y):
        top, bottom = y - self.a, y + self.d
        ctx.delim("(", x, top, bottom, self.dw, side="left")
        ctx.delim(")", x + self.w - self.dw, top, bottom, self.dw, side="right")
        self.inner.draw(ctx, x + self.dw + 2, y)


class Ctx:
    def __init__(self, page: pymupdf.Page, color):
        self.page, self.color = page, color
        self.tw = pymupdf.TextWriter(page.rect, color=color)
        self.shape = page.new_shape()

    def line(self, p, q, width):
        self.shape.draw_line(p, q)
        self.shape.finish(color=self.color, width=width, closePath=False)

    def delim(self, kind, x, top, bottom, dw, side):
        if not kind:  # "" is in every string: an array has no delimiters of its own
            return
        mid = (top + bottom) / 2
        if kind in "()":
            x0, x1 = (x + dw, x + dw * 0.2) if kind == "(" else (x, x + dw * 0.8)
            self.shape.draw_bezier((x0, top), (x1, top + (bottom - top) * 0.15), (x1, bottom - (bottom - top) * 0.15),
                                   (x0, bottom))
            self.shape.finish(color=self.color, width=0.8, closePath=False)
        elif kind == "|":
            xl = x + dw / 2
            self.line((xl, top), (xl, bottom), 0.8)
        elif kind == "{":
            xr, xm, xl = x + dw, x + dw * 0.55, x + dw * 0.1
            self.shape.draw_bezier((xr, top), (xm, top), (xm, top), (xm, top + (mid - top) * 0.3))
            self.shape.draw_line((xm, top + (mid - top) * 0.3), (xm, mid - (mid - top) * 0.2))
            self.shape.draw_bezier((xm, mid - (mid - top) * 0.2), (xm, mid), (xm, mid), (xl, mid))
            self.shape.draw_bezier((xl, mid), (xm, mid), (xm, mid), (xm, mid + (bottom - mid) * 0.2))
            self.shape.draw_line((xm, mid + (bottom - mid) * 0.2), (xm, bottom - (bottom - mid) * 0.3))
            self.shape.draw_bezier((xm, bottom - (bottom - mid) * 0.3), (xm, bottom), (xm, bottom), (xr, bottom))
            self.shape.finish(color=self.color, width=0.8, closePath=False)

    def commit(self):
        self.shape.commit()
        self.tw.write_text(self.page)


# ---------------------------------------------------------------- parsing

def _group(s: str, i: int) -> tuple[str, int]:
    depth = 0
    for j in range(i, len(s)):
        if s[j] == "{" and (j == 0 or s[j - 1] != "\\"):
            depth += 1
        elif s[j] == "}" and s[j - 1] != "\\":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
    return s[i + 1:], len(s)


def _split_top(s: str, sep: str) -> list[str]:
    """Split on `sep` outside braces and environments."""
    out, depth, env, cur, i = [], 0, 0, "", 0
    while i < len(s):
        if s.startswith("\\begin{", i):
            env += 1
        elif s.startswith("\\end{", i):
            env -= 1
        c = s[i]
        if c == "{" and (i == 0 or s[i - 1] != "\\"):
            depth += 1
        elif c == "}" and s[i - 1] != "\\":
            depth -= 1
        if depth == 0 and env == 0 and s.startswith(sep, i):
            out.append(cur)
            cur, i = "", i + len(sep)
            continue
        cur += c
        i += 1
    out.append(cur)
    return out


def parse(s: str, size: float) -> Box:
    items: list[Box] = []
    buf = ""

    def flush():
        nonlocal buf
        if buf:
            items.append(Text(s=buf, size=size))
            buf = ""

    def atom(t: str) -> Box:
        return Text(s=t, size=size, pad=size * 0.28 if t in RELATIONS else 0)

    i = 0
    while i < len(s):
        c = s[i]
        if c.isspace():
            flush()
            i += 1
            continue
        if c in "^_":
            flush()
            if s[i + 1:i + 2] == "{":
                g, j = _group(s, i + 1)
            else:
                g, j = s[i + 1:i + 2], i + 2
            small = parse(g, size * 0.7)
            base = items.pop() if items else Text(s="", size=size)
            if isinstance(base, Scripts):
                if c == "^":
                    base.sup = small
                else:
                    base.sub = small
                base.__post_init__()
                items.append(base)
            else:
                items.append(Scripts(base=base, sup=small if c == "^" else None, sub=small if c == "_" else None,
                                     size=size))
            i = j
            continue
        if c == "{":
            flush()
            g, j = _group(s, i)
            items.append(parse(g, size))
            i = j
            continue
        if c == "\\":
            flush()
            m = re.match(r"\\([A-Za-z]+)|\\(.)", s[i:])
            name = m.group(1) or m.group(2)
            j = i + m.end()
            if name == "begin":
                env, k = _group(s, j)
                spec = ""
                if env == "array" and s[k:k + 1] == "{":
                    spec, k = _group(s, k)
                end = s.find("\\end{%s}" % env, k)
                body = s[k:end if end >= 0 else len(s)]
                rows = [r for r in _split_top(body, "\\\\") if r.strip()]
                cells = [[parse(cl.strip(), size) for cl in _split_top(r, "&")] for r in rows]
                kw = {"pmatrix": dict(left="(", right=")"), "vmatrix": dict(left="|", right="|"),
                      "cases": dict(left="{", right="", align="l"), "array": dict(left="", right="")}[env]
                if env == "array":
                    cols = [ch for ch in spec if ch in "lcr|"]
                    bars, n = [], -1
                    for ch in cols:
                        if ch == "|":
                            bars.append(n)
                        else:
                            n += 1
                    kw["bars"] = tuple(bars)
                items.append(Grid(rows=cells, size=size, **kw))
                i = (end + len("\\end{%s}" % env)) if end >= 0 else len(s)
                continue
            if name == "left":
                k = s.find("\\right", j)
                inner = parse(s[j + 1:k], size)
                items.append(Delimited(inner=inner, size=size))
                i = k + len("\\right") + 1
                continue
            if name == "frac":
                a, k = _group(s, j)
                b, k = _group(s, k)
                items.append(Frac(num=parse(a, size * 0.85), den=parse(b, size * 0.85), size=size))
                i = k
                continue
            if name == "xrightarrow":
                g, k = _group(s, j)
                items.append(Arrow(label=parse(g, size * 0.7), size=size))
                i = k
                continue
            if name == "substack":
                g, k = _group(s, j)
                items.append(Stack(lines=[parse(r.strip(), size) for r in _split_top(g, "\\\\") if r.strip()]))
                i = k
                continue
            if name in ("operatorname", "text", "mathrm"):
                g, k = _group(s, j)
                items.append(Text(s=g, size=size))
                i = k
                continue
            if name == "mathbb":
                g, k = _group(s, j) if s[j:j + 1] == "{" else (s[j:j + 1], j + 1)
                items.append(Text(s=BB.get(g, g), size=size))
                i = k
                continue
            if name in ("quad",):
                items.append(Text(s="  ", size=size))
            elif name in (",", ";", " "):
                items.append(Text(s=" ", size=size * 0.6))
            elif name in ("{", "}"):
                items.append(Text(s=name, size=size))
            elif name == "|":
                items.append(Text(s="‖", size=size))
            elif name in SYMBOLS:
                items.append(atom(SYMBOLS[name]))
            else:
                items.append(Text(s="\\" + name, size=size))   # unknown: shown, and the gate reports it
            i = j
            continue
        if c in "=<>":
            flush()
            items.append(atom(c))
            i += 1
            continue
        if c in "+-":
            flush()
            prev = items[-1] if items else None
            unary = prev is None or (isinstance(prev, Text) and (prev.s.strip() in RELATIONS or prev.s.endswith("(")))
            items.append(Text(s="\u2212" if c == "-" else "+", size=size, pad=0 if unary else size * 0.18))
            i += 1
            continue
        buf += c
        i += 1
    flush()
    return Row(items=items)


# ---------------------------------------------------------------- a note

# A left-to-right island: a stretch with no Hebrew letter that starts and ends with something strong (a digit, a
# Latin or Greek letter, a bracket, an index, a math symbol). Neutral signs between two strong ones go with them, as
# in Unicode's bidi rules. The first version took only numbers and Latin words: a note in plain Unicode came out
# scrambled ("R1-R2/α→R1" drawn as "R1→α/R2-R1", "A^-1" as "-1^A"; hw4 0884, 7.12). A hyphen right after a Hebrew
# letter ("ו-") belongs to the Hebrew word.
_STRONG = r"A-Za-z0-9²³¹Ͱ-Ͽ⁰-₟ᵢ-ᵪ℀-⅏←-⇿∀-⋿"
# An island starts and ends on a letter, digit or bracket, never on an arrow or a sign: in "det(A)=0 ⇒ קולינאריים"
# the arrow belongs to the Hebrew sentence and is mirrored (hw5 0034, 7.12: it pointed away from the conclusion).
_EDGE = r"A-Za-z0-9²³¹Ͱ-Ͽ⁰-₟ᵢ-ᵪ℀-⅏"
_LTR = re.compile(
    r"(?:(?<![א-ת])[−\-](?=[" + _EDGE + r"(])|[" + _EDGE + r"(\[{|])"
    r"(?:[^֐-׿\n]*[" + _EDGE + r")\]}|'′])?")
_MIRROR = str.maketrans("()[]{}<>→←⇒⇐⟶⟵≤≥", ")(][}{><←→⇐⇒⟵⟶≥≤")


def _line_pieces(text_and_inline: list[tuple[str, str]], size: float) -> list[Box]:
    """A line in reading order (right to left) -> boxes in drawing order (left to right)."""
    reading: list[Box] = []
    for kind, s in text_and_inline:
        if kind == "inline":
            reading.append(parse(s, size))
            continue
        pos = 0
        for m in _LTR.finditer(s):
            if not re.search("[" + _EDGE + "]", m.group(0)):
                continue  # a bracket alone around Hebrew ("(המטריצה ללא...)") is not math: it stays with the Hebrew
            if m.start() > pos:
                reading.append(Text(s=s[pos:m.start()][::-1].translate(_MIRROR), size=size))
            reading.append(Text(s=m.group(0), size=size))
            pos = m.end()
        if pos < len(s):
            reading.append(Text(s=s[pos:][::-1].translate(_MIRROR), size=size))
    return list(reversed(reading))


def _lines(note: str, size: float) -> list[tuple[str, Box]]:
    """[("text" | "display", box)] top to bottom. A text line is broken at newlines (wrapping: the system's rtl)."""
    out: list[tuple[str, Box]] = []
    current: list[tuple[str, str]] = []
    for kind, s in mathnotation.segments(note):
        if kind == "display":
            if any(t.strip() for _, t in current):
                out.append(("text", Row(items=_line_pieces(current, size))))
            current = []
            out.append(("display", parse(s, size)))
            continue
        if kind == "text" and "\n" in s:
            parts = s.split("\n")
            for p in parts[:-1]:
                current.append(("text", p))
                if any(t.strip() for _, t in current):
                    out.append(("text", Row(items=_line_pieces(current, size))))
                current = []
            current.append(("text", parts[-1]))
            continue
        current.append((kind, s))
    if any(t.strip() for _, t in current):
        out.append(("text", Row(items=_line_pieces(current, size))))
    return out


def measure_note(note: str, size: float = 10.0) -> tuple[float, float]:
    lines = _lines(note, size)
    return (max((b.w for _, b in lines), default=0),
            sum(b.a + b.d + size * 0.35 for _, b in lines))


def draw_note(page: pymupdf.Page, note: str, rect, size: float = 10.0, color=(0.85, 0, 0)):
    """Right-aligned text lines, display blocks centred; returns the rect used, or None if it does not fit."""
    rect = pymupdf.Rect(rect)
    lines = _lines(note, size)
    w, h = measure_note(note, size)
    if w > rect.width + 0.5 or h > rect.height + 0.5:
        return None
    ctx = Ctx(page, color)
    y = rect.y0
    for kind, b in lines:
        y += b.a
        x = rect.x1 - b.w if kind == "text" else rect.x0 + (rect.width - b.w) / 2
        b.draw(ctx, x, y)
        y += b.d + size * 0.35
    ctx.commit()
    return pymupdf.Rect(rect.x1 - w if w < rect.width else rect.x0, rect.y0, rect.x1, rect.y0 + h)
