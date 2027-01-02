"""אילו חומרים יש לבניית מחוון: כלל אחד, שמסך ההתחלה באתר ממליץ לפיו מה כדאי להוסיף, ומנוע הבנייה (Task 8) קורא לפיו.
שום חומר אינו חובה (Matan, 2027-01-02): מה שחסר הוא המלצה, והבנייה יוצאת ממה שיש (`rubric/build.py`).

החומרים: דף התרגיל (`פדגוגי/Exercise sheet *.pdf`, השמות ש-dashboard/new_material.py כותב), הפתרון הרשמי
(`Official solution.pdf` בתיקיית המטלה, או `פדגוגי/Official solution*.pdf`, או `פדגוגי/Solutions.md` שיש בו טקסט), המכוון של המרצה,
ניקוד לכל סעיף (כמו שהבדיקה תיקח אותו: `grade.load_context`), ואישור הניקוד. עותק אחד של הכלל, בשום מקום אחר לא מחשבים אותו שוב.
`files` מוצאת את הקבצים עצמם (מנוע הבנייה, `rubric/build.py`, קורא אותם), ו-`materials` אומרת לפיה אם הם שם.
"""
from __future__ import annotations

from pathlib import Path

from grading import grade
from moodle import paths

from . import draft
from .deliver import _rendered_from_json


def _file(path: Path) -> Path | None:
    return path if path.is_file() else None


def _written(path: Path) -> Path | None:
    """קובץ טקסט שיש בו משהו: `Solutions.md` ריק הוא אין פתרון (Ruling T8-ready), לא פתרון."""
    try:
        return path if path.is_file() and path.read_text(encoding="utf-8-sig", errors="replace").strip() else None
    except OSError:
        return None


def files(a_dir: Path) -> dict:
    """הקבצים שהכלל מוצא, כנתיבים (מנוע הבנייה קורא אותם; `materials` אומר רק אם הם שם): `sheet` (דפי התרגיל, רשימה),
    `solution` (ה-PDF של הפתרון הרשמי, בתיקיית המטלה או ב-`פדגוגי/`), `solutions_md` (`פדגוגי/Solutions.md` שיש בו טקסט), `council` (
    `פדגוגי/Rubric.md` של מועצה: לא נוצר מ-rubric.json), `methods` (`פדגוגי/Solution methods.md`), `findings`
    (`Working notes/findings.md`); None כשאין. קוראת בלבד."""
    a_dir = Path(a_dir)
    ped = draft.pedagogy_dir(a_dir)
    sheets = sorted(p for p in ped.glob("Exercise sheet *.pdf") if p.is_file()) if ped.is_dir() else []
    pdfs = sorted(p for p in ped.glob("Official solution*.pdf") if p.is_file()) if ped.is_dir() else []
    solution = _file(a_dir / grade.SOLUTION) or (pdfs[0] if pdfs else None)
    council = ped / paths.RUBRIC_MD
    return {"sheet": sheets, "solution": solution, "solutions_md": _written(ped / draft.SOLUTIONS),
            "council": council if council.is_file() and not _rendered(ped) else None,
            "methods": _file(ped / draft.METHODS), "findings": _file(draft.notes_dir(a_dir) / draft.FINDINGS)}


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
    found = files(a_dir)
    solution = found["solution"].name if found["solution"] else ("Solutions.md" if found["solutions_md"] else None)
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
    return {"sheet": [p.name for p in found["sheet"]], "solution": solution, "key": key, "points": points,
            "pointsBy": {label: _clean(points_by.get(label, 0)) for label in labels}, "pointsConfirmed": confirmed,
            "submissions": len(grade.submission_numbers(a_dir))}
