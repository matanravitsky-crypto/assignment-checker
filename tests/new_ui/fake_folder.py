"""A made-up shared folder for the new interface (website/new): for its tests and for trying its screens against the
real server (tests/new_ui/serve.py). Product code never imports it.

    build(target, work_root=None) -> target / "Exercise Checking System"

The layout of the data folder since #201 (CLAUDE.md, "Years and semesters"): <year>/<semester>/<course>/<assignment>.
Two years, 2025-2026 and 2026-2027, each with its three semesters A, B and C (most of them empty, as
moodle/new_folders.open_years opens them), and:
2026-2027/A/Linear Algebra (the semester of the last pull):
  "Assignment 0 - Sets and Complex Numbers": 24 works, all graded by the real grading.grade_assignment with
          a fake Claude (fake_answer): points, marks and "needs a person" vary; 14 graded by ME and 10 by OTHER,
          4 approved, 2 of them returned to Moodle, 4 wait for a person (an unreadable part).
          It has two open remarks on its rubric by OTHER (write_remarks: Rubric remarks/): the approve phase's remarks
          panel lists them, "לכנס את הוועדה" runs a round with fake_role and its patches can be ticked.
          Its works 0011 and 0012 are the same file: the copying check ran, with that one strong pair.
          Its grading skill is published (write_skill: the package in the course's Grading skills folder, assembled into
          the temp tree's "installed skills", never ~/.claude/skills) and then its Rubric.md changed: the rubric screen says
          "הסקיל מאחור" with "לבנות שוב", and a course-settings save lists it.
          Its rubric was delivered after the works were graded: the unapproved works show "N עבודות לא מאושרות נבדקו במחוון
          קודם" on the grade page and in the approved phase, 10 of them (OTHER's) only counted by holder, and 0013 has no
          fingerprint at all ("unknown", behind a checkbox).
          Item 23 (write_learned_edits): 3 of its approved works (0001, 0002, 0016) have a later `grade_edit` that lowered the same
          question (the last one) by 5 points, with a reason or two: course settings shows "הצעות לכללים" with one proposal from them.
          It holds a pull lock of OTHER that is two hours old (STUCK_LOCK): the integrity banner and the admin's fix.
  "Assignment 1 - Vectors": 18 works pulled, none graded, 5 of them taken by OTHER. The last pull of the folder.
          OTHER holds its pull (the page offers "העבר אליי"). It has a built draft of a rubric (made-up rubric.json for
          its three questions, Rubric.md and a placeholder Rubric.pdf rendered from it, step "approve"): the rubric
          screen shows the table editor and the approval; nothing is delivered. Its draft waits at the step "dilemmas" with 3 open
          new-grader dilemmas and 2 decided (write_dilemmas; one for the assignment, one for the whole course, which is the other proposal of
          course settings): "דלג לאישור" goes on to the table editor. It has everything a build
          needs (exercise sheet, official solution, confirmed points, 18 works): throw the draft away and "בניית מחוון מעבודות"
          builds one with `fake_role` (the test server's Claude) in a few seconds.
          With `work_root` (the rubric engine's local work folder, RUBRIC_WORK of the test server), 2 of its works were graded
          by that draft as the samples phase grades them (write_samples): "המשך ל-5 עבודות לדוגמה" shows them, each opens read
          only with its marks, and "מה לא נכון כאן?" adds a remark of source "sample". Never written without `work_root`.
  "Assignment 3 - Linear Equations": Moodle's grade by what was handed in ("moodle_grade" basis submission, per_question
          any); 8 works, all graded by ME, two of them (PART_HANDED) did not hand in their last question. Its rubric was approved
          before the grading, so the 8 works count as graded by the current rubric: the approved phase's calibration panel
          ("כיול מ-8 עבודות שנבדקו", "לכיול ←", the cost) is enabled; Assignment 0's says how many works are missing.
  "Assignment 2": opened ahead by the site's "הוספה" (details with no Moodle id): the server shows it as empty.
2026-2027/A/Discrete Mathematics: an empty course folder.
2025-2026/B/Linear Algebra, the same course a semester earlier: "Assignment 0 - Sets and Complex Numbers" with 6 works
  pulled and none graded, and course settings of its own (OTHER saved "strict"), so the pickers have another
  semester to switch to and the settings show they are per semester.

Every name is made up (CLAUDE.md), students are numbers only, and no file holds a name, an ID number or an email:
the key's participant ids and the Moodle ids are invented, and its "original folder" carries a number, not a name.
"""
from __future__ import annotations

import contextlib
import csv
import itertools
import json
import os
import random
import re
import time
from pathlib import Path

import pymupdf

from grading import grade as grading
from copying import check as copying
from moodle import claims, course_settings, new_folders, paths, upload_log
from tests.fakes import fake_role          # the build's made-up Claude (rubric/build.py roles): serve.py puts it in dashboard/new_rubric_jobs.py

