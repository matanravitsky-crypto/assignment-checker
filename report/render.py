"""הדוח כ-HTML מוכן להדפסה ל-PDF (Chrome): מודל (`model.build`) פנימה, מחרוזת אחת החוצה. בלי קבצים ובלי Chrome.

עברית מימין לשמאל, מספר עמוד בתחתית כל עמוד (`@page`), שאלה חדשה בעמוד חדש (המעבר היחיד בין עמודים), וסעיפים רצופים באותו עמוד
עם קו הפרדה ורווח קטן; סעיף יכול להימשך לעמוד הבא (רק נוסח השאלה ושורה בטבלה לא נחתכים), בלי חצי עמוד ריק (אריאל, 2026-12-07). נוסחאות LaTeX (`$...$`) מצוירות
ב-KaTeX שנשמר בריפו (`assets/katex`), כך שאין צורך באינטרנט.

תוכן העניינים צריך מספרי עמודים, שידועים רק אחרי ההדפסה: לכל כותרת יש סימון בלתי נראה (`@@Q1@@`, `@@U1_2@@`)
ש-`pdf.py` מוצא ב-PDF, ואז מדפיס שוב עם המספרים (`pages`).
"""
from __future__ import annotations

import base64
import re
from functools import lru_cache
from html import escape
from pathlib import Path

from . import summary_render, tex
from .model import MISTAKE_MIN_PCT

ASSETS = Path(__file__).parent / "assets" / "katex"

