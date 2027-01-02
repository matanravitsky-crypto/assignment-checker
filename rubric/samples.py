"""5 עבודות שהוועדה עוברת עליהן לפי **הטיוטה** לפני שמאשרים אותה (item 19, Plan B Task 12), ובכל סבב 5 אחרות.

**הסבבים (Matan, 2027-01-02):** הוועדה עוברת על 5 עבודות, האדם כותב מה לא נכון, ההערות נכנסות לטיוטה, ואז היא עוברת על עוד 5, עד
שהוא מרוצה. לכן `pick` נותנת כל פעם עבודות שעוד לא היו בסבב של אותה טיוטה (`run.json`: `before` = אלה של הסבבים הקודמים, הישנות
קודם, ו-`opened` = מתי הטיוטה נפתחה), ורק כשכולן כבר היו היא חוזרת לישנות ביותר.

`run_samples` בודקת כמה עבודות (קודם כול כאלה שלא שימשו לבנייה, `pick`) בדיוק כמו שהבדיקה תבדוק אותן אחרי המסירה של הטיוטה, ולא כותבת כלום
לתיקיית המטלה (ריצה דרך Claude Code מוסיפה, כמו כל ריצה של Claude, שורת שימוש של טוקנים ועלות בלבד ל-`Grading usage by <PC>.jsonl`
שבראש תיקיית הנתונים):
- **ההקשר הוא של אחרי המסירה.** קובצי הטקסט שבראש `פדגוגי/` כמו שיהיו אחרי המסירה (`deliver._staging`, אותה תיקייה
  זמנית שהמסירה בודקת בה: מה שיש שם עכשיו, ומעליו Rubric.md, Solutions.md, Solution methods.md והערות לבדיקה של
  הטיוטה; findings.md, יומן השינויים ודוחות הסוכנים לא), והניקוד של כל שאלה כמו שהמסירה תכתוב אותו בפרטי המטלה
  (`deliver.rubric_points` של rubric.json של הטיוטה, ובלעדיו הטבלה של Rubric.md; המכוון הרשמי גובר, כמו בבדיקה).
- **כל עבודה** עוברת `grade.grade_offline`: הצעדים של `grade_assignment` אחד לאחד, בלי שום כתיבה.
- **מה שנכתב** נכתב רק במחשב הזה, בתיקיית העבודה המקומית (`folder(id)` = `work.folder(id)/samples`, אף פעם לא OneDrive):
  `<מספר>.json` לכל עבודה (מספרים בלבד: הציון, הניקוד, ההערות והסימונים, אחרי `privacy.scrub` עם השמות של העבודה), ה-PDF
  המסומן `<מספר>.pdf` (נשאר כאן, האתר לא מגיש אותו), ו-`run.json` (מתי, מי, אילו עבודות, ממה בטיוטה). ריצה חדשה מחליפה
  את הקודמת.
- **שמירה (Ruling T12-touched):** לפני הריצה ואחריה נלקחת "טביעה" של מה שכתיבה של בדיקה **לעבודות שנבדקות** הייתה משנה,
  ורק של זה: ה-`Grading notes/<n>.json` וה-`2 - Graded with comments/<n>.pdf` שלהן (שם, גודל, זמן), השורות שלהן בכל קובצי
  הציונים (דרך `moodle.grades`, כך ש-`Grades for Moodle.csv` ושורות של עבודות אחרות לא נחשבות) ומי לקח אותן בקובצי
  `Who grades what/`. עבודה של הצוות על עבודות אחרות באותו זמן היא הדבר הרגיל ולא משנה כלום. כשהטביעה השתנתה התוצאות
  **נשמרות** ומסומנות `touched` (ב-`run.json` וב-`view`), והריצה מסתיימת ב-`SamplesTouched`: המסך אומר שמשהו שינה את קבצי
  הבדיקה של העבודות האלה בזמן הריצה.

הריצה היא עבודת רקע משלה (`new_jobs`, סוג "samples"), בחוט שלה; היא לא כותבת לטיוטה ולא לוקחת את הנעילה שלה (רק קוראת),
ומסרבת כשמחשב אחר מחזיק את המטלה (`draft.Busy`). העבודה הראשונה נבדקת לבד והשאר אחריה ביחד
(`PARALLEL`): היא כותבת את חומר המטלה למטמון של Claude, וכל עבודה שיוצאת יחד איתה הייתה כותבת אותו שוב
(כמו `grade.first_alone` בבדיקה הרגילה). `job.stop` לא מתחיל
עבודות חדשות, ומה שכבר רץ מסתיים ונשמר; המכסה של Claude עוצרת עם
`grade.ClaudeLimit` (ו-`job.limit`), ומה שכבר נבדק נשאר.
"""
from __future__ import annotations