SYSTEM = "Exercise Checking System"
LA, DM = "Linear Algebra", "Discrete Mathematics"
YEARS = ("2025-2026", "2026-2027")
PERIOD, EARLIER = "2026-2027/A", "2025-2026/B"                   # <year>/<semester>
LA_ID, DM_ID, EARLIER_ID = f"{PERIOD}/{LA}", f"{PERIOD}/{DM}", f"{EARLIER}/{LA}"  # course ids (paths.course_id)
GRADED = "Assignment 0 - Sets and Complex Numbers"
PULLED = "Assignment 1 - Vectors"
EMPTY_SLOT = 2
EMPTY = f"Assignment {EMPTY_SLOT}"
POLICY = "Assignment 3 - Linear Equations"                       # Moodle's grade by what was handed in, all graded by ME
N_POLICY = 8
PART_HANDED = {"0003", "0006"}                                   # these two did not hand in their last question
EARLIER_HW = GRADED                                              # the same assignment, a semester earlier
ME, OTHER = "מתן", "יוסי"
N_GRADED, N_PULLED, N_EARLIER = 24, 18, 6
COPIED = ("0011", "0012")                                        # Assignment 0: the second file is the first one's bytes
STUCK_LOCK = f"{OTHER} (LAPTOP-2) pid=4242"                       # a pull lock as moodle/lock.py writes it ("<user> (<host>) pid=<pid>")
EARLIER_LEVEL = "strict"                                       # the earlier semester's course settings

MINE = [f"{i:04d}" for i in range(1, 15)]            # graded by ME
THEIRS = [f"{i:04d}" for i in range(15, N_GRADED + 1)]  # graded by OTHER
UNREADABLE = {"0003", "0008", "0017", "0021"}        # a part nobody can read: waits for a person
APPROVED = {"0001": ME, "0002": ME, "0005": ME, "0016": OTHER}
RETURNED = ["0001", "0002"]
UNKNOWN_FP = "0013"                                  # its notes have no rubric_fp (graded before notes carried one)
TAKEN_BY_OTHER = [f"{i:04d}" for i in range(14, N_PULLED + 1)]  # in Assignment 1

RUBRIC0 = [
    {"label": "דף קבוצות 11", "points": 25, "deductions": [{"text": "חסר נימוק להכלה", "points": 5}]},
    {"label": "דף קבוצות 12", "points": 25, "deductions": [{"text": "הפרכה בלי דוגמה נגדית", "points": 10}]},
    {"label": "דף מספרים מרוכבים 6", "points": 25, "deductions": [{"text": "טעות חישוב בצורה הקוטבית", "points": 3}]},
    {"label": "דף מספרים מרוכבים 7", "points": 25, "deductions": [{"text": "חסר שורש אחד מבין השורשים", "points": 5}]},
]
RUBRIC1 = [
    {"label": "דף וקטורים 3", "points": 30, "deductions": [{"text": "מכפלה סקלרית שגויה", "points": 5}]},
    {"label": "דף וקטורים 5", "points": 30, "deductions": [{"text": "חסר נימוק לאי-תלות", "points": 5}]},
    {"label": "דף וקטורים 8", "points": 40, "deductions": [{"text": "טעות בהיטל", "points": 5}]},
]
# The made-up wording of Assignment 0's questions, as the rubric builder keeps it in פדגוגי/Working notes/rubric.json
# (report/sources.py reads it): per rubric question the title (what was asked), the final answer and the solution lines.
# The server's api/reference shows them (the made-up folder has no lecturer tex), so the wording panel has something to edit.
WORDING = {
    "דף קבוצות 11": ("הוכיחו כי $A \\cap B \\subseteq A$ לכל שתי קבוצות.", "$A \\cap B \\subseteq A$", "x \\in A \\cap B \\Rightarrow x \\in A"),
    "דף קבוצות 12": ("הפריכו: אם $A \\cup B = A \\cup C$ אז $B = C$.", "$A = \\{1\\},\\ B = \\emptyset,\\ C = \\{1\\}$", "A \\cup B = A = A \\cup C,\\ B \\ne C"),
    "דף מספרים מרוכבים 6": ("רשמו את $z = 1 + i$ בצורה קוטבית.", "$z = \\sqrt{2}\\,e^{i\\pi/4}$", "|z| = \\sqrt{2},\\ \\arg z = \\pi/4"),
    "דף מספרים מרוכבים 7": ("מצאו את כל הפתרונות של $z^4 = -4$.", "$z = \\pm 1 \\pm i$", "z^4 = 4 e^{i\\pi} \\Rightarrow z = \\sqrt{2}\\,e^{i(\\pi + 2\\pi k)/4}"),
}
COMMENTS = ["חסר נימוק", "טעות חישוב בשורה השנייה", "ההכלה בכיוון אחד בלבד", "חסר מקרה של קבוצה ריקה",
            "הזווית בצורה הקוטבית שגויה"]