CSS = """
@page { size: A4; margin: 14mm 15mm 17mm; @bottom-center { content: counter(page); font: 10pt "Segoe UI", Arial, sans-serif; color: #555; } }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; direction: rtl; font: 11pt/1.45 "Segoe UI", Arial, "Noto Sans Hebrew", sans-serif; color: #1c2430; }
h1 { font-size: 24pt; margin: 0 0 6mm; line-height: 1.2; }
h2 { font-size: 17pt; margin: 0 0 3mm; }
h3 { font-size: 13.5pt; margin: 0 0 2mm; }
h4 { font-size: 10.5pt; margin: 4mm 0 1.5mm; color: #3b4a5e; }
p { margin: 0 0 2mm; }
.mk { break-after: avoid; display: block; height: 0; overflow: visible; font-size: 1px; line-height: 1px; color: #fff; direction: ltr; unicode-bidi: isolate; }
.muted { color: #667085; }
.kicker { color: #3b6ea8; font-weight: 600; margin: 0 0 3mm; }
.meta { display: grid; grid-template-columns: repeat(2, 1fr); gap: 2mm 8mm; margin: 0 0 6mm; }
.meta dt { font-size: 9pt; color: #667085; }
.meta dd { margin: 0; font-weight: 600; }
.tiles { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3mm; margin: 0 0 5mm; }
.tile { border: 1px solid #d5dbe5; border-radius: 3mm; padding: 3mm; background: #f6f8fb; }
.tile span { display: block; font-size: 9pt; color: #667085; }
.tile b { display: block; font-size: 17pt; line-height: 1.2; }
.tile small { font-size: 9pt; color: #667085; }
.basis { background: #eef4fb; border-right: 1.2mm solid #3b6ea8; padding: 2.5mm 3.5mm; margin: 0 0 5mm; }
.hist { display: flex; align-items: flex-end; gap: 2mm; height: 46mm; margin: 2mm 0 1mm; direction: ltr; }
.hist div { flex: 1; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; height: 100%; }
.hist i { display: block; width: 100%; background: #3b6ea8; border-radius: 1mm 1mm 0 0; min-height: 0.4mm; }
.hist i.low { background: #d0554b; }
.hist b { font-size: 9pt; margin-bottom: 0.7mm; }
.hist-l { display: flex; gap: 2mm; direction: ltr; margin: 0 0 4mm; }
.hist-l span { flex: 1; text-align: center; font-size: 8pt; color: #667085; }
.toc a { color: inherit; text-decoration: none; }
.toc a:hover { text-decoration: underline; }
table { width: 100%; border-collapse: collapse; margin: 0 0 3mm; }
th, td { padding: 1.6mm 2.2mm; text-align: right; vertical-align: top; border-bottom: 1px solid #e2e7ef; }
th { font-size: 9pt; color: #667085; font-weight: 600; background: #f6f8fb; }
td.n, th.n { text-align: center; white-space: nowrap; }
tr.qrow td { font-weight: 700; background: #f1f5fa; }
tr.urow td:first-child { padding-right: 7mm; }
.bar { display: inline-block; width: 22mm; height: 2.6mm; background: #e8ecf2; border-radius: 1.3mm; vertical-align: middle; margin-left: 2mm; overflow: hidden; direction: ltr; }
.bar i { display: block; height: 100%; }
.toc { break-before: page; }
.question { break-before: page; }
.q-head { margin-bottom: 3mm; }
.q-succ { margin: 0 0 3mm; }
.unit { padding: 0 0 3mm; }
tr { break-inside: avoid; }   /* שורה בטבלה לא נחתכת, אבל הטבלה כולה יכולה להימשך לעמוד הבא (בלי חצי עמוד ריק) */
h3, h4 { break-after: avoid; }
.unit > h3 + .muted { break-after: avoid; }   /* כותרת הסעיף וניקוד שלו לא נשארים לבדם בתחתית עמוד */
.unit + .unit { border-top: 0.4mm solid #aab4c4; padding-top: 4mm; margin-top: 0; }
.box { border: 1px solid #d5dbe5; border-radius: 2mm; padding: 2.5mm 3.5mm; margin: 0 0 2.5mm; }
.box h4 { margin: 0 0 1mm; }
.box p { margin: 0; }
.small { font-size: 9pt; color: #667085; }
.boxed { display: inline-block; border: 1px solid #1c2430; padding: 0 1.2mm; margin: 0 0.6mm; }
.part { margin: 0 0 3mm; }
.part > h4 { margin: 2mm 0 1mm; }
.qtext { margin: 0 0 1.5mm; break-inside: avoid; }   /* נוסח השאלה נשאר שלם; פתרון המרצה יכול להימשך בין עמודים */
.sol { font-size: 10pt; }
.sol ul, .sol ol { margin: 1mm 0; padding-right: 5mm; }
.katex { font-size: 1.04em; direction: ltr; unicode-bidi: isolate; display: inline-block; white-space: nowrap; }   /* נוסחה לא נחתכת בירידת שורה */
.nb { display: inline-block; white-space: nowrap; }
.m { display: inline-block; white-space: nowrap; direction: ltr; unicode-bidi: isolate; }   /* נוסחה (עם המירכאות שסביבה) כיחידה אחת */
.katex-display { margin: 1.5mm 0; }
.cover.after-sum h1 { font-size: 18pt; margin: 0 0 2mm; }   /* עמוד הפירוט: כותרת ותוכן עניינים קומפקטיים, כדי שהתוכן לא יתפוס עמוד וחצי (אריאל, 2026-12-13) */
.cover.after-sum .kicker { margin: 0 0 1.5mm; font-size: 10pt; }
.cover.after-sum .meta { margin: 0 0 3mm; }
.cover.after-sum .meta dt { display: inline; margin-left: 2mm; }
.cover.after-sum .meta dd { display: inline; font-weight: 600; font-size: 10pt; }
.cover.after-sum .meta div { display: block; }
.toc h2 { font-size: 13pt; margin: 0 0 1mm; }
.toc .small { margin: 0 0 1.5mm; }
.toc table { font-size: 9.5pt; margin: 0 0 2mm; }
.toc th, .toc td { padding: 0.7mm 2mm; line-height: 1.3; }
.toc td { padding: 0; }
.toc td a { display: block; padding: 0.7mm 2mm; }   /* הקישור ממלא את התא: כל השורה לחיצה */
.toc .bar { width: 18mm; height: 2.2mm; }
.toc tr.urow td:first-child { padding-right: 0; }
.toc tr.urow td:first-child a { padding-right: 6mm; }
.after-sum { break-before: page; }
.after-sum + .toc { break-before: auto; }
"""
CSS += summary_render.CSS


