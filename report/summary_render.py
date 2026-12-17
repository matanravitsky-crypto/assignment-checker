"""החלק הפותח של הדוח ("מה למדנו") כ-HTML: מודל (`summary.build`) פנימה, מחרוזת אחת החוצה. מגיע לפני הדוח המפורט.

כל טענה או נתון בשורה נפרדת (פתיחה, בעיות, המלצות). המספרים בגרף ובטקסט מאותו שדה (`pct`, `count`), ולכן זהים.
`rich` ו-`histogram` מגיעים מ-`render.py` (נוסחאות בתוך טקסט עברי, וההתפלגות), כדי שלא יהיה ייבוא מעגלי.
"""
from __future__ import annotations

import re
from html import escape

CSS = """
.sum .nowrap { white-space: nowrap; }
.sum .where { direction: rtl; unicode-bidi: isolate; white-space: nowrap; color: #3b6ea8; }
.sum .where .ref { direction: rtl; unicode-bidi: isolate; }
.sum .where a { color: inherit; text-decoration: underline; text-decoration-thickness: 0.2mm; text-underline-offset: 0.7mm; }   /* קו קטן ומרוחק מתחת: אומר שאפשר ללחוץ */
.sum { font-size: 9.6pt; line-height: 1.38; }
.sum h1 { font-size: 17.5pt; margin: 0 0 1.5mm; }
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
.sum .clabel { flex: 0 0 74mm; }
.sum .cbar { flex: 1; direction: rtl; }
.sum .cbar i { display: inline-block; height: 3.4mm; background: #2b6cb0; vertical-align: middle; }
.sum .cbar span { margin-right: 1.5mm; font-size: 8.6pt; color: #3b4a5e; }
.sum .keep { break-inside: avoid; }
.sum .chart { break-inside: avoid; }
/* עמוד הגרפים (תוכן עניינים, התפלגות, תמונה כללית), אחרי הבעיות המרכזיות: תמיד שלם בעמוד אחד: `--k` מקטין את הגרפים והשורות עד שהכול נכנס (`FIT_JS`) */
.sum .p1 { --k: 1; }
.sum .own-page { break-before: page; }
.sum .p1 .hist { height: calc(46mm * var(--k)); }
.sum .p1 .mini-toc ol { font-size: calc(9.6pt * var(--k)); }
.sum .p1 .mini-toc li.u { font-size: calc(9pt * var(--k)); }
.sum .p1 .crow { font-size: calc(9.6pt * var(--k)); margin-bottom: calc(0.7mm * var(--k)); }
.sum .p1 .cbar i { height: calc(3.4mm * var(--k)); }
.sum .p1 .cbar span { font-size: calc(8.6pt * var(--k)); }
"""

# מודד עותק של עמוד הגרפים ברוחב הדף (180 מ"מ; ההדפסה עצמה בגודל אחר מחלון הדפדפן) ומקטין את `--k` עד שהוא נכנס בגובה הדף.
FIT_JS = """document.addEventListener("DOMContentLoaded",function(){var el=document.querySelector(".p1");if(!el)return;
var go=function(){var H=258/25.4*96,w=document.createElement("div"),c=el.cloneNode(true),k=1;w.className="sum";
w.style.cssText="position:absolute;left:-99999px;top:0;width:180mm;visibility:hidden";w.appendChild(c);document.body.appendChild(w);
while(k>0.42&&c.getBoundingClientRect().height>H){k=Math.round((k-0.04)*100)/100;c.style.setProperty("--k",k);}
el.style.setProperty("--k",k);document.body.removeChild(w);};
(document.fonts&&document.fonts.ready?document.fonts.ready:Promise.resolve()).then(go);});"""

# הבעיות המרכזיות בשני עמודים: כשהן גולשות מעט (שורה בודדת בעמוד כמעט ריק), החלק מוקטן עד 88%. נכנס כבר, או ארוך מדי: בלי שינוי.
# `pages` סופר עמודים כמו ההדפסה: בעיה לא נחתכת, וכותרת נשארת עם מה שאחריה.
FIT_FIRST_JS = """document.addEventListener("DOMContentLoaded",function(){var el=document.querySelector(".sum .first");if(!el)return;
var go=function(){var H=264/25.4*96,w=document.createElement("div"),s=el.parentNode.cloneNode(true),c=s.querySelector(".first"),k=1;
w.style.cssText="position:absolute;left:-99999px;top:0;width:180mm;visibility:hidden";s.removeChild(s.querySelector(".p1"));w.appendChild(s);document.body.appendChild(w);
var pages=function(){var n=1,start=s.getBoundingClientRect().top,head=null;c.querySelectorAll("h2,.problem,:scope>ul>li").forEach(function(b){
var r=b.getBoundingClientRect(),top=head===null?r.top:head;if(b.tagName==="H2"){head=r.top;return;}head=null;if(r.bottom-start>H){n++;start=top;}});return n;};
while(k>0.88&&pages()>2){k=Math.round((k-0.01)*100)/100;c.style.zoom=k;}
if(k<1&&pages()<=2)el.style.zoom=k;document.body.removeChild(w);};
(document.fonts&&document.fonts.ready?document.fonts.ready:Promise.resolve()).then(go);});"""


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
    return (f'<h2>תמונה כללית: כמה סטודנטים עשו כל טעות</h2>'   # שורה אחת, "סטודנטים" (אריאל, 2026-12-09)
            f'<p class="sub nowrap">אחוז מתוך {sm["graded"]:,} הסטודנטים, בקירוב. סטודנט יכול לטעות בכמה דברים, ולכן הסכום גדול מ-100%.</p>'
            f'<div class="chart">{rows}</div>')


