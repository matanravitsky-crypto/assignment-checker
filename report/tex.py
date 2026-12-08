r"""גיליונות התרגילים של המרצה (קבצי `NN-*-sheet.tex` בתיקייה `For bot`): קריאה של השאלות והפתרונות, והפיכה ל-HTML.

המבנה בקבצים אחיד (נוצר אוטומטית מחומר הקורס): `\item[11.]` היא שאלה, `\item[(א)]` סעיף שלה, ו-`\begin{solution}`
הוא הפתרון המלא של מה שלפניו. `parse_sheet` מחזיר לכל שאלה את הנוסח, הפתרון והסעיפים (נוסח ופתרון לכל סעיף).
`to_html` מחזיר HTML עם הנוסחאות (`$...$`) מוכנות ל-KaTeX: פקודות הטקסט (`\\`, `\textbf`, רשימות, `\boxed`) הופכות
ל-HTML, ו-`\Set{x | ...}` לקבוצה עם `\mid`. שרטוטים (tikz) לא מוצגים.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html import escape

_SOL = re.compile(r"\\begin\{solution\}(.*?)\\end\{solution\}", re.S)
_TOKEN = re.compile(r"\\begin\{enumerate\}|\\end\{enumerate\}|\\item\[([^\]]*)\]")
_PH = "\x00SOL{}\x00"
_PH_RE = re.compile(r"\x00SOL(\d+)\x00")
_COMMENT = re.compile(r"(?<!\\)%.*$", re.M)
_HEADING = re.compile(r"\\(?:sub)*section\*?\{[^{}]*\}|\\begin\{center\}|\\end\{center\}|\\noindent")


@dataclass
class _Node:
    label: str
    start: int
    end: int = -1
    stem_end: int | None = None
    after: int | None = None
    children: list = field(default_factory=list)


def _label(raw: str) -> str:
    return re.sub(r"[().\s]", "", raw)


def parse_sheet(tex: str) -> dict[int, dict]:
    """`{מספר שאלה: {"text", "solutions": [..], "parts": {אות: {"text", "solutions": [..]}}}}`. הפתרונות הם LaTeX גולמי."""
    sols: list[str] = []

    def stash(m: re.Match) -> str:
        sols.append(m.group(1).strip())
        return _PH.format(len(sols) - 1)

    body = _SOL.sub(stash, _COMMENT.sub("", tex))
    levels: list[list[_Node]] = [[]]
    cur: list[_Node | None] = [None]
    top: list[_Node] = []
    for tk in _TOKEN.finditer(body):
        s = tk.group(0)
        if s.startswith("\\begin"):
            parent = cur[-1]
            if parent is not None and parent.stem_end is None:
                parent.stem_end = tk.start()
            levels.append([])
            cur.append(None)
        elif s.startswith("\\end"):
            if cur[-1] is not None:
                cur[-1].end = tk.start()
            kids = levels.pop()
            cur.pop()
            if cur[-1] is not None:   # גיליון מקונן: הסעיפים של הפריט שמעליו
                cur[-1].children, cur[-1].after = kids, tk.end()
            elif len(levels) == 1:    # הרשימה החיצונית: השאלות
                top.extend(kids)
        else:
            if cur[-1] is not None:
                cur[-1].end = tk.start()
            node = _Node(_label(tk.group(1)), tk.end())
            levels[-1].append(node)
            cur[-1] = node

    def region(a: int, b: int) -> tuple[str, list[str]]:
        seg = body[a:b]
        found = [sols[int(i)] for i in _PH_RE.findall(seg)]
        return _HEADING.sub("", _PH_RE.sub("", seg)).strip(), found

    out: dict[int, dict] = {}
    for q in top:
        if not q.label.isdigit() or q.end < 0:
            continue
        text, found = region(q.start, q.stem_end if q.stem_end is not None else q.end)
        if q.after is not None:
            found += region(q.after, q.end)[1]
        parts = {}
        for c in q.children:
            if not c.label or c.end < 0:
                continue
            ptext, psol = region(c.start, c.stem_end if c.stem_end is not None else c.end)
            if c.after is not None:
                psol += region(c.after, c.end)[1]
            parts[c.label] = {"text": ptext, "solutions": psol}
        out[int(q.label)] = {"text": text, "solutions": found, "parts": parts}
    return out


def sheet_title(tex: str) -> tuple[int, str] | None:
    """(מספר הגיליון, השם שלו) מהשורה בראש הקובץ: "גיליון תרגילים 01: קבוצות, עם פתרונות מלאים"."""
    m = re.search(r"גיליון תרגילים\s+(\d+):\s*(.*?)(?:,\s*עם פתרונות|\s*\(\d+ שאלות\)|$)", tex[:2000], re.M)
    return (int(m.group(1)), m.group(2).strip()) if m else None


# ---------- מ-LaTeX ל-HTML ----------
def _match_brace(s: str, i: int) -> int:
    """האינדקס של הסוגר שסוגר את זה שנפתח ב-s[i] == "{"; -1 כשלא נסגר."""
    depth = 0
    for j in range(i, len(s)):
        depth += (s[j] == "{") - (s[j] == "}")
        if depth == 0:
            return j
    return -1


def expand_set(math: str) -> str:
    r"""`\Set{x | x>0}` -> `\left\{ x \mid x>0 \right\}` (ה-`|` ברמה העליונה של הסוגריים בלבד)."""
    while True:
        i = math.find("\\Set{")
        if i < 0:
            return math
        j = _match_brace(math, i + 4)
        if j < 0:
            return math.replace("\\Set", "", 1)
        inner, depth, buf = expand_set(math[i + 5:j]), 0, []
        for ch in inner:
            depth += (ch == "{") - (ch == "}")
            buf.append("\\mid " if ch == "|" and depth == 0 else ch)
        body = re.sub(r"\\mid\s+", r"\\mid ", "".join(buf).strip())
        math = f"{math[:i]}\\left\\{{ {body} \\right\\}}{math[j + 1:]}"


def _hebrew_text(label: str) -> str:
    r"""עברית בתוך תווית של חץ ("דירוג") צריכה `\text{}`, אחרת KaTeX מציג אותה כמשתנים."""
    if "\\text" in label:
        return label
    return re.sub(r"[֐-׿](?:[֐-׿ \"'-]*[֐-׿])?", lambda m: "\\text{" + m.group(0) + "}", label)


def expand_gauss(math: str) -> str:
    r"""פקודות הגיליונות ש-KaTeX לא מכיר: `\grstep[מתחת]{מעל}` (חץ פש"א עם הפעולה) -> `\xrightarrow[מתחת]{מעל}`,
    `\grstepi{a}{b}` (פעולה ושלילתה) -> `\xrightleftharpoons[b]{a}`, `\framebox{x}` -> `\fbox{x}`."""
    math = math.replace("\\framebox", "\\fbox")
    while True:
        i = math.find("\\grstep")
        if i < 0:
            return math
        inv = math.startswith("\\grstepi", i)
        j = i + (8 if inv else 7)
        args: list[str] = []
        opt = ""
        if not inv and j < len(math) and math[j] == "[":
            k = math.find("]", j)
            if k < 0:
                return math.replace("\\grstep", "\\xrightarrow", 1)
            opt, j = _hebrew_text(math[j + 1:k]), k + 1
        for _ in range(2 if inv else 1):
            while j < len(math) and math[j] == " ":
                j += 1
            if j >= len(math) or math[j] != "{":
                args.append("")
                continue
            e = _match_brace(math, j)
            if e < 0:
                break
            args.append(math[j + 1:e])
            j = e + 1
        if inv:
            a, b = (args + ["", ""])[:2]
            new = f"\\xrightleftharpoons[{b}]{{{a}}}"
        else:
            top = _hebrew_text((args or [""])[0])
            new = f"\\xrightarrow[{opt}]{{{top}}}" if opt else f"\\xrightarrow{{{top}}}"
        math = math[:i] + new + math[j:]


_MATH = re.compile(r"(\$\$.*?\$\$|\$.*?\$|(?<!\\)\\\[.*?\\\]|(?<!\\)\\\(.*?\\\)|\\begin\{(?:align|equation|gather|cases)\*?\}.*?\\end\{(?:align|equation|gather|cases)\*?\})", re.S)
_BOXED = re.compile(r"\\boxed\{\\text\{(\$[^$]*\$)\}\}")
_ENV = re.compile(r"^\\begin\{(align|equation|gather|cases)(\*?)\}(.*)\\end\{\1\*?\}$", re.S)
_TIKZ = re.compile(r"\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}", re.S)


def _math(seg: str) -> str:
    env = _ENV.match(seg)
    if env:
        kind, inner = env.group(1), env.group(3)
        if kind == "equation":
            seg = f"$${inner}$$"
        elif kind == "cases":
            seg = f"$$\\begin{{cases}}{inner}\\end{{cases}}$$"
        else:
            seg = f"$$\\begin{{aligned}}{inner}\\end{{aligned}}$$"
    elif seg.startswith("\\["):
        seg = f"$${seg[2:-2]}$$"
    elif seg.startswith("\\("):
        seg = f"${seg[2:-2]}$"
    return escape(expand_gauss(expand_set(seg)), quote=False)


def _text(seg: str) -> str:
    seg = escape(seg, quote=False)
    seg = re.sub(r"\\\\\*?(?:\[[^\]]*\])?", "<br>", seg)   # ירידת שורה, גם "\\*[4pt]"; "\\[4pt]" אינו פתיחת נוסחה (ראו _MATH)
    for cmd, tag in (("textbf", "b"), ("emph", "i"), ("textit", "i"), ("underline", "u")):
        seg = re.sub(rf"\\{cmd}\{{([^{{}}]*)\}}", rf"<{tag}>\1</{tag}>", seg)
    seg = re.sub(r"\\begin\{itemize\}(?:\[[^\]]*\])?", "<ul>", seg)   # גם "[nosep]", "[leftmargin=*]": אפשרויות של הרשימה, לא טקסט
    seg = re.sub(r"\\end\{itemize\}", "</ul>", seg)
    seg = re.sub(r"\\begin\{enumerate\}(?:\[[^\]]*\])?", "<ol>", seg)
    seg = re.sub(r"\\end\{enumerate\}", "</ol>", seg)
    seg = re.sub(r"\\item(?:\[[^\]]*\])?", "<li>", seg)
    seg = re.sub(r"\\begin\{(?:minipage|multicols|tabular|adjustbox|parbox)\*?\}(?:\[[^\]]*\])?(?:\{[^{}]*\})?", "", seg)   # סביבת פריסה: בלי השם ובלי הארגומנט
    seg = re.sub(r"\\(?:begin|end)\{[A-Za-z]+\*?\}", "", seg)   # שאר הסביבות שלא מוכרות: בלי המילה האנגלית ("minipage")
    seg = re.sub(r"\\(?:qquad|quad|hspace\*?\{[^{}]*\}|,|;|:|!| )", " ", seg)
    seg = seg.replace("~", "&nbsp;").replace("\\%", "%").replace("\\&", "&amp;").replace("\\_", "_")
    seg = re.sub(r"\\(?:noindent|medskip|bigskip|smallskip|par)\b", "", seg)
    seg = re.sub(r"\\[A-Za-z]+\*?", "", seg)  # פקודת טקסט שלא מוכרת: לא מציגים קוד גולמי
    return seg.replace("{", "").replace("}", "")


def final_answers(solutions: list[str]) -> list[str]:
    """התשובה הסופית של פתרון: מה שבתוך `\\boxed{...}` בנוסחה, לפי הסדר. ריק כשאין תשובה מסומנת, וגם כשיש מסגרת של טקסט
    (`\\boxed{\\text{$A\\subseteq B$}}`, סימון של שלב בהוכחה ולא תשובה): אז מציגים את הפתרון המלא."""
    found: list[str] = []
    for src in solutions:
        src = _COMMENT.sub("", src or "")
        i = src.find("\\boxed{")
        while i >= 0:
            j, depth = i + len("\\boxed{"), 1
            while j < len(src) and depth:
                depth += (src[j] == "{") - (src[j] == "}")
                j += 1
            inner = src[i + len("\\boxed{"):j - 1].strip()
            if depth or not inner or inner.startswith("\\text"):
                return []
            found.append(inner)
            i = src.find("\\boxed{", j)
    return found


# פקודות של עימוד בגיליונות שאין להן מקום ב-HTML, ושבלי הניקוי הזה שוברות את החלוקה לטקסט ולנוסחאות:
# "\\[4pt]" (שורה חדשה עם רווח) נקרא כפתיחה של "\[...\]", ו-"\framebox{$1$}" (איבר מוביל) שם "$" בתוך נוסחה
_BREAK = re.compile(r"\\\\\*?(?:\[\s*-?[\d.]+\s*(?:pt|em|ex|mm|cm|in)\s*\])?")
_FRAMED = re.compile(r"\\(?:framebox|fbox)\{\$([^$]*)\$\}")
_LAYOUT = re.compile(r"\\setlength\{[^{}]*\}\{[^{}]*\}|\\begin\{minipage\}(?:\[[^\]]*\])*\{[^{}]*\}|\\end\{minipage\}"
                     r"|\\begin\{multicols\*?\}\{[^{}]*\}|\\end\{multicols\*?\}")


def to_html(src: str) -> str:
    """טקסט LaTeX של גיליון (עברית עם נוסחאות) -> HTML. הנוסחאות נשארות ב-`$...$` ל-KaTeX."""
    src = _TIKZ.sub("", _COMMENT.sub("", src or ""))
    src = _LAYOUT.sub("", _FRAMED.sub(r"\\boxed{\1}", _BREAK.sub(r"\\\\", src)))
    src = _BOXED.sub(lambda m: f"\x01{m.group(1)}\x02", src)
    out = []
    for i, seg in enumerate(_MATH.split(src)):
        out.append(_math(seg) if i % 2 else _text(seg))
    html = "".join(out).replace("\x01", '<span class="boxed">').replace("\x02", "</span>")
    return html.strip()