FEEDBACK = ["עבודה טובה ומסודרת.", "רוב הפתרונות נכונים, שימו לב לנימוקים.", "כדאי לבדוק שוב את החישובים.",
            "עבודה יפה. חסרים נימוקים בכמה מקומות."]

TOPS = (100, 550)  # where each question of a page starts, in thousandths of the page (fake_answer marks there)
LINES = ["A ∩ B ⊆ A, כי כל x ∈ A ∩ B שייך גם ל-A.", "נראה הכלה בכיוון השני: x ∈ A ∪ B ⇒ x ∈ A או x ∈ B.",
         "z = 1 + i = √2·(cos 45° + i·sin 45°)", "z⁴ = 4·(cos 180° + i·sin 180°) = −4", "לכן הטענה נכונה."]

_FONTS = Path("C:/Windows/Fonts")
_CSS = "@font-face {font-family: heb; src: url(arial.ttf);} * {font-family: heb, sans-serif; font-size: 13px; line-height: 1.6;}"


def fake_answer(seed: int, rubric: list[dict] = RUBRIC0, unreadable: bool | None = None,
                not_handed: tuple[int, ...] = ()) -> str:
    """What a fake Claude answers for one work, in the grading schema (tests/grading/test_grade.py answer()). The same
    seed gives the same answer. Points, marks and the feedback vary with it; `unreadable` (default: one seed in six)
    asks for a person, the only kind the grading code queues; `not_handed` are the indexes of the questions the work
    did not hand in ("submitted": False)."""
    rnd = random.Random(seed)
    unreadable = (seed % 6 == 2) if unreadable is None else unreadable
    questions, marks = [], []
    for i, q in enumerate(rubric):
        lost = rnd.choice([0, 0, 0, 2, 3, 5, 8, 12])
        page, y0 = 1 + i // 2, TOPS[i % 2]  # two questions a page, where work_pdf writes them
        comment = rnd.choice(COMMENTS) if lost else "נכון"
        questions.append({"label": q["label"], "points": q["points"] - lost, "comment": comment, "submitted": i not in not_handed,
                          "page": page, "x0": 80, "y0": y0, "x1": 920, "y1": y0 + 200})
        if lost:
            marks.append({"page": page, "x0": 100, "y0": y0 + 50, "x1": 900, "y1": y0 + 110, "text": comment,
                          "part": q["label"], "deduct": lost})
    why = f"סעיף {rubric[-1]['label']} בעמוד 2 לא קריא גם בהגדלה." if unreadable else ""
    return json.dumps({"questions": questions, "feedback": rnd.choice(FEEDBACK), "annotations": marks,
                       "needs_review": unreadable, "review_reason": why, "review_kind": "unreadable" if unreadable else ""},
                      ensure_ascii=False)


def work_pdf(number: str, title: str, pages: int = 2) -> bytes:
    """A typed "submission": two questions a page, a few lines of math each, and the work's number. No name."""
    doc = pymupdf.open()
    archive = pymupdf.Archive(str(_FONTS)) if (_FONTS / "arial.ttf").exists() else None
    for p in range(pages):
        page = doc.new_page()
        h = page.rect.height
        page.insert_htmlbox(pymupdf.Rect(50, 20, 545, 70), f'<div dir="rtl"><b>{title}</b> · עבודה {number}</div>',
                            css=_CSS, archive=archive)
        for k, top in enumerate(TOPS):
            n = 2 * p + k + 1
            lines = "".join(f"<p>{LINES[(n + j) % len(LINES)]}</p>" for j in range(5))
            page.insert_htmlbox(pymupdf.Rect(50, h * top / 1000, 545, h * (top + 300) / 1000),
                                f'<div dir="rtl"><b>שאלה {n}</b>{lines}</div>', css=_CSS, archive=archive)
    doc.subset_fonts()
    data = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return data


def _material_pdf(title: str, pages: int) -> bytes:
    """A made-up exercise sheet or official solution: a few pages, a heading and one line each. No name."""
    doc = pymupdf.open()
    for i in range(1, pages + 1):
        doc.new_page(width=595, height=842).insert_text((72, 100), f"{title} - page {i} of {pages}", fontsize=14)
    try:
        return doc.tobytes()
    finally:
        doc.close()


@contextlib.contextmanager
def _as(name: str):
    """GRADER_NAME for a moment: an approval is written into the file of whoever is "on this computer"."""
    old = os.environ.get("GRADER_NAME")
    os.environ["GRADER_NAME"] = name
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("GRADER_NAME", None)
        else:
            os.environ["GRADER_NAME"] = old