def esc(text) -> str:
    return escape(str(text), quote=False)


@lru_cache(maxsize=1)
def katex_head() -> str:
    """KaTeX כולו בתוך ה-HTML: ה-CSS עם הגופנים כ-data URI (קובץ HTML בתיקיית temp לא תמיד טוען גופנים מקבצים), והסקריפטים."""
    css = (ASSETS / "katex.min.css").read_text(encoding="utf-8")

    def font(m: re.Match) -> str:
        data = (ASSETS / "fonts" / m.group(1)).read_bytes()
        return f'url(data:font/woff2;base64,{base64.b64encode(data).decode()}) format("woff2")'

    css = re.sub(r"url\(fonts/([^)]+\.woff2)\)\s*format\(\"woff2\"\)", font, css)
    css = re.sub(r",url\(fonts/[^)]+\)\s*format\(\"(?:woff|truetype)\"\)", "", css)
    js = (ASSETS / "katex.min.js").read_text(encoding="utf-8") + "\n" + (ASSETS / "auto-render.min.js").read_text(encoding="utf-8")
    init = ('document.addEventListener("DOMContentLoaded",function(){renderMathInElement(document.body,'
            '{delimiters:[{left:"$$",right:"$$",display:true},{left:"$",right:"$",display:false}],throwOnError:false});document.querySelectorAll(".katex-display").forEach(function(d){var k=d.firstElementChild,w=d.clientWidth;if(k&&w&&k.scrollWidth>w){k.style.zoom=(w/k.scrollWidth*0.98).toFixed(3);}});});')
    return f"<style>{css}</style><script>{js}</script><script>{init}</script>"


def _pct(v) -> str:
    return "—" if v is None else f"{v}%"


def _num(v) -> str:
    if v is None:
        return "—"
    return str(int(v)) if float(v).is_integer() else str(round(float(v), 1))


def _color(pct) -> str:
    """אדום מתחת ל-60, ירוק מ-90: כמו בלשונית הסטטיסטיקה באתר."""
    if pct is None:
        return "#c9d1de"
    if pct < 60:
        return "#d0554b"
    if pct >= 90:
        return "#3f9a5a"
    return "#e0a030"


def _bar(pct) -> str:
    return f'<span class="bar"><i style="width:{pct or 0}%;background:{_color(pct)}"></i></span>{_pct(pct)}'


def _page(pages: dict | None, key: str) -> str:
    return str((pages or {}).get(key, "00"))


def _histogram(grade: dict, max_grade) -> str:
    h = grade.get("histogram") or {}
    counts, bins = h.get("counts") or [], h.get("bins") or []
    if not counts:
        return ""
    most = max(counts) or 1
    bars = "".join(
        f'<div><b>{c or ""}</b><i class="{"low" if b["to"] <= 0.6 * (max_grade or 100) else ""}" style="height:{100 * c / most * 0.82:.1f}%"></i></div>'
        for c, b in zip(counts, bins))
    labels = "".join(
        f'<span>{_num(b["from"])}–{_num(b["to"] if i == len(bins) - 1 else (b["to"] - 1 if float(b["to"]).is_integer() else b["to"]))}</span>'
        for i, b in enumerate(bins))
    return f'<h4>התפלגות הציונים</h4><div class="hist" role="img" aria-label="התפלגות ציונים">{bars}</div><div class="hist-l">{labels}</div>'


