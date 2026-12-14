"""What the student reads, cleaned before it is drawn: no raw LaTeX, no AI-sounding punctuation.

A drop-in for the system's engine (work order 3 in `references/system-work-orders.md`): `clean(text)` runs first in
`grade.plain`, before `mathtext` turns ^ and _ into small letters and before `rtl` lays the line out; not connected.
The rules stop the grader from writing these; this is the net under them, and the gate counts what got through.

- LaTeX the grader slipped in becomes what a careful hand writes: \\to → →, \\Rightarrow → ⇒, \\cdot → ·,
  \\lambda → λ, \\mathbb{R} → ℝ, \\frac{a}{b} → a/b (in brackets when a or b is more than one term, and the whole
  of it before a letter: \\frac{1}{2}x → (1/2)x), \\det → det, a_{i,j} → aᵢ,ⱼ (mathtext leaves an index with a
  comma), \\begin{pmatrix}1&2\\\\3&4\\end{pmatrix} → (1 2 ; 3 4), \\sqrt{x} → √x, $...$ → its content.
- ASCII arrows become arrows: -> →, => ⇒, <=> ⇔ (a minus before a number is never touched).
- AI punctuation becomes plain: a long dash between words becomes a short hyphen " - " (the team, 7.12), "…" three dots, curly quotes plain ones,
  "!" a full stop, and the stock openers ("חשוב לציין ש", "כמובן ש", "שים לב ש") are dropped.
- Unchanged: ^ and _ (mathtext's job), R2-R1→R2, sets "{ x | t∈ℝ }", Hebrew word order.
"""
from __future__ import annotations

import re

from . import mathnotation

SYMBOLS = {
    r"\to": "→", r"\rightarrow": "→", r"\Rightarrow": "⇒", r"\implies": "⇒", r"\Leftrightarrow": "⇔", r"\iff": "⇔",
    r"\leftarrow": "←", r"\Leftarrow": "⇐", r"\cdot": "·", r"\times": "×", r"\neq": "≠", r"\ne": "≠", r"\leq": "≤",
    r"\le": "≤", r"\geq": "≥", r"\ge": "≥", r"\in": "∈", r"\notin": "∉", r"\subseteq": "⊆", r"\subset": "⊂",
    r"\cup": "∪", r"\cap": "∩", r"\emptyset": "∅", r"\infty": "∞", r"\pm": "±", r"\forall": "∀", r"\exists": "∃",
    r"\lambda": "λ", r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ", r"\mu": "μ", r"\theta": "θ",
    r"\sum": "Σ", r"\det": "det", r"\rank": "rank", r"\dim": "dim", r"\ldots": "...", r"\dots": "...",
    r"\cdots": "...", r"\quad": " ", r"\,": " ", r"\;": " ", r"\ ": " ", r"\left": "", r"\right": "",
}
SUB = dict(zip("0123456789aehijklmnoprstuvx+-=()", "₀₁₂₃₄₅₆₇₈₉ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ₊₋₌₍₎"))
BB = {"R": "ℝ", "C": "ℂ", "N": "ℕ", "Z": "ℤ", "Q": "ℚ"}
STOCK = re.compile(r"(?:חשוב לציין|חשוב לזכור|יש לציין|ראוי לציין|כמובן|שים לב|שימו לב)\s*(?:ש|כי\s+)?[,:]?\s*")


def _group(s: str, i: int) -> tuple[str, int]:
    """The {...} starting at s[i] (balanced), and the index after it."""
    depth, j = 0, i
    while j < len(s):
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return s[i + 1:], len(s)


def _wrap(x: str) -> str:
    x = x.strip()
    return f"({x})" if re.search(r"[+\-−\s]", x) and not (x.startswith("(") and x.endswith(")")) else x


def _matrices(s: str) -> str:
    def one(m: re.Match) -> str:
        # rows end with two backslashes in LaTeX; after the answer's JSON is decoded one is just as likely
        rows = [r.strip() for r in re.split(r"\\{1,2}(?![A-Za-z])", m.group(2)) if r.strip()]
        body = " ; ".join(" ".join(c.strip() for c in r.split("&")) for r in rows)
        return {"b": f"[{body}]", "v": f"|{body}|"}.get(m.group(1), f"({body})")
    return re.sub(r"\\begin\{([pbvB]?)matrix\}(.*?)\\end\{[pbvB]?matrix\}", one, s, flags=re.S)