def _questions(rubric: list[dict]) -> list[dict]:
    sheets: dict[str, list[int]] = {}
    for q in rubric:
        sheet, num = q["label"].rsplit(" ", 1)
        sheets.setdefault(sheet, []).append(int(num))
    return [{"sheet": s, "numbers": nums} for s, nums in sheets.items()]


def _assignment(course_dir: Path, folder: str, details: dict, pulled: str, count: int, seed: int) -> Path:
    a = course_dir / folder
    for sub in (paths.TO_GRADE, paths.MARKED, paths.UPLOAD):
        (a / sub).mkdir(parents=True, exist_ok=True)
    (a / paths.INFO).write_text(json.dumps(details, ensure_ascii=False, indent=2), encoding="utf-8")
    rnd = random.Random(seed)
    pids = rnd.sample(range(200000, 299999), count)
    rows = []
    for i, pid in enumerate(pids, start=1):
        n = f"{i:04d}"
        (a / paths.TO_GRADE / f"{n}.pdf").write_bytes(work_pdf(n, details["title"]))
        rows.append({"number": n, "anon_file": f"{n}.pdf", "participant_id": str(pid),
                     "original_folder": f"Student {n}_{pid}_assignsubmission_file", "original_file": "hw.pdf"})
    with (a / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["number", "anon_file", "participant_id", "original_folder", "original_file"])
        w.writeheader()
        w.writerows(rows)
    with (a / paths.PULL_LOG).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["pulled_at", "by", "students", "new", "files", "parts", "partial"])
        w.writeheader()
        w.writerow({"pulled_at": pulled, "by": f"{OTHER} (PC)", "students": count, "new": count,
                    "files": count, "parts": 1, "partial": ""})
    return a


def _details(moodle_id: str, folder: str, title: str, rubric: list[dict], due: str, by_submission: bool = False) -> dict:
    return {**({"moodle_grade": {"basis": "submission", "per_question": "any"}} if by_submission else {}),"id": moodle_id, "course": LA, "course_id": "90417", "name": folder, "title": title,
            "course_title": "אלגברה לינארית", "questions": _questions(rubric),
            "submission_rules": ["כתב יד, קובץ PDF אחד", "כל שאלה בעמוד משלה"], "max_grade": 100,
            "rubric": {"questions": rubric}, "due": due}