def _cover(m: dict) -> str:
    c, g = m["counts"], m["grade"]
    tile = lambda label, value, sub="": f'<div class="tile"><span>{label}</span><b>{value}</b>{f"<small>{sub}</small>" if sub else ""}</div>'  # noqa: E731
    waiting = c["pending"] + c["needs_review"]
    basis = (f'<p class="basis">עוד {c["pending"]} לא נבדקו ו-{c["needs_review"]} ממתינות לבדיקה ידנית, והמספרים עלולים להשתנות כשיסתיימו.</p>'
             if waiting else "")   # רק כשהדוח חלקי: "הדוח מבוסס על ..." הוסר, זה כתוב בתיבת "נבדקו" (אריאל, 2-12-2026)
    summed = bool(m.get("summary"))   # עם חלק פותח: הכמויות, הממוצע, החציון וההתפלגות כבר שם (אריאל, 3-12-2026)
    return f"""<header class="cover{' after-sum' if summed else ''}">
<p class="kicker">דוח לסגל ההוראה{f" · {esc(m['course'])}" if m["course"] else ""}{f" · {esc(m['title'])}" if summed else ""}</p>
<h1>{"פירוט לפי שאלה וסעיף" if summed else esc(m["title"])}</h1>
<dl class="meta">
<div><dt>תאריך הפקת הדוח</dt><dd>{esc(m["today"])}</dd></div>
</dl>
{"" if summed else f'<div class="tiles">{tile("הוגשו", c["submitted"])}{tile("נבדקו", c["graded"], "הדוח מבוסס עליהן")}{"" if m.get("comments_only") else tile("ממוצע", _num(g.get("mean")), f"מתוך {_num(m["max_grade"])}") + tile("חציון", _num(g.get("median")))}</div>'}
{basis}
{"" if summed or m.get("comments_only") else _histogram(g, m["max_grade"])}
</header>"""


def _link(anchor: str, label: str) -> str:
    """קישור בתוכן העניינים אל הכותרת (מזהה `id` בגוף הדוח). Chrome שומר אותו כקישור פנימי ב-PDF."""
    return f'<a href="#{anchor}">{label}</a>'


def _toc(m: dict, pages: dict | None) -> str:
    """תוכן העניינים היחיד בדוח (עד 2026-12-17 היה גם אחד קצר לפניו). כל תא בשורה הוא קישור, ולכן אפשר ללחוץ בכל מקום בשורה."""
    bare = m.get("comments_only")   # "רק הערות, בלי ציון": בלי עמודת ניקוד

    def row(cls: str, anchor: str, name: str, points, pct, key: str) -> str:
        return (f'<tr class="{cls}"><td>{_link(anchor, esc(name))}</td>{"" if bare else f'<td class="n">{_link(anchor, _num(points))}</td>'}'
                f'<td>{_link(anchor, _bar(pct))}</td><td class="n">{_link(anchor, _page(pages, key))}</td></tr>')

    rows = []
    for qi, q in enumerate(m["questions"], 1):
        rows.append(row("qrow", f"q{qi}", q["name"], q["points"], q["success_pct"], f"Q{qi}"))
        rows += [row("urow", f"u{qi}_{ui}", u["title"], u["points"], u["success_pct"], f"U{qi}_{ui}") for ui, u in enumerate(q["units"], 1)]
    return ('<section class="toc"><h2>תוכן עניינים</h2>'
            '<p class="small">אפשר ללחוץ על כל שורה כדי לקפוץ לשאלה או לסעיף.</p>'   # מעל הטבלה (אריאל, 2-12-2026)
            f'<table><thead><tr><th>שאלה / סעיף</th>{"" if bare else '<th class="n">ניקוד</th>'}'
            f'<th>{"תקין" if bare else "אחוז הצלחה"}</th><th class="n">עמוד</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'
            + "</section>")


_FORMULA = re.compile(r'((?:[א-ת]-)?[("“]*)(\$[^$\n]+\$)([)"”]*[,.:;]*)')


