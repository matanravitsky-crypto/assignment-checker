"""סבב הערות: ועדה של קולות של Claude קוראת את ההערות הפתוחות ומציעה תיקונים שאדם מסמן (item 17, SKILL.md "## Step 6").

`run_round` רצה מהחוט של עבודת הרקע ומחזיקה את המטלה (`draft.holding`); התפקיד מחזיר טקסט בלבד, וכל הכתיבה היא של החוט הזה:
1. **טיוטה**: אם אין (מחוון מאושר, הערה אחרי האישור) נפתחת אחת מהמחוון המאושר (`draft.open_draft`): ראש `פדגוגי/` לא משתנה עד
   שמאשרים. טיוטה שהבנייה שלה נעצרה (step "building") לא מקבלת סבב.
2. **מה נשלח** (רק זה; הגשות לא נקראות מחדש): `remarks.md` (ההערות שנבחרו), `rubric-part.json` (`relevant`: רק הסעיפים
   ש-ההערות מזכירות, והמחוון כולו כשהערה אחת לא מזכירה סעיף), `agents.md` (`agent_paragraphs`: הפסקאות של אותם סעיפים בקובצי
   `Agents/` של הטיוטה) ו-`pages/` של העבודות שההערות מזכירות: העמודים שהבודק סימן בהם את השאלה של ההערה (`_marks`, ומה שהוא כתב
   שם נכנס ל-`remarks.md`), אחרת עמודי הבנייה שעוד במחשב הזה (`work.pages_dir`), אחרת העמודים הראשונים של ההגשה (`_draw`, בתיקייה
   הזמנית בלבד); בלעדיהם ההוראות אומרות שהסבב רץ בלי עמודים (החלופה של הסקיל). ההוראות: `## Step 6` של הסקיל ואחריו חמשת הקולות. מודל `SONNET`.
3. **התשובה** `schemas.ROUND` עוברת `privacy.scrub` עם השמות של העבודות של ההערות ושל המדגם (Ruling C5) ונשמרת
   ב-`Draft/Rounds/round-N.json`; ההערות מסומנות כמטופלות בקובץ של `by`. תיקון שאינו add / reword / note / points
   לא נשמר כתיקון: הוא עובר לשאלות, שמוצגות כהערות בלבד. `points` משנה כמה שורת הורדה קיימת מורידה, רק כשאדם מסמן אותו (המסך
   מראה מכמה לכמה, `was`); הניקוד של סעיף ושל שאלה משתנה רק בעורך הטבלה (Ruling P1).

`accept` מחילה את התיקונים שסומנו דרך `patches.apply_to_draft` (אותה בנייה מחדש של ה-PDF, שורה ביומן, ו"נתקבל" בקובץ הסבב
באותה כתיבה קצרה; "כבר נקלט" נבדק שוב בתוך אותה כתיבה, כך שתיקון לא נקלט פעמיים).

`take_all` (הסבבים של 5 העבודות, `dashboard/new_rubric_jobs.start_next`) מחילה את כולם בלי סימון.

`discard` זורקת את הטיוטה ומחזירה לפתוחות את ההערות שהסבבים שלה טיפלו בהן (`remarks.reopen`, בקובץ של מי שזורק).
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Callable

from grading import claude_jobs, grade
from moodle import atomic, paths

from . import build, deliver, draft, privacy, remarks, schemas, skill, team_words
from . import patches as patching
from . import work as workdir

ROUNDS = "Rounds"                         # בתיקיית הטיוטה: round-N.json
ROUND_COST = "≈ 10–30K טוקנים"            # נמדד 2026-12-25: 12K בלי עמודים, ועוד כ-1.5K לכל עמוד של עבודה: מחיר לפני כן (ruling 12)
PAGES_PER_WORK = 8
PAGES_MAX = 24
VOICES = ("solver", "student", "lecturer", "ta", "grader")
BUILDING = "הבנייה של הטיוטה לא הסתיימה: ממשיכים אותה (או זורקים) לפני סבב הערות"
NO_REMARKS = "אין הערות פתוחות מהמספרים שנבחרו (אולי כבר טופלו בסבב)"
NO_TABLE = "אין מכוון שאפשר לעבוד עליו (rubric.json): בונים או מייבאים מכוון קודם"
EMPTY = "הוועדה החזירה תשובה ריקה"
NO_ROUND = "אין סבב {n}"
BAD_PICK = "הבחירה לא תקינה: מספרים של תיקונים שיש בסבב ושעוד לא נקלטו"

PROMPT = """

