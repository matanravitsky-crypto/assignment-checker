"""The closing checklist of an assignment with instructions of its own (calculus_rules.SHEETS), asked for by the team on
2026-12-30: before a work is finished, every row of the rubric was looked at. The answer opens with one line for every row
(does it apply, and what is written in the work), so the marks are written from the list and not from memory; then the code
goes over the list itself. Rows that were skipped, and rows that apply and have no note on the work, are asked about once
more, and what is still open goes to a person."""
from __future__ import annotations

import json
import re

GENERAL = ("K", "N", "P")   # the rubric's rows for every section; G, R and W are rules, not rows
_ROW = re.compile(r"\|\s*([^\s|.]+)\.(\d+)\s*\|([^|]*)\|\s*([^\s|]+)\s*\|")
FINE = "תקין"               # a row that says what gets no note

RULES = """

צ'קליסט הסיום (checklist), השדה הראשון בתשובה. ממלאים אותו לפני שכותבים את הסימונים, ואי אפשר לסיים בלעדיו:
- טקסט אחד לכל מזהה בטבלאות של המחוון, לפי הסדר: כל השורות של כל סעיף שהוגש (98ז.1, 98ז.2 וכן הלאה), ואחריהן כל שורות K, N ו-P, שנבדקות פעם אחת על כל העבודה. לא מדלגים על שורה, גם כשברור שהיא לא חלה. שורות של סעיף שלא הוגש לא כותבים.
- לכל שורה חוזרים אל הדף ומחפשים אותה שם. המבנה: "מזהה|כן|מה כתוב בדף" כשהשורה חלה, ו-"מזהה|לא|למה" כשלא. קצר מאוד: עד 6 מילים ב"כן" ועד 3 ב"לא". למשל "98טו.8|כן|רק כלל המכפלה", "121.10|לא|כתוב x₁<x₂<x₃", "112ב.4|לא|".
- "כן" רק כשהתנאי של השורה מתקיים, ואז יש לה סימון ב-annotations עם אותו row. כשהערה של שורה אחרת כבר אומרת את אותו דבר: "לא", עם המזהה של אותה שורה. בשורת "תקין" שמתקיימת: "כן", בלי סימון.
- הצ'קליסט לא מוסיף דרישות. שורה שלא מתקיימת היא "לא", ולא מחפשים בכוח סיבה להעיר."""

ASK = ("בדיקת סיום של אותה עבודה. עברנו על הצ'קליסט בתשובה הקודמת שלך (למטה), והוא לא סגור:\n{gaps}\n"
       "חוזרים אל הדף עבור השורות האלה בלבד, ומחזירים רק את מה שנוסף, לא את כל התשובה:\n"
       "- checklist: טקסט לכל אחת מהשורות האלה, באותו מבנה.\n"
       "- annotations: סימון לכל שורה מהן שחלה ואין לה סימון. אם היא לא חלה, או שהערה אחרת כבר אומרת זאת: \"לא\" בצ'קליסט, ובלי סימון.\n"
       "- sections: רק סעיף שהסימן שלו משתנה בגלל הסימונים החדשים: points החדש, comment מעודכן, ו-deduct של הסימונים החדשים "
       "כך שסכום ה-deduct בסעיף שווה ל-1 פחות points. סעיף שלא משתנה לא כותבים.\n\nהתשובה הקודמת:\n{answer}")
REVIEW = "הצ'קליסט לא נסגר גם אחרי בדיקה חוזרת: {gaps}"
_LIST = {"type": "array", "items": {"type": "string"}}


def schema(out: dict) -> dict:
    """The answer's schema with the checklist first: what comes first is written first, and the marks follow from it."""
    return {**out, "properties": {"checklist": _LIST, **out["properties"]}, "required": ["checklist", *out["required"]]}


def _more(full: dict) -> dict:
    """What the second request returns: only the lines and the notes that are added, so it takes seconds and not minutes."""
    one = {"type": "object", "additionalProperties": False, "required": ["label", "points", "comment"],
           "properties": {"label": {"type": "string"}, "points": {"type": "number"}, "comment": {"type": "string"}}}
    return {"type": "object", "additionalProperties": False, "required": ["checklist", "annotations", "sections"],
            "properties": {"checklist": _LIST, "annotations": full["properties"]["annotations"],
                           "sections": {"type": "array", "items": one}}}