_C = r"^\sא-ת\"“”'׳״.,;:!?…—\u200e\u200f"      # תווים של נוסחה שנכתבה בלי $...$: כל תו שאינו אות עברית, רווח או פיסוק של משפט (לא רשימה סגורה: סימן חדש, כמו ±, לא שובר שורה; אריאל, 2026-12-21)
_SYM = re.compile(r"[α-ωΑ-Ω∅∞∑∏√ℝℂℕℤℚ⊂⊃⊄⊆⊇⊈∈∉∪∩≠≤≥≈±∓]")      # סימן מתמטי שהופך רצף לנוסחה גם בלי אות לטינית (ℝ³, ∅, ⊄)
_RUN = re.compile(rf"((?:[א-ת]-)?)([{_C}]+(?:(?:\s*[,;]\s*|\s+)[{_C}]+)*)")
_RUN_END = re.compile(r"(?:\s+[\-−–]+)?[\s/,;(]*$")


def _auto_runs(text: str) -> tuple[str, list[tuple[str, str]]]:
    """נוסחה שהבודק כתב בלי `$...$` ("det A=0", "(det A)²>0", "+·+", "diag(−1,1)") בתוך משפט עברי: בלי בידוד היא מתהפכת ומתפזרת
    ("0<²(det A)", "+·+" הופך ל-"–·–" ו"+" בשני צדי המשפט). כל רצף כזה הופך ליחידה שמאלית (`.m`), בדיוק כמו נוסחה עם `$`.
    רק רצף שיש בו אות לטינית או ספרה ליד סימן (או סימנים בלבד, "+·+"); מספר לבד ("הכרעה 8") נשאר כמו שהוא (אריאל, 2026-12-13, הגשה 5)."""
    found: list[tuple[str, str]] = []

    def take(m: re.Match) -> str:
        head, run = m.group(1), m.group(2)
        lead = len(run) - len(run.lstrip(" /,;)"))
        run = _RUN_END.sub("", run[lead:]) if lead < len(run) else ""
        while run.startswith("(") and run.count("(") > run.count(")"):   # סוגר פותח שהסוגר שלו מחוץ לנוסחה נשאר בטקסט העברי, כדי ששני הסוגריים יפנו זה אל זה (אריאל, 2026-12-13)
            run = run[1:]
            lead += 1
        while run.endswith(")") and run.count(")") > run.count("("):   # סוגר שסוגר סוגר עברי שמחוץ לנוסחה נשאר בחוץ, כדי שיתהפך נכון
            run = run[:-1]
        if lead and head:   # "ל-" שלפני סימן שנחתך: לא צמוד לנוסחה
            return m.group(0)
        nxt = m.string[m.end():m.end() + 1]
        if run.endswith(("-", "–", "−")) and re.match("[א-ת]", nxt):   # "det-ים": המקף שייך לסיומת העברית ולא לנוסחה, ולכן "ים-det" ולא "det-ים" (אריאל, 2026-12-21)
            run = run[:-1].rstrip()
        stripped = m.group(2)[:lead] + run
        tail = m.group(2)[len(stripped):]
        arrow = re.match(r"([⇒⇔⇐])\s+(\S.*)$", run)
        if arrow and re.search(r"[א-ת]\s*$", m.string[:m.start() + lead]) and not head:   # "שונים ⇒ A=O": החץ לפני הנוסחה, אחרי מילה עברית, מחוץ לנוסחה. הקורא רואה מימין לשמאל, ולכן ⇒ הופך ל-⇐ (כמו בין שתי מילים עבריות)
            glyph = _FLIP.get(arrow.group(1), arrow.group(1))
            run = arrow.group(2)
            if run and re.search(r"[A-Za-z]", run):
                found.append((head, run))
                return f"{m.group(2)[:lead]}{glyph} \x00{len(found) - 1}\x00{tail}"
        if not run or not (re.search(r"[A-Za-z]", run) or _SYM.search(run) or (re.search(r"\d", run) and re.search(r"[^\d\s.,()]", run)) or re.fullmatch(r"[+\-−–·×]{3,}", run)):
            return m.group(0)
        found.append((head, run))
        return f"{m.group(2)[:lead]}\x00{len(found) - 1}\x00{tail}"

    return _RUN.sub(take, text), found


