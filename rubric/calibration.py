"""כיול מתוך עבודות שנבדקו: סבב ה-Step 7 של הסקיל, דרך מסך הדילמות (item 22, Plan B Task 15).

אחרי שהבדיקה בדקה לפחות 50 עבודות (או את כולן) לפי המחוון הנוכחי, דוחות הבדיקה שלהן (`Grading notes`, מספרים בלבד) אומרים מה
המחוון החמיץ. `run_calibration` רצה מהחוט של עבודת הרקע ומחזיקה את המטלה (`draft.holding`); התפקיד אחד, מחזיר טקסט בלבד, וכל
הכתיבה היא של החוט הזה:
1. **אילו עבודות נספרות** (`notes_for`, `eligible`): `rubric_fp` של ההערה שווה ל-`grade.context_fingerprint` של היום; הערה בלי
   `rubric_fp` (נבדקה לפני Task 14) נספרת רק כש-`graded_at` שלה אחרי המסירה האחרונה (`rubric_delivered` ביומן הפעילות), ובלי
   מסירה רשומה היא לא נספרת (אין ממה לדעת באיזה מחוון נבדקה); הערה עם fp אחר אף פעם. עבודה שאושרה נספרת גם: זו החלטה של בודק.
2. **מה נשלח** (רק זה; הגשות לא נקראות): `calibration-input.md` (הפלט של `calibrate.build` של הסקיל, אחרי שהדוחות סודרו לפי שאלות
   המחוון דרך `deliver.label_matches` ונוקו משמות), `rubric.json` (המחוון כולו, לפי הטיוטה אם יש) ו-`agents.md` (הפסקאות של
   `grader-*.md` של `Agents/` ושל `findings.md` לשלוש השאלות עם הכי הרבה טעויות שאין להן שורה, `rounds.agent_paragraphs`). ההוראות:
   `## Step 7` של הסקיל. מודל `SONNET`.
3. **התשובה** `schemas.CALIBRATION` נקייה משמות ונשמרת ב-`Draft/Rounds/calibration-N.json` (מספרי עבודות, בלי שמות). כל תיקון
   (add / reword / note) הופך לדילמה במסך הדילמות עם `patch`; שום דבר בטיוטה לא משתנה לפני ה"כן" של אדם: אפשרות ראשונה =
   `dilemmas.decide` מחילה אותו דרך `patches.apply_to_draft`. שינוי ניקוד לא נכנס כתיקון: הוא שאלה בלי `patch` (הניקוד משתנה
   רק בעורך הטבלה, Ruling P1). טיוטה נפתחת מהמחוון המאושר רק אחרי שהתפקיד ענה ויש מה להכריע.
4. `close_decided` כותבת ליומן השינויים של הטיוטה "כיול מ-N דוחות: +a שורות, k ניסוחים" כשכל הדילמות של הסבב הוכרעו.

**מחיר של `eligible`** (רצה בכל בדיקת מצב של המסך): קריאת רשימת תיקיית `Grading notes` (גודל וזמן של כל קובץ מהרשימה עצמה),
קובץ הערה נקרא רק כשהגודל או הזמן שלו השתנו מאז הקריאה הקודמת, וה-fingerprint והמסירה האחרונה נשמרים לפי חתימה של הקבצים שהם
קוראים (ולכל היותר `FP_TTL_S` שניות). ל-1,000 עבודות: סריקה ראשונה = 1,000 קריאות של קובץ JSON קטן (כמו `stale_works`), ואחריה
כל בדיקה היא רשימה של 1,000 שמות ו-0 קריאות.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from activity_log import read as read_log
from grading import claude_jobs, grade
from moodle import atomic, paths

from . import build, deliver, dilemmas, draft, edit, privacy, rounds, schemas, skill, team_words
from . import patches as patching

MIN_GRADED = 50
COST = "≈ 15–25K טוקנים"                  # SKILL.md Step 7 ("≈ 15–25K: the rubric is the big part"): מוצג לפני ה"כן" (ruling 12)
ROUNDS = rounds.ROUNDS
FP_TTL_S = 30
TOP_QUESTIONS = 3                          # השאלות עם הכי הרבה טעויות שאין להן שורה, שהפסקאות שלהן נשלחות
IMPORTED = "כיול צריך מכוון שנבנה מ-rubric.json"
NOT_YET = "כיול מתחיל אחרי {min} עבודות שנבדקו (או כולן): עוד {n} עבודות"
EMPTY = rounds.EMPTY
OPTIONS = {"add": "להוסיף למכוון", "reword": "לנסח מחדש", "note": "להוסיף הערה"}
NO = "לא"
BUILDING = "הבנייה של הטיוטה לא הסתיימה: ממשיכים אותה (או זורקים) לפני כיול"
OPEN = "יש עוד דילמות כיול פתוחות מסבב קודם: פותחים את המכוון לעריכה ומכריעים בהן (או מוחקים אותן) לפני כיול נוסף"
TABLE_CHANGED = ('הסקיל rubric-builder השתנה: בפלט של calibrate.py אין טבלה "## לפי שאלה" עם שורה לכל שאלה של המחוון '
                 "({rows} שורות, {count} שאלות), והמערכת קוראת ממנה אילו שאלות לשלוח לוועדה")

PROMPT = """