import hashlib
import json
import random
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from grading import grade
from moodle import atomic, claims, grades, paths

from . import deliver, draft, edit, importing, privacy, work

N = 5                                       # כמה עבודות לדוגמה
COST = "≈ $0.6–1.1 לעבודה"                  # מה בדיקה של עבודה אחת עולה (Opus, docs/grading cost): נאמר לפני הכן (ruling 12)
FOLDER = "samples"                          # בתוך תיקיית העבודה המקומית של המטלה
RUN = "run.json"
NO_DRAFT = "אין טיוטה של מכוון: עבודות לדוגמה נבדקות רק לפי טיוטה, לפני האישור שלה"
BUILDING = "הבנייה של הטיוטה לא הסתיימה: ממשיכים אותה, ואז הוועדה עוברת על עבודות"
NONE_LEFT = "אין עבודות לבדוק: עוד לא נמשכו עבודות"
PARALLEL = 5                                     # כולן ביחד: 5 עבודות בזמן של אחת (הבדיקה הרגילה: grade.DEFAULT_PARALLEL)
NOT_FRESH = "המכוון שהבדיקה קוראת לא נבנה מהטבלה האחרונה, ולכן לא בודקים לפיו עבודות לדוגמה. "
TOUCHED = ("בזמן שהעבודות לדוגמה נבדקו השתנו קבצי הבדיקה של אחת מהן (ציון, הערות, קובץ מסומן או \"לקחתי\"; אולי בדיקה "
           "אמיתית שלה, כאן או במחשב אחר). התוצאות נשמרו, אבל כדאי לבדוק מה השתנה")
_KEEP = ("grade", "points", "comments", "marks", "unsure", "mistakes", "review", "review_kind", "feedback", "submitted",
         "course_grade", "not_graded", "technical_note", "model", "graded_at")    # בלי firsts: מה שנקרא בראש התשובה


class SamplesTouched(Exception):
    """A sample run changed the assignment's grading files (or something else did while it ran): its results are not kept."""


def folder(moodle_id: str) -> Path:
    return work.folder(moodle_id) / FOLDER


def _moodle_id(a_dir: Path) -> str:
    got = (grade.read_details(a_dir) or {}).get("id")
    if not got:
        raise ValueError("למטלה אין עדיין מזהה מודל, ולכן אין לה תיקיית עבודה במחשב הזה")
    return str(got)


def _read_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def _read_by_build(moodle_id: str) -> set[str]:
    """The works the build read: the sample and the fresh works of its manifest (with the pages) and of its own mark
    (`build.json`, which stays after the pages are deleted)."""
    read: set[str] = set()
    for path in (work.pages_dir(moodle_id) / "manifest.json", work.folder(moodle_id) / "build.json"):
        got = _read_json(path)
        if isinstance(got, dict):
            for key in ("sample", "fresh"):
                read |= {grade.number_key(str(n)) for n in got.get(key) or [] if isinstance(n, (str, int))}
    return read


def _opened(a_dir: Path) -> str:
    """Which draft is open: the rounds of 5 works start again with another one."""
    return str((draft.read_state(a_dir) or {}).get("opened_at") or "")


def shown(a_dir: Path) -> list[str]:
    """The works the committee has gone over by this draft, the oldest round first."""
    run = _run_of(a_dir) or {}
    if run.get("opened") != _opened(a_dir):
        return []
    return list(dict.fromkeys(str(n) for key in ("before", "done") for n in run.get(key) or []))


