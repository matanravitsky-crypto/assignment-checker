"""Calculus notation in the notes on the page (Noa, 2026-12-29, the first notes on Calculus 1): a whole expression as an
exponent or an index, a fraction of whole expressions, a root with its index, lim / ∫ / Σ with their limits, f′ and f″.

The grader writes math in plain text ("e^(2x+1)", "(√(x+1)-2)/(x-3)", "lim_(x→1) f(x)", "∫_(0)^(1) x^2 dx"). `build`
reads it and replaces every construct with one private character that rtl draws as a box (rtl._register), like the
matrices and the simple fractions before it. A box holds text that may hold other boxes, so a fraction in an exponent or
under a root works by itself. What it does not understand, or what is ambiguous ("1/2(x+1)"), stays as it was written.

A box gives its width and how far it goes above and below the baseline (`ext`), all at size 1 of the text around it, and
draws itself with the pen rtl.write gives it: `pen.text(x, y, s, size)` and `pen.line(points, size)`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

TEXT_UP, TEXT_DOWN = 0.74, 0.212   # a line of plain text above and below its baseline
AXIS = 0.3                         # the middle of "=" above the baseline (rtl.MAT_AXIS)
SCRIPT = 0.68                      # an exponent or an index, of the text's size
LIMIT = 0.62                       # what stands under lim, on ∫ and Σ
FRAC, FRAC_GAP = 0.78, 0.12        # as rtl.FRAC_SIZE, FRAC_GAP


@dataclass
class Script:
    """An exponent (up) or an index, after its base. lift: how much taller than a letter the base is."""
    body: str
    up: bool
    lift: float = 0.0

    def _shift(self) -> float:
        u, d = ext(self.body)
        return 0.3 + d * SCRIPT + self.lift if self.up else -(0.02 + (u - TEXT_UP + 0.2) * SCRIPT)

    def width(self, F) -> float:
        return F.width(self.body, False) * SCRIPT + 0.05

    def ext(self) -> tuple[float, float]:
        u, d = ext(self.body)
        s = self._shift()
        return max(s + u * SCRIPT, TEXT_UP), max(d * SCRIPT - s, 0.0)

    def draw(self, pen, F, x, y, size) -> None:
        pen.text(x + 0.03 * size, y - self._shift() * size, self.body, size * SCRIPT)


@dataclass
class Frac:
    """A fraction whose sides are whole expressions (rtl.Fraction keeps the simple ones)."""
    num: str
    den: str
    sign: str = ""

    def width(self, F) -> float:
        return max(F.width(self.num, False), F.width(self.den, False)) * FRAC + 0.24 + F.width(self.sign, False)

    def ext(self) -> tuple[float, float]:
        return AXIS + FRAC_GAP + sum(ext(self.num)) * FRAC, FRAC_GAP + sum(ext(self.den)) * FRAC - AXIS

    def draw(self, pen, F, x, y, size) -> None:
        w, fs, axis = self.width(F) * size, size * FRAC, y - AXIS * size
        if self.sign:
            pen.text(x, y, self.sign, size)
            sw = F.width(self.sign, False) * size
            x, w = x + sw, w - sw
        pen.line([(x + 0.08 * size, axis), (x + w - 0.08 * size, axis)], size)
        pen.text(x + (w - F.width(self.num, False) * fs) / 2, axis - FRAC_GAP * size - ext(self.num)[1] * fs, self.num, fs)
        pen.text(x + (w - F.width(self.den, False) * fs) / 2, axis + FRAC_GAP * size + ext(self.den)[0] * fs, self.den, fs)


@dataclass
class Root:
    body: str
    index: str = ""

    def _lead(self, F) -> float:   # the check of the radical, with the index standing on it
        return max(F.width(self.index, False) * 0.55 + 0.16, 0.5) if self.index else 0.5

    def width(self, F) -> float:
        return self._lead(F) + F.width(self.body, False) + 0.12

    def ext(self) -> tuple[float, float]:
        u, d = ext(self.body)
        return u + (0.28 if self.index else 0.16), d + 0.03

    def draw(self, pen, F, x, y, size) -> None:
        u, d = ext(self.body)
        top, bot, lead = y - (u + 0.1) * size, y + d * size, self._lead(F) * size
        foot = x + lead - 0.24 * size
        mid = bot - (bot - top) * 0.42
        pen.line([(foot - 0.22 * size, mid + 0.05 * size), (foot - 0.12 * size, mid), (foot, bot),
                  (x + lead - 0.04 * size, top), (x + self.width(F) * size - 0.04 * size, top)], size)
        if self.index:
            pen.text(x + 0.02 * size, mid - 0.12 * size, self.index, size * 0.55)
        pen.text(x + lead, y, self.body, size)


@dataclass
class Name:
    """An indeterminate form in quotation marks, or empty brackets: text, in one piece."""
    body: str

    def width(self, F) -> float:
        return F.width(self.body, False)

    def ext(self) -> tuple[float, float]:
        return TEXT_UP, TEXT_DOWN

    def draw(self, pen, F, x, y, size) -> None:
        pen.text(x, y, self.body, size)


@dataclass
class Tall:
    """Round brackets as tall as what is in them: "(1+1/x)^x"."""
    body: str

    def width(self, F) -> float:
        return F.width(self.body, False) + 0.7

    def ext(self) -> tuple[float, float]:
        u, d = ext(self.body)
        return u + 0.04, d + 0.04

    def draw(self, pen, F, x, y, size) -> None:
        u, d = self.ext()
        w, top, bot = self.width(F) * size, y - u * size, y + d * size
        h, b = bot - top, 0.24 * size
        for edge, k in ((x + 0.06 * size, 1), (x + w - 0.06 * size, -1)):
            pen.curve([(edge + k * b, top), (edge - k * b * 0.3, top + h * 0.28), (edge - k * b * 0.3, bot - h * 0.28),
                       (edge + k * b, bot)], size)
        pen.text(x + 0.35 * size, y, self.body, size)


@dataclass
class Big:
    """lim, max and the like with what stands under them; Σ and ∏ with limits under and over; ∫ with limits at its side."""
    op: str
    low: str = ""
    high: str = ""

    @property
    def _size(self) -> float:
        return 1.0 if self.op.isalpha() and self.op.isascii() else 1.45

    def _side(self) -> bool:
        return self.op in "∫∮∬"

    def width(self, F) -> float:
        op, lo, hi = F.width(self.op, False) * self._size, F.width(self.low, False) * LIMIT, F.width(self.high, False) * LIMIT
        return (op + max(lo, hi) + 0.14 if self._side() else max(op, lo, hi) + 0.04) + 0.16

    def _op_ext(self) -> tuple[float, float]:
        return (TEXT_UP, 0.02) if self._size == 1.0 else (AXIS + 0.72, 0.72 - AXIS)

    def ext(self) -> tuple[float, float]:
        u, d = self._op_ext()
        (lu, ld), (hu, hd) = ext(self.low), ext(self.high)
        if self._side():
            return (u - 0.1 + hu * LIMIT * 0.6 if self.high else u), (d + 0.1 + ld * LIMIT if self.low else d)
        return (u + 0.06 + (hu + hd) * LIMIT if self.high else u), (d + 0.08 + (lu + ld) * LIMIT if self.low else d)

    def draw(self, pen, F, x, y, size) -> None:
        u, d = self._op_ext()
        ls, os = LIMIT * size, self._size * size
        ow = F.width(self.op, False) * os
        # a big sign stands around the axis: its own middle is 0.27 of its size above its baseline
        oy = y if self._size == 1.0 else y - AXIS * size + 0.27 * os
        if self._side():
            pen.text(x, oy, self.op, os)
            pen.text(x + ow + 0.08 * size, y - (u - 0.1 - ext(self.high)[0] * LIMIT * 0.4) * size, self.high, ls)
            pen.text(x + ow + 0.02 * size, y + (d + 0.1) * size, self.low, ls)
            return
        w = (self.width(F) - 0.16) * size
        pen.text(x + (w - ow) / 2, oy, self.op, os)
        if self.low:
            pen.text(x + (w - F.width(self.low, False) * ls) / 2, y + (d + 0.08 + ext(self.low)[0] * LIMIT) * size, self.low, ls)
        if self.high:
            pen.text(x + (w - F.width(self.high, False) * ls) / 2, y - (u + 0.06 + ext(self.high)[1] * LIMIT) * size, self.high, ls)


def ext(s: str) -> tuple[float, float]:
    """How far a string goes above and below its baseline, at size 1: its letters, and the boxes in it."""
    from . import rtl
    got = [rtl.box_ext(c) for c in s if c in rtl._MAT]
    return max([TEXT_UP, *(u for u, _ in got)]), max([TEXT_DOWN, *(d for _, d in got)])


# ---------- reading the text ----------
_HEB = re.compile(r"[\u0590-\u05FF]")
_BOX = "\U000F0000-\U000FFFFF"
_SCRIPTS = "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱᵀᵗ₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ"
_ATOM = re.compile(rf"[A-Za-z0-9α-ωΑ-Ω∞∅ℝℂℕℤℚ{_SCRIPTS}{_BOX}]+(?:\.\d+)?")
_FUNCTION = re.compile(r"(?:(?:arc)?(?:sin|cos|tan|tg|cot|ctg|sec|csc)h?[⁰-⁹²³⁻¹]*|ln[²³]?|log[₀-₉ₐ]*|exp|det|[fghuvFGHyP][₀-₉ₙ]*[′″‴]*|[A-Za-z][′″‴]+)$")
_SIGNS = {"sum": "∑", "Σ": "∑", "∑": "∑", "prod": "∏", "Π": "∏", "∏": "∏", "int": "∫", "∫": "∫", "∮": "∮", "∬": "∬"}
_WORDS = ("limsup", "liminf", "lim", "max", "min", "sup", "inf")
_OP = re.compile(r"(?<![A-Za-z])(limsup|liminf|lim|max|min|sup|inf|sum|prod|int)(?![A-Za-z])|[Σ∑Π∏∫∮∬]")
_TO = r"[-−+]?[A-Za-z0-9∞π.]+[⁺⁻]?"
_LIM_BARE = re.compile(rf"\s*_?\s*([A-Za-z][₀-₉]?\s*(?:→|->)\s*{_TO})(?=[\s(\[]|$)")
_ROOT = re.compile(r"(?<![A-Za-z])(?:sqrt|cbrt)(?=[(\[{])|[√∛∜]")
# "0/0" in quotation marks (grade.plain) is one piece of its formula: '="0/0"=1' is read left to right as a whole
_NAME = re.compile(r'"[-+±]?[01∞][/·*][-+±]?[0∞]"')
_PRIMES = {1: "′", 2: "″", 3: "‴"}
_CUES = re.compile(rf"[\^_/√∛∜'Σ∑Π∏∫∮∬]|[{_BOX}]\)|[⁰¹²³⁴-⁹⁺⁻⁼⁽⁾ⁿⁱ]{{3}}|sqrt|cbrt|(?<![A-Za-z])(?:lim|sum|int|prod)(?![A-Za-z])")


def _match(s: str, i: int) -> int:
    """Where the bracket opened at i closes, -1 when it does not."""
    pair, depth = {"(": ")", "{": "}", "[": "]"}[s[i]], 0
    for j in range(i, len(s)):
        depth += (s[j] == s[i]) - (s[j] == pair)
        if depth == 0:
            return j
    return -1


def _script(s: str, i: int, up: bool) -> tuple[str, int] | None:
    """What stands after the ^ or _ at i-1: a group in brackets, or one sign, number or letter. (text, where it ends)."""
    if i >= len(s):
        return None
    if s[i] in "({":
        j = _match(s, i)
        body = s[i + 1:j].strip() if j > 0 else ""
        return (body, j + 1) if body and not _HEB.search(body) else None
    m = (re.compile(rf"[-−+]?(?:\d+(?:\.\d+)?|[A-Za-zα-ω](?![A-Za-z])|∞|[{_BOX}])[′'²³]*|[-−+](?![\w(])") if up
         else re.compile(r"(?:\d+|[A-Za-zα-ω]{1,2}(?![A-Za-z])|∞)")).match(s, i)
    if not m:
        return None
    end = m.end()
    if up and end < len(s) and s[end] == "^":   # e^x^2
        more = _script(s, end + 1, True)
        end = more[1] if more else end
    return s[i:end], end


_RUN = re.compile(r"(?<=[A-Za-zα-ω0-9])[⁰¹²³⁴-⁹⁺⁻ⁿ]{3,}")


def _script_box(small: str, register, lift: float = 0.0) -> str:
    from . import mathtext
    obj = Script(mathtext.flat(small), True, round(lift, 2))
    return register(repr(obj), lambda: obj)


# Brackets with nothing in them but a space or dots, as a student writes the derivative of all that is above: "( )'". With
# no letter in them they were taken for Hebrew, and the ′ went to their left (Noa, 2026-12-29, Calculus 1)
_EMPTY = re.compile(r"(?<!['\"״׳′])[(\[][ .…_□]*[)\]](?:[′″‴]|'{1,3}(?!\w))?")


def _empty(m: re.Match) -> Name:
    return Name(re.sub("'+$", lambda p: _PRIMES[len(p.group(0))], m.group(0)))


def build(s: str, register, quoted: bool = False) -> str:
    """The text with every construct as a box character. register(source, make) -> the character (rtl._register)."""
    s = _NAME.sub(lambda m: register(m.group(0), lambda: Name(m.group(0))), s)
    s = _EMPTY.sub(lambda m: register(m.group(0), lambda: _empty(m)), s)
    if not _CUES.search(s):
        return s

    # xⁿ⁺¹ in small characters comes from two fonts, a big n and a tiny +: a run of three or more is drawn as a script
    s = _RUN.sub(lambda m: _script_box(m.group(0), register), s)

    def sub(x: str) -> str:
        return build(x.strip(), register)

    def box(obj) -> str:
        return register(repr(obj), lambda: obj)

    # the pieces: "a" an atom, "g" a group (its inside), "s" a script on the piece before it, "/" and "o" anything else
    out: list[tuple[str, str]] = []
    i, n = 0, len(s)

    def based() -> bool:
        return bool(out) and out[-1][0] in "ags"

    def tall() -> float:
        """How much taller than a letter the piece before is; a group with a tall inside becomes tall brackets."""
        k, x = out[-1]
        if k == "g" and ext(x)[0] > 1.0 and not _HEB.search(x):
            out[-1] = ("a", box(Tall(x)))
            return ext(out[-1][1])[0] - TEXT_UP - 0.15
        return max(ext(x[-1:])[0] - TEXT_UP - 0.15, 0.0) if k == "a" else 0.0

    while i < n:
        c = s[i]
        op = _OP.match(s, i)
        if op:
            j, low, high = op.end(), "", ""
            for _ in range(2):
                if j < n and s[j] in "_^":
                    got = _script(s, j + 1, s[j] == "^")
                    # "lim_x→1": the arrow and where it goes are part of it
                    bare = _LIM_BARE.match(s, j) if s[j] == "_" and s[j + 1:j + 2].isalpha() else None
                    if bare:
                        got = bare.group(1), bare.end()
                    if not got:
                        break
                    low, high = (got[0], high) if s[j] == "_" else (low, got[0])
                    j = got[1]
            name = op.group(0)
            # mathtext made short limits into small characters already: ∫₀¹, Σₙ
            small = re.compile(r"([₀-₉₊₋ₐₑₙₖ]*)([⁰¹²³⁴-⁹⁺⁻ⁿ]*)").match(s, op.end()) if not (low or high) else None
            if small and small.group(0) and name not in _WORDS:
                from . import mathtext
                low, high, j = mathtext.flat(small.group(1)), mathtext.flat(small.group(2)), small.end()
            elif not low and name.startswith("lim"):
                bare = _LIM_BARE.match(s, op.end())
                low, j = (bare.group(1), bare.end()) if bare else ("", j)
            elif low and not high and name not in _WORDS:   # "∫_(0)¹": the upper one was made small, the lower was not
                m = re.compile(r"[⁰¹²³⁴-⁹⁺⁻ⁿ]+").match(s, j)
                if m:
                    from . import mathtext
                    high, j = mathtext.flat(m.group(0)), m.end()
            if low or high or name in "∫∑" and s[j:j + 1].strip() + s[j + 1:j + 2].strip():   # a bare ∫ too: it opens the formula
                low, high = (sub(re.sub(r"\s*->\s*", "→", x)) for x in (low, high))
                out.append(("b", box(Big(_SIGNS.get(name, name), low, high))))
                while j < n and s[j] == " " and j + 1 < n and not _HEB.match(s[j + 1]):   # the box has its own space
                    j += 1
                i = j
                continue
        root = _ROOT.match(s, i)
        if root:
            j, index = root.end(), {"∛": "3", "∜": "4", "cbrt": "3"}.get(root.group(0), "")
            if j < n and s[j] == "[":
                k = _match(s, j)
                index, j = (sub(s[j + 1:k]), k + 1) if k > 0 else (index, j)
            body = ""
            if j < n and s[j] in "({":
                k = _match(s, j)
                body, j = (s[j + 1:k], k + 1) if k > 0 else ("", j)
            else:   # √2, √x; "√x²" stays as it is: over what?
                m = re.compile(rf"(?:\d+|[A-Za-zα-ω])(?![\w{_SCRIPTS}^.])").match(s, j)
                body, j = (m.group(0), m.end()) if m else ("", j)
            if body.strip() and not _HEB.search(body):
                out.append(("a", box(Root(sub(body), index))))
                i = j
                continue
        if c in "^_" and based():
            got = _script(s, i + 1, c == "^")
            if got:
                lift = tall() if c == "^" else 0.0
                out.append(("s", box(Script(sub(got[0]), c == "^", round(lift, 2)))))
                i = got[1]
                continue
        if c == "(":
            j = _match(s, i)
            if j > 0:
                out.append(("g", build(s[i + 1:j], register)))
                i = j + 1
                continue
        bars = re.compile(r"\|(?! )([^|;\u0590-\u05FF]{1,30})(?<! )\|").match(s, i) if c == "|" and not based() else None
        if bars:   # |x-1|/(x-1)
            out.append(("a", "|" + build(bars.group(1), register) + "|"))
            i = bars.end()
            continue
        if c == "'" and not quoted:
            k = len(re.compile("'+").match(s, i).group(0))
            before = out[-1] if out else ("", "")
            opened = any(k_ == "o" and x == "'" for k_, x in out)   # 'f' and '(x+1)' are quotations, not derivatives
            after = s[i + k:i + k + 1]
            if k <= 3 and not opened and not after.isalnum() and (
                    before[0] in "gs" or before[0] == "a" and re.search(rf"[A-Za-z{_BOX}]$", before[1])):
                if before[0] == "a":
                    out[-1] = ("a", before[1] + _PRIMES[k])
                else:
                    tall()
                    out.append(("s", _PRIMES[k]))
                i += k
                continue
        m = re.compile(r"[⁰¹²³⁴-⁹⁺⁻⁼⁽⁾ⁿⁱᵀᵗ₀-₉₊₋]+").match(s, i)
        if m and based() and (out[-1][0] != "a" or out[-1][1][-1] >= "\U000F0000"):   # "(x-1)²": mathtext made the exponent small already
            lift = tall()
            small = m.group(0)
            if small[0] in "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ" and (lift or len(small) > 2):
                small = _script_box(small, register, lift)
            out.append(("s", small))
            i = m.end()
            continue
        m = _ATOM.match(s, i)
        if m:
            out.append(("a", m.group(0)))
            i = m.end()
            continue
        out.append(("/" if c == "/" else "o", c))
        i += 1
    return _write(_fractions(out, box))


def _write(parts: list[tuple[str, str]]) -> str:
    return "".join(f"({x})" if k == "g" else x for k, x in parts)


def _left(parts, k: int) -> int:
    """Where the operand that ends before the "/" at k starts, k when there is none."""
    i = k - 1
    while i >= 0 and parts[i][0] == "s":
        i -= 1
    if i < 0 or parts[i][0] not in "ag":
        return k
    if parts[i][0] == "g":
        j = i - 1
        while j >= 0 and parts[j][0] == "s":   # sin²(x)
            j -= 1
        if j >= 0 and parts[j][0] == "a":   # f(x)/2, and n(n+1)/2: over all of the product
            return j
    return i


def _right(parts, k: int) -> int:
    """Where the operand that starts after the "/" at k ends (one past it), k when there is none or it is ambiguous."""
    i = k + 1
    if i >= len(parts) or parts[i][0] not in "ag":
        return k
    if parts[i][0] == "a":
        j = i + 1
        while j < len(parts) and parts[j][0] == "s":
            j += 1
        if j < len(parts) and parts[j][0] == "g":
            if not _FUNCTION.fullmatch(parts[i][1]):   # 1/2(x+1): over 2, or over all of it? as written
                return k
            i = j
    i += 1
    while i < len(parts) and parts[i][0] == "s":
        i += 1
    return k if i < len(parts) and parts[i][0] in "ag" else i


def _fractions(parts: list[tuple[str, str]], box) -> list[tuple[str, str]]:
    k = 0
    while k < len(parts):
        if parts[k][0] != "/":
            k += 1
            continue
        a, b = _left(parts, k), _right(parts, k)
        num, den = parts[a:k], parts[k + 1:b]
        chain = (a > 0 and parts[a - 1][0] == "/") or (b < len(parts) and parts[b][0] == "/")
        whole = len(num) > 1 or len(den) > 1 or (num and num[0][0] == "g") or (den and den[0][0] == "g") or \
            any(re.search(f"[{_BOX}]", x) for _, x in num + den)
        # two plain atoms were judged by rtl._FRACTION already (dates, "a/b/c"): what it left stays
        if a == k or b == k or chain or not whole or _HEB.search(_write(num) + _write(den)):
            k += 1
            continue
        top, low = (side[0][1] if len(side) == 1 else _write(side) for side in (num, den))
        sign = ""
        if a > 0 and parts[a - 1][1] in ("-", "−") and (a == 1 or parts[a - 2][0] in "ob" and parts[a - 2][1] not in ")]"
                                                         and not _HEB.search(parts[a - 2][1])):   # "ו-": a prefix
            sign, a = "-", a - 1
        parts[a:b] = [("a", box(Frac(top.strip(), low.strip(), sign)))]
        k = a + 1
    return parts