def latex(s: str) -> str:
    s = re.sub(r"\$+([^$]*)\$+", r"\1", s)
    s = _matrices(s)
    out, i = [], 0
    while i < len(s):
        if s.startswith(r"\frac", i) and s[i + 5:i + 6] == "{":
            a, j = _group(s, i + 5)
            b, k = _group(s, j) if s[j:j + 1] == "{" else ("", j)
            frac = f"{_wrap(latex(a))}/{_wrap(latex(b))}"
            # \frac{1}{2}x reads 1/(2x) when written 1/2x: a fraction before a letter, digit or bracket is bracketed
            out.append(f"({frac})" if re.match(r"[\w(\\]", s[k:k + 1]) else frac)
            i = k
            continue
        if s.startswith(r"\sqrt", i) and s[i + 5:i + 6] == "{":
            a, j = _group(s, i + 5)
            out.append("√" + _wrap(latex(a)))
            i = j
            continue
        m = re.match(r"_\{([^{}]*,[^{}]*)\}", s[i:])  # a_{i,j}: mathtext leaves an index with a comma as it is
        if m and all(c in SUB or c == "," for c in m.group(1).replace(" ", "")):
            out.append("".join(SUB.get(c, c) for c in m.group(1).replace(" ", "")))
            i += m.end()
            continue
        m = re.match(r"\\mathbb\{?([A-Z])\}?", s[i:])
        if m:
            out.append(BB.get(m.group(1), m.group(1)))
            i += m.end()
            continue
        m = re.match(r"\\(?:text|mathrm|operatorname|mathbf)\{", s[i:])
        if m:
            a, j = _group(s, i + m.end() - 1)
            out.append(a)
            i = j
            continue
        m = re.match(r"\\[A-Za-z]+|\\[,; ]", s[i:])
        if m and m.group(0) in SYMBOLS:
            out.append(SYMBOLS[m.group(0)])
            i += m.end()
            continue
        out.append(s[i])
        i += 1
    s = "".join(out)
    return re.sub(r"\\([{}])", r"\1", s)


def arrows(s: str) -> str:
    s = s.replace("<=>", "⇔").replace("<->", "↔").replace("=>", "⇒")
    return re.sub(r"(?<![<\-])->", "→", s)


_HEB_CHAR = re.compile(r"[֐-׿]")


def _dash(m: re.Match) -> str:
    """A sentence dash becomes a comma (the user, 9.12: "a comma or a colon, never a long dash"). Until 9.12 a short
    hyphen stood between Hebrew words, and a comma only next to math, where a hyphen reads as a minus (hw5 0130)."""
    left, right = m.string[:m.start()].split(), m.string[m.end():].split()
    if not left:
        return ""
    return ", " if right else ""


def no_long_dash(s: str) -> str:
    """Only the dashes of `style`: what every assignment gets before its notes are drawn, also one without
    `note_style` (the final quality gate, 9.12). A range with no spaces ("8ב–8ה", "3–5") keeps a short hyphen."""
    s = re.sub(r"(?<=\d|[א-ת])[–—―](?=\d)", "-", s)
    s = re.sub(r"\s*[—―–]\s*", _dash, s)
    s = re.sub(r"\s+,", ",", s)
    s = re.sub(r",\s*,", ",", s)
    return re.sub(r"\s{2,}", " ", s).strip()


def style(s: str) -> str:
    s = re.sub(r"\s*[—―]\s*", _dash, s)                       # the team (7.12): a short hyphen, never a long dash
    s = re.sub(r"(?<=[^\d\s])\s+–\s+(?=[^\d\s])", _dash, s)   # an en dash between words; "3–5" (a range) stays
    s = re.sub(r"(?<=\S)–(?=\S)", "-", s)                    # a range of sections, "8ב–8ה" (hw5 0118, 7.12): a hyphen
    s = s.replace("–", ", ")
    s = s.replace("…", "...").replace("“", '"').replace("”", '"').replace("„", '"').replace("‘", "'").replace("’", "'")
    s = re.sub(r"!+", ".", s)
    s = STOCK.sub("", s)
    s = re.sub(r"\s+,", ",", s)
    s = re.sub(r",\s*,", ",", s)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip()


def plain(text: str) -> str:
    """The fallback for an engine with no math renderer: LaTeX flattened to Unicode on one line."""
    return style(arrows(latex(text)))


clean = plain  # the name the first drop-in used