def pick(a_dir: Path, n: int = N) -> list[str]:
    """The `n` works of the next round, by number, the same ones until that round runs (by the Moodle id): works the build did not read
    and no round of this draft had, then works the build did read (`view` says which: `seen`), and only when every work
    has been in a round, the ones of the oldest rounds again (`again`)."""
    a_dir = Path(a_dir)
    moodle_id = _moodle_id(a_dir)
    every, read, had, n = set(grade.submission_numbers(a_dir)), _read_by_build(moodle_id), shown(a_dir), max(n, 0)
    rng, got = random.Random(int(moodle_id)), []
    for pool in (every - read - set(had), (every & read) - set(had)):
        got += rng.sample(sorted(pool), k=min(n - len(got), len(pool)))
    return sorted(got + [x for x in had if x in every][:n - len(got)])


def _of_numbers(name: str, numbers: set[str]) -> bool:
    """A file of one of `numbers`: `<n>.json`, `<n>.pdf` or a `<n>-…` variant."""
    return any(name.startswith(f"{n}.") or name.startswith(f"{n}-") for n in numbers)


def _grading_state(a_dir: Path, numbers: list[str]) -> dict:
    """What a grading write for `numbers` would change, and nothing else (Ruling T12-touched): their notes and marked files
    (name -> size, mtime), their rows in every grades file (read by `moodle.grades`: `Grades for Moodle.csv` and other works'
    rows are not in it) and the claim files' entries for them. Other works graded, approved or taken meanwhile change nothing."""
    want = set(numbers)
    files: dict[str, tuple[int, int]] = {}
    for sub in (paths.NOTES, paths.MARKED):
        base = a_dir / sub
        for p in (base.iterdir() if base.is_dir() else []):
            if p.is_file() and _of_numbers(p.name, want):
                try:
                    st = p.stat()
                except OSError:
                    continue
                files[f"{sub}/{p.name}"] = (st.st_size, st.st_mtime_ns)
    rows = {}
    for path in grades.files(a_dir):
        got = grades.read_file(path)
        mine = {n: got[n] for n in sorted(want & got.keys())}
        if mine:                                                    # a new file of another grader with no sampled row: nothing
            rows[path.name] = mine
    held = {}
    base = claims.folder(a_dir)
    for path in (sorted(base.glob("*.json")) if base.is_dir() else []):
        try:
            taken = json.loads(path.read_text(encoding="utf-8")).get("numbers") or {}
        except (OSError, ValueError, AttributeError):   # half-synced: skipped, as claims.read_all does
            continue
        mine = {n: str(at) for n, at in taken.items() if grade.number_key(str(n)) in want}
        if mine:
            held[path.name] = mine
    return {"files": files, "rows": rows, "claims": held}


def _draft_sha(a_dir: Path) -> str:
    """What of the draft grading would read: rubric.json and the text files that go to the top of פדגוגי."""
    h = hashlib.sha256()
    d = draft.draft_dir(a_dir)
    for name in (paths.RUBRIC_JSON, *(k for k in deliver.TOP if k.lower().endswith(".md"))):
        try:
            h.update(name.encode("utf-8") + b"\0" + (d / name).read_bytes() + b"\0")
        except OSError:
            h.update(name.encode("utf-8") + b"\0-\0")
    return h.hexdigest()


def _context(a_dir: Path):
    """The grading context as it will be after the draft is delivered (the module's docstring)."""
    files = deliver.from_draft(draft.draft_dir(a_dir))
    if "Rubric.md" not in files:
        raise ValueError(NO_DRAFT + " (בטיוטה אין Rubric.md)")
    rubric = draft.read_rubric(a_dir)
    points = None if rubric is not None else importing.as_rubric(a_dir)
    with deliver._staging(a_dir, files) as staged:                 # the same folder the delivery checks against
        ctx = grade.load_context(a_dir, pedagogy_dir=staged)
        labels = [q.label for q in ctx.questions]
        found = (deliver.rubric_points(rubric, labels) if rubric is not None
                 else {**grade.pedagogy_points(grade.pedagogy_text(grade.pedagogy_files(a_dir, folder=staged)), labels),
                       **(deliver.rubric_points(points, labels) if points else {})})
    rows = deliver.new_rows(a_dir, rubric, points)                 # an approval writes the questions by section: so do the samples
    if rows:
        ctx.questions = [grade.Question(row["label"], row["points"], str(row.get("criteria") or ""), row.get("deductions") or [])
                         for row in rows]
        found = {row["label"]: row["points"] for row in rows}
    key = ctx.official_key
    for q in ctx.questions:
        if found.get(q.label) and not (key and key.points.get(q.label)):
            q.points = found[q.label]
    if ctx.no_rubric and all(q.points for q in ctx.questions):    # the draft gives the points the details lacked
        ctx.no_rubric = ""
    return ctx