---
You are the committee of ONE calibration round (Step 7 above), as one agent on `sonnet`. Do not write any file and do not use
any tool other than Read on the files listed in the message: `calibration-input.md` (the output of `calibrate.py`: what the
bot found that the rubric does not cover, work numbers only), `rubric.json` (the whole rubric: its rows are what the mistakes
are compared with) and `agents.md` (only the paragraphs of the agents' reports and of `findings.md` about the questions with
the most uncovered mistakes). Submissions are never re-read.

Answer in the five voices, in `voices` (Hebrew, <= 40 lines in all, one short paragraph each): {voices}. Per question: which
uncovered mistakes are a NEW row (desc, type, regular, strict = regular + 1), which are an EXISTING row that needs clearer
wording (quote the exact current desc and the new one), which stay out (a one-off, or already a general rule), and which
"unsure" clusters need a sentence in `note`.

Then, in `patches`, the changes a person may tick, each exactly in the shapes of `scripts/apply_patches.py` and nothing else:
`add` (q, letter, action, desc, type, regular, strict), `reword` (q, letter, action, old_desc = the exact current desc, desc)
and `note` (q, letter, action, note). `q` is the question's `n` and `letter` the section's letter, as in `rubric.json`.
`regular` and `strict` are whole points: the table takes no halves.
Points never change in a calibration round: a deduction too high or too low, a section's points, a rebalance: put it in
`questions` (one line each, Hebrew) and not in a patch. Anything that is not a patch but a question for the person goes there too.
"""


# ---------- which graded works count ----------
_notes: dict[str, dict[str, tuple]] = {}    # assignment folder -> {file name: ((mtime_ns, size), info)}
_fp: dict[str, tuple] = {}                  # assignment folder -> (signature, time, fingerprint)
_delivery: dict[str, tuple] = {}            # assignment folder -> (signature, when the last delivery was written, local time or None)


def _load(path: Path) -> dict:
    """The one JSON read of a notes file: {} for one that is missing, broken or not a dict."""
    try:
        got = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def _info(path: Path) -> dict:
    note = _load(path)
    return {"graded": bool(note.get("points")), "fp": note.get("rubric_fp") if isinstance(note.get("rubric_fp"), str) else "",
            "at": note.get("graded_at") if isinstance(note.get("graded_at"), str) else ""}


def _scan(a_dir: Path) -> dict[str, dict]:
    """{number: info} of every notes file, reading only the files that changed since the last scan of this folder."""
    folder, key = Path(a_dir) / paths.NOTES, str(Path(a_dir).resolve())
    kept, fresh, out = _notes.get(key, {}), {}, {}
    try:
        entries = [e for e in os.scandir(folder) if e.name.endswith(".json") and e.is_file()] if folder.is_dir() else []
    except OSError:
        entries = []
    for e in entries:
        try:
            st = e.stat()
        except OSError:
            continue
        stamp = (st.st_mtime_ns, st.st_size)
        old = kept.get(e.name)
        got = old[1] if old and old[0] == stamp else _info(Path(e.path))
        fresh[e.name] = (stamp, got)
        out[grade.number_key(e.name[:-5])] = got
    _notes[key] = fresh
    return out


def _stat(p: Path) -> tuple:
    try:
        x = Path(p).stat()
        return (p.name, x.st_mtime_ns, x.st_size)
    except OSError:
        return (Path(p).name, None, None)


def _material_signature(a_dir: Path) -> tuple:
    """Size and time of the folder's own files the fingerprint reads most often: the details and the top of the pedagogy folder."""
    a_dir = Path(a_dir)
    top = [p for p in draft.pedagogy_dir(a_dir).iterdir() if p.is_file()] if draft.pedagogy_dir(a_dir).is_dir() else []
    return tuple(_stat(p) for p in [a_dir / paths.INFO, *sorted(top)])