def build(target: Path, work_root: Path | None = None) -> Path:
    """The made-up data folder under `target`. Returns `target / "Exercise Checking System"`. `work_root`: the rubric engine's
    local work folder of this made-up computer (RUBRIC_WORK), where the sample works of Assignment 1 are written; None = none."""
    root = Path(target) / SYSTEM
    root.mkdir(parents=True, exist_ok=True)
    new_folders.open_years(root, YEARS[0], YEARS[-1])
    la, dm = root / LA_ID, root / DM_ID
    dm.mkdir(parents=True, exist_ok=True)

    a0 = _assignment(la, GRADED, _details("99000001", GRADED, "הגשה 0 - קבוצות ומספרים מרוכבים", RUBRIC0,
                                          "2026-11-20T23:59:00"), "2026-11-21T00:12:00", N_GRADED, seed=7)
    first, second = COPIED  # a copied work: the same file, as the copying check finds it
    (a0 / paths.TO_GRADE / f"{second}.pdf").write_bytes((a0 / paths.TO_GRADE / f"{first}.pdf").read_bytes())
    # what #details shows as already filed: the exercise sheet (3 pages) in פדגוגי and the official solution (2 pages) next to the details
    sheet = a0 / paths.PEDAGOGY[1] / "Exercise sheet 1 - Sets.pdf"
    sheet.parent.mkdir(parents=True, exist_ok=True)
    sheet.write_bytes(_material_pdf("Exercise sheet 1 - Sets", 3))
    (a0 / grading.SOLUTION).write_bytes(_material_pdf("Official solution", 2))
    for who, numbers in ((ME, MINE), (OTHER, THEIRS)):
        for n in numbers:
            seed = int(n)
            grading.grade_assignment(a0, [n], who=who, parallel=1,
                                     ask=lambda req, s=seed, u=(n in UNREADABLE): fake_answer(s, RUBRIC0, u))
    write_approved_rubric(a0, RUBRIC0)    # approved after the works were graded, as in the real order of things
    write_reference_edits(a0, RUBRIC0)
    write_remarks(a0)
    write_skill(a0, root, Path(target) / "installed skills")
    for n, who in APPROVED.items():
        note = json.loads((a0 / paths.NOTES / f"{n}.json").read_text(encoding="utf-8"))
        row = grading.read_grades(a0)[n]
        points = [float(p) for p in row["points"].split(";")]
        with _as(who):
            grading.save_review(a0, n, points, note.get("comments") or [], row.get("feedback") or "", by=f"{who} (PC)")
    write_learned_edits(a0)
    # item 21: the works were graded before the rubric was delivered and the skill was behind, so every note carries an older
    # rubric_fp and the unapproved works show as "graded by an older rubric". One work (0013, mine) is from before notes carried one
    note_path = grading.notes_path(a0, UNKNOWN_FP)
    note = json.loads(note_path.read_text(encoding="utf-8"))
    note.pop("rubric_fp")
    note_path.write_text(json.dumps(note, ensure_ascii=False, indent=1), encoding="utf-8")
    # a pull of OTHER that died two hours ago: moodle/lock.py's text, and a time past LOCK_MINUTES, so datastore.doctor
    # reports a stuck lock (the integrity banner, and the admin's fix that removes it)
    lock = a0 / paths.PULL_LOCK
    lock.write_text(STUCK_LOCK, encoding="utf-8")
    two_hours_ago = time.time() - 2 * 3600
    os.utime(lock, (two_hours_ago, two_hours_ago))
    log = a0 / paths.UPLOAD / upload_log.LOG_FILE
    with log.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=upload_log.LOG_FIELDS)
        w.writeheader()
        for n in RETURNED:
            marked = a0 / paths.MARKED / f"{n}.pdf"
            w.writerow({"number": n, "file": marked.name, "sha256": upload_log.file_hash(marked),
                        "zip": "Graded - part 01.zip", "uploaded_at": "2026-12-01T10:30:00", "by": f"{ME} (PC)"})

    a3 = _assignment(la, POLICY, _details("99000004", POLICY, "הגשה 3 - מערכות משוואות לינאריות", RUBRIC0,
                                          "2026-11-27T23:59:00", by_submission=True), "2026-11-28T00:10:00", N_POLICY, seed=17)
    # item 22: its rubric was delivered and approved BEFORE the works were graded, so all of its 8 notes carry the fingerprint of the
    # rubric that grades now: the approved phase's calibration panel is enabled (every submission graded). Assignment 0's works are
    # older than its rubric: the same panel says "עוד 24 עבודות" there
    write_approved_rubric(a3, RUBRIC0)
    for i in range(1, N_POLICY + 1):
        n = f"{i:04d}"
        last = (len(RUBRIC0) - 1,) if n in PART_HANDED else ()
        grading.grade_assignment(a3, [n], who=ME, parallel=1,
                                 ask=lambda req, s=i, x=last: fake_answer(s, RUBRIC0, False, x))

    a1 = _assignment(la, PULLED, {**_details("99000002", PULLED, "הגשה 1 - וקטורים במישור ובמרחב", RUBRIC1, "2026-12-04T23:59:00"),
                                  "points_confirmed": {"by": ME, "at": "2026-12-05T09:30:00"}},
                     "2026-12-05T00:09:00", N_PULLED, seed=11)
    # what a build needs (rubric/materials.py): the exercise sheet in פדגוגי, the official solution next to the details, the
    # points confirmed (above) and the works pulled, so the rubric screen of this assignment can start one (the draft below is
    # thrown away first; the test server builds with fake_role)
    sheet1 = a1 / paths.PEDAGOGY[1] / "Exercise sheet 1 - Vectors.pdf"
    sheet1.parent.mkdir(parents=True, exist_ok=True)
    sheet1.write_bytes(_material_pdf("Exercise sheet 1 - Vectors", 2))
    (a1 / grading.SOLUTION).write_bytes(_material_pdf("Official solution", 2))
    claims.take(a1, TAKEN_BY_OTHER, OTHER)
    write_built_draft(a1, RUBRIC1)
    write_dilemmas(a1)
    if work_root is not None:
        write_samples(a1, Path(work_root))    # after the dilemmas: graded by the draft as it is now (not "older")
    # OTHER holds this assignment's pull: the event actions.set_task writes ("<slot>:pull", claims.set_task), as OTHER
    claims.set_task(la, claims.task_key(PULLED, "pull"), True, who=OTHER)

    empty = la / EMPTY  # as new_folders.add_course opens one: details with no Moodle id, the folder to grade from
    (empty / paths.TO_GRADE).mkdir(parents=True)
    (empty / paths.INFO).write_text(json.dumps({"course": LA, "name": EMPTY}), encoding="utf-8")

    earlier = root / EARLIER_ID
    _assignment(earlier, EARLIER_HW, _details("99000003", EARLIER_HW, "הגשה 0 - קבוצות ומספרים מרוכבים", RUBRIC0,
                                              "2026-03-20T23:59:00"), "2026-03-21T00:05:00", N_EARLIER, seed=13)
    course_settings.save(earlier, OTHER, {"level": EARLIER_LEVEL})
    # the check keeps each file's size and mtime in ns (Copying check.json, how it knows later that files came): real ns
    # are 19 digits, which test_no_student_name_anywhere reads as an ID number, so these made-up files get small ones
    for i, f in enumerate(sorted((a0 / paths.TO_GRADE).iterdir()), start=1):
        os.utime(f, ns=(i * 100, i * 100))
    with _as(ME):
        copying.check_assignment(a0)
    # its fingerprints are 16 hex digits and a new PDF's are random: one in two thousand is digits only, which that test
    # would read as an ID number. A letter in front of such a fingerprint keeps it a made-up one (nothing compares it again)
    report = copying.report_path(a0)
    text = report.read_text(encoding="utf-8")
    report.write_text(re.sub(r'"\d(\d{15})"', r'"a\1"', text), encoding="utf-8")  # Assignment 0 has its check (with the pair); the others never ran it
    # a note's rubric_fp is 16 hex digits too: digits only (one in two thousand) would read as an ID number to the same test
    for note_file in root.rglob(f"{paths.NOTES}/*.json"):
        text = note_file.read_text(encoding="utf-8")
        fixed = re.sub(r'("rubric_fp": ")\d(\d{15})"', r'\1a\2"', text)
        if fixed != text:
            note_file.write_text(fixed, encoding="utf-8")
    write_usage(root)
    return root


