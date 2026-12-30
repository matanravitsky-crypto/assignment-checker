"""What the team wrote about ONE assignment on the site, in its own words, and how strict to be in it (Matan, 2026-12-30).

Kept in the assignment's `Assignment details.json` as `guidance` = {"text", "level", "by", "at"}, so everything that reads the
assignment has it: a grading run (`grade.load_context` puts `block` first among the instructions), the sample works of a draft, the
assignment's grading skill (its package freezes the details) and the roles that build the rubric (`of(...)["text"]`, rubric/asked.py).
`level`: "" = as the course (course_settings), or "lenient" / "normal" / "strict" for this assignment alone; it then replaces the
course's (`level_of`, read by course_rules.for_assignment).

An assignment without it gives "" and is graded exactly as before, byte for byte; `stored` adds nothing to its fingerprint either.
Writing it: dashboard/new_guidance.py.
"""
from __future__ import annotations

LEVELS = ("", "lenient", "normal", "strict")
MAX_TEXT = 5000
KEY = "guidance"

TITLE = ("ההנחיות של המטלה הזו (נכתבו באתר; כשהן סותרות את המחוון או את הגדרות הקורס בשאלה על מה מורידים וכמה, הן קובעות. "
         "הניקוד של כל סעיף לא משתנה):")
LEVEL = {
    "lenient": ('- גמישות בניקוד, מקל: כל ניכוי הוא הניכוי של "רגיל" פחות נקודה, ולא פחות מ-0. '
                'טעות שהניכוי שלה יורד ל-0 עדיין מסומנת במקומה עם הערה.'),
    "normal": '- גמישות בניקוד, רגיל: כל ניכוי הוא עמודת "רגיל" של המחוון.',
    "strict": ('- גמישות בניקוד, מחמיר: כל ניכוי הוא עמודת "מחמיר" של המחוון, כלומר הניכוי של "רגיל" ועוד נקודה, '
               'ולא יותר מהניקוד של הסעיף.'),
}


def of(details) -> dict:
    """{"text", "level", "by", "at"} of an assignment's details; a value that is not one the site writes counts as none."""
    g = details.get(KEY) if isinstance(details, dict) else None
    g = g if isinstance(g, dict) else {}
    text, level = g.get("text"), g.get("level")
    return {"text": text.strip() if isinstance(text, str) else "", "level": level if level in LEVELS else "",
            "by": g.get("by") or None, "at": g.get("at") or None}


def stored(details) -> dict | None:
    """What of it counts in the fingerprint of the grading material (grade.context_fingerprint); None when it says nothing."""
    g = of(details)
    return {"text": g["text"], "level": g["level"]} if g["text"] or g["level"] else None


def level_of(details) -> str:
    return of(details)["level"]


def block(details, no_points: bool = False) -> str:
    """The lines the grader reads; "" when nothing was written. `no_points`: a course of comments only, where no level applies."""
    g = of(details)
    lines = [LEVEL[g["level"]]] if g["level"] and not no_points else []
    lines += [f"  {line.rstrip()}" if line.strip() else "" for line in g["text"].splitlines()]
    return "\n".join([TITLE, *lines]) if lines else ""