_DIRECTION = re.compile(r"(?<=כיוון) ([⇒⇐⇔]) (?=[א-ת\"“(])")        # "כיוון ⇒ עם מקרה": החץ מסמן איזה כיוון, בסוגריים
_IMPLIES = re.compile(r"(?<=[א-ת]) (⇒) (?=[א-ת])")   # "הפיכה ⇒ מתחלפת" בין מילים עבריות: הקורא מימין לשמאל, ולכן החץ מוחלף כדי שיצביע מהמילה הראשונה אל השנייה (אריאל, 2026-12-13)
_FLIP = {"⇒": "⇐"}   # רק ⇒: בניסוחים שבדקתי (הגשות 4-5) כל חץ בין שתי מילים עבריות הוא ⇒ עם ההנחה ראשונה; ⇐ כזה לא קיים, ולכן נשאר כמו שהוא


def _rich(text: str) -> str:
    """טקסט עברי עם נוסחאות (`$...$`, לפעמים בין מירכאות או סוגריים, לפעמים עם פסיק או נקודתיים אחריהן): הנוסחה עצמה היא יחידה
    שמאלית שאינה נחתכת (`.m`), ומה שצמוד אליה (מירכאות, סוגריים, "ל-", פסיק, נקודתיים) נשאר עברי ונשאר איתה באותה שורה (`.nb`),
    כך שהפסיק לא נתלש לתחילת השורה הבאה והמירכאות לא מתהפכות (אריאל, 2-12-2026). נוסחה בלי `$` מטופלת אותו דבר (`_auto_runs`)."""
    parts = re.split(r"(\$[^$\n]+\$)", str(text))
    runs: list[tuple[str, str]] = []
    plain = ""
    for i, seg in enumerate(parts):
        if i % 2:
            plain += seg
        else:
            t, found = _auto_runs(seg)
            plain += re.sub(r"\x00(\d+)\x00", lambda m: f"\x00{len(runs) + int(m.group(1))}\x00", t)
            runs += found
    def arrow(m: re.Match) -> str:   # "כיוון ⇒ עם מקרה" → "כיוון (⇒) עם מקרה": חץ לבד בין מילים נראה כמצביע על המילה שליד, בלי הקשר (אריאל, 2026-12-13)
        runs.append(("", f"({m.group(1)})"))
        return f" \x00{len(runs) - 1}\x00 "

    def implies(m: re.Match) -> str:   # הטקסט נשאר באותו סדר מילים; רק כיוון החץ מתהפך
        return f" {_FLIP[m.group(1)]} "
    plain = _IMPLIES.sub(implies, _DIRECTION.sub(arrow, plain))
    out = _FORMULA.sub(lambda m: f'<span class="nb">{m.group(1)}<span class="m">{m.group(2)}</span>{m.group(3)}</span>', esc(plain))
    return re.sub(r"\x00(\d+)\x00", lambda m: f'<span class="nb">{esc(runs[int(m.group(1))][0])}<span class="m">{esc(runs[int(m.group(1))][1])}</span></span>', out)


def _deducted(r: dict) -> str:
    """"1": מה שהמחוון מנכה על הטעות בכל עבודה שיש בה, בלי "לעבודה" ובלי הסכום של כל העבודות."""
    if not r["deduction"]:
        return "—"
    return _num(r["deduction"])   # בלי "בסך הכול": כמה נקודות אבדו בכל העבודות לא מעניין את הסגל (אריאל, 2-12-2026)


def _in_sections(r: dict) -> str:
    return " · ".join(f'{esc(s["letter"])} {_pct(s["pct"])}' for s in r.get("in_sections") or []) or "—"