def write_built_draft(a: Path, rubric: list[dict]) -> None:
    """A draft the committee built and nobody approved yet (rubric/draft.py): `Working notes/Draft/` with a made-up rubric.json
    (a question per rubric label, one section each, two steps and the label's deductions as errors, strict = regular + 1),
    its Rubric.md as the skill's render_md.py renders it, a placeholder Rubric.pdf, the changelog and State.json (kind
    "built", step "approve", rendered from that rubric.json). Nothing is delivered: the top of פדגוגי stays as it was."""
    from rubric import draft, skill
    questions = [{"n": q["label"], "points": q["points"], "sections": [{
        "letter": "א", "points": q["points"], "title": "שאלה על וקטורים", "answer": "$\\vec{v} = (1, 2, 3)$",
        "solution": "\\vec{v} = (1, 2, 3)",
        "steps": [{"desc": "מוצא את הווקטור", "points": q["points"] - 5}, {"desc": "כותב את התשובה", "points": 5}],
        "errors": [{"desc": d["text"], "type": "חישוב", "regular": str(d["points"]), "strict": str(d["points"] + 1)}
                   for d in q["deductions"]]}]} for q in rubric]
    full = {"course": "אלגברה לינארית", "term": "2026", "max_grade": 100, "questions": questions}
    sha = draft.save_rubric(a, full)
    folder = draft.draft_dir(a)
    (folder / paths.RUBRIC_MD).write_text(skill.load("render_md").render(full), encoding="utf-8")
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "Rubric draft (made up)")
    pdf.save(str(folder / paths.RUBRIC_PDF))
    pdf.close()
    (folder / paths.RUBRIC_LOG).write_text("סבב 1: נבנה\n", encoding="utf-8")
    draft.write_state(a, kind="built", step="approve", by=ME, opened_at="2026-12-23T09:00:00", y=18, rendered_from=sha)


def write_dilemmas(a: Path) -> None:
    """The draft of Assignment 1 comes with the dilemmas a new-grader run would have raised (rubric/dilemmas.py): three open and
    one decided for the whole assignment (so a line is in the draft's הערות לבדיקה.md), made-up text, numbers only; the draft
    waits at step "dilemmas", where the rubric screen shows the cards, the decisions list and the two foot buttons."""
    from rubric import dilemmas, draft
    q = [x["label"] for x in RUBRIC1]
    got = dilemmas.add(a, [
        {"source": "new-grader", "q": q[0], "section": {"q": q[0], "letter": "א"}, "seen": 4, "text": "תלמידים כותבים את המכפלה הסקלרית בלי להציב את הווקטורים. האם זו טעות בסימון או בהבנה?",
         "options": ["טעות בסימון: מורידים נקודה", "טעות בהבנה: מורידים כרגיל"]},
        {"source": "new-grader", "q": q[1], "section": {"q": q[1], "letter": "א"}, "seen": 7, "text": "נימוק חלקי לאי-תלות לינארית: האם מקבלים דוגמה אחת במקום הוכחה?",
         "options": ["כן, מקבלים", "לא, דורשים הוכחה"]},
        {"source": "new-grader", "q": q[2], "section": None, "seen": 2, "text": "פתרון בדרך שאין במחוון: היטל דרך נוסחה במקום דרך זווית. האם לקבל גם אותה?",
         "options": ["לקבל", "לא לקבל"]},
        {"source": "new-grader", "q": q[2], "section": None, "seen": 3, "text": "תשובה סופית נכונה בלי פירוט: כמה נקודות מגיעות?",
         "options": ["הכול", "חצי"]}])
    dilemmas.decide(a, got[3]["id"], "חצי מהנקודות", "assignment", ME)
    # item 23: a decision for the whole course: it waits as a proposal for the course's rules (rubric/learned.py), for a manager to accept
    course = dilemmas.add(a, [{"source": "new-grader", "q": q[0], "section": {"q": q[0], "letter": "ב"}, "seen": 5,
                               "text": "וקטור שסומן בחץ או בקו מעל האות ולא בסימון הרגיל: האם להוריד נקודה?", "options": ["להוריד נקודה", "לא להוריד"]}])
    dilemmas.decide(a, course[0]["id"], "לא מורידים על סימון של וקטור, בחץ או בקו מעל האות", "course", ME)
    draft.write_state(a, step="dilemmas")