def _write_run(out: Path, run: dict) -> None:
    atomic.write_json_atomic(out / RUN, run)


def _clear(out: Path) -> None:
    """The files of the last run (only what a run writes: its .json and .pdf files)."""
    for p in list(out.glob("*.json")) + list(out.glob("*.pdf")) if out.is_dir() else []:
        p.unlink(missing_ok=True)


def _result(n: str, note: dict, ctx, names: list[str]) -> dict:
    out = {"number": n, **{k: note[k] for k in _KEEP if k in note},
           "questions": [{"label": q.label, "points": q.points} for q in ctx.questions], "max_grade": ctx.max_grade}
    return privacy.scrub_all(out, names)


def run_samples(a_dir: Path, job, *, by: str, numbers: list[str] | None = None, ask=None, model: str | None = None,
                parallel: int = PARALLEL) -> dict:
    """Grades `numbers` (default `pick`) by the draft, `parallel` at a time (a work takes 2-3 minutes). `ask`/`model`: as in
    `grade.grade_offline` (None = the real Claude of this computer, with the zoom pass). Returns {numbers, graded, failed,
    stopped}. ValueError (no draft, a number with no work, nothing left), `draft.Busy`, `SamplesTouched` (results kept, marked
    `touched`), `grade.ClaudeLimit`."""
    a_dir = Path(a_dir)
    moodle_id = _moodle_id(a_dir)
    state = draft.read_state(a_dir)
    if state is None:
        raise ValueError(NO_DRAFT)
    if state.get("step") == "building":
        raise ValueError(BUILDING)
    held = draft.busy(a_dir)
    if held is not None:
        raise draft.Busy(*held)
    if numbers is None:
        numbers = pick(a_dir)
    else:
        have = set(grade.submission_numbers(a_dir))
        numbers = list(dict.fromkeys(grade.number_key(str(n)) for n in numbers))
        unknown = [n for n in numbers if n not in have]
        if unknown:
            raise ValueError(f"אין במטלה עבודות כאלה: {', '.join(unknown[:10])}")
    if not numbers:
        raise ValueError(NONE_LEFT)
    total = len(numbers)
    job.step("prepare", 0, total, "מכינים את הטיוטה לבדיקה…")
    if draft.read_rubric(a_dir) is not None:                       # the works are graded by Rubric.md: never by one older than the table
        built = edit.render_if_stale(a_dir)
        if not built["rendered"]:
            raise ValueError(f"{NOT_FRESH}{built['error']}")
    sha = _draft_sha(a_dir)                                        # before it is read: a save in between makes the results "older"
    ctx = _context(a_dir)
    grade.require_rubric(ctx)
    every = grade.student_names(a_dir)                             # only to scrub what is written here
    out = folder(moodle_id)
    before = _grading_state(a_dir, numbers)
    earlier, opened = [n for n in shown(a_dir) if n not in numbers], _opened(a_dir)     # read before the last round's files go
    _clear(out)
    out.mkdir(parents=True, exist_ok=True)
    run = {"at": datetime.now().isoformat(timespec="seconds"), "by": by, "numbers": numbers, "draft": sha, "opened": opened, "before": earlier,
           "model": model or grade.default_model(), "done": [], "failed": {}, "stopped": False, "finished": False}
    _write_run(out, run)
    failure: Exception | None = None
    halt = threading.Event()                                       # the quota or a missing key: the works not started yet are not

    alone, warmed = threading.Lock(), threading.Event()

    def one(n: str):
        if not warmed.is_set():
            with alone:
                if not warmed.is_set():
                    try:
                        return graded(n)
                    finally:
                        warmed.set()
        return graded(n)

    def graded(n: str):
        if job.stop.is_set() or halt.is_set():
            return None
        try:
            return grade.grade_offline(a_dir, n, ctx, ask=ask, model=model)
        except Exception as e:
            if isinstance(e, grade.NoApiKey) or grade.is_limit(str(e)):
                halt.set()                                         # here, before the works that waited for the first one start
            raise

    def told() -> None:
        ready = len(run["done"]) + len(run["failed"])
        job.step("grading", ready, total, (f"בודקים {total} עבודות לפי הטיוטה: {ready} מוכנות" + ("" if ready else ". הראשונה לבד, והשאר אחריה ביחד"))
                 if total > 1
                 else f"בודקים את עבודה {numbers[0]} לפי הטיוטה")
    told()
    with ThreadPoolExecutor(max_workers=max(1, min(parallel, total))) as pool:
        futures = {pool.submit(one, n): n for n in numbers}
        for fut in as_completed(futures):                          # every one is read, also after a failure: a work already paid for is kept
            n = futures[fut]
            try:
                got = fut.result()
                if got is None:
                    run["stopped"] = run["stopped"] or job.stop.is_set()
                    continue
                note, marked = got
                atomic.write_json_atomic(out / f"{n}.json", _result(n, note, ctx, every.get(n, [])))
                atomic.write_atomic(out / f"{n}.pdf", marked)
                run["done"] = [x for x in numbers if x in run["done"] or x == n]
            except grade.NoApiKey as e:
                failure = failure or e
            except Exception as e:  # noqa: BLE001 - one work that failed does not stop the others (as in grade_assignment)
                if grade.is_limit(str(e)):
                    job.limit, failure = True, failure or e
                else:
                    run["failed"][n] = privacy.scrub(str(e) or type(e).__name__, every.get(n, []))
            _write_run(out, run)
            told()
    if job.limit and failure is not None:
        failure = grade.ClaudeLimit(f"המכסה של Claude נגמרה אחרי {len(run['done'])} עבודות לדוגמה. "
                                    f"אפשר להריץ שוב כשהיא מתחדשת. ({failure})")
    touched = _grading_state(a_dir, numbers) != before
    if failure is not None:
        run["error"] = str(failure) or type(failure).__name__
    else:
        run["finished"] = True
    if touched:
        run["touched"] = True                                      # the results stay; the screen says what happened
    _write_run(out, run)
    if touched:
        raise SamplesTouched(TOUCHED) from failure
    if failure is not None:
        raise failure
    job.step("done", len(run["done"]), total, f"נבדקו {len(run['done'])} מתוך {total} עבודות לדוגמה")
    return {"numbers": numbers, "graded": run["done"], "failed": run["failed"], "stopped": run["stopped"]}