def _fingerprint(a_dir: Path) -> str:
    key, sig, now = str(Path(a_dir).resolve()), _material_signature(a_dir), time.monotonic()
    held = _fp.get(key)
    if held and held[0] == sig and now - held[1] < FP_TTL_S:
        return held[2]
    value = grade.context_fingerprint(a_dir)
    _fp[key] = (sig, now, value)
    return value


def _naive_local(text: str) -> datetime | None:
    try:
        when = datetime.fromisoformat(str(text))
    except ValueError:
        return None
    return when.astimezone().replace(tzinfo=None) if when.tzinfo else when


def _last_delivery(a_dir: Path) -> datetime | None:
    """When the last `rubric_delivered` event was written (local time), None when none is on record."""
    folder, key = Path(a_dir) / paths.ACTIVITY_LOG, str(Path(a_dir).resolve())
    sig = tuple(_stat(p) for p in sorted(folder.glob("*.jsonl"))) if folder.is_dir() else ()
    held = _delivery.get(key)
    if held and held[0] == sig:
        return held[1]
    events = [w for w in (_naive_local(e.get("at")) for e in read_log(a_dir, "rubric_delivered")) if w]
    value = max(events) if events else None
    _delivery[key] = (sig, value)
    return value


def _counted(a_dir: Path) -> list[str]:
    """The numbers of the graded works whose note was written by the rubric that grades now (see the top of the file)."""
    found = _scan(a_dir)
    now = _fingerprint(a_dir)
    since = _last_delivery(a_dir) if any(i["graded"] and not i["fp"] for i in found.values()) else None
    out = []
    for n, i in found.items():
        if not i["graded"]:
            continue
        if i["fp"]:
            if i["fp"] == now:
                out.append(n)
        elif since is not None and (at := _naive_local(i["at"])) is not None and at >= since:
            out.append(n)
    return sorted(out)


def uncounted(a_dir: Path) -> int:
    """How many graded works have no fingerprint and still do not count (`_counted`): graded before the rubric was delivered from the
    site, or with no delivery on record. Read only; the panel says in one line why they are not in `eligible`'s count."""
    a_dir = Path(a_dir)
    found = _scan(a_dir)
    bare = [n for n, i in found.items() if i["graded"] and not i["fp"]]
    if not bare:
        return 0
    counted = set(_counted(a_dir))
    return sum(1 for n in bare if n not in counted)


def eligible(a_dir: Path) -> dict:
    """{"graded": works of the current rubric, "needed": how many more works until it may run, "ok"}. ok when graded >= `MIN_GRADED`
    or every submission is graded; `needed` is then 0, else the works still to grade for either of the two. Reads only."""
    a_dir = Path(a_dir)
    graded = len(_counted(a_dir))
    if graded >= MIN_GRADED:
        return {"graded": graded, "needed": 0, "ok": True}
    submissions = len(grade.submission_numbers(a_dir))
    if submissions and graded >= submissions:
        return {"graded": graded, "needed": 0, "ok": True}
    left = min(MIN_GRADED - graded, submissions - graded) if submissions > graded else MIN_GRADED - graded
    return {"graded": graded, "needed": left, "ok": False}


_KEEP = ("points", "mistakes", "unsure", "review", "review_kind", "graded_at")


