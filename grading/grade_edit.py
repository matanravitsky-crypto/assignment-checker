"""עריכת ציון: פונקציה אחת (edit_grade), רשימת יעדים לעדכון (TARGETS), ורשומה ביומן (activity_log).

    edit_grade(assignment_dir, "0001", points=[...], comments=[...], feedback="...", by="dana (PC)", reason="...")

1. בודקת את הקלט: יש הגשה כזו, יש מחוון, ניקוד לכל שאלה ולא מעל המחוון, ויש סיבה כשמשנים ציון קיים.
2. מחשבת את הציון החדש מהניקוד (כמו הבדיקה: המערכת מחשבת, לא האדם).
3. מעדכנת אותו בכל יעד ב-TARGETS, לפי הסדר. יעד שנכשל עוצר את השאר, והשגיאה אומרת איפה כן עודכן ואיפה לא
   (אפשר לשמור שוב: כל יעד פשוט כותב את הציון החדש).
4. כותבת ליומן מי, מתי, מאיזה ציון לאיזה ולמה (או, אם נכשלה, מה הגיע לאן).

מקום חדש שצריך לעדכן בו ציון = מחלקה חדשה עם name, label, enabled() ו-apply(edit), ושורה ב-TARGETS. הפונקציה לא משתנה.

מסד הנתונים (DatabaseTarget): כבוי עד ש-connect_database(store) מחבר אליו store עם save_grade(edit: GradeEdit) -> None.
datastore/ledger.py נותן LedgerStore: רושם "grade_edit_intent" ביומן לפני שאר היעדים (קריסה באמצע = עריכה לא גמורה
שה-doctor מראה). הדשבורד יחבר אותו בהפעלה (שלב 3 של הצעה A); העריכה הגמורה נרשמת תמיד ("grade_edit").

טבלת הציונים למודל (MoodleTableTarget, moodle/moodle_table.py): כבויה עד ש-connect_moodle_table(build) מחבר אליה
את moodle_table.build. כשהיא מחוברת היא לא optional: עריכה שלא הגיעה אליה נכשלת.

מסד הנתונים הסטטיסטי בדרייב (StatsTarget, stats/): אחרון ברשימה, כי הוא נגזר מקובצי הציונים. optional: אם הוא נכשל
העריכה נשמרת בכל השאר, והכישלון נרשם ביומן (not_updated).

grading לא מייבא אף אחד משלושת אלה. הדשבורד מחבר את שלושתם בהפעלה (web_server.connect_stores).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol

import pymupdf

import activity_log
from moodle import grades, paths

from . import grade as g_

ACTION = "grade_edit"
ACTION_FAILED = "grade_edit_failed"
MAX_REASON = 1000


_BOX_KEYS = {"page", "x0", "y0", "x1", "y1", "text"}
_MARK_KEYS = _BOX_KEYS | {"part", "deduct", "row", "anchor", "fixed", "at"}  # since 2026-11-15 a mark also says its part and the points it took


class ReasonRequired(g_.GradingError):
    """נשאר בשביל מי שתופס אותו. מ-2026-12-16 (אורי: "אל תעשה חובה") הסיבה רשות ואף אחד לא מעלה אותו."""


class EditIncomplete(g_.GradingError):
    """הציון עודכן רק בחלק מהמקומות."""

    def __init__(self, message: str, updated: list[str], failed: str):
        super().__init__(message)
        self.updated, self.failed = updated, failed


@dataclass
class GradeEdit:
    """כל מה שיעד צריך כדי לעדכן את הציון אצלו."""
    assignment_dir: Path
    number: str
    ctx: g_.Context
    graded: g_.Graded           # הציון החדש: ניקוד, הערות, משוב, סימונים
    files: list[Path]           # קבצי ההגשה
    old: dict                   # שורת הציון לפני העריכה (מאוחדת מכל קבצי הציונים), {} אם לא היה ציון
    note: dict                  # Grading notes לפני העריכה
    by: str
    at: str
    reason: str
    kind: str                   # edit / review / first

    @property
    def new_grade(self) -> str:
        return g_.grade_text(self.graded.grade)

    @property
    def old_grade(self) -> str | None:
        return (self.old.get("grade") or "").strip() or None

    @property
    def points(self) -> list[float]:
        return self.graded.points


class Target(Protocol):
    name: str    # ביומן
    label: str   # בהודעות לאדם

    def enabled(self) -> bool: ...

    def apply(self, edit: GradeEdit) -> None: ...


# ---------- היעדים ----------
class GradeStore(Protocol):
    def save_grade(self, edit: GradeEdit) -> None: ...


@dataclass
class DatabaseTarget:
    """מסד הנתונים. כבוי עד ש-connect_database מחבר אליו store."""
    name: str = "database"
    label: str = "מסד הנתונים"
    store: GradeStore | None = None

    def enabled(self) -> bool:
        return self.store is not None

    def apply(self, edit: GradeEdit) -> None:
        self.store.save_grade(edit)


@dataclass
class MarkedPdfTarget:
    """עמוד הסיכום ב-PDF המסומן (2 - Graded with comments/0001.pdf)."""
    name: str = "marked_pdf"
    label: str = "עמוד הסיכום ב-PDF המסומן"

    def enabled(self) -> bool:
        return True

    def apply(self, edit: GradeEdit) -> None:
        marked = edit.assignment_dir / paths.MARKED / f"{edit.number}.pdf"
        if marked.exists() and "marks" not in edit.note:
            out = g_._resummarize(marked.read_bytes(), edit.graded, edit.ctx)  # נבדקה לפני שהיו Grading notes: הסימונים רק ב-PDF
        else:
            try:
                pdf, _ = g_.submission_pdf(edit.files, guard=bool(edit.ctx.options["ink_guard"]))  # the pages it was graded on
            except g_.InkLost:
                # The guard sent this work to a person because a page loses ink when it is redrawn. The person has now
                # looked at the student's own file and decided, so their grade is saved on the pages as they can be
                # drawn (until 2026-12-20 the save failed here, and such a work could never get a grade)
                pdf, _ = g_.submission_pdf(edit.files, guard=False)
            out = g_.mark_pdf(pdf, edit.graded, edit.ctx) if pdf else None
            if out:
                edit.note = _where_drawn(edit)
        if out:
            marked.parent.mkdir(exist_ok=True)
            tmp = marked.with_suffix(".pdf.tmp")
            tmp.write_bytes(out)
            tmp.replace(marked)


def _where_drawn(edit: GradeEdit) -> dict:
    """The work's note with where every mark's note stands on the PDF just drawn, for the new interface's page (it shows
    that PDF): `note` and `link` of each mark, `drawn` when its box was fitted to the writing a little off the saved one,
    `margins`, and `drawn_at` = this edit, so a reader knows the places are the
    ones of the last save. The drawn marks are the note's own, in their order; one that found no place on its page (its
    words went to the first page) has none."""
    drawn, marks = list(edit.graded.marks), []
    for m in edit.note.get("marks") or []:
        if isinstance(m, dict) and _BOX_KEYS <= set(m):
            m = {k: v for k, v in m.items() if k not in ("note", "link", "drawn")}
            at = next((i for i, d in enumerate(drawn) if (d.page, d.text, d.part) == (m["page"], m["text"], m.get("part", ""))), None)
            if at is not None:
                d = drawn[at]
                box, was = [round(v, 1) for v in (d.x0, d.y0, d.x1, d.y1)], [m["x0"], m["y0"], m["x1"], m["y1"]]
                moved = any(abs(a - b) > 1 for a, b in zip(box, was))
                m.update({k: v for k, v in (("note", d.note), ("link", d.link), ("drawn", box if moved else None)) if v})
                del drawn[:at + 1]
        marks.append(m)
    note = {k: v for k, v in edit.note.items() if k != "margins"}
    margins = {str(k): v for k, v in edit.graded.margins.items()}
    return {**note, "marks": marks, **({"margins": margins} if margins else {}), "drawn_at": edit.at}


@dataclass
class NotesTarget:
    """Grading notes/0001.json: ההערות, הטעויות ומי בדק. מזה האתר מראה את העבודה."""
    name: str = "notes"
    label: str = paths.NOTES

    def enabled(self) -> bool:
        return True

    def apply(self, edit: GradeEdit) -> None:
        note = {k: v for k, v in edit.note.items() if k != "error"}
        g_.write_notes(edit.assignment_dir, edit.number, {
            **note, "comments": edit.graded.comments, "mistakes": edit.graded.mistakes,
            "reviewed": {"by": edit.by, "at": edit.at, "points": edit.points}})


@dataclass
class GradesCsvTarget:
    """Grades by <name>.csv של מי שעורך: משם הציון עולה למודל. השורה מאושרת (approved), ולכן גוברת על כל
    שורה אחרת של העבודה בכל קבצי הציונים (moodle/grades.py) והבדיקה האוטומטית לא דורסת אותה."""
    name: str = "grades_csv"
    label: str = "קובץ הציונים (Grades by <name>.csv)"

    def enabled(self) -> bool:
        return True

    def apply(self, edit: GradeEdit) -> None:
        # נעילת תהליך ובדיקת סכמה (datastore): שתי עריכות מאותו מחשב לא דורסות זו את זו, וציון לא חוקי לא נכתב
        grades.update_own(edit.assignment_dir, edit.number,
                          {**edit.old, "number": edit.number, "grade": edit.new_grade, "feedback": edit.graded.feedback,
                           "points": ";".join(g_._pts(p) for p in edit.points),
                           "approved": f"{edit.by} {edit.at[:16].replace('T', ' ')}",
                           "graded_at": edit.at, "graded_by": edit.by,
                           **({} if edit.graded.course is None else {"course_grade": g_._pts(edit.graded.course)})},
                          max_grade=edit.ctx.max_grade, question_points=[q.points for q in edit.ctx.questions])


@dataclass
class StatsTarget:
    """מסד הנתונים הסטטיסטי בדרייב (stats/, "Statistics/<קורס>/Assignment N.json" ו-"All assignments.csv"): ממוצעים,
    התפלגות, טעויות נפוצות. נגזר מקובצי הציונים, ולכן בא אחרי GradesCsvTarget. optional: כישלון כאן לא מבטל עריכה
    שכבר נשמרה בכל השאר. הוא נרשם ביומן (not_updated), והקורא הבא של הסטטיסטיקה מחשב אותה מחדש.

    כבוי עד ש-connect_stats(build) מחבר אליו את stats.build. grading לא מייבא את stats (stats הוא שתלוי ב-grading:
    הוא קורא את המחוון וההערות דרכו), ולכן מי שמרכיב את המערכת מחבר אותו: הדשבורד ב-web_server.connect_stores.
    בלי חיבור (grading כסקיל לבד, או `python -m grading`) הסטטיסטיקה מחושבת מחדש אצל הקורא הבא שלה (stats.read)."""
    name: str = "stats_db"
    label: str = "מסד הנתונים הסטטיסטי בדרייב"
    optional: bool = True
    build: Callable[..., object] | None = None

    def enabled(self) -> bool:
        return self.build is not None

    def apply(self, edit: GradeEdit) -> None:
        self.build(edit.assignment_dir, by=edit.by)


@dataclass
class MoodleTableTarget:
    """Grades for Moodle.csv (moodle/moodle_table.py): כל ציון ליד מזהה המשתתף של מודל, שממנו הציון עולה לסטודנט הנכון.
    נגזר מקובצי הציונים ומהמפתח, ולכן אחרי GradesCsvTarget. לא optional כשהוא מחובר: טבלה ישנה = הציון הישן היה עולה
    למודל, אז עריכה שלא הגיעה אליה נכשלת ואומרת איפה כן עודכן.

    כבוי עד ש-connect_moodle_table(build) מחבר אליו את moodle_table.build, כמו הסטטיסטיקה: moodle_table מושך איתו את
    ההחזרה (upload, anonymize, pull_check), ו-grading שיוצא לסקיל לא צריך אותה. מי שמרכיב את המערכת מחבר אותו: הדשבורד
    ב-web_server.connect_stores. בלי חיבור (סקיל, `python -m grading`) הטבלה לא נבנית כאן, וזה בטוח: ההעלאה בונה אותה
    מחדש לפני שהיא ממלאת את גיליון מודל (moodle/upload.py), והעלאת הציונים קוראת את הציונים עצמם (moodle/send_grades.py)."""
    name: str = "moodle_table"
    label: str = "טבלת הציונים למודל (Grades for Moodle.csv)"
    build: Callable[[Path], object] | None = None

    def enabled(self) -> bool:
        return self.build is not None

    def apply(self, edit: GradeEdit) -> None:
        self.build(edit.assignment_dir)


# הסדר הוא סדר העדכון. מקום חדש = שורה חדשה כאן
TARGETS: list[Target] = [DatabaseTarget(), MarkedPdfTarget(), NotesTarget(), GradesCsvTarget(), MoodleTableTarget(),
                         StatsTarget()]


def connect_database(store: GradeStore | None) -> None:
    """מחבר את מסד הנתונים (או מנתק, עם None). store צריך save_grade(edit: GradeEdit)."""
    for t in TARGETS:
        if isinstance(t, DatabaseTarget):
            t.store = store


def connect_stats(build: Callable[..., object] | None) -> None:
    """מחבר את מסד הנתונים הסטטיסטי (או מנתק, עם None): build(assignment_dir, by=None), כמו stats.build.
    אחרי כל עריכה (יעד optional) ובסוף כל ריצת בדיקה (grade.grade_assignment)."""
    for t in TARGETS:
        if isinstance(t, StatsTarget):
            t.build = build


def stats_builder() -> Callable[..., object] | None:
    """מה ש-connect_stats חיבר, או None."""
    return next((t.build for t in TARGETS if isinstance(t, StatsTarget) and t.build is not None), None)


def connect_moodle_table(build: Callable[[Path], object] | None) -> None:
    """מחבר את טבלת הציונים למודל (או מנתק, עם None): build(assignment_dir), כמו moodle_table.build.
    אחרי כל עריכה (יעד שאינו optional) ובסוף כל ריצת בדיקה (grade.grade_assignment)."""
    for t in TARGETS:
        if isinstance(t, MoodleTableTarget):
            t.build = build


def moodle_table_builder() -> Callable[[Path], object] | None:
    """מה ש-connect_moodle_table חיבר, או None."""
    return next((t.build for t in TARGETS if isinstance(t, MoodleTableTarget) and t.build is not None), None)


# ---------- הפונקציה ----------
def kind_of(old: dict) -> str:
    """edit: לעבודה כבר יש ציון. review: היא מחכה בתור הבדיקה הידנית. first: אין לה ציון (הבדיקה נכשלה)."""
    if not (old.get("grade") or "").strip():
        return "first"
    if (old.get("review") or "").strip() and not grades.is_approved(old):
        return "review"
    return "edit"


def needs_reason(old: dict) -> bool:
    """הסיבה לשינוי רשות (אורי, 2026-12-16). כשכותבים אותה היא נרשמת ביומן עם השינוי."""
    return False


def history_all(assignment_dir: Path) -> list[dict]:
    """כל עריכות הציון של המטלה, מהישנה לחדשה."""
    return [e for e in activity_log.read(assignment_dir) if e.get("action") in (ACTION, ACTION_FAILED)]


def history(assignment_dir: Path, number: str) -> list[dict]:
    """כל העריכות של עבודה, מהישנה לחדשה (גם אלה שלא הגיעו לכל המקומות)."""
    n = g_.number_key(number)
    return [e for e in activity_log.read(assignment_dir, number=n) if e.get("action") in (ACTION, ACTION_FAILED)]


def edit_grade(assignment_dir: Path, number: str, points: list, comments: list, feedback: str, by: str,
               reason: str = "", mistakes: list | None = None, targets: list[Target] | None = None,
               marks: list | None = None, submitted: list | None = None) -> dict:
    """עורכת ציון של עבודה אחת ומעדכנת אותו בכל היעדים (ראו בראש הקובץ). מחזירה {number, grade, from, updated}.
    marks: סימונים שאדם שינה בבדיקה הידנית, `[{"i": מקום הסימון ברשימה, "x0", "y0", "x1", "y1"}]` (אלפיות של העמוד):
    מלבן שהוזז או שגודלו שונה נשמר ב-Grading notes כ-fixed ומצויר ב-PDF המסומן בדיוק שם; עם `"text"` ההערה של הסימון
    מוחלפת בנוסח של האדם, ועם `"remove": true` הסימון נמחק מהעבודה. `"at": [x0, y0, x1, y1]` (אלפיות של עמוד העבודה, x
    מעל 1000 הוא השוליים): ההערה עצמה תיכתב שם; `[]` מחזיר אותה למקום שהמערכת בוחרת.
    submitted: במטלה שהציון שלה במודל נקבע לפי מה שהוגש (grades.course_policy): לכל סעיף במחוון, האם הוגש, כמו שהאדם
    קבע. ציון הקורס מחושב מחדש לפיו (הכול False: 0, הגשה לא תקינה). בלעדיו ציון הקורס נשאר כמו שהיה."""
    n = g_.number_key(number)
    files = g_.submission_files(assignment_dir)
    if n not in files:
        raise g_.GradingError(f"אין הגשה {n} בתיקייה \"{paths.TO_GRADE}\".")
    ctx = g_.load_context(assignment_dir, send_solution=False)
    g_.require_rubric(ctx)
    if not isinstance(points, list) or len(points) != len(ctx.questions):
        raise g_.GradingError(f"צריך ניקוד לכל אחת מ-{len(ctx.questions)} השאלות.")
    pts = [g_._round_half_up(g_._num(p)) for p in points]
    over = [f"{q.label}: {g_._pts(p)} מתוך {g_._pts(q.points)}" for p, q in zip(pts, ctx.questions) if p > q.points]
    if over:  # לא חותכים בשקט: מי שמאשר רואה שהניקוד עובר את המחוון
        raise g_.GradingError(f"הניקוד עובר את המכוון ({'; '.join(over)}). {g_.RUBRIC_RULE}")
    texts = [str(c or "").strip()[:500] for c in (comments if isinstance(comments, list) else [])]
    texts = (texts + [""] * len(pts))[:len(pts)]
    picked = [g_._mistakes(m) for m in mistakes] if isinstance(mistakes, list) and len(mistakes) == len(pts) else None
    names = g_.student_names(assignment_dir).get(n, [])
    why = g_.scrub(" ".join(str(reason or "").split())[:MAX_REASON], names)
    # the pages of the work, for a new note: counted before the lock, since building the submission's PDF takes a while
    # and the files are known already (2026-12-21, the new interface's final review)
    pages = _pages_for(marks, files[n])
    with g_._write_lock:
        old = g_.read_grades(assignment_dir).get(n, {})
        kind = kind_of(old)
        note = g_.read_notes(assignment_dir, n)
        note, moved = _move_marks(note, marks, names, pages)
        handed = _submitted(submitted, ctx, len(pts))
        if handed is not None:
            note = {**note, "submitted": handed}
        graded = g_.Graded(pts, texts, g_.compute_grade(pts, ctx), str(feedback or "").strip()[:3000],
                           [g_.Mark(**{k: m[k] for k in m if k in _MARK_KEYS}) for m in note.get("marks") or []
                            if isinstance(m, dict) and _BOX_KEYS <= set(m)],
                           mistakes=picked or note.get("mistakes") or [],
                           places=[g_.Mark(**m) for m in note.get("places") or []
                                   if isinstance(m, dict) and set(m) == {"page", "x0", "y0", "x1", "y1", "text"}],
                           submitted=[x is True for x in note.get("submitted") or []], typed=note.get("typed") is True)
        # saved without a text (grade.py, write_notes): asking for one dropped them all, and with them every "טוב מאוד" (0177, 30.12)
        spot = _BOX_KEYS - {"text"}
        graded.right_lines = [g_.Mark(text="", **{k: m[k] for k in (*spot, "part")}) for m in note.get("right_lines") or []
                              if isinstance(m, dict) and spot | {"part"} <= set(m)]
        if ctx.sheet:   # drawn again as it was (calculus.py): the signs at the final answers, and a work that was not graded
            graded.answers = [g_.Mark(**{k: m[k] for k in (*_BOX_KEYS, "text")}) for m in note.get("answers") or []
                              if isinstance(m, dict) and _BOX_KEYS | {"text"} <= set(m)]
            graded.printed = note.get("printed") is True
            graded.not_graded = "" if any(pts) else str(note.get("not_graded") or "")
        # ציון הקורס לא תלוי בניקוד (מה שהוגש, מוקלדת, העתקה): העמוד הראשון שמצויר מחדש אומר את אותו ציון קורס
        graded.course = note.get("course_grade") if isinstance(note.get("course_grade"), (int, float)) else None
        graded.course_why = str(note.get("course_why") or "")
        course_was = graded.course
        if handed is not None:  # the person said what was handed in: the course grade follows it
            g_.course_grade(graded, ctx, grades.identical(assignment_dir).get(n))
            note = {**note, "course_grade": graded.course, "course_why": graded.course_why}
        graded.technical_note = str(note.get("technical_note") or "")  # the note on the grade page stays through an edit
        graded.pasted_note = str(note.get("pasted_note") or "")
        g_.scrub_graded(graded, names)
        # graded_at עד המיקרו-שנייה: שתי עריכות באותה שנייה (שני אנשים, או אחד שתיקן מיד) - האחרונה גוברת במיזוג
        at = datetime.now().isoformat(timespec="microseconds")
        edit = GradeEdit(assignment_dir, n, ctx, graded, files[n], old, note, by, at, why, kind)
        base = {"number": n, "from": edit.old_grade, "to": edit.new_grade, "points_from": old.get("points") or None,
                "points_to": ";".join(g_._pts(p) for p in pts), "reason": why, "kind": kind,
                **({"marks_moved": moved} if moved else {}),
                **({"course_from": course_was, "course_to": graded.course} if graded.course != course_was else {})}
        updated: list[str] = []
        not_updated: list[dict] = []  # יעדים optional שנכשלו: העריכה נשמרה, והם יתעדכנו בפעם הבאה
        for t in (TARGETS if targets is None else targets):
            if not t.enabled():
                continue
            try:
                t.apply(edit)
            except Exception as e:
                if getattr(t, "optional", False):
                    not_updated.append({"target": t.name, "error": str(e)[:300]})
                    continue
                activity_log.record(assignment_dir, ACTION_FAILED, by, **base, updated=updated, failed=t.name,
                                    error=str(e)[:500])
                done = ", ".join(_label(x, targets) for x in updated) or "בשום מקום"
                raise EditIncomplete(f"הציון של עבודה {n} לא עודכן ב{t.label}: {e}. עודכן: {done}. "
                                     "אפשר לשמור שוב.", updated, t.name) from e
            updated.append(t.name)
        activity_log.record(assignment_dir, ACTION, by, **base, updated=updated,
                            **({"not_updated": not_updated} if not_updated else {}))
    out = {"number": n, "grade": edit.new_grade if graded.grade is None else graded.grade, "from": edit.old_grade, "updated": updated}
    if not_updated:
        out["not_updated"] = [_label(x["target"], targets) for x in not_updated]
    if marks:  # האתר שלח סימונים שהשתנו: כמה מהם נשמרו (מערכת ישנה לא עונה על זה, והאתר אומר שהם לא נשמרו)
        out["marks_moved"] = moved
    if handed is not None:
        out["course_grade"] = graded.course
    return out


def _number(v) -> bool:
    """מספר של ממש: לא True/False, לא מחרוזת, לא NaN ולא אינסוף (json.loads מקבל את שניהם)."""
    try:
        return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)
    except OverflowError:
        return False


MAX_NOTE = 500  # כמו ההערה לשאלה


def _submitted(submitted: list | None, ctx, count: int) -> list[bool] | None:
    """מה שהאדם קבע שהוגש, לכל סעיף במחוון. None: לא נשלח, או שלמטלה אין ציון קורס לפי מה שהוגש."""
    if submitted is None or ctx.policy is None:
        return None
    if not isinstance(submitted, list) or len(submitted) != count or not all(isinstance(x, bool) for x in submitted):
        raise g_.GradingError("הסימון של מה שהוגש לא תקין.")
    return list(submitted)


def _pages_for(marks: list | None, files: list[Path]) -> int | None:
    """כמה עמודים יש לעבודה כמו שהצייר רואה אותה (אחרי חיתוך עמוד ארוך), כשיש הערה חדשה לבדוק מולם. None: אין צורך,
    או שאי אפשר לפתוח או לקרוא את הקבצים (אז אין גבול עליון)."""
    if not isinstance(marks, list) or not any(isinstance(m, dict) and m.get("add") is True for m in marks):
        return None
    try:
        data, _ = g_.submission_pdf(files, guard=False)
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            return doc.page_count or None
    except (RuntimeError, ValueError, OSError):  # OSError: a file that can't be read (OneDrive, permissions)
        return None


def _new_mark(item: dict, names: list[str] | tuple, pages: int | None = None) -> dict:
    """הערה חדשה שאדם הוסיף: עמוד, מלבן, טקסט, סעיף והנקודות שהיא לוקחת. לא תקין: GradingError."""
    bad = g_.GradingError("הסימונים שהוזזו לא תקינים.")
    page, text, part, deduct = item.get("page"), item.get("text"), item.get("part", ""), item.get("deduct")
    raw = [item.get(k) for k in ("x0", "y0", "x1", "y1")]
    if isinstance(page, bool) or not isinstance(page, int) or page < 1 or (pages is not None and page > pages) or not all(_number(v) for v in raw) \
            or not (isinstance(text, str) and text.strip()) or not isinstance(part, str) \
            or not (_number(deduct) and 0 <= deduct <= 100):
        raise bad
    box = [min(1000.0, max(0.0, float(v))) for v in raw]
    if box[2] - box[0] < 5 or box[3] - box[1] < 5:
        raise bad
    said = g_.plain(g_.scrub(" ".join(text.split())[:MAX_NOTE], list(names)))
    if not said:
        raise bad
    return {"page": page, "x0": round(box[0], 1), "y0": round(box[1], 1), "x1": round(box[2], 1), "y1": round(box[3], 1),
            "text": said, "part": part, "deduct": deduct, "fixed": True}


def _move_marks(note: dict, marks: list | None, names: list[str] | tuple = (), pages: int | None = None) -> tuple[dict, int]:
    """ה-note עם הסימונים שאדם שינה, וכמה השתנו באמת: מלבן שהוזז (fixed), הערה שנכתבה מחדש (text) וסימון שנמחק
    (remove). קלט לא תקין: GradingError, ושום דבר לא נשמר."""
    if not marks:
        return note, 0
    listed = note.get("marks")
    old = [m for m in listed if isinstance(m, dict)] if isinstance(listed, list) else []
    # כל סימון פעם אחת לכל היותר: רשימה ארוכה מהסימונים שיש, או אותו סימון פעמיים, אינה מהאתר
    # הערה שאדם הוסיף ("add") אינה סימון שיש: היא לא נספרת באורך הרשימה
    if not isinstance(marks, list):
        raise g_.GradingError("הסימונים שהוזזו לא תקינים.")
    edits = [m for m in marks if not (isinstance(m, dict) and m.get("add") is True)]
    if len(edits) > len(old):
        raise g_.GradingError("הסימונים שהוזזו לא תקינים.")
    new, moved, seen, gone, added = [dict(m) for m in old], 0, set(), set(), []
    for item in marks:
        if not isinstance(item, dict):
            raise g_.GradingError("הסימונים שהוזזו לא תקינים.")
        if item.get("add") is True:
            added.append(_new_mark(item, names, pages))
            moved += 1
            continue
        deduct = item.get("deduct")
        if deduct is not None and not (_number(deduct) and 0 <= deduct <= 100):
            raise g_.GradingError("הסימונים שהוזזו לא תקינים.")
        i, raw = item.get("i"), [item.get(k) for k in ("x0", "y0", "x1", "y1")]
        text = item.get("text")
        if isinstance(i, bool) or not isinstance(i, int) or i in seen or not 0 <= i < len(old) \
                or not _BOX_KEYS <= set(old[i]) or not all(_number(v) for v in raw) \
                or not (text is None or (isinstance(text, str) and text.strip())) \
                or item.get("remove") not in (None, False, True):
            raise g_.GradingError("הסימונים שהוזזו לא תקינים.")
        seen.add(i)
        box = [min(1000.0, max(0.0, float(v))) for v in raw]
        if box[2] - box[0] < 5 or box[3] - box[1] < 5:
            raise g_.GradingError("הסימונים שהוזזו לא תקינים.")
        was = [old[i][k] for k in ("x0", "y0", "x1", "y1")]
        # was: איפה הסימון היה בדף של מי שהזיז. הסימון נמצא במקום אחר (העבודה נבדקה מחדש, מישהו אחר הזיז): לא נוגעים,
        # כי המקום ברשימה כבר לא מצביע על אותו סימון
        shown = item.get("was")
        if shown is not None and not (isinstance(shown, list) and len(shown) == 4 and all(
                _number(s) and _number(w) and abs(s - w) < 0.5 for s, w in zip(shown, was))):
            raise g_.GradingError("העבודה השתנתה מאז שהדף נפתח, והסימונים שהוזזו כבר לא אותם סימונים. "
                                  "רעננו את הדף והזיזו שוב.")
        if item.get("remove") is True:
            gone.add(i)
            moved += 1
            continue
        changed = False
        if not all(_number(w) and abs(w - b) < 0.5 for w, b in zip(was, box)):
            new[i].update(x0=round(box[0], 1), y0=round(box[1], 1), x1=round(box[2], 1), y1=round(box[3], 1), fixed=True)
            changed = True
        if text is not None:
            # the same last touch as a note Claude wrote (A^-1 -> A⁻¹): the marked PDF draws the text as it is
            said = g_.plain(g_.scrub(" ".join(text.split())[:MAX_NOTE], list(names)))
            if said and said != " ".join(str(old[i].get("text") or "").split()):
                new[i]["text"] = said
                changed = True
        if item.get("at") is not None:
            at = _note_place(item["at"])
            if at != (old[i].get("at") or []):
                new[i].pop("at", None)
                new[i].update({"at": at} if at else {})
                changed = True
        if new[i].get("at") and new[i]["text"] != old[i].get("text"):
            new[i]["at"] = [*new[i]["at"][:3], new[i]["at"][1]]   # other words need another height (grade._person_spot)
        if deduct is not None and deduct != old[i].get("deduct"):
            new[i]["deduct"] = deduct
            changed = True
        moved += changed
    if not moved:
        return note, 0
    return {**note, "marks": [m for i, m in enumerate(new) if i not in gone] + added}, moved


MAX_AT = 1500.0   # how far right a note may stand: the margin of a page (grade.MARGIN), and some


def _note_place(raw) -> list[float]:
    """Where a person put a note ("at" of a mark): [x0, y0, x1, y1] in thousandths of the page itself, or [] for the
    place the system chooses. Not valid: GradingError."""
    if raw == []:
        return []
    if not isinstance(raw, list) or len(raw) != 4 or not all(_number(v) for v in raw):
        raise g_.GradingError("המקום של ההערה לא תקין.")
    x0, x1 = (round(min(MAX_AT, max(0.0, float(raw[i]))), 1) for i in (0, 2))
    y0, y1 = (round(min(1000.0, max(0.0, float(raw[i]))), 1) for i in (1, 3))
    if x1 - x0 < 20 or y1 < y0:
        raise g_.GradingError("המקום של ההערה לא תקין.")
    return [x0, y0, x1, y1]


def _label(name: str, targets: list[Target] | None) -> str:
    return next((t.label for t in (TARGETS if targets is None else targets) if t.name == name), name)
