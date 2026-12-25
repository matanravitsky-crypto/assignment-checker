"""הניקוד של מחוון מיובא: מהטבלה שב-Rubric.md ומהניקוד שהתמלול החזיר, לשאלות של המטלה (משמש את `importing.py`).

נכנס: `[{label, points}]` כמו שהמחוון כותב ("8", "8א", "שאלה 8 סעיף א"), ותוויות המטלה. יוצא: שאלות וסעיפים (`merged`), מה מתאים
למה (`resolve`), ו-`rubric.json` קטן של הניקוד בלבד (`as_rubric`), שהמסירה (`deliver`) והעבודות לדוגמה (`samples`) קוראות כמו
מחוון שנבנה. מחוון של אדם כותב לרוב טבלה לפי שאלה ("8 | 15") ומפרט את הסעיפים בגוף ("8א (7 נק')"): שתי הצורות הן אותו ניקוד
כשהסכומים שווים, והמפורטת קובעת (יובא מחוון אמיתי של הצוות, 2026-12-25: כל שאלה בו הוצגה כטעות).
"""
from __future__ import annotations

import re

from . import deliver

_SECTION = re.compile(r"^(.*?\d+)\s*(?:סעיף\s+)?[(.\-]?\s*([א-ת])\s*[).'׳]?$")      # "8א", "8 א", "8(א)", "8.א", "שאלה 8 סעיף א"
_WORD = re.compile(r"^(?:שאלה|תרגיל)\s+(?=\S)")                                       # "שאלה 8" -> "8"


def split(label: str) -> tuple[str, str]:
    """(השאלה, אות הסעיף) של תווית; "" כשאין אות."""
    m = _SECTION.match(label.strip())
    return (m.group(1).strip(), m.group(2)) if m else (label.strip(), "")


def bare(n: str) -> str:
    return _WORD.sub("", n)


def _same(a, b) -> bool:
    return abs(float(a) - float(b)) < 1e-9


def _clean(x: float) -> int | float:
    return int(x) if float(x).is_integer() else float(x)


def questions(points: list[dict]) -> tuple[list[dict], list[str]]:
    """`[{label, points}]` לפי שאלה, בסדר שלה: `[{n, label, points, sections: [{letter, label, points}]}]` (`label` None כשהמחוון
    כתב רק את הסעיפים), ומה שסותר את עצמו: אותה תווית פעמיים, או שורה של שאלה שאינה סכום הסעיפים שלה."""
    out: dict[str, dict] = {}
    problems: list[str] = []
    for p in points:
        label = str(p.get("label") or "").strip()
        n, letter = split(label)
        q = out.setdefault(bare(n), {"n": n, "label": None, "points": None, "sections": []})
        if (letter and any(s["letter"] == letter for s in q["sections"])) or (not letter and q["label"] is not None):
            problems.append(f"{label or 'שורה בלי תווית'} מופיע פעמיים בטבלת הניקוד")
        elif letter:
            q["sections"].append({"letter": letter, "label": label, "points": p.get("points")})
        else:
            q["label"], q["points"] = label, p.get("points")
    for q in out.values():
        total = sum(float(s["points"]) for s in q["sections"])
        if q["label"] is None:
            q["points"] = _clean(total)
        elif q["sections"] and not _same(total, q["points"]):
            problems.append(f"{q['label']}: בשורה של השאלה {_clean(q['points'])} נק', וסכום הסעיפים שלה {_clean(total)}")
    return list(out.values()), problems


def merged(rows: list[dict], said: list[dict]) -> tuple[list[dict], list[str]]:
    """(השאלות של הטבלה `rows`, מה שסותר בהן). שאלה שהטבלה נותנת לה ניקוד אחד, והתמלול (`said`) מפרט את סעיפיה באותו סכום,
    מקבלת את הסעיפים. הטבלה קובעת: סעיפים שלא מסתכמים אליה לא נכנסים."""
    table, problems = questions(rows)
    spoken = {bare(q["n"]): q for q in questions(said)[0]}
    for q in table:
        other = spoken.get(bare(q["n"]))
        if other and other["sections"] and not q["sections"] and _same(other["points"], q["points"]):
            q["sections"] = other["sections"]
    return table, problems