# ---------------------------------------------------------------- the team's standard (math-notation.md, 7.12)

_OPS = [("<=>", r" \iff "), ("=>", r" \implies "), ("->", r" \to "), ("!=", r" \neq "), ("<=", r" \le "),
        (">=", r" \ge "), ("*", r" \cdot ")]


def _fix_math(m: str) -> str:
    m = m.replace("bmatrix", "pmatrix").replace("Bmatrix", "pmatrix")
    for a, b in _OPS:
        m = m.replace(a, b)
    for r in reversed(mathnotation.reversed_row_ops(m)):  # the arrow points at the row that changes
        right = r.group(3).rstrip()
        m = m[:r.start()] + right.strip() + r" \to " + r.group(1) + r.group(3)[len(right):] + m[r.end():]
    return re.sub(r" {2,}", " ", m).strip()


def _pmatrix(rows: list[list[str]]) -> str:
    """pmatrix, or for an augmented one (a "|" in its rows) the standard's array with a bar inside \\left( \\right)."""
    if "|" in rows[0]:
        k = rows[0].index("|")
        spec = "c" * k + "|" + "c" * (len(rows[0]) - k - 1)
        body = r" \\ ".join(" & ".join(c.replace("−", "-") for c in r if c != "|") for r in rows)
        return r"\left(\begin{array}{" + spec + "} " + body + r" \end{array}\right)"
    return r"\begin{pmatrix} " + r" \\ ".join(" & ".join(c.replace("−", "-") for c in r) for r in rows) + r" \end{pmatrix}"


def _flat_to_pmatrix(s: str, display: bool) -> tuple[str, bool]:
    """One-line matrices to pmatrix; `True` when one was found (the segment then has to be a display block)."""
    found = mathnotation.flat_matrices(s)
    for m, rows in reversed(found):
        p = _pmatrix(rows)
        s = s[:m.start()] + (p if display else "$$" + p + "$$") + s[m.end():]
    return s, bool(found)


# ---------------------------------------------------------------- plain math written by the old rules, upgraded

_ATOM = r"(?:\((?:[^()]|\([^()]*\))*\)|[A-Za-z0-9Ͱ-Ͽ]+(?:_\{[^{}]*\})?)"
_ISLAND = re.compile(
    r"(?:(?<![א-ת])[−\-](?=[A-Za-z0-9Ͱ-Ͽ(])|[A-Za-z0-9Ͱ-Ͽ(\[{|])"
    r"(?:[^֐-׿\n$]*[A-Za-z0-9Ͱ-Ͽ⁰-₟ᵢ-ᵪ¹²³ᵗ)\]}|'′])?")
_SUBS = dict(zip("₀₁₂₃₄₅₆₇₈₉ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ", "0123456789aehijklmnoprstuvx"))
_SUPS = dict(zip("⁰¹²³⁴⁵⁶⁷⁸⁹⁻ᵗ", "0123456789-t"))
_SIGNAL = re.compile(r"/|\^|_|→|⇒|⇔|≠|≤|≥|·|\bR\d|[₀-₉⁰-⁹¹²³⁻ᵗ]")
_UNI = {"→": r" \to ", "⇒": r" \implies ", "⇔": r" \iff ", "≠": r" \neq ", "≤": r" \le ", "≥": r" \ge ", "·": r" \cdot ",
        "−": "-", "×": r" \times ", "∈": r" \in "}


def _strip_parens(x: str) -> str:
    if x.startswith("(") and x.endswith(")"):
        depth = 0
        for i, c in enumerate(x):
            depth += c == "("
            depth -= c == ")"
            if depth == 0 and i < len(x) - 1:
                return x  # "(a)(b)": the outer brackets are not one pair
        return x[1:-1]
    return x