---
You are the committee of ONE remark round (Step 6 above), as one agent on `sonnet`. Do not write any file and do not use
any tool other than Read on the files listed in the message: `remarks.md` (the open remarks, one block each),
`rubric-part.json` (ONLY the sections the remarks are about, or the whole rubric when a remark names no section) and
`agents.md` (only the paragraphs of those sections from the agents' reports). When there is a `pages` folder, it holds the pages of the
works the remarks name (`<work>_p<page>.jpg`): look at them before you answer. Nothing else is re-read.

Answer in the five voices, in `voices` (Hebrew, <= 30 lines in all, one short paragraph each): {voices}. Per remark: what
changes, where, any objection, and which grader file supports it. Only the voices go there: the patches and the questions have fields
of their own.

Then, in `patches`, the changes a person may tick, each exactly in the shapes of `scripts/apply_patches.py` and nothing else:
`add` (q, letter, action, desc, type, regular, strict), `reword` (q, letter, action, old_desc = the exact current desc, desc)
and `note` (q, letter, action, note). `q` is the question's `n` and `letter` the section's letter, as in `rubric-part.json`.
`regular` and `strict` are whole points: the table takes no halves. When less than a point is fair, `regular` is "0" (a comment
only) or "1", whichever is closer to the remark and to the rows beside it.
One more shape: `points` (q, letter, action, desc = the exact current desc of an existing row, regular, strict = regular + 1, never
above the section's points) when a remark says a row deducts too much, too little or nothing (then regular is "0"). The remark is
the person's decision and the tick is their approval: propose it, do not ask whether to. The points of a section, of a step or of a
question never change in a patch: put that in `questions` (one line each, Hebrew), with anything else that is a real question for
the person and is not already answered by the remark. Often there is none: then `questions` is empty.
The patches together must leave the section with no two lines that contradict each other, and say each change once: change or reword
the row itself, and add a `note` only for what no row says.
When the person approves, the site builds the PDF, `Rubric.md` and the grading skill from this table by itself: never ask about
them or mention them.
{without_pages}"""


# ---------- which sections a remark names ----------
def _letters(text) -> set[str]:
    return {x for x in re.split(r"[,\s]+", str(text or "").strip()) if x}


def _entries(r: dict) -> list[dict]:
    return [q for key in ("questions", "american") for q in (r.get(key) or []) if isinstance(q, dict)]


def _picked(q: dict, items: list[dict]) -> tuple[bool, set[int]]:
    """(האם שאלה `q` של המחוון מוזכרת בהערה כלשהי, אילו מהסעיפים שלה מוזכרים; ריק = לא נקבע סעיף). הקשר בין השאלה של הערה
    לשאלה במחוון הוא רק דרך `deliver.label_matches` (Rulings L1/L1b) או ה-`n` שלה בעצמו; הסעיף לפי האות, או לפי הסעיף שהתווית
    קובעת (תווית של "9א")."""
    n = str(q.get("n", "")).strip()
    sections = [s for s in q.get("sections") or [] if isinstance(s, dict)]
    mentioned, which, whole = False, set(), False
    for item in items:
        asked = str(item.get("q") or "").strip()
        if not asked:
            continue
        matches = deliver.label_matches(q, [asked])
        if asked != n and not matches:
            continue
        mentioned = True
        letter = str(item.get("letter") or "").strip()
        hit = {i for i, s in enumerate(sections) if letter and letter in _letters(s.get("letter"))}
        if not hit and not letter:
            hit = {m["section"] for m in matches if m["section"] is not None and m["letter"]} if asked != n else set()
        which |= hit
        whole = whole or not hit             # a remark that names the question and no section of it: all of its sections
    return mentioned, set() if whole else which


def _written(entries: list[dict], items: list[dict]) -> list[dict]:
    """סעיפים שהטקסט של הערה מזכיר נוסף על הסעיף שלה ("וגם ב-13ג"), כל אחד כמו הערה עליו: הוועדה צריכה לראות גם אותם."""
    out = []
    for q in entries:
        number = re.search(r"\d+$", str(q.get("n", "")).strip())
        for letter in {x for s in q.get("sections") or [] if isinstance(s, dict) for x in _letters(s.get("letter"))} if number else ():
            said = re.compile(rf"(?<!\d){number.group()}\s?\(?(?:סעיף )?{re.escape(letter)}(?![א-ת])")
            if any(said.search(str(i.get("text") or "")) for i in items):
                out.append({"q": str(q["n"]).strip(), "letter": letter})
    return out


def _select(r: dict, items: list[dict]) -> list[tuple[dict, list[dict]]] | None:
    """[(שאלה, הסעיפים שלה)] של מה שההערות מזכירות (גם בטקסט שלהן, `_written`), או None כשצריך את כל המחוון: הערה שלא מזכירה
    סעיף (או שהשאלה שלה לא נמצאה)."""
    if not items or any(not str(i.get("q") or "").strip() for i in items):
        return None
    entries = _entries(r)
    chosen = []
    for item in items:
        if not any(_picked(q, [item])[0] for q in entries):
            return None
    items = [*items, *_written(entries, items)]
    for q in entries:
        mentioned, which = _picked(q, items)
        if mentioned:
            sections = [s for s in q.get("sections") or [] if isinstance(s, dict)]
            chosen.append((q, [s for i, s in enumerate(sections) if i in which] if which else sections))
    return chosen or None


def relevant(r: dict, items: list[dict]) -> dict:
    """החלק של המחוון `r` שההערות `items` עוסקות בו: הסעיפים שהן מזכירות (עם השאלה שלהם), או המחוון כולו כשהערה אחת לא מזכירה
    סעיף. עותק; `r` לא משתנה."""
    picked = _select(r, items)
    if picked is None:
        return json.loads(json.dumps(r))
    return {"questions": [{**{k: v for k, v in q.items() if k != "sections"}, "sections": json.loads(json.dumps(sections))}
                          for q, sections in picked]}


def named(r: dict, items: list[dict]) -> list[tuple[str, str]]:
    """[(n של שאלה, אות סעיף)] של `relevant`; רשימה ריקה כשצריך את כל המחוון (ואז גם הפסקאות של כל הסוכנים)."""
    picked = _select(r, items)
    return [] if picked is None else [(str(q.get("n", "")).strip(), str(s.get("letter", "")).strip())
                                      for q, sections in picked for s in sections]


# ---------- the agents' paragraphs ----------
def _blocks(text: str) -> list[str]:
    """פסקאות של קובץ סוכן: בלוקים מופרדים בשורה ריקה; ברשימה (שורות "- " או טבלה) כל שורה פסקה בפני עצמה."""
    out: list[str] = []
    for block in re.split(r"\n\s*\n", text):
        lines = [l for l in block.splitlines() if l.strip()]
        if len(lines) > 1 and sum(1 for l in lines if re.match(r"\s*(?:[-*]|\||\d+[.)])\s", l)) >= len(lines) - 1:
            out += [l for l in lines if not l.lstrip().startswith("#")]
        elif lines:
            out.append("\n".join(lines))
    return out


def _mentions(paragraph: str, q: str, letter: str) -> bool:
    if not q or not re.search(rf"(?<![\w]){re.escape(q)}(?![\d])", paragraph):
        return False
    return not letter or bool(re.search(rf"(?<![\w]){re.escape(letter)}(?![\w])", paragraph))


def agent_paragraphs(folder: Path, sections: list[tuple[str, str]], cap: int = 200) -> str:
    """הפסקאות של קובצי הסוכנים (`*.md` בתיקייה) שמזכירות את אחד מ-`sections` (n של שאלה ואות סעיף), לכל קובץ תחת כותרת עם
    שמו. `sections` ריק = כל הפסקאות. לא יותר מ-`cap` שורות בסך הכול. מחרוזת ריקה כשאין תיקייה או אין פסקה."""
    folder, out, used = Path(folder), [], 0
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        hits = [p for p in _blocks(text) if not sections or any(_mentions(p, q, l) for q, l in sections)]
        hits = hits[:max(0, cap - used - 1)]
        if hits:
            out.append(f"## {path.stem}\n" + "\n".join(hits))
            used += 1 + sum(h.count("\n") + 1 for h in hits)
        if used >= cap:
            break
    return "\n\n".join(out) + ("\n" if out else "")


# ---------- the round's files ----------
def _dir(a_dir: Path) -> Path:
    return draft.draft_dir(a_dir) / ROUNDS


def _read_round(path: Path) -> dict:
    try:
        got = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise ValueError(f"קובץ הסבב {path.name} קיים ולא נקרא עכשיו ({type(e).__name__}): אולי OneDrive עוד מסנכרן אותו") from e
    if not isinstance(got, dict) or not isinstance(got.get("patches"), list):
        raise ValueError(f"קובץ הסבב {path.name} אינו בפורמט הנכון")
    return got


def read_all(a_dir: Path) -> list[dict]:
    """סבבי ההערות של הטיוטה לפי מספר (רשימה ריקה כשאין טיוטה או סבבים). `ValueError` כשקובץ לא נקרא."""
    folder = _dir(Path(a_dir))
    files = sorted(folder.glob("round-*.json"), key=lambda p: int(re.search(r"(\d+)", p.stem).group(1))) if folder.is_dir() else []
    return [_read_round(p) for p in files]


def _next(a_dir: Path) -> int:
    return 1 + max([r.get("n", 0) for r in read_all(a_dir) if isinstance(r.get("n"), int)] or [0])


def _page_files(moodle_id: str | None, numbers: list[str]) -> tuple[list[Path], list[str]]:
    """(עמודים של העבודות שההערות מזכירות כשהם עוד בתיקיית העבודה של המחשב, המספרים שאין להם עמודים)."""
    if not moodle_id or not numbers:
        return [], list(numbers)
    try:
        folder = workdir.pages_dir(moodle_id) / "pages"
    except ValueError:
        return [], list(numbers)
    found: list[Path] = []
    gone: list[str] = []
    for n in numbers:
        mine = sorted(folder.glob(f"{n}_p*.jpg"))[:PAGES_PER_WORK] if folder.is_dir() else []
        if mine and len(found) + len(mine) <= PAGES_MAX:
            found += mine
        else:
            gone.append(n)
    return found, gone


def _marks(a_dir: Path, items: list[dict]) -> dict[str, list[dict]]:
    """מה שהבודק סימן בעבודה של כל הערה, בשאלה שלה: {מזהה הערה: [{page, text, deduct}]}. הערה מעבודה לדוגמה קוראת את תוצאות הדוגמאות
    שבמחשב הזה, אחרת את Grading notes. מה שלא נקרא = אין סימונים."""
    from . import samples
    out: dict[str, list[dict]] = {}
    tried = None
    for r in items:
        n, q = r.get("number"), str(r.get("q") or "").strip()
        if not n or not q:
            continue
        try:
            if r.get("source") == "sample":
                tried = {x.get("number"): x for x in samples.results(a_dir)} if tried is None else tried
                note = tried.get(n) or {}
            else:
                note = grade.read_notes(a_dir, n)
        except (OSError, ValueError):
            continue
        hits = [m for m in note.get("marks") or [] if isinstance(m, dict) and str(m.get("part") or "").strip() == q
                and isinstance(m.get("page"), int)]
        if hits:
            out[r["id"]] = [{k: m.get(k) for k in ("page", "text", "deduct")} for m in hits]
    return out


def _draw(a_dir: Path, n: str, wanted: set[int], out: Path) -> list[Path]:
    """העמודים `wanted` של ההגשה `n` (ריק: הראשונים) כתמונות `<n>_pNN.jpg` ב-`out`, במספור שהבודק רואה. [] כשאי אפשר לקרוא אותה."""
    made: list[Path] = []
    with tempfile.TemporaryDirectory(prefix="rubric-round-pages-", ignore_cleanup_errors=True) as tmp:
        try:
            pdf, _ = grade.submission_pdf(grade.submission_files(a_dir).get(n) or [])
            if not pdf:
                return []
            (Path(tmp) / "work.pdf").write_bytes(pdf)
            drawn = build.pages(Path(tmp) / "work.pdf", Path(tmp) / "pages")
        except Exception:  # noqa: BLE001 - a work that cannot be drawn: the round runs without its pages, and says so
            return []
        out.mkdir(parents=True, exist_ok=True)
        for i, p in enumerate(drawn, 1):
            if i in wanted or (not wanted and i <= PAGES_PER_WORK):
                made.append(Path(shutil.copy2(p, out / f"{n}_p{i:02d}.jpg")))
    return made[:PAGES_PER_WORK]


def _remarks_md(items: list[dict], names, marks: dict[str, list[dict]] | None = None) -> str:
    out = ["# הערות על המחוון", ""]
    for r in items:
        where = " ".join(x for x in (f"עבודה {r['number']}" if r.get("number") else "", r.get("q") or "",
                                     f"סעיף {r['letter']}" if r.get("letter") else "") if x)
        out.append(f"## {r['id']}" + (f" ({where})" if where else ""))
        out += [privacy.scrub(str(r.get("text", "")), names), ""]
        seen = (marks or {}).get(r["id"]) or []
        if seen:
            out += ["מה הבודק סימן שם, לפי הטיוטה של אז:"] + [
                privacy.scrub(f"- עמוד {m['page']}: {m.get('text') or ''}" + (f" (הוריד {m['deduct']:g})" if m.get("deduct") else ""), names)
                for m in seen] + [""]
    return "\n".join(out)


def takes(table: dict, good: list[dict], questions: list[str]) -> tuple[list[dict], list[str]]:
    """(התיקונים שהמחוון `table` מקבל, השאלות): אדם מסמן רק מה שייקלט (`patches.refused`), והשאר נאמר לו כשאלה עם הסיבה."""
    no = patching.refused(table, good)
    said = [f"הוועדה הציעה ({p['q']} {p['letter']}): {p.get('note') or p['desc']}. זה לא נכנס למכוון כמו שהוא: {no[i]}. "
            "אפשר להוסיף את זה בעורך הטבלה, בניסוח ובניקוד שלכם" for i, p in enumerate(good) if i in no]
    return [p for i, p in enumerate(good) if i not in no], questions + said


def _sanitized(answer: dict, names, table: dict | None = None) -> tuple[str, list[dict], list[str]]:
    """(קולות, תיקונים תקינים, שאלות) מתשובת התפקיד, הכול מנוקה משמות. תיקון בצורה לא תקינה או בפעולה אחרת, ושינוי
    הורדה של שורה שאין ב-`table`, או תיקון שהמחוון לא היה מקבל (`takes`), הופך לשאלה: הוא אף פעם לא ניתן להחלה. `points` מקבל `was`: כמה השורה מורידה עכשיו."""
    voices = privacy.scrub(str(answer.get("voices") or ""), names).strip()
    questions = [privacy.scrub(str(q), names).strip() for q in answer.get("questions") or []]
    good: list[dict] = []
    for p in answer.get("patches") or []:
        try:
            patching._checked([p])
            if p["action"] == "points":
                p = {**p, "was": str(patching.row(table or {}, p).get("regular", ""))}
        except patching.PatchFailed:
            if isinstance(p, dict):
                where = " ".join(str(p.get(k, "")).strip() for k in ("q", "letter") if str(p.get(k, "")).strip())
                what = str(p.get("note") or p.get("desc") or p.get("action") or "").strip()
                questions.append(privacy.scrub(f"הוועדה הציעה שינוי שאינו תיקון של שורה או הערה ({where}): {what}", names).strip())
            continue
        good.append(privacy.scrub_all(p, names))
    if table:
        good, questions = takes(table, good, questions)
    if not voices and not good and not questions:
        raise ValueError(EMPTY)
    return voices, good, [q for q in questions if q]


def run_round(a_dir: Path, ids: list[str], job: claude_jobs.Job, *, by: str,
              role: Callable[..., dict] = claude_jobs.run_role) -> dict:
    """סבב הערות על ההערות הפתוחות `ids` (ראו את ראש הקובץ). מחזירה את הסבב כמו שנשמר ב-`Rounds/round-N.json`:
    {n, at, by, remarks, voices, patches, questions, accepted, withoutPages}. `ValueError` (אין הערות פתוחות כאלה, אין מחוון,
    טיוטה שהבנייה שלה נעצרה), `draft.Busy` / `draft.Conflict`, `claude_jobs.RoleFailed` (התפקיד נכשל; ההערות נשארות פתוחות)."""
    a_dir = Path(a_dir)
    with draft.holding(a_dir) as lock:
        job.step("round", 0, 1, "קוראים את ההערות")
        chosen = [r for r in remarks.open_remarks(a_dir) if r.get("id") in set(ids)]
        if not chosen:
            raise ValueError(NO_REMARKS)
        state = draft.read_state(a_dir)
        if state is not None and state.get("step") == "building":
            raise ValueError(BUILDING)
        if state is None:
            from . import importing                  # an imported rubric has no table: it changes by importing again
            if importing.delivered_import(a_dir):
                raise ValueError(importing.REIMPORT)
            if not isinstance(atomic.read_json(draft.notes_dir(a_dir) / paths.RUBRIC_JSON), dict):
                raise ValueError(NO_TABLE)
            draft.open_draft(a_dir, by)
        table = draft.read_rubric(a_dir)
        if table is None:
            raise ValueError(NO_TABLE)
        details = grade.read_details(a_dir) or {}
        moodle_id = str(details["id"]) if details.get("id") else None
        every = grade.student_names(a_dir)
        numbers = sorted({r["number"] for r in chosen if r.get("number")})
        names = sorted({n for num in [*numbers, *workdir.sample_numbers(moodle_id)] for n in every.get(num, [])}, key=len, reverse=True)
        part = relevant(table, chosen)
        sections = named(table, chosen)
        marks = _marks(a_dir, chosen)
        at = {n: {m["page"] for r in chosen if r.get("number") == n for m in marks.get(r["id"], [])} for n in numbers}
        pages, gone = _page_files(moodle_id, [n for n in numbers if not at[n]])
        gone = sorted({*gone, *(n for n in numbers if at[n])})
        scratch = Path(tempfile.mkdtemp(prefix="rubric-round-")).absolute()
        try:
            (scratch / "remarks.md").write_text(_remarks_md(chosen, names, marks), encoding="utf-8", newline="\n")
            (scratch / "rubric-part.json").write_text(
                json.dumps(privacy.scrub_all(part, names), ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
            text = agent_paragraphs(draft.draft_dir(a_dir) / draft.AGENTS, sections) or "(אין פסקאות רלוונטיות בדוחות הסוכנים)\n"
            (scratch / "agents.md").write_text(privacy.scrub(text, names), encoding="utf-8", newline="\n")
            inputs = [scratch / "remarks.md", scratch / "rubric-part.json", scratch / "agents.md"]
            if pages:
                (scratch / "pages").mkdir()
                for p in pages:
                    shutil.copy2(p, scratch / "pages" / p.name)
            sent = len(pages)
            for n in list(gone):                             # not a page of the build: drawn from the submission itself, in this folder only
                got = _draw(a_dir, n, at[n], scratch / "pages") if sent < PAGES_MAX else []
                sent += len(got)
                if got:
                    gone.remove(n)
            if sent:
                inputs.append(scratch / "pages")
            note = (f"\nThe pages of works {', '.join(gone)} cannot be read on this computer: "
                    "this round runs without pages, as Step 6 says (\"after <work> is gone\"), on the remarks, the rubric "
                    "and the agents' paragraphs alone. Say so in `voices`.\n") if gone else ""
            prompt = (skill.section(skill.SKILL / "SKILL.md", "## Step 6") + PROMPT.format(voices=", ".join(VOICES), without_pages=note)
                      + team_words.section(details))
            job.step("round", 0, 1, "הוועדה מתכנסת")
            answer = role(prompt, inputs, schemas.ROUND, model=build.SONNET, tools="Read", purpose="rubric-round")
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        draft.keep(lock)
        voices, good, questions = _sanitized(answer, names, table)
        n = _next(a_dir)
        done = {"n": n, "at": datetime.now().isoformat(timespec="seconds"), "by": by, "remarks": [r["id"] for r in chosen],
                "voices": voices, "patches": good, "questions": questions, "accepted": [], "withoutPages": gone}
        with draft.writing(a_dir):
            atomic.write_json_atomic(_dir(a_dir) / f"round-{n}.json", done)
            remarks.mark_handled(a_dir, by, [r["id"] for r in chosen], n)
        job.step("round", 1, 1, "הסבב הסתיים")
        return done


def accept(a_dir: Path, n: int, indices: list[int], by: str) -> dict:
    """מחילה בטיוטה את התיקונים `indices` של סבב `n` (רק אלה) דרך `patches.apply_to_draft`: בנייה מחדש של ה-PDF, שורה
    "הערות סבב N" ביומן השינויים, ו"נתקבל" בקובץ הסבב באותה כתיבה. מחזירה {"lines": [...], "round": הסבב אחרי}. `ValueError`
    (אין סבב, בחירה לא תקינה או תיקון שכבר נקלט), `patches.PatchFailed` (תיקון שלא מתאים לטבלה: שום דבר לא נכתב),
    `draft.Busy` / `draft.Conflict`."""
    a_dir = Path(a_dir)
    if isinstance(n, bool) or not isinstance(n, int):
        raise ValueError(BAD_PICK)
    path = _dir(a_dir) / f"round-{n}.json"
    if not path.is_file():
        raise ValueError(NO_ROUND.format(n=n))
    got = _read_round(path)
    picked = sorted(set(indices)) if isinstance(indices, list) and all(isinstance(i, int) and not isinstance(i, bool) for i in indices) else []
    if not picked or any(i < 0 or i >= len(got["patches"]) or i in got.get("accepted", []) for i in picked):
        raise ValueError(BAD_PICK)
    line = f"- הערות סבב {n}: {len(picked)} תיקונים ({by}, {datetime.now():%Y-%m-%d})"

    def fresh() -> None:                       # inside the write: the round as it is now, not as it was read before the lock
        now = _read_round(path)
        if any(i >= len(now["patches"]) or i in now.get("accepted", []) for i in picked):
            raise ValueError(BAD_PICK)         # another tab (or computer) accepted it in between: it is never applied twice

    def mark() -> None:
        now = _read_round(path)
        now["accepted"] = sorted({*now.get("accepted", []), *picked})
        atomic.write_json_atomic(path, now)
    lines = patching.apply_to_draft(a_dir, [got["patches"][i] for i in picked], by=by, line=line, then=mark, check=fresh)
    return {"lines": lines, "round": _read_round(path)}


def take_all(a_dir: Path, n: int, by: str) -> dict:
    """כל התיקונים של סבב `n` לטיוטה, בלי סימון אחד אחד: האדם רואה אותם בסבב הבא של 5 העבודות, ושום דבר לא מגיע לבדיקה לפני
    האישור שלו (Matan, 2027-01-02). כשהם לא מתאימים לטבלה ביחד, אחד אחד; מה שלא נקלט נשאר פתוח בסבב והמסך מראה אותו.
    מחזירה כמו `accept`."""
    path = _dir(Path(a_dir)) / f"round-{n}.json"
    left = [i for i in range(len(_read_round(path)["patches"])) if i not in _read_round(path).get("accepted", [])]
    lines: list[str] = []
    try:
        return accept(a_dir, n, left, by) if left else {"lines": lines, "round": _read_round(path)}
    except patching.PatchFailed:
        if len(left) == 1:
            return {"lines": lines, "round": _read_round(path)}
    for i in left:
        try:
            lines += accept(a_dir, n, [i], by)["lines"]
        except patching.PatchFailed:
            continue
    return {"lines": lines, "round": _read_round(path)}


def discard(a_dir: Path, by: str) -> dict:
    """זורקת את הטיוטה, ולפני כן מחזירה לפתוחות את ההערות שסבבים של הטיוטה טיפלו בהן (Ruling F3-discard-remarks): ה-ids
    שבכל `Rounds/round-*.json` שלה שעדיין מטופלים נרשמים כ"נפתחו מחדש" בקובץ ההערות של `by` (מי שזורק; קובץ של אדם אחר לא
    נוגע, `remarks.reopen`). הכול בכתיבה אחת. מחזירה {"reopened": כמה}. `ValueError` כשקובץ סבב או קובץ הערות לא נקרא:
    הטיוטה לא נזרקת (אחרת ההערות של אותו סבב היו נשארות מטופלות בלי תיקון), `draft.Busy` / `draft.Conflict`. אישור טיוטה לא
    קורא לה: ההערות שטופלו נשארות מטופלות."""
    a_dir = Path(a_dir)
    with draft.writing(a_dir):
        try:
            ids = sorted({str(i) for r in read_all(a_dir) for i in (r.get("remarks") or []) if isinstance(i, str)})
            handled = remarks.read(a_dir)[1] if ids else {}
        except ValueError as e:
            raise ValueError(f"{e}. הטיוטה לא נזרקה, כדי שההערות שהסבבים שלה טיפלו בהן יחזרו להיות פתוחות: "
                             "נסו שוב אחרי הסנכרון") from e
        back = [i for i in ids if i in handled]
        remarks.reopen(a_dir, by, back)
        draft.discard(a_dir)
    return {"reopened": len(back)}