def differ(rows: list[dict], said: list[dict]) -> list[str]:
    """השאלות שהתמלול והטבלה לא מסכימים עליהן, כל אחת כ-"8: 45 בתמלול, 50 בטבלה"."""
    a, b = ({bare(q["n"]): q for q in questions(x)[0]} for x in (said, rows))
    lines = []
    for n in [*b, *(n for n in a if n not in b)]:
        x, y = a.get(n), b.get(n)
        parts = [{s["letter"]: float(s["points"]) for s in q["sections"]} if q else {} for q in (x, y)]
        if x is None or y is None or not _same(x["points"], y["points"]):
            lines.append(f"{n}: {x['points'] if x else 'אין'} בתמלול, {y['points'] if y else 'אין'} בטבלה")
        elif all(parts) and parts[0] != parts[1]:
            lines.append(f"{n}: הסעיפים מחולקים אחרת בתמלול ובטבלה")
    return lines


def flat(qs: list[dict]) -> list[dict]:
    """בחזרה ל-`[{label, points}]`: שורה לסעיף, ולשאלה בלי סעיפים שורה אחת."""
    return [{"label": x["label"], "points": x["points"]} for q in qs for x in (q["sections"] or [q])]


def _entry(n: str, q: dict) -> dict:
    return {"n": n, "sections": [{"letter": s["letter"], "points": s["points"]} for s in q["sections"]]} if q["sections"] else {
        "n": n, "points": q["points"]}


def _found(q: dict, labels: list[str]) -> tuple[list[dict], list[dict]]:
    """(השורות של השאלה `[{label, points, mine: [תוויות המטלה]}]`, השאלות של `as_rubric`), לפי `deliver.label_matches` בלבד."""
    for n in dict.fromkeys((q["n"], bare(q["n"]))):
        entry = _entry(n, q)
        got = deliver.label_matches(entry, labels) if n else []
        if got and got[0]["section"] is None:
            mine = [m["label"] for m in got]                      # one match: the entry takes its full name, so its sections do too ("קבוצות 11" + "א")
            return [{"label": q["label"] or n, "points": q["points"], "mine": mine}], [_entry(mine[0], q) if len(mine) == 1 else entry]
        if got:
            return [{"label": s["label"], "points": s["points"], "mine": [m["label"] for m in got if m["section"] == j]}
                    for j, s in enumerate(q["sections"])], [entry]
        alone = [{"n": f"{n}{s['letter']}", "points": s["points"]} for s in q["sections"]]       # "8א" for "וקטורים 8א"
        mine = [[m["label"] for m in deliver.label_matches(e, labels)] for e in alone]
        if any(mine):
            return [{"label": s["label"], "points": s["points"], "mine": x} for s, x in zip(q["sections"], mine)], alone
    rows = [q] if q["label"] is not None or not q["sections"] else q["sections"]
    return [{"label": x["label"], "points": x["points"], "mine": []} for x in rows], [_entry(bare(q["n"]), q)]


def resolve(qs: list[dict], labels: list[str]) -> list[dict]:
    """לכל שאלה (או סעיף, כשהמטלה מוגדרת לפי סעיף) `{"label", "points", "match", "why"}`. `match` היא התווית היחידה של המטלה,
    או None והסיבה ב-`why`: אין התאמה, התאמה לכמה תוויות, או תווית שנתפסה כבר בידי שורה קודמת."""
    out: list[dict] = []
    taken: dict[str, str] = {}
    for q in qs:
        for row in _found(q, labels)[0]:
            label, mine, match, why = row["label"], row["mine"], None, ""
            if not label:
                why = "שורה בטבלת הניקוד בלי תווית"
            elif not mine:
                why = f"{label} במחוון לא מתאים לאף שאלה של המטלה ({', '.join(labels)})"
            elif len(mine) > 1:
                why = f"{label} במחוון מתאים ליותר משאלה אחת במטלה ({', '.join(mine)})"
            elif mine[0] in taken:
                why = f"{label} ו-{taken[mine[0]]} במחוון מתאימים לאותה שאלה ({mine[0]})"
            else:
                match = mine[0]
                taken[match] = label
            out.append({"label": label, "points": row["points"], "match": match, "why": why})
    return out


def as_rubric(qs: list[dict], labels: list[str]) -> dict:
    """הניקוד כמו ב-rubric.json (`{"questions": [{n, sections | points}]}`), בשמות שמתאימים לתוויות המטלה."""
    return {"questions": [e for q in qs for e in _found(q, labels)[1]]}
