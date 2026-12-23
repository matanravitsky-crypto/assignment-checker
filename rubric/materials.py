"""האם החומרים מוכנים לבניית מחוון: כלל אחד, שמסך ההתחלה באתר מציג ומנוע הבנייה (Task 8) מסרב לפיו.

החומרים: דף התרגיל (`פדגוגי/Exercise sheet *.pdf`, השמות ש-dashboard/new_material.py כותב), הפתרון הרשמי
(`Official solution.pdf` בתיקיית המטלה, או `פדגוגי/Official solution*.pdf`, או `פדגוגי/Solutions.md`), המכוון של המרצה,
ניקוד לכל סעיף (כמו שהבדיקה תיקח אותו: `grade.load_context`), ואישור הניקוד. עותק אחד של הכלל, בשום מקום אחר לא מחשבים אותו שוב.
"""
from __future__ import annotations

from pathlib import Path

from grading import grade
from moodle import paths

from . import draft
from .deliver import _rendered_from_json


def _sheets(ped: Path) -> list[str]:
    return sorted(p.name for p in ped.glob("Exercise sheet *.pdf") if p.is_file()) if ped.is_dir() else []


def _solution(a_dir: Path, ped: Path) -> str | None:
    if (a_dir / grade.SOLUTION).is_file():
        return grade.SOLUTION
    if ped.is_dir():
        pdfs = sorted(p.name for p in ped.glob("Official solution*.pdf") if p.is_file())
        if pdfs:
            return pdfs[0]
        if (ped / "Solutions.md").is_file():
            return "Solutions.md"
    return None


def _clean(x: float) -> int | float:
    return int(x) if float(x).is_integer() else float(x)


def _rendered(ped: Path) -> bool:
    """המחוון שנמסר נוצר מ-`rubric.json` (`Rubric.md` אומר זאת בראשו): הניקוד שלו הוא של מחוון שאושר בתהליך."""
    md = ped / paths.RUBRIC_MD
    try:
        return md.is_file() and _rendered_from_json(md)
    except OSError:
        return False


def materials(a_dir: Path) -> dict:
    """{"sheet": [שמות], "solution": שם או None, "key": יש מכוון, "points": לכל סעיף יש ניקוד והבדיקה לא אומרת "אין מחוון",
    "pointsBy": {סעיף: ניקוד}, "pointsConfirmed": {by, at} של פרטי המטלה, או True כשהניקוד מגיע מהמכוון או ממחוון שנמסר
    ונוצר מ-rubric.json, אחרת None, "submissions": כמה עבודות נמשכו}. קוראת בלבד."""
    a_dir = Path(a_dir)
    ped = draft.pedagogy_dir(a_dir)
    details = grade.read_details(a_dir)
    details = details if isinstance(details, dict) else {}
    labels = grade.question_labels(details) if isinstance(details.get("questions"), list) else []
    key = grade.official_key(a_dir) is not None
    try:
        ctx = grade.load_context(a_dir, send_solution=False)
        points_by = {q.label: q.points for q in ctx.questions if q.label in labels}
        no_rubric = bool(ctx.no_rubric)
    except grade.GradingError:
        points_by, no_rubric = {}, True
    points = bool(labels) and not no_rubric and all((points_by.get(label) or 0) > 0 for label in labels)
    confirmed = details.get("points_confirmed")
    if isinstance(confirmed, dict) and confirmed:
        confirmed = {"by": confirmed.get("by"), "at": confirmed.get("at")}
    elif key or _rendered(ped):
        confirmed = True
    else:
        confirmed = None
    return {"sheet": _sheets(ped), "solution": _solution(a_dir, ped), "key": key, "points": points,
            "pointsBy": {label: _clean(points_by.get(label, 0)) for label in labels}, "pointsConfirmed": confirmed,
            "submissions": len(grade.submission_numbers(a_dir))}