LEARNED_EDITS = {"0001": ME, "0002": ME, "0016": OTHER}          # approved works of Assignment 0 whose last question was lowered by an edit


def write_learned_edits(a: Path) -> None:
    """Item 23: three `grade_edit` events of Assignment 0, each lowering the last question of an approved work by 5 points (the work's
    points before were 5 more), so the repeated-edit proposal of rubric/learned.py appears in the course settings. Each event is the
    work's latest and says what the grades file says now (`to` and `points_to` are the work's own grade and points), so the ledger
    and the files agree: the integrity check finds nothing. Made-up reasons, numbers only."""
    from activity_log import record
    reasons = {"0001": "הנימוק חסר רק במעבר האחרון, וההוכחה נכונה", "0002": "", "0016": "אותה טעות בסימון, לא הורדתי עליה בשאלות אחרות"}
    rows = grading.read_grades(a)
    for n, who in LEARNED_EDITS.items():
        row = rows[n]
        pts = [float(x) for x in row["points"].split(";")]
        before = pts[:-1] + [pts[-1] + 5]
        fmt = lambda xs: ";".join(str(int(x)) if x == int(x) else str(x) for x in xs)
        record(a, "grade_edit", f"{who} (PC)", number=n, **{"from": str(int(float(row["grade"])) + 5), "to": str(int(float(row["grade"])))},
               points_from=fmt(before), points_to=fmt(pts), reason=reasons[n], kind="graded")


SAMPLES = 2                                                     # Assignment 1's sample works graded by its draft (write_samples)


def write_samples(a: Path, work_root: Path) -> None:
    """Two works of Assignment 1 graded by its draft exactly as the samples phase grades them (rubric/samples.py run_samples,
    with the made-up Claude `fake_answer` for RUBRIC1): their results go to `work_root/<moodle id>/samples/` only, by number,
    and nothing is written to the shared folder (run_samples checks it). The first works `samples.pick` gives."""
    from dashboard import new_jobs
    from rubric import samples
    old = os.environ.get("RUBRIC_WORK")
    os.environ["RUBRIC_WORK"] = str(work_root)
    try:
        seeds = itertools.count(21)
        numbers = samples.pick(a)[:SAMPLES]
        samples.run_samples(a, new_jobs.Job("samples", "fake-folder"), by=ME, numbers=numbers, model="claude-opus-5-5",
                            ask=lambda req: fake_answer(next(seeds), RUBRIC1, False))
    finally:
        if old is None:
            os.environ.pop("RUBRIC_WORK", None)
        else:
            os.environ["RUBRIC_WORK"] = old


def write_approved_rubric(a: Path, rubric: list[dict]) -> None:
    """What the rubric builder leaves in פדגוגי once a rubric is delivered and approved (rubric/deliver.py, rubric/draft.py
    approved_after_delivery): the full `Working notes/rubric.json` (per section the points, steps and errors, and the title,
    final answer and solution report/sources.py reads), `Rubric.md` as the skill's render_md.py renders it from that file, a
    one-page placeholder Rubric.pdf, and the changelog with the delivery and the approval. Made-up: the same questions as the
    details' rubric, so the new interface's rubric screen shows this assignment as "approved"."""
    from rubric import skill
    questions = []
    for q in rubric:
        title, answer, solution = WORDING[q["label"]]
        name, letter = q["label"].removeprefix("דף "), "א"       # "קבוצות 11", as grade.pedagogy_points and deliver.rubric_points read n
        questions.append({"n": name, "points": q["points"], "sections": [{
            "letter": letter, "points": q["points"], "title": title, "answer": answer, "solution": solution,
            "steps": [{"desc": "מוצא את המבנה הנכון", "points": q["points"] - 5}, {"desc": "כותב את התשובה", "points": 5}],
            "errors": [{"desc": d["text"], "type": "חישוב", "regular": str(d["points"]), "strict": str(d["points"] + 1)}
                       for d in q["deductions"]]}]})
    ped = a / paths.PEDAGOGY[1]
    path = ped / paths.RUBRIC_NOTES / paths.RUBRIC_JSON
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"course": "אלגברה לינארית", "term": "2026", "max_grade": 100, "questions": questions},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    (ped / paths.RUBRIC_MD).write_text(skill.load("render_md").render(json.loads(path.read_text(encoding="utf-8"))),
                                       encoding="utf-8")
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "Rubric (made up)")
    pdf.save(str(ped / paths.RUBRIC_PDF))
    pdf.close()
    (ped / paths.RUBRIC_NOTES / paths.RUBRIC_LOG).write_text(
        f"- סבב 1: נבנה\n- נמסר ({ME}, 2026-11-19)\n- מאושר ({ME}, 2026-11-19)\n", encoding="utf-8")