def notes_for(a_dir: Path) -> list[dict]:
    """The notes of the counted works, by number, each as {"number", "points", "mistakes", "unsure", "review", "review_kind", "graded_at"}
    (what `calibrate.build` reads; never the comments, marks or any other free text of a work)."""
    a_dir = Path(a_dir)
    out = []
    for n in _counted(a_dir):
        note = grade.read_notes(a_dir, n)
        if note.get("points"):
            out.append({"number": n, **{k: note[k] for k in _KEEP if k in note}})
    return out


def imported(a_dir: Path) -> bool:
    """The rubric came from an import (no `rubric.json` to patch): a delivered one, or a draft with no table."""
    from . import importing
    a_dir = Path(a_dir)
    if draft.read_state(a_dir) is None:
        return importing.delivered_import(a_dir)
    return draft.read_rubric(a_dir) is None


# ---------- the input of the committee ----------
def by_question(notes: list[dict], table: dict, labels: list[str]) -> list[dict]:
    """`calibrate.build` reads a note's lists by the rubric's question index, and a note's lists are by the check's labels, so each
    note is laid out by the rubric's questions first, through `deliver.label_matches` only: a question's points are the sum of its
    labels', its mistakes the labels' together and it is unsure when any of them is."""
    index = {label: i for i, label in enumerate(labels)}
    groups = [sorted({index[m["label"]] for m in deliver.label_matches(q, labels) if m["label"] in index})
              for q in table.get("questions") or [] if isinstance(q, dict)]

    def pick(values, i):
        return values[i] if isinstance(values, list) and i < len(values) else None
    out = []
    for note in notes:
        pts, uns, mis = note.get("points"), note.get("unsure"), note.get("mistakes")
        out.append({**note,
                    "points": [sum(float(pick(pts, i) or 0) for i in g) for g in groups],
                    "unsure": [any(bool(pick(uns, i)) for i in g) for g in groups],
                    "mistakes": [[m for i in g for m in (pick(mis, i) or []) if isinstance(m, str)] for g in groups]})
    return out


def _uncovered(text: str, count: int) -> list[int]:
    """The last column of `calibrate.build`'s per-question table (the mistakes that match no row of the rubric), by question.
    `skill.SkillChanged` when that table is missing or has not a row per question (R15: a changed skill is never read as "nothing found")."""
    lines = text.splitlines()
    try:
        start = next(i for i, l in enumerate(lines) if l.startswith("## ") and "לפי שאלה" in l)
    except StopIteration:
        raise skill.SkillChanged(TABLE_CHANGED.format(rows=0, count=count)) from None
    rows = []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
        if cells and re.fullmatch(r"\d+", cells[-1]):
            rows.append(int(cells[-1]))
    if len(rows) != count:
        raise skill.SkillChanged(TABLE_CHANGED.format(rows=len(rows), count=count))
    return rows


def _sections_of(table: dict, text: str) -> list[tuple[str, str]]:
    """[(n, letter)] of the sections of the questions with most uncovered mistakes (at most TOP_QUESTIONS); [] when none has any. `skill.SkillChanged` as `_uncovered`."""
    questions = [q for q in table.get("questions") or [] if isinstance(q, dict)]
    counts = _uncovered(text, len(questions))
    ranked = sorted((i for i, c in enumerate(counts) if c > 0), key=lambda i: (-counts[i], i))[:TOP_QUESTIONS]
    return [(str(questions[i].get("n", "")).strip(), str(s.get("letter", "")).strip())
            for i in sorted(ranked) for s in questions[i].get("sections") or [] if isinstance(s, dict)]


def _where(p: dict) -> str:
    return f"{p['q']} סעיף {p['letter']}"


def _dilemma(p: dict, works: int, by: str) -> dict:
    head = f"כיול מ-{works} דוחות, {_where(p)}: "
    if p["action"] == "add":
        text = (f'{head}הבוט תיאר טעות שאין לה שורה במכוון ({p["type"]}): "{p["desc"]}" (רגיל {p["regular"]}, מחמיר {p["strict"]}). '
                "להוסיף שורה?")
    elif p["action"] == "reword":
        text = f'{head}הניסוח של שורה לא מתאים למה שקורה בפועל. במקום "{p["old_desc"]}" לכתוב "{p["desc"]}"?'
    else:
        text = f'{head}להוסיף הערה בסעיף: "{p["note"]}"?'
    return {"source": "calibration", "q": p["q"], "section": {"q": p["q"], "letter": p["letter"]}, "seen": 0, "text": text,
            "options": [OPTIONS[p["action"]], NO], "patch": p, "by": by}