def _mistakes(mk: dict, u: dict | None = None) -> str:
    """טבלת הטעויות של יחידה. ביחידה של כמה סעיפים הכותרת אומרת על אילו סעיפים הטבלה (כולם יחד),
    ועמודה נוספת אומרת באילו סעיפים כל טעות קרתה. כשאין טעות נפוצה כתוב במפורש שאין."""
    if mk.get("omit"):   # הצוות הסתיר את כל הטעויות של הסעיף (report/edits.py)
        return ""
    many = bool(u) and len(u["letters"]) > 1
    sections = f' ב{u["title"]}' if many else ""
    title = f"<h4>טעויות נפוצות{esc(sections)}</h4>"
    scope = ('<p class="small">הטבלה מאחדת את כל הסעיפים האלה: האחוז הוא מכלל העבודות בכל הסעיפים יחד, '
             'והעמודה "באילו סעיפים" אומרת היכן הטעות קרתה ובכמה אחוז מהעבודות של אותו סעיף.</p>' if many and mk["shown"] else "")
    if not mk["shown"]:
        what = "לא נמצאו טעויות בסעיפים האלה." if many else "לא נמצאו טעויות בסעיף הזה."
        if mk["has_other"]:
            what = f'אין טעות נפוצה: אף טעות לא חוזרת ביותר מ-{MISTAKE_MIN_PCT}% מהעבודות.'
        return f'<div class="mk-block">{title}<p class="muted">{what}</p></div>'
    head = ('<th>טעות</th><th class="n">אחוז העבודות</th>' + ('<th>באילו סעיפים</th>' if many else "")
            + ('<th class="n">נקודות שנוכו</th>' if mk["show_deduction"] else "")
            + ("<th>סוג</th>" if mk["show_type"] else ""))
    rows = "".join(
        f'<tr><td>{_rich(r["text"])}</td><td class="n">{_pct(r["pct"])}</td>' + (f'<td class="n">{_in_sections(r)}</td>' if many else "")
        + (f'<td class="n">{_deducted(r)}</td>' if mk["show_deduction"] else "")
        + (f'<td>{esc(r["type"]) or "—"}</td>' if mk["show_type"] else "") + "</tr>" for r in mk["shown"])
    # בלי הערות מתחת לטבלה ("טעויות נוספות ... לא מוצגות", "ניסוחים דומים אוחדו"): אריאל, 2-12-2026
    return f'<div class="mk-block">{title}{scope}<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def _final(answers: list[str]) -> str:
    """"תשובה סופית בלבד": מה שהמרצה הקיפה במסגרת בפתרון, בלי הדרך אליו."""
    lines = "".join("<p>" + tex.to_html("$" + a + "$") + "</p>" for a in answers)
    return f'<div class="box sol"><h4>תשובת המרצה</h4>{lines}</div>'


def _right_line(pct) -> str:
    """השורה מתחת לכותרת בקורס של "רק הערות, בלי ציון": בלי ניקוד ובלי ממוצע."""
    return f"תקין אצל {_pct(pct)} מהעבודות"