BEHIND_NOTE = "\nהערה שנוספה אחרי שהסקיל נבנה.\n"      # what write_skill adds to Assignment 0's Rubric.md: the skill is then behind


def write_skill(a: Path, root: Path, install_to: Path) -> None:
    """Publishes Assignment 0's grading skill (tools/assignment_skill.build, as the approval does) into the made-up folder's own
    "Grading skills" and the temp tree's `install_to`, then changes its Rubric.md, so the rubric screen shows the skill as behind.
    The factory finds the assignment by its Moodle id under ASSIGNMENT_DATA, which is pointed at this folder only while it builds."""
    from tools import assignment_skill
    before = os.environ.get("ASSIGNMENT_DATA")
    os.environ["ASSIGNMENT_DATA"] = str(root)
    try:
        assignment_skill.build(str(grading.read_details(a)["id"]), by=ME, install_to=Path(install_to))
    finally:
        if before is None:
            os.environ.pop("ASSIGNMENT_DATA", None)
        else:
            os.environ["ASSIGNMENT_DATA"] = before
    md = a / paths.PEDAGOGY[1] / paths.RUBRIC_MD
    md.write_text(md.read_text(encoding="utf-8") + BEHIND_NOTE, encoding="utf-8")


def write_remarks(a: Path) -> None:
    """Two open remarks on Assignment 0's approved rubric, written by OTHER (rubric/remarks.py: one file per writer, his own):
    one that came from a grading edit of work 0007 and one from a sample work, made-up text. The rubric screen lists them, and a
    round (the test server's fake Claude) proposes a patch on the sections they name, which a person ticks."""
    from rubric import remarks
    remarks.add(a, OTHER, "ההורדה על חוסר נימוק להכלה גבוהה מדי: ההוכחה נכונה והנימוק חסר רק במעבר האחרון",
                number="0007", q=RUBRIC0[0]["label"], letter="א", source="review")
    remarks.add(a, OTHER, "חסרה במחוון דרך פתרון שלישית לשורשים: הצבה ישירה בנוסחת דה-מואבר",
                q=RUBRIC0[3]["label"], letter="א", source="sample")


def write_reference_edits(a: Path, rubric: list[dict]) -> None:
    """The team's own wording of each question, its final answer and its solution (report/reference_edits.py, `Reports/Reference
    edits.json`): what the manual-review panel shows for Assignment 0, whose rubric.json labels do not match its grading labels
    (see write_approved_rubric), so the wording has no other source in the made-up folder."""
    edits = {}
    for q in rubric:
        title, answer, solution = WORDING[q["label"]]
        at = "2026-11-19T10:00:00"
        edits[q["label"]] = {"question": {"text": title, "by": ME, "at": at}, "final": {"text": answer, "by": ME, "at": at},
                             "solution": {"text": solution, "by": ME, "at": at}}
    path = a / paths.REPORTS / paths.REFERENCE_EDITS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(edits, ensure_ascii=False, indent=1), encoding="utf-8")


def write_usage(root: Path, runs: int = 30) -> None:
    """Made-up lines of the grading cost log, in the shape grading/claude_cli.log_usage appends to paths.USAGE_LOG
    (at, model, purpose, input, output, cache_read, cache_write, turns, cost_usd, seconds), so dashboard/usage.summary
    reads them as it reads real ones. Every number is invented; they hold no work and no person."""
    rnd = random.Random(5)
    with (root / paths.USAGE_LOG).open("w", encoding="utf-8") as f:
        for i in range(runs):
            opus = i % 3 == 0
            f.write(json.dumps({
                "at": f"2026-12-{1 + i // 3:02d}T{9 + i % 3:02d}:{rnd.randrange(60):02d}:00",
                "model": "claude-opus-5-5" if opus else "claude-sonnet-5-5", "purpose": "grade",
                "input": rnd.randrange(20, 90), "output": rnd.randrange(1500, 4000),
                "cache_read": rnd.randrange(80_000, 200_000), "cache_write": rnd.randrange(20_000, 60_000),
                "turns": 12 if opus else 5, "cost_usd": round(0.97 + rnd.random() / 10, 4) if opus else round(0.16 + rnd.random() / 20, 4),
                "seconds": round(40 + rnd.random() * 60, 1)}) + "\n")
