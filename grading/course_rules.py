"""The course's settings from the new interface, as the grader reads them: a block of lines in the instructions.

The settings (moodle/course_settings.py) are saved per course from the site: the grading level, mistakes to ignore,
rules the team taught the grader, and free text. `load_context` adds `for_assignment(assignment_dir)` to the
instructions, after the assignment's own (guidance.block, `grading_instructions`) and before the run's, so Claude reads it under
"הנחיות מהמרצה" in the cached part of every request of the assignment (grade.context_text).

A course with no settings, or with only the defaults, gives "" and adds nothing, not even a newline: such an assignment
is graded exactly as before 2026-12-21, the same SYSTEM and the same request byte for byte (like grading_options).
What goes to Moodle (`moodle`) is not the grader's and never shows here, with one exception: "רק הערות, בלי ציון"
(mode "none", for an assignment with no `moodle_grade` of its own: grades.feedback_only) adds NO_POINTS, since the
student then gets only the texts Claude writes and they must not name points (Task 6c ruling). The points themselves are
given as always. Every other mode gives exactly the block it gave before.

A rubric's skill package (tools/assignment_skill.py) carries the course's settings frozen at its build, as
`Course settings.json` in its assignment folder (FROZEN). When that file is there it wins: the package grades by the
settings it was built with, wherever it is, until it is built again. Never in an assignment folder of the site (one
with its submissions folder): there the course's settings always count (settings_for).
"""
from __future__ import annotations

import json
from pathlib import Path

from moodle import course_settings, grades, paths

from . import guidance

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
# "רק הערות, בלי ציון": the student gets the marked work with the comments and no grade (grading/summary.py), so the texts
# that reach them (the answer's comment, mistakes, annotations' text, feedback) name no points; points and deduct are
# given as always, for the team
NO_POINTS = ('- בקורס הזה הסטודנטים מקבלים רק את ההערות, בלי ציון: ב-comment וב-mistakes של כל סעיף, ב-text של כל '
             'הערה וב-feedback לא מזכירים נקודות, ניכויים או ציון (לא "-2", לא "ירדו 3 נקודות", לא "ציון", לא "מתוך 10"). '
             'לא מחושב ציון לעבודה: points ו-deduct הם רק סימון פנימי של מה תקין ומה לתקן בכל סעיף.')


# A rubric of comments only, with no points (Noa, 2026-12-28): the code gives every question LEVEL_POINTS and Claude places
# it on three levels. Nobody sees the numbers: they become the ✓ / ✓✗ / ✗ on the work (grade.check_kind)
LEVEL_POINTS = 10
LEVELS = ('- במחוון של המטלה הזו אין ניקוד, רק הערות, וזה תקין. points הוא רמה פנימית שאף אחד לא רואה כמספר, ורק אחד '
          'משלושה ערכים: 10 = הסעיף תקין (גם כשיש בו הערת ניסוח קטנה, עם deduct 0), 5 = הדרך נכונה בעיקרה ויש טעות או '
          'נימוק חסר שצריך לתקן, 0 = הסעיף חסר, או שהטעות בו מהותית. סכום ה-deduct של הסימונים בסעיף הוא 10 פחות points. '
          'מה נחשב טעות ומה כתוב בהערה נקבע רק לפי המחוון.')

# Every course of comments only gets this after the grading rules (grade.system_for), whatever the assignment: Noa's
# remarks on the first notes of Calculus 1, 2026-12-29. The drawing of the notation is in every course (rtl, mathbox)
COMMENTS_ONLY = """
כתיבת ההערות בקורס של הערות בלבד:
- סימון ליד שורות (right_lines): כשבסעיף יש טעות בדרך והתשובה הסופית נכונה, מוסיפים ל-right_lines את השורה של התשובה הסופית הנכונה: part, page, מלבן צמוד סביב השורה, ו-text = מה שכתוב בה, כמו שהסטודנט כתב. הקוד מצייר לידה ✓, ומצייר ✗ ליד כל שורה שסומנה כשגויה (הערה עם deduct גדול מ-0), אז המלבן של ההערה הוא סביב השורה השגויה עצמה. בסעיף שכולו נכון או כולו שגוי, וגם כשהתשובה הסופית שגויה, לא מוסיפים. אין כאלה: רשימה ריקה.
- מתמטיקה בהערות נכתבת בטקסט רגיל, בלי LaTeX, והקוד מצייר אותה: מעריך שהוא ביטוי בסוגריים, e^(2x+1); שבר עם סוגריים סביב מונה ומכנה שיש בהם יותר מאיבר אחד, (x^2-1)/(x-1); שורש √(x+1), שורש שלישי ∛(x+1); גבול lim_(x→1) f(x); נגזרות f'(x), f''(x); אינטגרל ∫_(0)^(1) x^2 dx; סכום Σ_(n=1)^(∞) 1/n^2.
- צורה לא מוגדרת נכתבת במירכאות, כי היא שם ולא מספר: "0/0", "∞/∞", "0·∞", "1^∞".
- שוויון נכתב קצר, כדי שייכנס בשורה אחת: מצטטים רק את החלק שהטעות בו, לא שרשרת שלמה."""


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