def _unit(u: dict, qi: int, ui: int, opts: dict) -> str:
    stats = _right_line(u["success_pct"]) if u["points"] is None else f'ניקוד {_num(u["points_each"])}{" לכל סעיף" if len(u["letters"]) > 1 else ""} · ממוצע {_num(u["mean"])} מתוך {_num(u["points"])} · הצלחה {_pct(u["success_pct"])}'
    parts = [f'<section class="unit" id="u{qi}_{ui}"><span class="mk">@@U{qi}_{ui}@@</span><h3>{esc(u["title"] if u["title"].startswith(u["qname"]) else f'{u["qname"]} · {u["title"]}')}</h3><p class="muted">{stats}</p>']
    many = len(u["letters"]) > 1
    for p in u["parts"]:   # מגיליון התרגילים של המרצה: נוסח ופתרון לכל סעיף
        body = []
        if opts["question_text"] and p["text"]:
            body.append(f'<p class="qtext">{tex.to_html(p["text"])}</p>')
        if opts["solution"] and p.get("final"):
            body.append(_final(p["final"]))
        elif opts["solution"] and p["solutions"]:
            body.append(f'<div class="box sol"><h4>פתרון המרצה</h4>{"<hr>".join(tex.to_html(x) for x in p["solutions"])}</div>')
        letter = f'<h4>סעיף {esc(p["letter"])}</h4>' if many else ""
        parts.append(f'<div class="part">{letter}{"".join(body)}</div>')
    if opts["solution"] and u.get("final"):
        parts.append(_final(u["final"]))
    elif opts["solution"] and u["solutions"]:
        parts.append(f'<div class="box sol"><h4>פתרון המרצה</h4>{"<hr>".join(tex.to_html(x) for x in u["solutions"])}</div>')
    if opts["question_text"] and u["text"]:   # בלי גיליון: הכותרת מהמחוון
        parts.append(f'<div class="box"><h4>השאלה</h4><p>{tex.to_html(u["text"])}</p></div>')
    if opts["solution"] and (u["answer"] or u["solution"]):
        sol = f'<p>$${u["solution"]}$$</p>' if u["solution"] else ""
        parts.append(f'<div class="box"><h4>פתרון המרצה</h4><p>{tex.to_html(u["answer"])}</p>{sol}</div>')
    if opts["mistakes"]:
        parts.append(_mistakes(u["mistakes"], u))
    parts.append("</section>")
    return "".join(parts)


def _question(q: dict, qi: int, opts: dict) -> str:
    sections = ""
    if len(q["sections"]) > 1:   # אחוזי ההצלחה לכל סעיף בשורה אחת (הניקוד והממוצע של כל סעיף בשורת הסעיף עצמו)
        sections = ('<p class="q-succ"><b>אחוזי הצלחה לפי סעיף:</b> '
                    + " · ".join(f'{esc(s["name"])} {_pct(s["success_pct"])}' for s in q["sections"]) + "</p>")
    stem = f'<div class="box"><h4>השאלה</h4><p>{tex.to_html(q["stem"])}</p></div>' if q.get("stem") else ""
    score = (_right_line(q["success_pct"]) if q["points"] is None
             else f'{_num(q["points"])} נקודות · ממוצע {_num(q["mean"])} · הצלחה כוללת {_pct(q["success_pct"])}')
    head = (f'<div class="q-head"><span class="mk">@@Q{qi}@@</span><h2>{esc(q["name"])}</h2>'
            f'<p class="muted">{score}</p>{sections}{stem}</div>')
    return f'<section class="question" id="q{qi}">{head}{"".join(_unit(u, qi, ui, opts) for ui, u in enumerate(q["units"], 1))}</section>'


def _short_dashes(html: str) -> str:
    """מקף ארוך (—) ובינוני (–) הופכים תמיד למקף קצר (אריאל, 2026-12-13): בדוח הם נראים רע, והמקף הקצר גם לא מסדר מחדש מספרים בשורה עברית.
    מינוס של נוסחה (−, U+2212) לא משתנה."""
    return html.replace("—", "-").replace("–", "-")


def render(model: dict, pages: dict | None = None, katex: bool = True) -> str:
    """ה-HTML של הדוח. pages: מספרי העמודים של הכותרות (מ-`pdf.find_pages`), או None להדפסה הראשונה."""
    opts = model["options"]
    body = []
    detail = opts.get("detail", True)
    body.append(summary_render.render(model, _rich, _histogram))
    if detail:   # בלי "detail": רק עמוד הפתיחה (אריאל, 3-12-2026)
        if opts["cover"]:
            body.append(_cover(model))
        if opts["toc"]:
            body.append(_toc(model, pages))
        body.extend(_question(q, qi, opts) for qi, q in enumerate(model["questions"], 1))
    head = f'<meta charset="utf-8"><title>{esc(model["title"])}</title><style>{CSS}</style>{katex_head() if katex else ""}<script>{summary_render.FIT_JS}{summary_render.FIT_FIRST_JS}</script>'
    return f'<!doctype html><html lang="he" dir="rtl"><head>{head}</head><body>{_short_dashes("".join(body))}</body></html>'