def _said(data: dict) -> dict[str, bool]:
    lines = [str(x).split("|") for x in data.get("checklist") or []]
    return {x[0].strip(): x[1].strip() == "כן" for x in lines if len(x) > 1 and x[1].strip() in ("כן", "לא")}


def rows(rubric: str) -> dict[str, tuple[str, str]]:
    """The rows of the rubric's tables: id -> (the section, or K, N, P; the row's kind)."""
    return {f"{m[1]}.{m[2]}": (m[1], m[4]) for m in map(_ROW.match, rubric.splitlines()) if m}


def gaps(raw: str, ctx) -> tuple[list[str], list[str]]:
    """(rows nobody looked at, rows that apply and have no note) in an answer."""
    try:
        data = json.loads(raw)
    except ValueError:
        return [], []
    if data.get("printed") or data.get("typed") or data.get("not_graded"):
        return [], []   # not graded: no list to close
    handed = {q.get("label") for q in data.get("questions") or [] if isinstance(q, dict) and q.get("submitted") is not False}
    if not handed:
        return [], []
    known = {k: v for k, v in rows(ctx.rubric_text).items() if v[0] in handed or v[0] in GENERAL}
    said = _said(data)
    noted = {str(a.get("row") or "").strip() for a in data.get("annotations") or [] if isinstance(a, dict)}
    return ([k for k in known if k not in said],
            [k for k, (_, kind) in known.items() if said.get(k) and kind != FINE and k not in noted])


def _text(skipped: list[str], bare: list[str]) -> str:
    return "\n".join(filter(None, [skipped and f"- שורות שלא נבדקו: {', '.join(skipped)}",
                                   bare and f"- שורות שחלות ואין להן סימון: {', '.join(bare)}"]))


def _with_more(raw: str, more: str) -> str:
    """The answer with the lines, the notes and the changed sections of the second request."""
    data, new = json.loads(raw), json.loads(more)
    lines = {str(x).split("|")[0].strip(): x for x in data.get("checklist") or []}
    lines.update({str(x).split("|")[0].strip(): x for x in new.get("checklist") or []})
    data["checklist"] = list(lines.values())
    notes = [a for a in new.get("annotations") or [] if isinstance(a, dict)]
    data["annotations"] = [*(data.get("annotations") or []), *notes]
    changed = {q.get("label"): q for q in new.get("sections") or [] if isinstance(q, dict)}
    for q in data.get("questions") or []:
        q["mistakes"] = [*(q.get("mistakes") or []), *(a["row"] for a in notes if a.get("part") == q.get("label") and a.get("row"))]
        if q.get("label") in changed:
            q["points"] = q["points_low"] = q["points_high"] = changed[q["label"]]["points"]
            q["comment"] = changed[q["label"]]["comment"]
    return json.dumps(data, ensure_ascii=False, indent=1)


def closed_answer(raw: str, ctx, images: list, ask, model: str) -> str:
    """The answer with its checklist closed: when the code finds it open, one short request about exactly those rows. What
    it adds is taken when fewer rows are open; the answer as it was otherwise, also when the request fails."""
    from . import grade
    found = gaps(raw, ctx)
    if not any(found):
        return raw
    req = grade.build_request(ctx, images, model)
    req["messages"][0]["content"].append({"type": "text", "text": ASK.format(gaps=_text(*found), answer=raw)})
    form = req["output_config"]["format"]
    req["output_config"] = {**req["output_config"], "format": {**form, "schema": _more(form["schema"])}}
    try:
        again = _with_more(raw, ask(req))
        grade.parse_answer(again, ctx, len(images))
    except (grade.GradingError, ValueError, KeyError, TypeError) as e:
        if isinstance(e, grade.GradingError) and grade.is_limit(str(e)):
            raise
        return raw
    return again if sum(map(len, gaps(again, ctx))) < sum(map(len, found)) else raw


def ask_person(g, raw: str, ctx) -> None:
    """A checklist that is still open after the second request: a person looks at those rows."""
    found = gaps(raw, ctx)
    if any(found) and not g.not_graded:
        g.review = " ".join(filter(None, [g.review, REVIEW.format(gaps=_text(*found).replace("\n", " "))]))
        g.review_kind = g.review_kind or "other"