def _island_to_latex(s: str) -> str:
    """One left-to-right stretch of plain math to LaTeX, where no guess is needed: R1 -> R_{1} (a row), A^-1 ->
    A^{-1}, a/b -> \\frac{a}{b} when a and b are one term or one bracketed group, Unicode signs to commands."""
    # Unicode indices the old rules wrote (R₂, x₄, Aᵗ, A⁻¹) to _{} and ^{}
    s = re.sub("[" + "".join(_SUBS) + "]+", lambda m: "_{" + "".join(_SUBS[c] for c in m.group(0)) + "}", s)
    s = re.sub("[" + "".join(_SUPS) + "]+", lambda m: "^{" + "".join(_SUPS[c] for c in m.group(0)) + "}", s)
    s = re.sub(r"\bR(\d)\b", r"R_{\1}", s)
    s = re.sub(r"([A-Za-z0-9Ͱ-Ͽ)])\^\{?(-?[A-Za-z0-9]+)\}?", r"\1^{\2}", s)
    s = re.sub(r"([A-Za-zͰ-Ͽ])_(?!\{)([A-Za-z0-9]+)", r"\1_{\2}", s)
    for _ in range(4):  # nested fractions, innermost first
        new = re.sub(rf"({_ATOM})\s*/\s*({_ATOM})",
                     lambda m: r"\frac{" + _strip_parens(m.group(1)) + "}{" + _strip_parens(m.group(2)) + "}", s, count=1)
        if new == s:
            break
        s = new
    for a, b in _UNI.items():
        s = s.replace(a, b)
    return re.sub(r" {2,}", " ", s).strip()


def _upgrade_plain_math(s: str) -> str:
    """Every left-to-right stretch of a Hebrew sentence that is surely math (it has /, ^, an arrow, ≠, · or a row
    R1) goes into $...$ as LaTeX: the renderer then draws fractions stacked and indices small (hw4 0884, 7.12: the
    graded PDF showed "A^-1" and "1/(α-1)" as typed). A bracket of numbers only ("(1 0 0 | 3 -1)") stays as it is."""
    out, pos = [], 0
    for m in _ISLAND.finditer(s):
        isl = m.group(0)
        if not _SIGNAL.search(isl) or "|" in isl:
            continue
        out.append(s[pos:m.start()])
        out.append("$" + _island_to_latex(isl) + "$")
        pos = m.end()
    out.append(s[pos:])
    return "".join(out)


def normalize(note: str) -> str:
    """A note brought to the standard where it can be done without guessing; what cannot (a flat matrix, Hebrew in
    math) is left for the gate to report. Math stays LaTeX: the renderer (`mathrender`) draws it."""
    # one-line matrices in the text first: they become display blocks, which the loop below then leaves alone
    note = "".join(_flat_to_pmatrix(s, False)[0] if k == "text" else ("$$" + s + "$$" if k == "display" else "$" + s + "$")
                   for k, s in mathnotation.segments(note))
    out = []
    for kind, s in mathnotation.segments(note):
        if kind == "display":
            out.append("$$" + _fix_math(_flat_to_pmatrix(s, True)[0]) + "$$")
        elif kind == "inline":
            s, flat = _flat_to_pmatrix(s, True)
            out.append(("$$" if flat else "$") + _fix_math(s) + ("$$" if flat else "$"))
        else:
            lead, trail = s[:len(s) - len(s.lstrip())], s[len(s.rstrip()):]  # the space next to a $ stays
            s = lead + style(s) + trail if s.strip() else s
            # plain math the old rules wrote ("A^-1", "x_1", "1/(α-1)", "R1-R2→R1"): into $...$ as LaTeX
            s = _upgrade_plain_math(s)
            # a negative number standing alone in the sentence; inside an expression ("(1 0 | 3 -1)", "(-1/α)") it is
            # part of a left-to-right island already, and a $ there would cut it (hw4 0884, 7.12)
            parts = re.split(r"(\$[^$]*\$)", s)                     # what is already in $ stays as it is
            for i in range(0, len(parts), 2):
                for m in reversed(mathnotation.standalone_negatives(parts[i])):
                    p = parts[i]
                    parts[i] = p[:m.start()] + "$" + m.group(0).replace("−", "-") + "$" + p[m.end():]
            s = "".join(parts)
            out.append(s)
    s = "".join(out).strip()
    # a factor and its matrix stay one expression: "1/(ad−bc)·(d −b; −c a)" (hw5 0118, 7.12) drew the fraction in the
    # sentence and the matrix on a line of its own
    s = re.sub(r"(?<!\$)\$([^$]+)\$\s*(?:·|\\cdot)\s*\$\$([^$]+)\$\$", lambda m: "$$" + m.group(1) + r" \cdot " + m.group(2) + "$$", s)
    s = re.sub(r"\$\$([^$]+)\$\$\s*(?:·|\\cdot)\s*\$([^$]+)\$(?!\$)", lambda m: "$$" + m.group(1) + r" \cdot " + m.group(2) + "$$", s)
    return s