# ---------- the round's files ----------
def _dir(a_dir: Path) -> Path:
    return draft.draft_dir(a_dir) / ROUNDS


def _files(a_dir: Path) -> list[Path]:
    folder = _dir(a_dir)
    return sorted(folder.glob("calibration-*.json"), key=lambda p: int(re.search(r"(\d+)", p.stem).group(1))) if folder.is_dir() else []


def _next(a_dir: Path) -> int:
    return 1 + max([int(re.search(r"(\d+)", p.stem).group(1)) for p in _files(a_dir)] or [0])


def last_run(a_dir: Path) -> dict | None:
    """{"n", "at", "by", "works", "dilemmas": how many} of the last calibration round saved in the draft, or None."""
    files = _files(Path(a_dir))
    got = _load(files[-1]) if files else {}
    if not got:
        return None
    return {"n": got.get("n"), "at": got.get("at"), "by": got.get("by"), "works": got.get("works"), "dilemmas": len(got.get("dilemmas") or [])}


def open_count(a_dir: Path) -> int:
    """How many dilemmas of source "calibration" still wait for a decision (Dilemmas.json outlives an approval, which discards the draft)."""
    try:
        return sum(1 for i in dilemmas.read(Path(a_dir)) if i.get("source") == "calibration" and not i.get("decision"))
    except (ValueError, OSError):
        return 0


def view(a_dir: Path) -> dict:
    """What the approved phase shows: `eligible`, the cost line, whether the rubric is an import, the calibration dilemmas still open, the
    last round and `uncounted` (graded works with no fingerprint that do not count: graded before the site delivered the rubric)."""
    return {**eligible(a_dir), "cost": COST, "imported": imported(a_dir), "open": open_count(a_dir), "last": last_run(a_dir),
            "uncounted": uncounted(a_dir)}


