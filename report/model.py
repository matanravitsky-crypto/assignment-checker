"""מודל הדוח המקצועי: מה נכנס אליו ובאיזה סדר, בלי HTML ובלי קבצים (הכול מילונים).

מקבל את הסטטיסטיקה של המטלה (`stats.read`: מספרים בלבד, בלי שום פרט מזהה של סטודנט) ואת בלוקי המחוון
(`sources.blocks`), ומחזיר מילון אחד שהתבנית (`render.py`) מציירת. היחידה היא הסעיף. שאלה היא מסגרת וסיכום.
סעיפים זהים שהמחוון כותב בבלוק אחד ("א, ב, ד, ה") מוצגים יחד, עם תשובה אחת.

הכללים (נקבעו עם הצוות המקצועי, 2026-11-27):
- טעות נפוצה מוצגת כשורה רק אם היא ב-2% לפחות מהעבודות ובשתי עבודות לפחות. השאר: שורה אחת "טעויות נוספות".
- המלצה לסעיף רק כשטעות שמורידה נקודות (לא "הערה בלבד") היא ב-20% לפחות מהעבודות שלו; עמוד ההמלצות מאחד טעויות זהות מכמה סעיפים.
- ניסוחים דומים של אותה טעות (Claude מנסח לפעמים בעצמו) מאוחדים לפי דמיון, בלי Claude ובלי טוקנים.
- בלי מספרי הגשה ובלי כמויות של עבודות לכל סעיף: הכמויות רק בעמוד הראשון.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from difflib import SequenceMatcher

from . import tex

MISTAKE_MIN_PCT = 2          # פחות מזה (או פחות משתי עבודות): "טעויות נוספות"
MISTAKE_MIN_COUNT = 2
RECOMMEND_PCT = 10           # טעות שמורידה נקודות בכל כך הרבה מהעבודות של סעיף מקבלת המלצה (הוחלט 2026-11-29)
NOTATION_PCT = 20            # הערת סימון שלא מורידה נקודות ("הערה בלבד") בכל כך הרבה מהעבודות: "הערות סימון חוזרות"
SIMILAR = 0.88               # דמיון בין ניסוחים שנחשב אותה טעות

DEFAULT_OPTIONS = {"cover": True, "toc": True, "question_text": True, "solution": True, "solution_mode": "full", "mistakes": True,
                   "recommendations": True, "units": None}   # units: מזהי הסעיפים (view), None = כולם
_LABEL = re.compile(r"^(.*?\d+)\s*([א-ת])$")


class NothingToReport(Exception):
    """אין עבודות שנבדקו: אין על מה להפיק דוח."""


def _pct(part: float, whole: float) -> int | None:
    return min(100, int(100 * part / whole + 0.5)) if whole else None


def _norm(text: str) -> str:
    return re.sub(r"[\s\"'`.,:;!?()\[\]{}]+", " ", text).strip()


def _similar(a: str, b: str) -> bool:
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio() >= SIMILAR


def _close(a: str, b: str) -> bool:
    """אותה טעות בעמוד ההמלצות: דמיון גבוה, או שנוסח אחד מוכל בשני ("לא הראה ש..." מול "לא הראה ש... (הן באמת לא)").
    רק שם, ברשימה קצרה: בטבלאות הטעויות הסף קפדני יותר, כדי לא לאחד טעויות שונות."""
    x, y = _norm(a), _norm(b)
    return SequenceMatcher(None, x, y).ratio() >= 0.75 or (min(len(x), len(y)) >= 12 and (x in y or y in x))


def group_units(per_question: list[dict], blocks: list[dict]) -> list[dict]:
    """השאלות והסעיפים של המטלה, בסדר המחוון: `[{"name", "units": [{"id", "labels", "title", "block", "qs"}]}]`.
    רק מה שבסטטיסטיקה (כלומר מה שהיה להגשה). בלי בלוק במחוון, הסעיף עומד לבדו ובלי תשובה."""
    by_label = {lb: b for b in blocks for lb in b["labels"]}
    questions: dict[str, dict] = {}
    seen: dict[tuple, dict] = {}
    for q in per_question:
        label = str(q.get("label") or "")
        b = by_label.get(label)
        if b:
            qname, key = b["question"], (b["question"], tuple(b["labels"]))
        else:
            m = _LABEL.match(label)
            qname, key = (m.group(1) if m else label), (label,)
        unit = seen.get(key)
        if unit is None:
            unit = seen[key] = {"labels": [], "block": b, "qs": [], "qname": qname}
            questions.setdefault(qname, {"name": qname, "units": []})["units"].append(unit)
        unit["labels"].append(label)
        unit["qs"].append(q)
    for qn in questions.values():
        for unit in qn["units"]:
            rest = [lb[len(unit["qname"]):].strip() if lb.startswith(unit["qname"]) else "" for lb in unit["labels"]]
            if all(rest):   # "קבוצות 11" + "א": סעיף א. תווית בלי אות סעיף (מחוון בלי בלוקים): התווית עצמה היא הכותרת
                letters = rest
                title = f"סעיפים {', '.join(letters)}" if len(letters) > 1 else f"סעיף {letters[0]}"
            else:
                letters, title = list(unit["labels"]), ", ".join(unit["labels"])
                if all(lb.isdigit() for lb in unit["labels"]):   # שאלה בלי סעיפים ("16"): היא כולה היחידה
                    title = "השאלה כולה"
            unit["letters"], unit["title"] = letters, title
            unit["id"] = f"{unit['qname']}|{','.join(unit['labels'])}"
        if qn["name"].isdigit():   # שאלה שהמחוון מכנה במספר בלבד ("8"): "שאלה 8"
            qn["name"] = f"שאלה {qn['name']}"
    return list(questions.values())


def view(stats: dict, blocks: list[dict]) -> list[dict]:
    """מה שחלון "הפקת דוח" מציג לבחירה: שאלות ובתוכן סעיפים, עם מזהים (`DEFAULT_OPTIONS['units']`)."""
    return [{"name": q["name"], "units": [{"id": u["id"], "title": u["title"]} for u in q["units"]]}
            for q in group_units(stats.get("per_question") or [], blocks)]


def _success(qs: list[dict]) -> tuple[float | None, float, int | None]:
    """(ממוצע כולל, ניקוד כולל, אחוז הצלחה) של קבוצת סעיפים: סכום הממוצעים מתוך סכום הניקוד המרבי."""
    pts = sum(q.get("points") or 0 for q in qs)
    means = [q.get("mean") for q in qs if q.get("mean") is not None]
    if not pts or not means:
        return None, pts, None
    mean = sum(means)
    return round(mean, 1), pts, _pct(mean, pts)


def unit_mistakes(qs: list[dict], block: dict | None, letters: list[str] | None = None) -> dict:
    """הטעויות של יחידה (סעיף או בלוק סעיפים זהים): מאחדות ניסוחים דומים, ומחזירות את מה שעובר את הסף.
    ביחידה של כמה סעיפים (`letters`, באותו סדר כמו `qs`) לכל טעות יש `in_sections`: באילו סעיפים היא קרתה ובכמה אחוז
    מהעבודות של אותו סעיף, כדי שיהיה ברור שהטבלה היא לכל הסעיפים יחד ומה קרה בכל אחד."""
    types = {e["desc"]: e["type"] for e in (block or {}).get("errors", [])}
    canon = [m["text"] for q in qs for m in q.get("mistakes") or [] if m.get("in_rubric")] + list(types)
    canon = list(dict.fromkeys(canon))
    reps: list[str] = []          # נציגים של ניסוחים חופשיים שלא במחוון
    merged: dict[str, dict] = {}
    for qi, q in enumerate(qs):
        for m in q.get("mistakes") or []:
            text = m["text"]
            if text in canon:
                key = text
            else:
                key = next((c for c in canon if _similar(text, c)), None) or next((r for r in reps if _similar(text, r)), None)
                if key is None:
                    reps.append(text)
                    key = text
            row = merged.setdefault(key, {"text": key, "count": 0, "deduction": None, "in_rubric": key in canon,
                                          "type": types.get(key, ""), "by": {}})
            row["count"] += m.get("count") or 0
            row["by"][qi] = row["by"].get(qi, 0) + (m.get("count") or 0)
            if m.get("deduction") is not None:
                row["deduction"] = max(row["deduction"] or 0, m["deduction"])
    graded = sum(q.get("graded") or 0 for q in qs)
    rows = []
    for r in merged.values():
        r["pct"] = _pct(r["count"], graded)
        r["lost"] = round(r["count"] * r["deduction"], 1) if r["deduction"] else None
        by = r.pop("by")
        r["in_sections"] = ([{"letter": letters[i], "pct": _pct(c, qs[i].get("graded") or 0)} for i, c in sorted(by.items()) if c]
                            if letters and len(qs) > 1 and len(letters) == len(qs) else [])
        rows.append(r)
    rows.sort(key=lambda r: (-(r["pct"] or 0), -(r["lost"] or 0), r["text"]))
    shown = [r for r in rows if (r["pct"] or 0) >= MISTAKE_MIN_PCT and r["count"] >= MISTAKE_MIN_COUNT]
    return {"shown": shown, "has_other": len(shown) < len(rows),
            "show_type": any(r["type"] for r in shown), "show_deduction": any(r["deduction"] for r in shown)}


def _date(value) -> str:
    if not value:
        return ""
    try:
        return datetime.fromisoformat(str(value)).strftime("%d/%m/%Y")
    except ValueError:
        return str(value)


def build(stats: dict, blocks: list[dict], options: dict | None = None, *, details: dict | None = None,
          today: date | None = None, texts=None, solutions=None, lookup=None) -> dict:
    """מודל הדוח. lookup(שם שאלה) = `sources.sheet_lookup`: הנוסח והפתרון של המרצה מגיליון התרגילים (שאלה וסעיפיה).
    בלעדיו (או כשהגיליון לא נמצא) texts / solutions: הכותרת והתשובה מהמחוון."""
    opts = {**DEFAULT_OPTIONS, **(options or {})}
    counts = stats.get("counts") or {}
    if not counts.get("graded"):
        raise NothingToReport("אין עדיין עבודות שנבדקו במטלה הזו")
    details = details or {}
    chosen = set(opts["units"]) if opts.get("units") is not None else None
    questions = []
    for q in group_units(stats.get("per_question") or [], blocks):
        units = []
        sheet = lookup(q["name"]) if lookup else None
        for u in q["units"]:
            if chosen is not None and u["id"] not in chosen:
                continue
            mean, pts, pct = _success(u["qs"])
            m = unit_mistakes(u["qs"], u["block"], u["letters"]) if opts["mistakes"] else {"shown": [], "has_other": False,
                                                                           "show_type": False, "show_deduction": False}
            answer, solution = solutions(u["block"]) if (solutions and u["block"] and not sheet) else ("", "")
            final = opts["solution"] and opts["solution_mode"] == "final"   # רק התשובה המסומנת, אם יש
            parts = [{"letter": letter, "text": sheet["parts"][letter]["text"] if opts["question_text"] else "",
                      "solutions": sheet["parts"][letter]["solutions"] if opts["solution"] else [],
                      "final": tex.final_answers(sheet["parts"][letter]["solutions"]) if final else []}
                     for letter in u["letters"] if sheet and letter in sheet["parts"]]
            units.append({
                "id": u["id"], "title": u["title"], "qname": q["name"], "letters": u["letters"],
                "points_each": u["qs"][0].get("points"), "mean": mean, "points": pts, "success_pct": pct,
                "parts": parts, "solutions": (sheet["solutions"] if sheet and not sheet["parts"] and opts["solution"] else []),
                "final": tex.final_answers(sheet["solutions"]) if final and sheet and not sheet["parts"] else [],
                "text": (texts(u["block"]) if (texts and u["block"] and not sheet) else "") if opts["question_text"] else "",
                "answer": answer if opts["solution"] else "", "solution": solution if opts["solution"] else "",
                "mistakes": m,
                "recommend": [r for r in m["shown"] if (r["pct"] or 0) >= RECOMMEND_PCT and r["deduction"]] if opts["recommendations"] else [],
                # הערה בלבד (במחוון, ניכוי 0): לא מורידה נקודות, אבל אם היא חוזרת בהרבה עבודות זה אות להוראה על סימון
                "notes": [r for r in m["shown"] if (r["pct"] or 0) >= NOTATION_PCT and r["in_rubric"] and r["deduction"] == 0]
                         if opts["recommendations"] else [],
            })
        if not units:
            continue
        allq = [x for u in q["units"] if (chosen is None or u["id"] in chosen) for x in u["qs"]]
        mean, pts, pct = _success(allq)
        questions.append({"name": q["name"], "stem": sheet["text"] if sheet and opts["question_text"] else "", "mean": mean, "points": pts, "success_pct": pct, "units": units,
                          "sections": [{"name": letter, "points": x.get("points"), "mean": x.get("mean"), "success_pct": x.get("success_pct")}
                                       for u in units for letter, x in zip(u["letters"], _qs(q, u["id"]))]})
    if not questions:
        raise NothingToReport("לא נבחר אף סעיף לדוח")
    return {
        "title": str(details.get("title") or stats.get("title") or ""), "course": str(details.get("course_title") or stats.get("course") or ""),
        "due": _date(details.get("due")), "today": (today or date.today()).strftime("%d/%m/%Y"),
        "counts": {"submitted": counts.get("submitted") or 0, "graded": counts.get("graded") or 0,
                   "pending": counts.get("pending") or 0, "needs_review": counts.get("needs_review") or 0,
                   "approved": counts.get("approved") or 0},
        "grade": stats.get("grade") or {}, "max_grade": stats.get("max_grade"),
        "questions": questions, "recommendations": recommendations(questions) if opts["recommendations"] else [],
        "notation": recommendations(questions, "notes") if opts["recommendations"] else [],
        "options": opts,
    }


def _qs(q: dict, unit_id: str) -> list[dict]:
    return next(u["qs"] for u in q["units"] if u["id"] == unit_id)


def recommendations(questions: list[dict], field: str = "recommend") -> list[dict]:
    """עמוד ההמלצות: כל הטעויות שעברו את הסף (`field`: "recommend" לטעויות שמורידות נקודות, "notes" להערות סימון),
    כשטעות זהה מכמה סעיפים היא שורה אחת."""
    merged: dict[str, dict] = {}
    for q in questions:
        for u in q["units"]:
            for r in u[field]:
                key = next((k for k in merged if k == r["text"] or _close(k, r["text"])), r["text"])
                row = merged.setdefault(key, {"text": key, "pct": 0, "where": []})
                row["pct"] = max(row["pct"], r["pct"] or 0)
                row["where"].append(u["title"] if u["title"].startswith(q["name"]) else f"{q['name']} {u['title']}")
    return sorted(merged.values(), key=lambda r: (-r["pct"], r["text"]))
