"""החלק הפותח של הדוח ("מה למדנו") כ-HTML: מודל (`summary.build`) פנימה, מחרוזת אחת החוצה. מגיע לפני הדוח המפורט.

כל טענה או נתון בשורה נפרדת (פתיחה, בעיות, המלצות). המספרים בגרף ובטקסט מאותו שדה (`pct`, `count`), ולכן זהים.
`rich` ו-`histogram` מגיעים מ-`render.py` (נוסחאות בתוך טקסט עברי, וההתפלגות), כדי שלא יהיה ייבוא מעגלי.
"""
from __future__ import annotations

from html import escape

CSS = """
.sum { font-size: 9.6pt; line-height: 1.38; }
.sum h1 { font-size: 19pt; margin: 0 0 1.5mm; }
.sum h2 { font-size: 13pt; margin: 4.5mm 0 1.5mm; padding-bottom: 0.8mm; border-bottom: 0.3mm solid #c9d1de; break-after: avoid; }
.sum h3 { font-size: 11pt; margin: 3.5mm 0 1mm; break-after: avoid; }
.sum h3 b { color: #3b6ea8; font-weight: 600; }
.sum .sub { color: #667085; margin: 0 0 2.5mm; }
.sum .lead { background: #eef4fb; border-right: 1.2mm solid #3b6ea8; padding: 2mm 3.5mm; margin: 0 0 2mm; }
.sum .lead p { margin: 0 0 1mm; }
.sum .lead p:last-child { margin: 0; }
.sum p { margin: 0 0 1mm; }
.sum ul { margin: 0 0 1.5mm; padding: 0 5mm 0 0; }
.sum li { margin: 0 0 0.6mm; }
.sum .problem { break-inside: avoid; }
.sum .rec { background: #f1f6ee; border-right: 1.2mm solid #4c8a3f; padding: 1.5mm 3.5mm; margin: 1.5mm 0 2mm; }
.sum .rec b { display: block; color: #35682b; }
.sum .rec p { margin: 0; }
.sum .chart { margin: 1mm 0 2mm; }
.sum .crow { display: flex; align-items: center; gap: 2mm; margin: 0 0 0.7mm; }
.sum .clabel { flex: 0 0 62mm; }
.sum .cbar { flex: 1; direction: rtl; }
.sum .cbar i { display: inline-block; height: 3.4mm; background: #2b6cb0; vertical-align: middle; }
.sum .cbar span { margin-right: 1.5mm; font-size: 8.6pt; color: #3b4a5e; }
.sum .keep { break-inside: avoid; }
"""


def esc(text) -> str:
    return escape(str(text), quote=False)


def _lines(text: str, rich, tag: str = "p") -> str:
    """כל שורה בנפרד (טענה בשורה): טקסט שאדם כתב בכמה שורות נשאר בכמה שורות."""
    return "".join(f"<{tag}>{rich(x.strip())}</{tag}>" for x in str(text or "").splitlines() if x.strip())


def _num(v) -> str:
    if v is None:
        return "—"
    return str(int(v)) if float(v).is_integer() else str(round(float(v), 1))


def _chart(sm: dict, rich) -> str:
    if not sm["chart"]:
        return ""
    top = max(t["pct"] for t in sm["chart"]) or 1
    rows = "".join(
        f'<div class="crow"><div class="clabel">{rich(t["name"])}</div>'
        f'<div class="cbar"><i style="width:{max(1, 100 * t["pct"] / top * 0.82):.1f}%"></i><span>{t["pct"]}% ({t["count"]})</span></div></div>'
        for t in sm["chart"])
    return (f'<h2>תמונה כללית: כמה תלמידים עשו כל טעות</h2>'
            f'<p class="sub">אחוז מתוך {sm["graded"]:,} התלמידים שעשו את הטעות לפחות פעם אחת במטלה.<br>'
            f'תלמיד יכול לטעות בכמה דברים, ולכן האחוזים לא מסתכמים ל-100%. '
            f'האחוזים הם בקירוב, כי אותה טעות נרשמה בניסוחים שונים.</p><div class="chart">{rows}</div>')


def _problems(sm: dict, rich) -> str:
    if not sm["problems"]:
        return ""
    out = ['<h2>הבעיות המרכזיות, ומה אפשר לעשות בשיעור</h2>']
    for k, p in enumerate(sm["problems"], 1):
        items = []
        for t in p["themes"]:
            if len(p["themes"]) == 1 and not t["example"]:
                continue                                     # נושא יחיד בלי דוגמה: האחוז כבר בכותרת
            ex = f': {rich(t["example"])}' if t["example"] else ""
            items.append(f'<li><b>{t["pct"]}%</b> {rich(t["name"])}{ex}</li>')
        rec = (f'<div class="rec"><b>המלצה לשיעור:</b>{_lines(p["recommendation"], rich)}</div>' if p["recommendation"] else "")
        out.append(f'<section class="problem"><h3>{k}. {rich(p["title"])} <b>({p["pct"]}% מהתלמידים)</b></h3>'
                   f'{_lines(p["lead"], rich)}{f"<ul>{"".join(items)}</ul>" if items else ""}{rec}</section>')
    return "".join(out)


def _less(sm: dict, rich) -> str:
    if not sm["less"] and not sm["copying_pairs"]:
        return ""
    items = [f'<li><b>{t["pct"]}%</b> {rich(t["name"])}</li>' for t in sm["less"]]
    if sm["copying_pairs"]:
        n = sm["copying_pairs"]
        items.append(f'<li><b>העתקות:</b> בדיקת ההעתקות מצאה {"זוג חשוד אחד" if n == 1 else f"{n} זוגות חשודים"}.</li>')
    return f'<h2>טעויות נוספות, פחות נפוצות</h2><ul>{"".join(items)}</ul>'


def render(m: dict, rich, histogram) -> str:
    """ה-HTML של החלק הפותח, או מחרוזת ריקה כשאין (`m["summary"]` ריק)."""
    sm = m.get("summary")
    if not sm:
        return ""
    g, c = m["grade"], m["counts"]
    meta = " · ".join(x for x in (
        esc(m["course"]), f'{c["graded"]:,} הגשות', f'נתוני הבדיקה נכונים ל-{esc(m["data_date"])}' if m.get("data_date") else "",
        f'ממוצע {_num(g.get("mean"))}', f'חציון {_num(g.get("median"))}') if x)
    lead = _lines(sm["headline"], rich) + _lines(sm["intro"], rich)
    hist = histogram(g, m["max_grade"])
    return (f'<section class="sum"><h1>מה למדנו מבדיקת {rich(m["title"])}</h1><p class="sub">{meta}</p>'
            f'<div class=keep>{hist}</div>'
            f'{f"<div class=lead>{lead}</div>" if lead else ""}{_chart(sm, rich)}{_problems(sm, rich)}{_less(sm, rich)}'
            f'</section>')