def run_calibration(a_dir: Path, job: claude_jobs.Job, *, by: str, role: Callable[..., dict] = claude_jobs.run_role) -> dict:
    """Runs the calibration round (see the top of the file) and returns what `Rounds/calibration-N.json` holds:
    {n, at, by, works, numbers, voices, patches, questions, dilemmas: [ids], logged}. `ValueError` (an imported rubric, fewer works than
    `MIN_GRADED`, no rubric, a draft whose build stopped, an empty answer), `draft.Busy` / `draft.Conflict`, `claude_jobs.RoleFailed`
    (nothing was written). A round that found nothing to decide opens no draft and writes no file: its voices are the job's result."""
    a_dir = Path(a_dir)
    with draft.holding(a_dir) as lock:
        job.step("calibration", 0, 3, "קוראים את דוחות הבדיקה")
        state = draft.read_state(a_dir)
        if state is not None and state.get("step") == "building":
            raise ValueError(BUILDING)
        if imported(a_dir):
            raise ValueError(IMPORTED)
        if open_count(a_dir):
            raise ValueError(OPEN)
        got = eligible(a_dir)
        if not got["ok"]:
            raise ValueError(NOT_YET.format(min=MIN_GRADED, n=got["needed"]))
        table = draft.read_rubric(a_dir) if state is not None else atomic.read_json(draft.notes_dir(a_dir) / paths.RUBRIC_JSON)
        if not isinstance(table, dict):
            raise ValueError(rounds.NO_TABLE)
        notes = notes_for(a_dir)
        labels = list(edit.question_points(a_dir))
        every = grade.student_names(a_dir)
        names = sorted({n for note in notes for n in every.get(note["number"], [])}, key=len, reverse=True)
        scratch = Path(tempfile.mkdtemp(prefix="rubric-calibration-")).absolute()
        try:
            shown = [", ".join(dict.fromkeys(m["label"] for m in deliver.label_matches(q, labels))) or str(q.get("n", ""))
                     for q in table.get("questions") or [] if isinstance(q, dict)]
            text = privacy.scrub(skill.load("calibrate").build(by_question(privacy.scrub_all(notes, names), table, labels), table, shown), names)
            base = draft.draft_dir(a_dir) if state is not None else draft.notes_dir(a_dir)
            source = scratch / "source"
            source.mkdir()
            for p in [*sorted((base / draft.AGENTS).glob("grader-*.md")), base / draft.FINDINGS]:
                if p.is_file():
                    shutil.copy2(p, source / p.name)
            sections = _sections_of(table, text)
            paragraphs = rounds.agent_paragraphs(source, sections) if sections else ""
            (scratch / "calibration-input.md").write_text(text, encoding="utf-8", newline="\n")
            (scratch / "rubric.json").write_text(
                json.dumps(privacy.scrub_all(table, names), ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
            (scratch / "agents.md").write_text(
                privacy.scrub(paragraphs or "(אין פסקאות רלוונטיות בדוחות הסוכנים)\n", names), encoding="utf-8", newline="\n")
            prompt = skill.section(skill.SKILL / "SKILL.md", "## Step 7") + PROMPT.format(voices=", ".join(rounds.VOICES)) + team_words.of(a_dir)
            job.step("calibration", 1, 3, "הוועדה קוראת את הדוחות")
            answer = role(prompt, [scratch / "calibration-input.md", scratch / "rubric.json", scratch / "agents.md"],
                          schemas.CALIBRATION, model=build.SONNET, tools="Read", purpose="rubric-calibration")
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        draft.keep(lock)
        voices, good, questions = rounds._sanitized(answer, names)
        good, questions = rounds.takes(table, good, questions)
        works = len(notes)
        items = [_dilemma(p, works, by) for p in good]
        items += [{"source": "calibration", "q": "", "section": None, "seen": 0, "options": [], "patch": None, "by": by,
                   "text": f"כיול מ-{works} דוחות: {q}"} for q in questions]
        done = {"n": 0, "at": datetime.now().isoformat(timespec="seconds"), "by": by, "works": works,
                "numbers": [note["number"] for note in notes], "voices": voices, "patches": good, "questions": questions,
                "dilemmas": [], "logged": False}
        if not items and state is None:
            job.step("calibration", 3, 3, "הכיול הסתיים: אין מה להכריע")
            return done
        job.step("calibration", 2, 3, "פותחים את הדילמות")
        if state is None:
            draft.open_draft(a_dir, by)
        added = dilemmas.add(a_dir, items)        # ids from what add returns, never by text (an earlier round may have the same words)
        done["dilemmas"] = [i["id"] for i in added]
        done["n"] = _next(a_dir)
        with draft.writing(a_dir):
            atomic.write_json_atomic(_dir(a_dir) / f"calibration-{done['n']}.json", done)
        if done["dilemmas"]:
            draft.write_state(a_dir, step="dilemmas")
        job.step("calibration", 3, 3, "הכיול הסתיים")
        return done


def _took(item: dict, action: str) -> bool:
    """The decision was a yes to the item's own patch of that action, in its section (what `dilemmas.decide` applies)."""
    patch, decision, options = item.get("patch"), item.get("decision") or {}, item.get("options") or []
    return bool(isinstance(patch, dict) and patch.get("action") == action and options and decision.get("scope") == "section"
                and decision.get("text") == options[0])


def close_decided(a_dir: Path) -> list[str]:
    """For each calibration round whose dilemmas are all decided (a removed one does not wait), once: writes "- כיול מ-N דוחות: +a שורות,
    k ניסוחים" to the draft's changelog and marks the round `logged`. Returns the lines it wrote. [] without a draft."""
    a_dir = Path(a_dir)
    if draft.read_state(a_dir) is None:
        return []
    written = []
    for path in _files(a_dir):
        got = _load(path)
        if not got or got.get("logged") or not got.get("dilemmas"):
            continue
        items = {i.get("id"): i for i in dilemmas.read(a_dir)}
        mine = [items[i] for i in got["dilemmas"] if i in items]
        if not mine or any(not i.get("decision") for i in mine):
            continue
        line = f"- כיול מ-{got.get('works')} דוחות: +{sum(_took(i, 'add') for i in mine)} שורות, {sum(_took(i, 'reword') for i in mine)} ניסוחים"
        with draft.writing(a_dir):
            patching._log(a_dir, line)
            atomic.write_json_atomic(path, {**got, "logged": True})
        written.append(line)
    return written
