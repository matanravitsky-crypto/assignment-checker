"""בניית מחוון מ-Y עבודות בלי שיחה: השלבים 1–4 של הסקיל rubric-builder, בתפקידים של Claude Code שרצים ברקע (item 14).

`run(a_dir, y, job, by=)` רצה מהחוט של עבודת הרקע ומחזיקה את המטלה (`draft.holding`) מההתחלה ועד הסוף:
1. **החומרים** (Step 1): מה שיש (`rubric.materials`), ושום דבר מהם אינו חובה (Matan, 2027-01-02: המלצה, לא חיוב). בלי פתרון
   תפקיד 0 פותר לבד (`SOLVE_ALONE`), בלי דף תרגיל הוא משחזר את השאלות מהעבודות (`NO_SHEET`), בלי ניקוד הוועדה מציעה אותו
   (`NO_POINTS`), בלי שאלות בפרטי המטלה הטבלה קובעת אותן (`edit.table_points`), ובלי עבודות הבודק כותב טעויות צפויות. `BuildFailed` רק
   כשאין כלום: לא דף, לא פתרון ולא עבודה. תיקיית העבודה המקומית
   `work.folder(<מזהה מודל>)` (לא OneDrive): `Solutions.md`, `Solution methods.md`, `findings.md` ומחוון מועצה מועתקים
   ל-`inputs/`; ממחוון המועצה גם שני חלקים (`council_parts`): §0–§3 למרצה, §0, §3 ו-§4 למתרגל וליו"ר (SKILL.md Step 2: רק
   הם מקבלים אותו, ורק את הסעיפים שלהם; בלי הכותרות האלה, את כולו, והדוח אומר); דפי התרגיל (`inputs/sheet/`) ובלי
   `Solutions.md` גם הפתרון הרשמי (`inputs/solution/`) הופכים לתמונות אפורות (`pages`, PyMuPDF: השרת לא מריץ את
   prep_inputs.py); המדגם הוא `grading.sample.build` (Y עבודות, במסך `WORKS`, ועוד `FRESH` שהוועדה לא רואה).
2. **הוועדה** (Step 2): תפקיד 0 לבד כשאין `Solutions.md`; אחריו הבודקים (`grader-1..K`, K = ⌈Y/10⌉, קבוצות מאוזנות לפי
   עמודים, `SONNET` ב-effort medium) והפותר, הסטודנט, המרצה והמתרגל, `PARALLEL` בבת אחת. ההוראות מ-`references/roles.md`
   (`skill.role_prompt`), שורת הניקוד מ-`edit.question_points`.
3. **היו"ר** (Step 3): `merge-rules.md` + `format.md` + הדוחות → `rubric.json`, הממצאים (`errors-summary.md`) ודרכי הפתרון. מה
   ש-`edit.check_table` חוסם (המאמת של הסקיל קודם, אחריו שאלה שלא מתאימה לתווית) ושגיאת TeX חוזרים ליו"ר עם השורה, עד
   `MERGE_RETRIES` פעמים, ואז `BuildFailed` עם השורה. בלי xelatex הטיוטה נשמרת בלי PDF (`rendered_from` None).
4. **הבודק החדש** (Step 4, פעם אחת): `rubric.json` כטקסט ו-`NEW_GRADER_WORKS` העבודות שהוועדה לא ראתה עם הכי הרבה עמודים;
   הניחושים והתיקונים שלו הם דילמות (`dilemmas.add`), לא תיקונים בשקט. אין עבודות כאלה (Y = כל העבודות): לא רץ, והדוח אומר.
5. **הטיוטה**: הקבצים של `deliver.from_work` ב-`Working notes/Draft/`, שורה ביומן "- נבנה מ-Y עבודות (<מי>)" ו-`State.json`
   `{kind: "built", step: "dilemmas" | "samples", y, by, at, rendered_from, rendered_md, rendered_pdf, report}`
   (`rendered_md`/`rendered_pdf`: ה-sha256 של הקבצים שנכתבו, `draft.rendered_hashes`). ראש `פדגוגי/` לא משתנה עד האישור.

**פרטיות**: כל טקסט של תפקיד עובר `privacy.scrub` (השמות של העבודות שנקראו, מטבלת המפתח; מספרי זהות; מיילים) לפני שהוא
נכתב, גם בתיקיית העבודה. **החזקות הן לחוט**: רק החוט של העבודה כותב (תיקיית העבודה, הטיוטה, `dilemmas.add`); חוטי התפקידים
רק מריצים את `role` ומחזירים טקסט. אחרי כל תפקיד `draft.keep`. **עצירה**: `job.stop` לא מתחיל אף תפקיד חדש; מה שהסתיים נשמר.
**המשך**: טיוטה ב-step "building" היא בנייה שנעצרה (מכסה, עצירה, השרת עלה מחדש), עם אותו Y (Y אחר = ValueError), ורק
תפקיד שהדוח שלו ב-`agents/` חסר או ריק רץ שוב. `build.json` בתיקיית העבודה (מספרים בלבד) אומר לאיזו בנייה היא שייכת
(`opened_at` של State.json) ואילו עבודות נדגמו: תיקייה של בנייה אחרת (מחשב אחר, בנייה ישנה) מתרוקנת; מדגם שנמחק (`work.sweep`)
נדגם שוב, ואם יצאו עבודות אחרות (נמשכו עבודות חדשות) הדוחות והמחוון נמחקים ונכתבים מחדש. בנייה חדשה מתחילה מתיקייה ריקה.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import tempfile
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

import pymupdf

from grading import claude_jobs, grade, sample
from moodle import atomic, new_folders, paths

from . import deliver, dilemmas, draft, edit, pdf, privacy, questions as asking, schemas, skill, team_words
from . import materials as rule
from . import work as workdir

GROUP = 10                    # עבודות לבודק אחד (SKILL.md Step 1.4: "~10 submissions balanced by page count")
FRESH = 6                     # עבודות שהוועדה לא רואה, לבודק החדש (Step 1.4: --fresh 6)
NEW_GRADER_WORKS = 4          # מהן, אלה עם הכי הרבה עמודים (Step 4; roles.md אומר 3: Ruling Q5/P23)
MAX_SIDE = 1000               # עמודי המדגם (Step 1.4: --max-side 1000 --crop)
PAGE_WIDTH = 1100             # עמודי דף התרגיל והפתרון
JPEG_QUALITY = 70
MERGE_RETRIES = 2             # היו"ר שוב עם השורה של הבדיקה, לכל היותר כך
PARALLEL = 4                  # תפקידים בבת אחת
SONNET = "claude-sonnet-5-5"  # הבודקים והבודק החדש (Step 2, Step 4)
GRADER_EFFORT = "medium"
LINES = {"solutions": 150, "solver": 50, "student": 40, "lecturer": 40, "grader": 60, "ta": 60, "new-grader": 50}  # roles.md
SHEET_ROLES = ("solver", "student", "lecturer", "ta")

SOLUTIONS, METHODS, FINDINGS, COUNCIL = draft.SOLUTIONS, draft.METHODS, draft.FINDINGS, paths.RUBRIC_MD
COPIES = (("solutions_md", SOLUTIONS), ("methods", METHODS), ("findings", FINDINGS), ("council", COUNCIL))  # Step 1.2
WORK_FILES = ("rubric.json", "Rubric.md", "rubric.pdf", "CHANGELOG.md", METHODS)   # בתיקיית העבודה (deliver.from_work)
SUMMARY = "errors-summary.md"
NEW_GRADER_SAVED = "new-grader.json"
CHAIR_QUESTIONS = "chair-questions.json"
CHAIR_MAX = asking.BLOCK      # שאלות של היו"ר לאדם, לכל היותר
MARK = "build.json"           # בתיקיית העבודה: {opened_at, sample, fresh}, מספרים בלבד
# the council Rubric.md's parts (the retired `rubric` skill's "## §N ..." headings): SKILL.md Step 2 and its token table
COUNCIL_HEADING = re.compile(r"^#{1,4}[ \t]*§[ \t]*(\d+)(?!\d)", re.MULTILINE)
COUNCIL_FOR = {"lecturer": (0, 1, 2, 3), "ta": (0, 3, 4)}     # the chair takes the TA's: §0 points, §3 and §4 deductions

WORKS = 5                     # כמה עבודות הוועדה קוראת בבנייה מהמסך, או כל העבודות כשיש פחות: לא שואלים (Matan, 2027-01-02)
SHOWN = 5                     # בלי דף תרגיל: מכמה עבודות לכל היותר משחזרים את השאלות
NOTHING = "אין ממה לבנות מכוון: עוד לא נמשכו עבודות, ואין דף תרגיל"
BUILT_LINE = "- נבנה מ-{y} עבודות ({by})"
BUILT_ALONE = "- נבנה בלי עבודות ({by})"
# what a role is told when a material is not there; none of them is required
SOLVE_ALONE = ("\n\n## No official solution\nThere is no official solution here: solve every question yourself from the sheet, in the "
               "methods of the topic, and check every result.\n")
NO_SHEET = ("\n\n## No exercise sheet\nThere is no exercise sheet here. The .jpg files are pages of students' works on this assignment: take "
            "the questions from them (their numbers, and what most of the works copied or answered), write the text of each question as "
            "you understand it, mark what you had to guess with [?], and solve every question yourself. A student's answer is never the "
            "solution.\n")
NO_POINTS = ("\n\n## The points\nNo points are written for {which}, so nothing about them is fixed yet. Propose them: whole points, more for what is "
             "harder or longer, {total} in the whole assignment; points printed on the sheet are the points.\n")
PROPOSED = "הניקוד לשאלות הוא הצעה של הוועדה, כי בפרטי המטלה אין ניקוד: אפשר לשנות אותו בטבלה"
STOPPED = "הבנייה נעצרה. מה שהסתיים נשמר, ואפשר להמשיך מאיפה שנעצרה"
HAS_DRAFT = "כבר יש טיוטה של המכוון: ממשיכים בה, או זורקים אותה ובונים מחדש"
ORPHAN = ("בתיקיית הטיוטה יש קבצים בלי State.json: אולי OneDrive עוד מביא אותה. חכו לסנכרון, או זרקו את הטיוטה")
NO_PAGES = "לאף עבודה במדגם אין עמוד שאפשר לקרוא: אין מה לתת לבודקים"
SAMPLED = ("הבנייה שנעצרה היא של {have} עבודות ולא {y}: ממשיכים עם {have}, או זורקים את הטיוטה ומתחילים מחדש")
COUNCIL_WHOLE = ("במכוון המועצה (Rubric.md) אין הכותרות §0–§4: המרצה, המתרגל והיו\"ר קיבלו את כולו, וזה עלה יותר")
STEP4_WORKS = re.compile(r"(?<!\d)(\d+) of the `fresh` submissions")
STEP4_CHANGED = ('הסקיל rubric-builder השתנה: "## Step 4" ב-SKILL.md כבר לא אומר {n} עבודות לבודק החדש '
                 '(NEW_GRADER_WORKS בקוד): צריך לעדכן את build.py')
NOT_MERGED = "המכוון לא עבר את הבדיקה גם אחרי {n} ניסיונות של היו\"ר:\n{line}"
EMPTY = "התפקיד {name} החזיר תשובה ריקה"
NO_NEW_GRADER = "הבודק החדש לא רץ: לא נשארו עבודות שהוועדה לא קראה"
NO_PDF = "ה-PDF לא נבנה (אין MiKTeX במחשב הזה): בונים אותו מהמסך אחרי ההתקנה"
WHERE = "הקבצים בטיוטה (Working notes/Draft), והבדיקה לא קוראת אותם עד האישור"


class BuildFailed(Exception):
    """הבנייה לא הושלמה: ההודעה בעברית אומרת למה (אין ממה לבנות, נעצרה, היו"ר לא הצליח). מה שהסתיים נשמר."""


# ---------- materials ----------
def materials(a_dir: Path) -> dict:
    """הקבצים שהבנייה קוראת (`rubric.materials.files`: `sheet` רשימת דפי התרגיל, `solution` ה-PDF של הפתרון הרשמי,
    `solutions_md`, `council`, `methods`, `findings`; None כשאין), ו-`ready`: הכלל האחד של "מוכן" (`rubric.materials.materials`)."""
    return {**rule.files(a_dir), "ready": rule.materials(a_dir)}


def missing(m: dict) -> list[str]:
    """למה אי אפשר לבנות: רק כשאין שום דבר לבנות ממנו. כל חומר אחר שחסר הוא המלצה של המסך ולא סיבה לעצור; ריקה = אפשר לבנות."""
    there = m.get("sheet") or m.get("solution") or m.get("solutions_md") or (m.get("ready") or {}).get("submissions")
    return [] if there else [NOTHING]


def works_for(a_dir: Path, pulled: int) -> int:
    """מכמה עבודות הבנייה מהמסך: `WORKS`, או כולן כשיש פחות; בנייה שנעצרה ממשיכה עם המספר שהתחילה בו."""
    state = draft.read_state(a_dir) or {}
    y = state.get("y") if state.get("kind") == "built" and state.get("step") == "building" else None
    return y if isinstance(y, int) and not isinstance(y, bool) else min(WORKS, pulled)


# ---------- pages and groups ----------
def pages(pdf: Path, out: Path, width: int = PAGE_WIDTH, *, start: int = 1) -> list[Path]:
    """כל עמוד של `pdf` כתמונה אפורה ברוחב `width` (JPEG באיכות 70): `out/page-NN.jpg`, מ-`start` והלאה (כמה קבצים
    לאותה תיקייה). מחזירה את הנתיבים לפי הסדר."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    made: list[Path] = []
    with pymupdf.open(pdf) as doc:
        for i, page in enumerate(doc):
            zoom = width / page.rect.width
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY, alpha=False)
            path = out / f"page-{start + i:02d}.jpg"
            pix.save(str(path), jpg_quality=JPEG_QUALITY)
            made.append(path)
    return made


def groups(manifest: dict, size: int = GROUP) -> list[list[str]]:
    """העבודות של המדגם שיש להן עמוד, ב-⌈n/size⌉ קבוצות של `size` לכל היותר, מאוזנות לפי מספר העמודים: הכבדה הבאה
    לקבוצה הקלה ביותר שיש בה מקום. כל קבוצה ממוינת; בלי עבודות עם עמוד, אין קבוצות."""
    pages_of = manifest.get("pages") or {}
    works = [n for n in manifest.get("sample") or [] if pages_of.get(n)]
    if not works:
        return []
    k = math.ceil(len(works) / size)
    bins: list[list[str]] = [[] for _ in range(k)]
    loads = [0] * k
    for n in sorted(works, key=lambda n: (-len(pages_of[n]), n)):
        i = min((i for i in range(k) if len(bins[i]) < size), key=lambda i: (loads[i], len(bins[i]), i))
        bins[i].append(n)
        loads[i] += len(pages_of[n])
    return [sorted(b) for b in bins]


# ---------- the council rubric and the skill's Step 4 ----------
def council_parts(text: str, wanted) -> str | None:
    """מחוון מועצה (`## §N ...`): הכותרת שלו (מה שלפני ה-§ הראשון) והחלקים `wanted`, לפי הסדר; None כשאחד מהם לא נמצא."""
    marks = [(m.start(), int(m.group(1))) for m in COUNCIL_HEADING.finditer(text)]
    if not marks or not set(wanted) <= {n for _, n in marks}:
        return None
    ends = [start for start, _ in marks[1:]] + [len(text)]
    return text[:marks[0][0]] + "".join(text[start:end] for (start, n), end in zip(marks, ends) if n in wanted)


def check_step4() -> None:
    """`SkillChanged` כש-"## Step 4" של SKILL.md לא אומר עוד `NEW_GRADER_WORKS` עבודות (Ruling T8-R15): ההוראות של התפקיד
    לא לוקחות את הפסקה הזו, ולכן שינוי של המספר בה צריך להיכשל בקול ולא לעבור בשקט."""
    found = STEP4_WORKS.search(skill.section(skill.SKILL / "SKILL.md", "## Step 4"))
    if not found or int(found.group(1)) != NEW_GRADER_WORKS:
        raise skill.SkillChanged(STEP4_CHANGED.format(n=NEW_GRADER_WORKS))


# ---------- small helpers ----------
def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _num(value) -> float:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return 0.0
    return x if x == x and abs(x) != float("inf") else 0.0


def _fmt(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else str(x)


def _filled(path: Path) -> bool:
    try:
        return path.is_file() and bool(path.read_text(encoding="utf-8-sig", errors="replace").strip())
    except OSError:
        return False


def _read_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def _read_text(path: Path) -> str:
    try:
        return Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def _date(due) -> str:
    """`due` של פרטי המטלה ("2026-11-01T23:59") כמו בכותרת של המחוון: dd/mm/yyyy, או "" כשאין."""
    try:
        return datetime.fromisoformat(str(due)[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return ""


def _text(answer, name: str) -> str:
    text = answer.get("text") if isinstance(answer, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise claude_jobs.RoleFailed(EMPTY.format(name=name))
    return text


# ---------- the prompts that are not in roles.md ----------
def _chair_prompt(*, course: str, questions: list[str], points: str, date: str, y: int, k: int, council: bool) -> str:
    """היו"ר: `merge-rules.md` ו-`format.md` של הסקיל כמו שהם, ואחריהם העובדות של הריצה הזו ומה מחזירים במקום קבצים.
    `questions` ריקה: אין שאלות בפרטי המטלה, והיו"ר לוקח אותן מ-`Solutions.md`. `points` ריק: אין ניקוד (`NO_POINTS` נוסף אחרי)."""
    ends = (f"- the questions of the assignment: {', '.join(questions)}. Every question's `n` is \"<sheet> <number>\" as in "
            "format.md and ends with one of these; never a question that is not here." if questions else
            "- the questions of the assignment are not listed: take all of them from Solutions.md, in its order. Every question's `n` is "
            "\"<sheet> <number>\" as in format.md (\"שאלה <number>\" when the sheet has no short name), no two alike.")
    rules = skill.section(skill.SKILL / "references" / "merge-rules.md", "# Merging")
    fmt = skill.section(skill.SKILL / "references" / "format.md", "# rubric.json")
    reports = "solver.md, student.md, lecturer.md, ta.md" + (f" and grader-1.md … grader-{k}.md" if k else "")
    facts = [
        "## This run",
        f"You are the chair: merge the committee's reports (the input files: {reports}) into rubric.json by the rules "
        "above, in the format above." + (" Rubric.md is the course's council rubric: it wins on points and deductions."
                                         if council else ""),
        f"- course: {course}",
        ends + " A question with no sections is one section, `letter` \"א\".",
        *(["- the points, fixed, per grading label (a label such as \"8א\" is section א of the question whose `n` ends with 8); "
           f"never change them: {points}"] if points else []),
        *([f"- date: {date}"] if date else []),
        f"- the graders read {y} submissions: every count is out of {y}." if y else
        "- no submission was read: the errors are predicted, so write no counts.",
        "Math only as LaTeX ($\\cap$, $\\mathbb{R}$, $\\times$), never Unicode math symbols; no Markdown (** or backticks) "
        "anywhere in the rubric. מחמיר = רגיל + 1 on every row, capped at the section's points.",
        "Do not write any file. Return four fields:",
        "- rubric: the whole rubric.json object.",
        f"- findings: errors-summary.md in Hebrew Markdown: per question the most common errors with counts out of {y}, "
        "missing or unreadable submissions by number, rows added, open questions for the lecturer, and one ⚠ line for "
        "every disagreement with Rubric.md.",
        "- methods: Solution methods.md in Hebrew Markdown, from solver.md: the accepted methods per section and what is "
        "outside the course scope, for people and for the grading bot.",
        "- questions: what you need a person to decide before works are graded by this rubric: the open questions for the lecturer, and "
        f"every place where the answer would change what a grader deducts or accepts, at most {CHAIR_MAX}, the ones "
        "that touch the most submissions first; [] when nothing is open. The person sees only this list, with no report next to it. "
        + asking.FIELDS,
        "Privacy: refer to a submission only by its 4-digit number. Never write a name, ID number or email, even if a "
        "report has one.",
    ]
    return rules.rstrip() + "\n\n" + fmt.rstrip() + "\n\n" + "\n".join(facts) + "\n"


def _again(line: str, r: dict) -> str:
    """מה שמתווסף להוראות של היו"ר כשהתשובה הקודמת נדחתה: השורות של הבדיקה (או של TeX) והמחוון שנדחה."""
    return ("\n## The previous answer was refused\nThe checker said:\n" + line.strip() + "\n"
            "Return the whole answer again (rubric, findings, methods, questions) with exactly that fixed and everything else as it "
            "was. The refused rubric:\n" + json.dumps(r, ensure_ascii=False, indent=1) + "\n")


def _new_grader_answer(k: int) -> str:
    return (f"\n## This run\nHere you have {k} submissions (their pages are the .jpg files) and rubric.json. Do not write "
            "any file and do not return `text`. Return two fields instead. `guesses`: every moment you had to guess, one "
            "item each: `number` (the submission's 4-digit number), `q` (the question's `n` exactly as in rubric.json), "
            "`letter` (the section's letter, or \"\" for the whole question), `text` (what you had to guess and why, in "
            "Hebrew, one or two short sentences), " + asking.OPTIONS + " The one you think is right is first. "
            "The same question in several submissions is one item. `fixes`: the list \"תיקונים מוצעים למחוון\", only edits that no "
            "guess of yours already asks about, at most 5, each with `q`, `letter`, `text` (one concrete edit, in Hebrew) and "
            "`options` as above (what the grader would then do, the edit's own answer first). Both lists empty when you could "
            "grade every submission without guessing. Never write a name, ID number or email.\n")


# ---------- the run ----------
@dataclass
class _Task:
    name: str
    prompt: str
    inputs: list[Path]
    model: str
    effort: str | None


@dataclass
class _Run:
    a_dir: Path
    w: Path
    moodle_id: str
    y: int
    by: str
    job: claude_jobs.Job
    role: Callable[..., dict]
    lock: Path
    m: dict
    details: dict
    names: list[str] = field(default_factory=list)
    manifest: dict = field(default_factory=dict)
    points: dict = field(default_factory=dict)
    reports: list[Path] = field(default_factory=list)
    opened: str = ""

    @property
    def inputs(self) -> Path:
        return self.w / "inputs"

    @property
    def agents(self) -> Path:
        return self.w / "agents"

    @property
    def pages_folder(self) -> Path:
        return workdir.pages_dir(self.moodle_id) / "pages"

    def go(self) -> dict:
        self._open()
        self.points = edit.question_points(self.a_dir)
        self._prepare()
        self._solutions()
        asked = self._committee()
        r, rendered = self._merge(fresh=asked)
        self._chair_questions(r)
        self._new_grader(r)
        return self._to_draft(r, rendered)

    # --- the parts every step uses
    def _stopped(self) -> None:
        if self.job.stop.is_set():
            raise BuildFailed(STOPPED)

    def _write(self, path: Path, text: str) -> None:
        """כל טקסט שנכתב (תיקיית העבודה או הטיוטה) עובר כאן: בלי פרטים של אדם."""
        atomic.write_atomic(path, privacy.scrub(text, self.names))

    def _points_line(self) -> str:
        """הניקוד שכבר נקבע, לכל תווית; "" כשאין (מה שחסר נאמר ב-`_points_note`)."""
        return ", ".join(f"{label}: {_fmt(p)}" for label, p in self.points.items() if p)

    def _points_note(self) -> str:
        """`NO_POINTS` כשלשאלות, או לחלק מהן, עוד אין ניקוד: הוועדה מציעה אותו. "" כשהכול נקבע."""
        unset = [label for label, p in self.points.items() if not p]
        which = "this assignment" if len(unset) == len(self.points) else ", ".join(unset)
        return NO_POINTS.format(which=which, total=self._total()) if unset else ""

    def _total(self) -> int:
        """הסך של המכוון: סכום הניקוד שנקבע, וכשחלקו חסר `max_grade` של פרטי המטלה (100 כשאין)."""
        known = sum(self.points.values())
        if known > 0 and all(self.points.values()):
            return int(known) if float(known).is_integer() else 0
        return int(_num(self.details.get("max_grade"))) or 100

    def _role_prompt(self, name: str, kind: str = "") -> str:
        """ההוראות של תפקיד מהסקיל, עם שורת הניקוד, ומה שמתווסף כשאין ניקוד."""
        return (skill.role_prompt(kind or name, lines=LINES[kind or name], points=self._points_line() or "none yet")
                + self._points_note())

    def _read(self) -> bool:
        """יש במדגם עבודה עם עמוד שאפשר לקרוא."""
        return any((self.manifest.get("pages") or {}).get(n) for n in self.manifest.get("sample") or [])

    # --- Step 1
    def _open(self) -> None:
        """טיוטה בבנייה = המשך; אין טיוטה = בנייה חדשה מתיקיית עבודה ריקה; כל טיוטה אחרת נשארת כמו שהיא."""
        state = draft.read_state(self.a_dir)
        if state is not None:
            if state.get("kind") == "built" and state.get("step") == "building":
                if state.get("y") != self.y:
                    raise ValueError(SAMPLED.format(have=state.get("y"), y=self.y))
                self.opened = str(state.get("opened_at") or "")
                return
            raise BuildFailed(HAS_DRAFT)
        folder = draft.draft_dir(self.a_dir)
        if folder.is_dir() and any(folder.iterdir()):
            raise BuildFailed(ORPHAN)
        self.opened = _now()
        draft.write_state(self.a_dir, kind="built", step="building", y=self.y, by=self.by, opened_at=self.opened)

    def _clear(self, *, everything: bool) -> None:
        """הדוחות וקבצי היו"ר בתיקיית העבודה; `everything`: גם העמודים, `inputs/` ו-`build.json` (תיקייה של בנייה אחרת)."""
        if everything:
            workdir.delete_pages(self.moodle_id)
            if self.inputs.exists():
                shutil.rmtree(self.inputs)
            (self.w / MARK).unlink(missing_ok=True)
        if self.agents.exists():
            shutil.rmtree(self.agents)
        for name in WORK_FILES:
            (self.w / name).unlink(missing_ok=True)

    def _prepare(self) -> None:
        self._stopped()
        self.job.step("prepare", 0, 0, f"מכין את החומרים ואת {self.y} העבודות")
        mark = _read_json(self.w / MARK)
        if not isinstance(mark, dict) or not self.opened or mark.get("opened_at") != self.opened:
            self._clear(everything=True)           # a new build, or a work folder that another build left here
            mark = None
        self.inputs.mkdir(parents=True, exist_ok=True)
        self.agents.mkdir(parents=True, exist_ok=True)
        for key, name in COPIES:
            if self.m.get(key):
                shutil.copyfile(self.m[key], self.inputs / name)
            elif key != "solutions_md":                # gone from פדגוגי since the last run (Solutions.md may be role 0's)
                (self.inputs / name).unlink(missing_ok=True)
        self._council()
        sheet, solution = self.inputs / "sheet", self.inputs / "solution"
        for folder in (sheet, solution):
            if folder.exists():
                shutil.rmtree(folder)
        n = 1
        for p in self.m["sheet"]:
            n += len(pages(p, sheet, start=n))
        if self.m.get("solution") and not _filled(self.inputs / SOLUTIONS):
            pages(self.m["solution"], solution)
        self.manifest = self._sample()
        drawn = {key: list(self.manifest.get(key) or []) for key in ("sample", "fresh")}
        if mark is not None and {key: mark.get(key) for key in drawn} != drawn:
            self._clear(everything=False)          # the reports read works that are not this sample
            self.agents.mkdir(parents=True, exist_ok=True)
        atomic.write_json_atomic(self.w / MARK, {"opened_at": self.opened, **drawn})
        if not self._read() and not (sheet.is_dir() or solution.is_dir() or _filled(self.inputs / SOLUTIONS)):
            raise BuildFailed(NO_PAGES)            # no work can be read and nothing else is here
        every = grade.student_names(self.a_dir)
        read = [*(self.manifest.get("sample") or []), *(self.manifest.get("fresh") or [])]
        self.names = sorted({name for n in read for name in every.get(n, [])}, key=len, reverse=True)

    def _council(self) -> None:
        """החלקים של מחוון המועצה לכל תפקיד שמקבל אותו (`council-<role>/Rubric.md`); בלי הכותרות, את כולו."""
        whole = self.inputs / COUNCIL
        for role, wanted in COUNCIL_FOR.items():
            folder = self.inputs / f"council-{role}"
            if folder.exists():
                shutil.rmtree(folder)
            if whole.is_file():
                text = _read_text(whole)
                folder.mkdir(parents=True)
                atomic.write_atomic(folder / COUNCIL, council_parts(text, wanted) or text)

    def _council_for(self, role: str) -> list[Path]:
        part = self.inputs / f"council-{role}" / COUNCIL
        return [part] if part.is_file() else []

    def _sample(self) -> dict:
        """המדגם שכבר בתיקיית העבודה כשהוא של Y עבודות (מדגם של Y אחר: ValueError), אחרת `grading.sample.build`."""
        folder = workdir.pages_dir(self.moodle_id)
        manifest = _read_json(folder / "manifest.json")
        if isinstance(manifest, dict) and isinstance(manifest.get("sample"), list):
            have = len(manifest["sample"])
            if have != self.y:
                raise ValueError(SAMPLED.format(have=have, y=self.y))
            return manifest
        if folder.exists():
            workdir.delete_pages(self.moodle_id)          # a sample cut short: pages without a manifest
        try:
            return sample.build(self.a_dir, folder, n=self.y, fresh=FRESH, max_side=MAX_SIDE, crop=True)
        except sample.BadOut as e:
            raise BuildFailed(str(e)) from e

    # --- Step 2
    def _solutions(self) -> None:
        """תפקיד 0, לבד, כשאין `Solutions.md`: הפתרון המלא מדף התרגיל, ומהפתרון הרשמי כשהוא בתיקייה. בלי פתרון הוא פותר לבד,
        ובלי דף תרגיל הוא לוקח את השאלות מעמודים של עבודות."""
        target = self.inputs / SOLUTIONS
        if _filled(target):
            return
        self._stopped()
        self.job.step("solutions", 0, 1, "כותב את הפתרון המלא (Solutions.md)")
        prompt, inputs = self._role_prompt("solutions"), [p for p in (self.inputs / "sheet", self.inputs / "solution") if p.is_dir()]
        if not (self.inputs / "sheet").is_dir():
            listed = self.manifest.get("pages") or {}
            works = [n for n in self.manifest.get("sample") or [] if listed.get(n)][:SHOWN]
            inputs += [self.pages_folder / name for n in works for name in listed[n]]
            prompt += NO_SHEET
        elif not (self.inputs / "solution").is_dir():
            prompt += SOLVE_ALONE
        answer = self.role(prompt, inputs, schemas.TEXT, model=grade.default_model(), tools="Read")
        self._write(target, _text(answer, "solutions"))
        draft.keep(self.lock)
        self.job.step("solutions", 1, 1, "הפתרון המלא נכתב")

    def _tasks(self) -> list[_Task]:
        """הבודקים קודם (הם הארוכים), ואחריהם ארבעת התפקידים של הדף; לכל אחד הקבצים של SKILL.md Step 2."""
        solutions = self.inputs / SOLUTIONS
        team = team_words.section(self.details)
        sheet = [p for p in (self.inputs / "sheet",) if p.is_dir()]

        def have(name: str) -> list[Path]:
            return [self.inputs / name] if (self.inputs / name).is_file() else []
        tasks: list[_Task] = []
        prompt = self._role_prompt("grader") + team
        listed = self.manifest.get("pages") or {}
        for k, group in enumerate(groups(self.manifest), 1):
            files = [self.pages_folder / name for n in group for name in listed[n]]
            tasks.append(_Task(f"grader-{k}", prompt, [solutions, *files], SONNET, GRADER_EFFORT))
        if not tasks:                                      # no work to read: the role writes the errors it expects (roles.md §4)
            tasks.append(_Task("grader-1", prompt, [*sheet, solutions], SONNET, GRADER_EFFORT))
        inputs = {"solver": [*sheet, solutions, *have(METHODS)], "student": [*sheet, solutions],
                  "lecturer": [*sheet, solutions, *self._council_for("lecturer")],
                  "ta": [solutions, *have(METHODS), *self._council_for("ta"), *have(FINDINGS)]}
        model = grade.default_model()
        for name in SHEET_ROLES:
            tasks.append(_Task(name, self._role_prompt(name) + team, inputs[name], model, None))
        return tasks

    def _committee(self) -> bool:
        """התפקידים שהדוח שלהם חסר, `PARALLEL` בבת אחת. החוטים רק מריצים; החוט הזה כותב כל דוח כשהוא מגיע. כשל (או
        עצירה) לא מתחיל אף תפקיד נוסף; מה שהסתיים נכתב, ואז הכשל עולה. True כשתפקיד כלשהו רץ עכשיו."""
        tasks = self._tasks()
        self.reports = [self.agents / f"{t.name}.md" for t in tasks]
        todo = [t for t in tasks if not _filled(self.agents / f"{t.name}.md")]
        done = len(tasks) - len(todo)
        self.job.step("committee", done, len(tasks), "הוועדה קוראת")
        if not todo:
            return False
        self._stopped()
        halt = threading.Event()

        def call(t: _Task):
            if self.job.stop.is_set() or halt.is_set():
                return t, None, None
            try:
                answer = self.role(t.prompt, t.inputs, schemas.TEXT, model=t.model, effort=t.effort, tools="Read")
                return t, _text(answer, t.name), None
            except Exception as e:                        # noqa: BLE001 - raised on the job's thread below
                halt.set()
                return t, None, e
        failed: Exception | None = None
        with ThreadPoolExecutor(max_workers=PARALLEL, thread_name_prefix="rubric-role") as pool:
            try:
                for future in as_completed([pool.submit(call, t) for t in todo]):
                    t, text, error = future.result()
                    if text is not None:
                        self._write(self.agents / f"{t.name}.md", text)
                        draft.keep(self.lock)
                        done += 1
                        self.job.step("committee", done, len(tasks), "הוועדה קוראת")
                    elif error is not None and failed is None:
                        failed = error
            except BaseException:
                halt.set()
                raise
        if failed is not None:
            raise failed
        self._stopped()
        return True

    # --- Step 3
    def _merge(self, fresh: bool) -> tuple[dict, bool]:
        """(המחוון, האם ה-PDF נבנה). מחוון ששמור מהמשך של ריצה שהוועדה שלה לא רצה שוב נבדק כמו תשובה של היו"ר."""
        target, summary, methods = self.w / "rubric.json", self.agents / SUMMARY, self.w / METHODS
        r = _read_json(target) if not fresh and _filled(summary) and _filled(methods) else None
        if not isinstance(r, dict):
            r = None
            for p in (target, summary, methods):
                p.unlink(missing_ok=True)
        for name in ("Rubric.md", "rubric.pdf"):
            (self.w / name).unlink(missing_ok=True)
        council = bool(self._council_for("ta"))
        listed = deliver.assignment_labels(self.a_dir)
        base = _chair_prompt(course=self._course(), questions=(grade.question_labels(self.details) or list(self.points)) if listed else [],
                             points=self._points_line(), date=_date(self.details.get("due")), y=self.y if self._read() else 0,
                             k=len(groups(self.manifest)) or 1, council=council) + self._points_note() + team_words.section(self.details)
        inputs = [*self.reports, *self._council_for("ta"), *([] if listed else [self.inputs / SOLUTIONS])]
        asked, extra, line = 0, "", ""
        while True:
            if r is None:
                if asked > MERGE_RETRIES:
                    raise BuildFailed(NOT_MERGED.format(n=asked, line=line))
                self._stopped()
                for p in (self.agents / NEW_GRADER_SAVED, self.agents / "new-grader.md", self.agents / CHAIR_QUESTIONS):   # of another rubric
                    p.unlink(missing_ok=True)
                self.job.step("merge", asked + 1, MERGE_RETRIES + 1, "היו\"ר מאחד את הדוחות למכוון")
                answer = self.role(base + extra, inputs, schemas.MERGE, model=grade.default_model(), tools="Read")
                asked += 1
                draft.keep(self.lock)
                r = self._take(answer)
            blocking, _ = edit.check_table(self.a_dir, r)
            if blocking:
                line, extra, r = "\n".join(blocking), _again("\n".join(blocking), r), None
                continue
            self.job.step("pdf", 0, 0, "בונה את ה-PDF")
            try:
                self._render(r)
                return r, True
            except pdf.RenderFailed as e:
                if e.kind == "missing":
                    return r, False
                line, extra, r = e.text, _again(e.text, r), None

    def _course(self) -> str:
        """The course's Hebrew name (the details, else the course's own), else its folder's name."""
        return str(self.details.get("course_title") or new_folders.hebrew_title(self.a_dir.parent) or self.details.get("course") or "")

    def _term(self) -> str:
        """The second line of the rubric's heading: 'הגשה 1 - וקטורים · סמסטר א׳ תשפ"ז'."""
        year, semester = paths.period_of(self.a_dir)
        when = " ".join(x for x in (paths.SEMESTER_NAMES.get(semester, ""), paths.hebrew_year(year)) if x)
        return " · ".join(x for x in (str(self.details.get("title") or "").strip(), when) if x)

    def _take(self, answer) -> dict:
        """תשובה של היו"ר לתיקיית העבודה, בלי פרטים של אדם: `rubric.json` (עם התאריך, שם הקורס, המטלה והסמסטר, והסך מהניקוד),
        `agents/errors-summary.md`, `Solution methods.md`, ו-`agents/chair-questions.json` (השאלות שלו לאדם)."""
        answer = answer if isinstance(answer, dict) else {}
        r = answer.get("rubric")
        r = dict(privacy.scrub_all(r, self.names)) if isinstance(r, dict) else {}
        for q in r.get("questions") if isinstance(r.get("questions"), list) else []:     # the checker wants a letter; asking the chair again takes minutes
            only = q.get("sections") if isinstance(q, dict) else None
            if isinstance(only, list) and len(only) == 1 and isinstance(only[0], dict) and not str(only[0].get("letter") or "").strip():
                only[0]["letter"] = "א"
        if self._course():
            r["course"] = self._course()
        if not str(r.get("term") or "").strip():
            r["term"] = self._term()
        if _date(self.details.get("due")):
            r["date"] = _date(self.details.get("due"))
        if self._total():
            r["max_grade"] = self._total()
        self._write(self.agents / SUMMARY, str(answer.get("findings") or ""))
        self._write(self.w / METHODS, str(answer.get("methods") or ""))
        questions = asking.clean(answer.get("questions"), self.names)[:CHAIR_MAX]
        atomic.write_atomic(self.agents / CHAIR_QUESTIONS, json.dumps(questions, ensure_ascii=False, indent=1))
        atomic.write_atomic(self.w / "rubric.json", json.dumps(r, ensure_ascii=False, indent=2) + "\n")
        return r

    def _labels(self, r: dict) -> list[str]:
        return list(edit.table_points(self.a_dir, r))

    def _item(self, r: dict, source: str, x: dict, **more) -> dict:
        return asking.item(r, self._labels(r), source, x, **more)

    def _chair_questions(self, r: dict) -> None:
        """מה שהיו"ר השאיר פתוח למרצה, כדילמות: מי שעובד מהאתר לא פותח את findings.md. שאלה זהה לא נוספת פעמיים."""
        items = [self._item(r, "chair", x) for x in asking.clean(_read_json(self.agents / CHAIR_QUESTIONS), self.names)]
        if items:
            dilemmas.add(self.a_dir, items)

    def _render(self, r: dict) -> None:
        """`Rubric.md` ו-`rubric.pdf` לתיקיית העבודה (השמות של `deliver.from_work`), דרך `pdf.render` בתיקייה זמנית."""
        scratch = Path(tempfile.mkdtemp(prefix="rubric-build-"))
        try:
            md, built = pdf.render(r, scratch)
            shutil.copyfile(md, self.w / "Rubric.md")
            shutil.copyfile(built, self.w / "rubric.pdf")
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    # --- Step 4
    def _new_grader(self, r: dict) -> None:
        """הבודק החדש על העבודות שהוועדה לא ראתה; תשובה שכבר שמורה (המשך) לא נשאלת שוב, ודילמה זהה לא נוספת פעמיים."""
        listed = self.manifest.get("pages") or {}
        chosen = sorted((n for n in self.manifest.get("fresh") or [] if listed.get(n)),
                        key=lambda n: (-len(listed[n]), n))[:NEW_GRADER_WORKS]
        if not chosen:
            return
        saved = self.agents / NEW_GRADER_SAVED
        answer = _read_json(saved)
        if not isinstance(answer, dict):
            self._stopped()
            self.job.step("new-grader", 0, 1, f"בודק חדש מנסה את המכוון על {len(chosen)} עבודות")
            # role 6 of roles.md as it is (it says 3 submissions; SKILL.md Step 4 says 4: Ruling Q5/P23) and what to
            # return instead of text. Not SKILL.md's Step 4 itself: it tells the one who runs the role to apply the fixes
            prompt = (skill.role_prompt("new-grader", lines=LINES["new-grader"], points=self._points_line() or "as in rubric.json")
                      + _new_grader_answer(len(chosen)) + team_words.section(self.details))
            files = [self.w / "rubric.json", *(self.pages_folder / name for n in sorted(chosen) for name in listed[n])]
            raw = self.role(prompt, files, schemas.NEW_GRADER, model=SONNET, tools="Read")
            draft.keep(self.lock)
            answer = self._guesses(raw)
            atomic.write_atomic(saved, json.dumps(answer, ensure_ascii=False, indent=1))
        items = self._dilemmas(answer, r)
        if items:
            dilemmas.add(self.a_dir, items)
        self._write(self.agents / "new-grader.md", _new_grader_md(sorted(chosen), answer))
        self.job.step("new-grader", 1, 1, "הבודק החדש סיים")

    def _guesses(self, raw) -> dict:
        """התשובה של הבודק החדש, נקייה: מספר עבודה רק כשהוא מספר קצר, כל טקסט בלי פרטים של אדם, בלי טקסטים ריקים."""
        raw = raw if isinstance(raw, dict) else {}
        guesses = []
        for g in raw.get("guesses") or []:
            number = str(g.get("number") or "").strip() if isinstance(g, dict) else ""
            guesses += [{"number": number if re.fullmatch(r"\d{1,6}", number) else "", **x}
                        for x in (asking.clean([g], self.names) if isinstance(g, dict) else [])]
        return {"guesses": guesses, "fixes": asking.clean(raw.get("fixes"), self.names)}

    def _dilemmas(self, answer: dict, r: dict) -> list[dict]:
        """כל ניחוש הוא דילמה של הסעיף שלו (`seen` = כמה ניחושים היו על אותו סעיף, `work` = העבודה שבה הוא עלה), עם ההכרעות
        המוכנות שלו. תיקון מוצע בסעיף שיש בו ניחוש הוא אותה שאלה שוב: הוא נשאר בדוח של הבודק החדש ולא נשאל פעמיים."""
        labels = self._labels(r)
        guesses = [(asking.place(r, labels, g["q"], g["letter"]), g) for g in answer.get("guesses") or []]
        seen = Counter(where for where, _ in guesses)
        items = [self._item(r, "new-grader", g, seen=seen[where], work=g.get("number") or "") for where, g in guesses]
        for fix in answer.get("fixes") or []:
            q, letter = asking.place(r, labels, fix["q"], fix["letter"])
            if not (q and (q, letter) in seen):
                items.append(self._item(r, "new-grader", fix))
        return items

    # --- the draft
    def _to_draft(self, r: dict, rendered: bool) -> dict:
        """הקבצים של `deliver.from_work` לטיוטה, `rubric.json` דרך `draft.save_rubric` (ה-sha שלו הוא `rendered_from`
        כשה-PDF נבנה ממנו), היומן עם שורת הבנייה אחרי ההיסטוריה של המחוון שנמסר, ו-`State.json`. הטיוטה נפתחת בעבודות שהוועדה
        עוברת עליהן ("samples"), והשאלות שלה מחכות לידן; בלי עבודות בכלל, בשאלות או באישור."""
        self.job.step("draft", 0, 1, "שומר את הטיוטה")
        log = draft.notes_dir(self.a_dir) / paths.RUBRIC_LOG
        history = _read_text(log).rstrip("\n")
        atomic.write_atomic(self.w / "CHANGELOG.md", history + ("\n" if history.strip() else "")
                            + (BUILT_LINE if self.y else BUILT_ALONE).format(y=self.y, by=self.by) + "\n")
        files = deliver.from_work(self.w)
        lines = report(self.w, r)
        if self._points_note():
            lines = [*lines[:2], PROPOSED, *lines[2:-1]][:9] + lines[-1:]
        with draft.writing(self.a_dir):
            folder = draft.draft_dir(self.a_dir)
            for key, src in files.items():
                if key != paths.RUBRIC_JSON:
                    dest = folder / (paths.RUBRIC_LOG if key == deliver.CHANGELOG else key)
                    atomic.write_atomic(dest, src.read_bytes())
            sha = draft.save_rubric(self.a_dir, r)
            waiting = dilemmas.counts(dilemmas.read(self.a_dir))["open"]
            step = "samples" if self.m["ready"]["submissions"] else "dilemmas" if waiting else "approve"
            draft.write_state(self.a_dir, kind="built", step=step, y=self.y, by=self.by,
                              at=_now(), rendered_from=sha if rendered else None, report=lines, **draft.rendered_hashes(self.a_dir))
        self.job.step("draft", 1, 1, "הטיוטה נשמרה")
        return {"report": lines}


def _new_grader_md(chosen: list[str], answer: dict) -> str:
    out = ["# הבודק החדש", "", f"עבודות: {', '.join(chosen)}", ""]
    guesses, fixes = answer.get("guesses") or [], answer.get("fixes") or []
    if not guesses and not fixes:
        return "\n".join(out + ["בדק את כל העבודות בלי לנחש"]) + "\n"
    out += ["## ניחושים"] + [f"- {' '.join(x for x in (g['number'], g['q'], g['letter']) if x)}: {g['text']}"
                             for g in guesses] + ["", "## תיקונים מוצעים למחוון"] + [
        f"- {' '.join(x for x in (f['q'], f['letter']) if x)}: {f['text']}" if f["q"] else f"- {f['text']}" for f in fixes]
    return "\n".join(out) + "\n"


def run(a_dir: Path, y: int, job: claude_jobs.Job, *, by: str, role: Callable[..., dict] = claude_jobs.run_role) -> dict:
    """בונה מחוון מ-`y` עבודות לטיוטה (ראו את ראש הקובץ; 0 רק כשאין במטלה עבודות) ומחזירה {"report": [שורות]}. נקראת מהחוט של עבודת הרקע (`job`:
    התקדמות ב-`step`, עצירה ב-`stop`). `BuildFailed` (אין ממה לבנות, נעצרה, היו"ר לא הצליח, כבר יש טיוטה אחרת),
    `ValueError` (Y לא מתאים, מדגם של Y אחר), `draft.Busy` (מישהו אחר מחזיק), `claude_jobs.RoleFailed` (תפקיד נכשל; `limit`
    כשנגמרה המכסה): בכל אלה מה שהסתיים נשמר והטיוטה נשארת ב-step "building", כדי להמשיך מאיפה שנעצרה."""
    a_dir = Path(a_dir)
    check_step4()
    m = materials(a_dir)
    pulled = m["ready"]["submissions"]
    if isinstance(y, bool) or not isinstance(y, int) or y < (1 if pulled else 0):
        raise ValueError(f"Y הוא מספר העבודות לבנייה, מספר שלם חיובי (לא {y!r})")
    lacking = missing(m)
    if lacking:
        raise BuildFailed("\n".join(lacking))
    if y > pulled:
        raise ValueError(f"יש {pulled} עבודות, לא {y}")
    details = grade.read_details(a_dir)
    moodle_id = str(details.get("id") or "")
    folder = workdir.folder(moodle_id)
    with draft.holding(a_dir) as lock:
        return _Run(a_dir, folder, moodle_id, y, by, job, role, lock, m, details).go()


# ---------- the report ----------
_LISTED = re.compile(r"\s*([-*•]|\|)")
_RULER = re.compile(r"[|:\-\s]+")


def _bare(line: str) -> str:
    """שורה של רשימה או של טבלה, בלי הסימנים: "- x" -> "x", "| a | 3/5 |" -> "a — 3/5"."""
    line = line.strip().replace("**", "")
    if line.startswith("|"):
        return " — ".join(c.strip() for c in line.strip("|").split("|") if c.strip())
    return line.lstrip("-*• ").strip()


def _clip(text: str, n: int = 320) -> str:
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _most_common(findings: list[str], y: int) -> list[str]:
    """השורות עם מספרים בממצאים, הנפוצות קודם (3/9 לפני 2/9, מתוך `y` העבודות שנקראו; שבר אחר הוא מתמטיקה), וכל אחת עם השאלה שהיא נכתבה תחתיה: "(ב) ..." לא מובנת לבד."""
    got, under = [], ""
    for line in findings:
        if line.startswith("#"):
            under = re.sub(r"\s*\([\d.]+[^)]*\)\s*$", "", line.strip("# ").strip()) if line.startswith("##") else ""
        elif _LISTED.match(line) and re.search(r"\d", line) and "⚠" not in line and not _RULER.fullmatch(line.strip()):
            seen = [int(n) for n in re.findall(rf"(?<![\d/])(\d+)\s*(?:/|מתוך)\s*{y}(?![\d/])", line)]
            got.append((-max((n for n in seen if n <= y), default=0), f"{under} {_bare(line)}" if re.search(r"\d", under) else _bare(line)))
    return [text for _, text in sorted(got, key=lambda x: x[0])]


def _count(n: int, one: str, many: str) -> str:
    return one if n == 1 else f"{n} {many}"


def _deduction(value) -> int:
    found = [int(x) for x in re.findall(r"\d+", str(value or ""))]
    return max(found) if found else 0


def report(work: Path, r: dict) -> list[str]:
    """עד 10 שורות בעברית על הבנייה (SKILL.md Step 5.4), בלי Claude: הסך ומכמה עבודות, הניקוד לשאלה, שלושת הניכויים
    הכבדים, הטעויות הנפוצות (מהממצאים), הבודק החדש, כל ⚠ מול Rubric.md, ה-PDF כשלא נבנה, ואיפה הקבצים."""
    work = Path(work)
    manifest = _read_json(work.joinpath(*workdir.PAGES, "manifest.json"))
    manifest = manifest if isinstance(manifest, dict) else {}
    entries = [q for key in ("questions", "american") for q in r.get(key) or [] if isinstance(q, dict)]
    total = sum(_num(q.get("points")) for q in entries)
    read = len(manifest.get("sample") or [])
    lines = [f"מכוון של {_fmt(total)} נקודות, " + (f"נבנה מ-{read} עבודות" if read else "נבנה בלי עבודות: הטעויות בו צפויות ולא נראו"),
             "ניקוד לשאלה: " + ", ".join(f"{q.get('n')}: {_fmt(_num(q.get('points')))}" for q in entries)]
    rows = [(_deduction(e.get("regular")), str(e.get("desc", "")).strip(), q.get("n"), s.get("letter"), e.get("regular"))
            for q in r.get("questions") or [] if isinstance(q, dict)
            for s in q.get("sections") or [] if isinstance(s, dict)
            for e in s.get("errors") or [] if isinstance(e, dict)]
    heavy = sorted(rows, key=lambda x: -x[0])[:3]
    if heavy:
        lines.append("הניכויים הכבדים: " + "; ".join(f"{d} ({n} {letter}, {reg})" for _, d, n, letter, reg in heavy))
    findings = _read_text(work / "agents" / SUMMARY).splitlines()
    lines += [f"שווה לדעת: {_clip(l)}" for l in _most_common(findings, len(manifest.get("sample") or []))[:2]]
    asked = len(_read_json(work / "agents" / CHAIR_QUESTIONS) or [])
    council_asked = f"הוועדה השאירה {_count(asked, 'שאלה פתוחה אחת', 'שאלות פתוחות')}, עכשיו בשלב השאלות. " if asked else ""
    saved = _read_json(work / "agents" / NEW_GRADER_SAVED)
    listed = manifest.get("pages") or {}
    if isinstance(saved, dict):
        g, f = len(saved.get("guesses") or []), len(saved.get("fixes") or [])
        lines.append(council_asked + f"הבודק החדש: {_count(g, 'ניחוש אחד', 'ניחושים')}, {_count(f, 'תיקון מוצע אחד', 'תיקונים מוצעים')}. מה שעלה מהם עכשיו בשלב השאלות" if g or f
                     else council_asked + "הבודק החדש בדק את המכוון בלי לנחש")
    elif not any(listed.get(n) for n in manifest.get("fresh") or []):
        lines.append(council_asked + NO_NEW_GRADER)
    council = _read_text(work / "inputs" / COUNCIL)
    if council:                                      # ⚠ is a difference from the council's Rubric.md: without one there is none to tell
        lines += [_clip(_bare(l)) for l in findings if "⚠" in l][:2]
    if council and any(_read_text(work / "inputs" / f"council-{role}" / COUNCIL) == council for role in COUNCIL_FOR):
        lines.append(COUNCIL_WHOLE)
    if not (work / "rubric.pdf").is_file():
        lines.append(NO_PDF)
    return lines[:9] + [WHERE]                       # at most 10, and where the files are is always there
