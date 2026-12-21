"""The course's settings from the new interface, as the grader reads them: a block of lines in the instructions.

The settings (moodle/course_settings.py) are saved per course from the site: the grading level, mistakes to ignore,
rules the team taught the grader, and free text. `load_context` adds `for_assignment(assignment_dir)` to the
instructions, after the assignment's own `grading_instructions` and before the run's, so Claude reads it under
"הנחיות מהמרצה" in the cached part of every request of the assignment (grade.context_text).

A course with no settings, or with only the defaults, gives "" and adds nothing, not even a newline: such an assignment
is graded exactly as before 2026-12-21, the same SYSTEM and the same request byte for byte (like grading_options).
What goes to Moodle (`moodle`) is not the grader's and never shows here.

A rubric's skill package (tools/assignment_skill.py) carries the course's settings frozen at its build, as
`Course settings.json` in its assignment folder (FROZEN). When that file is there it wins: the package grades by the
settings it was built with, wherever it is, until it is built again.
"""
from __future__ import annotations

import json
from pathlib import Path

from moodle import course_settings

FROZEN = "Course settings.json"   # a skill package's copy of its course's settings (tools/assignment_skill.py build)

TITLE = "הגדרות הקורס (נקבעו באתר וחלות על כל מטלה בקורס; כשהן סותרות את המחוון בכמה מורידים, הן קובעות):"
LEVEL = {
    "strict": ('- רמת בדיקה מחמירה: כל ניכוי הוא עמודת "מחמיר" של המחוון, כלומר הניכוי של "רגיל" ועוד נקודה, '
               'ולא יותר מהניקוד של הסעיף.'),
    "lenient": ('- רמת בדיקה מקלה: כל ניכוי הוא הניכוי של "רגיל" פחות נקודה, ולא פחות מ-0. '
                'טעות שהניכוי שלה יורד ל-0 עדיין מסומנת במקומה עם הערה.'),
}
IGNORE = {  # in this order
    "calc": ("- טעות חישוב (טעות חשבון באמצע דרך נכונה, למשל 3·4=13) לא מורידה נקודות: מסמנים אותה במקומה עם הערה "
             "ו-deduct 0, וממשיכים לבדוק לפי מה שהסטודנט קיבל."),
    "copy": ("- נתון שהועתק לא נכון מהשאלה: בודקים לפי מה שהסטודנט העתיק. ההעתקה עצמה לא מורידה נקודות: "
             "מסמנים אותה עם הערה ו-deduct 0."),
}
LEARNED = "- כללים שהצוות קבע לקורס:"
FREE = "- מה שהצוות כתב על הקורס במילים שלו:"


def _lines(text: str) -> list[str]:
    """The text's lines, without the blank ones at its start and end."""
    lines = text.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def _learned(settings: dict) -> list[str]:
    items = settings.get("learned")
    if not isinstance(items, list):
        return []
    out = []
    for item in items:
        t = item.get("text") if isinstance(item, dict) else None
        if isinstance(t, str) and t.strip():
            first, *rest = _lines(t.strip())
            out += [f"  - {first}", *(f"    {line}" if line.strip() else "" for line in rest)]
    return out


def _free(settings: dict) -> list[str]:
    free = settings.get("free")
    t = free.get("text") if isinstance(free, dict) else None
    return [f"  {line}" if line.strip() else "" for line in _lines(t)] if isinstance(t, str) else []


def text(settings: dict) -> str:
    """The block Claude reads, from the merged settings (course_settings.read): only the lines that apply, in this
    order: the level, the mistakes to ignore, what the team taught, the free text. "" when every value is its default.

    course_settings.read lays a file over DEFAULT without validating it (a hand edit, an older file), so a value that
    is not one grading knows counts as its default, never as a rule: an unknown level is normal, an `ignore` value that
    is not exactly True is off, a `learned` that is not a list (or an item without a non-blank text) is skipped, a free
    text that is not a string is ""."""
    if not isinstance(settings, dict):
        return ""
    lines = []
    level = settings.get("level")
    if isinstance(level, str) and level in LEVEL:
        lines.append(LEVEL[level])
    ignore = settings.get("ignore")
    if isinstance(ignore, dict):
        lines += [line for key, line in IGNORE.items() if ignore.get(key) is True]
    learned = _learned(settings)
    if learned:
        lines += [LEARNED, *learned]
    free = _free(settings)
    if free:
        lines += [FREE, *free]
    return "\n".join([TITLE, *lines]) if lines else ""


def settings_for(assignment_dir: Path) -> dict:
    """The settings grading of this assignment folder reads: a frozen FROZEN in the folder (a skill package's copy)
    wins; otherwise its course's (the folder above it), as saved from the site. A frozen copy that is not a JSON
    object raises ValueError: only `build` writes it, and grading a package without its course's rules would be
    silently wrong."""
    assignment_dir = Path(assignment_dir)
    frozen = assignment_dir / FROZEN
    if frozen.is_file():
        try:
            data = json.loads(frozen.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            raise ValueError(f"{FROZEN} in {assignment_dir} can't be read ({type(e).__name__}): build the skill again") from e
        if not isinstance(data, dict):
            raise ValueError(f"{FROZEN} in {assignment_dir} is not the course's settings: build the skill again")
        return data
    return course_settings.read(assignment_dir.parent)


def for_assignment(assignment_dir: Path) -> str:
    """The block for this assignment folder (text of settings_for): "" when its course has no settings."""
    return text(settings_for(assignment_dir))