def _run_of(a_dir: Path) -> dict | None:
    try:
        got = _read_json(folder(_moodle_id(a_dir)) / RUN)
    except ValueError:
        return None
    return got if isinstance(got, dict) else None


def results(a_dir: Path) -> list[dict]:
    """The results of the last run, in its order: [{number, grade, points, comments, marks, unsure, review, feedback,
    questions: [{label, points}], max_grade, ...}]; [] when none ran."""
    a_dir = Path(a_dir)
    run = _run_of(a_dir)
    if not run:
        return []
    out = folder(_moodle_id(a_dir))
    got = [_read_json(out / f"{n}.json") for n in run.get("done") or [] if isinstance(n, str)]
    return [r for r in got if isinstance(r, dict)]


def view(a_dir: Path) -> dict:
    """What the screen shows: {count, numbers, at, by, failed, stopped, finished (False with no error and no stop and no job
    running = the run was cut: a crash, a closed laptop), touched (Ruling T12-touched), older (the draft changed since), error?,
    next (the works of the next round), seen (those of `next` that the build read), over (how many works the rounds of this draft went
    over), again (those of `next` that were in a round already: no others are left), cost, results}."""
    a_dir = Path(a_dir)
    run = _run_of(a_dir) or {}
    rows = results(a_dir)
    try:
        upcoming, had = pick(a_dir), shown(a_dir)
        read = _read_by_build(_moodle_id(a_dir))
    except ValueError:
        upcoming, had, read = [], [], set()
    out = {"count": len(rows), "numbers": run.get("numbers") or [], "at": run.get("at"), "by": run.get("by"),
           "failed": run.get("failed") or {}, "stopped": bool(run.get("stopped")), "finished": bool(run.get("finished")),
           "touched": bool(run.get("touched")),
           "older": bool(run) and run.get("draft") != _draft_sha(a_dir), "next": upcoming,
           "seen": [x for x in upcoming if x in read], "over": len(had), "again": [x for x in upcoming if x in had],
           "cost": COST, "results": rows}
    if run.get("error"):
        out["error"] = run["error"]
    return out