def text(settings: dict, no_points: bool | None = None) -> str:
    """The block Claude reads, from the merged settings (course_settings.read): only the lines that apply, in this
    order: the level, the mistakes to ignore, NO_POINTS, what the team taught, the free text. "" when every value is its
    default. NO_POINTS is there when `no_points` says so; None = by the settings alone (mode exactly "none").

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
    if course_settings.feedback_only(settings) if no_points is None else no_points:
        lines.append(NO_POINTS)
    learned = _learned(settings)
    if learned:
        lines += [LEARNED, *learned]
    free = _free(settings)
    if free:
        lines += [FREE, *free]
    return "\n".join([TITLE, *lines]) if lines else ""


def settings_for(assignment_dir: Path) -> dict:
    """The settings grading of this assignment folder reads.

    An assignment folder of the site (it has its submissions folder, paths.TO_GRADE) always reads its course's, the
    folder above it, as saved from the site: the site shows the course's settings, so its grading follows them, and a
    Course settings.json put into such a folder by hand is never read (valid or broken, it can't pin the grading or
    stop the site's /api/state). Any other folder (a skill package's assignment folder, a rubric brought for a draft)
    reads its frozen FROZEN when it has one: the package grades by the settings it was built with. A frozen copy that
    is not a JSON object raises GradingError, like a bad grading_options: only `build` writes it, and grading a package
    without its course's rules would be silently wrong."""
    assignment_dir = Path(assignment_dir).resolve()   # "." has a course above it too
    frozen = assignment_dir / FROZEN
    if not (assignment_dir / paths.TO_GRADE).is_dir() and frozen.is_file():
        try:
            data = json.loads(frozen.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            data = e
        if not isinstance(data, dict):
            from .grade import GradingError   # grade imports this module
            raise GradingError(f"ב-{FROZEN} שבתיקיית הסקיל ({assignment_dir}) אין הגדרות קורס שאפשר לקרוא "
                               f"({type(data).__name__}), ולכן לא בדקתי: צריך לבנות את הסקיל מחדש")
        return data
    return course_settings.read(assignment_dir.parent)


def stored_for(assignment_dir: Path) -> dict:
    """What settings_for reads, as it is stored (no DEFAULT laid under it, no "at"/"by"): the same folder rules, for the
    fingerprint of the grading material (grade.context_fingerprint)."""
    assignment_dir = Path(assignment_dir).resolve()
    if not (assignment_dir / paths.TO_GRADE).is_dir() and (assignment_dir / FROZEN).is_file():
        return {k: v for k, v in settings_for(assignment_dir).items() if k not in ("at", "by")}   # the frozen copy is already as stored
    return course_settings.stored(assignment_dir.parent)


def for_assignment(assignment_dir: Path) -> str:
    """The block for this assignment folder (text of settings_for): "" when its course has no settings. NO_POINTS when
    its students get only comments (grades.feedback_only: the course's mode "none", from the frozen copy in a package,
    and no `moodle_grade` of the assignment's own)."""
    settings, details = settings_for(assignment_dir), grades.details(Path(assignment_dir))
    if guidance.level_of(details):   # this assignment's own level (guidance.block says it) replaces the course's
        settings = {**settings, "level": "normal"}
    return text(settings, grades.feedback_only(details, settings))