def _places(m: dict) -> dict[str, tuple[str, str | None]]:
    """תווית סעיף ("2א") → (איך נכתב: "2א", הקישור אל הסעיף בדוח המפורט או None כשאין דוח מפורט). המזהים זהים לאלה ש-`render.py` נותן
    לכותרות (`u{שאלה}_{יחידה}`, לפי הסדר במודל). סעיף שמוצג יחד עם סעיפים אחרים ביחידה אחת מקשר אל היחידה."""
    out: dict[str, tuple[str, str | None]] = {}
    detail = m.get("options", {}).get("detail", True)
    for qi, q in enumerate(m.get("questions") or [], 1):
        for ui, u in enumerate(q["units"], 1):
            for label, letter in zip(u.get("labels") or [], u["letters"]):
                out[label] = (label, f"u{qi}_{ui}" if detail else None)   # "4ד": מספר השאלה ואחריו הסעיף, בלי נקודה (אריאל, 2026-12-09)
    return out


def _where(t: dict, places: dict) -> str:
    """`[4א, 4ג]` ליד הערה: בסדר הסעיפים, כל סעיף קישור אל מקומו בדוח המפורט, עם קו קטן מתחתיו. מימין לשמאל, מספר השאלה ואחריו הסעיף;
    כל סעיף יחידה משלו (`.ref`) כדי שהמספר והאות לא יתערבבו עם הפסיק."""
    parts = []
    for w in t.get("where") or []:
        label = w["label"]
        text, anchor = places.get(label) or (label, None)
        ref = f'<a href="#{anchor}">{esc(text)}</a>' if anchor else esc(text)
        parts.append(f'<span class="ref">{ref}</span>')   
    return f' <span class="where">[{", ".join(parts)}]</span>' if parts else ""


def _problems(sm: dict, rich, places: dict) -> str:
    if not sm["problems"]:
        return ""
    out = ['<h2>בעיות מרכזיות והמלצות להרצאות/תרגולים</h2>']
    for k, p in enumerate(sm["problems"], 1):
        items = []
        for t in p["themes"]:
            if len(p["themes"]) == 1 and not t["example"]:
                if t.get("where"):                           # נושא יחיד בלי דוגמה: האחוז כבר בכותרת, ונשארת רק שורת הסעיפים
                    items.append(f'<li>הופיעה בעיקר ב{_where(t, places)}</li>')
                continue
            ex = f': {rich(t["example"])}' if t["example"] else ""
            items.append(f'<li><b>{t["pct"]}%</b> {rich(t["name"])}{ex}{_where(t, places)}</li>')
        rec = (f'<div class="rec"><b>המלצה לשיעור:</b>{_lines(p["recommendation"], rich)}</div>' if p["recommendation"] else "")
        out.append(f'<section class="problem"><h3>{k}. {rich(p["title"])} <b>({p["pct"]}% מהסטודנטים)</b></h3>'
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


def render(m: dict, rich, histogram, mini_toc: str = "") -> str:
    """ה-HTML של החלק הפותח, או מחרוזת ריקה כשאין (`m["summary"]` ריק)."""
    sm = m.get("summary")
    if not sm:
        return ""
    g, c = m["grade"], m["counts"]
    meta = " · ".join(x for x in (   # בלי שם הקורס: הוא בכותרת (אריאל, 2026-12-09)
        f'{c["graded"]:,} הגשות', f'הבדיקה עודכנה לאחרונה ב-{esc(m["data_date"])}' if m.get("data_date") else "",
        f'ממוצע {_num(g.get("mean"))}', f'חציון {_num(g.get("median"))}') if x)
    lead = _lines(sm["headline"], rich) + _lines(sm["intro"], rich)
    hist = histogram(g, m["max_grade"])
    number = re.sub(r"^הגשה\s+(\d+)", lambda k: f"הגשה מספר {k.group(1)}", m["title"])
    title = " - ".join(x for x in (esc(m["course"]), rich(number)) if x)   # "אלגברה לינארית להנדסה - הגשה מספר 4 - שם המטלה"
    first = _problems(sm, rich, _places(m)) + _less(sm, rich)   # הבעיות המרכזיות נקראות ראשונות, ועמוד הגרפים אחריהן (2026-12-17)
    return (f'<section class="sum"><h1>{title}</h1><p class="sub">{meta}</p>{f"<div class=first>{first}</div>" if first else ""}'
            f'<div class="p1{" own-page" if first else ""}">{mini_toc}<div class=keep>{hist}</div>'
            f'{f"<div class=lead>{lead}</div>" if lead else ""}{_chart(sm, rich)}</div>'
            f'</section>')
