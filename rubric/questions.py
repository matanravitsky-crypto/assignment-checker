"""The questions a rubric leaves for a person: how a role is asked for them, how its answer becomes dilemmas, and "עוד 10 שאלות".

A build ends with the chair's questions and the new grader's guesses (build.py), as dilemmas (dilemmas.py). `more` asks for up to
`BLOCK` further ones on the draft as it is now: one role reads the rubric, the findings, the agents' reports, what was already asked
and what was answered, and what the team wrote about the assignment. An empty answer means nothing worth a person's time is left.

Every question comes with ready decisions, and the first one keeps what the rubric does now (of the chair and of `more`) or is what the
new grader would do: it is the default of a question nobody answers, written into the draft when the person moves on (`dilemmas.settle`)."""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Callable

from grading import claude_jobs, grade
from moodle import paths

from . import deliver, dilemmas, draft, edit, privacy, schemas, team_words, work

BLOCK = 10                  # questions in one block, on the screen and in one answer (Matan, 2026-12-30)
COST = "≈ 30–80K טוקנים"    # the texts it reads, measured on LA assignments 1 and 0 (60K and 140K characters)
NO_DRAFT = "אין טיוטה פתוחה: שואלים שאלות על טיוטה של מכוון, לפני האישור"
BUILDING = "הבנייה של המכוון נעצרה באמצע: ממשיכים אותה או זורקים את הטיוטה, ורק אז שואלים"

# the ready decisions of a question for a person
OPTIONS = ("`options` (the 2 or 3 decisions a teaching assistant can choose from, in Hebrew). A chosen option goes into the rubric "
           "as it is, without `text`, so each is one whole instruction to a grader that stands on its own: what the student did and "
           "what it costs, such as \"בדיקה על וקטורי מיקום במקום על הפרשים: מורידים 2 (הבנה)\" and \"בדיקה על וקטורי מיקום במקום על "
           "הפרשים: הערה בלבד\".")
# one question of the chair and of `more`
FIELDS = ("Each has `q` (the question's `n` exactly as in the rubric, or \"\" when it is about several questions), `letter` (the "
          "section's letter, or \"\" when it is about several of them), `text` (in Hebrew, one or two short sentences that stand on their "
          "own: what the rubric does now, and what is open, as a question), and " + OPTIONS + " The first option keeps what the rubric does now. One that changes a row says what it "
          "replaces, such as \"נמצא פרמטר ולא נכתבה הנקודה: מורידים 3, ולא 2 כמו בטבלה\".")

PROMPT = """You prepare the grading rubric of one exercise of a university mathematics course. The committee has built the rubric you are
given, and graders will grade hundreds of handwritten submissions by it, each alone and without asking anyone. Before that, the
teaching team answers your questions, and every answer goes into the rubric and to the graders.

Ask at most {block} questions, the ones whose answers matter most to the grades: where two careful graders would deduct differently, where
the rubric is silent or contradicts itself about something students really wrote (the reports say what they wrote and how often), where a
deduction may be harsher or softer than the team wants, which alternative ways are accepted, what counts as enough justification.
The ones that touch the most submissions come first.

- `asked.json` holds every question already asked and what was decided. Never ask one of them again, also not in other words, and
  never ask what a decision, the rubric or the team's words already answer.
- Do not ask about the points of a question or of a section: they are fixed. Do not ask what only mathematics decides: work it out.
- The person sees only the question, with no report next to it. Hebrew, simple words, mathematics as LaTeX between dollar signs.
- Fewer good questions are better than many: return an empty list when nothing is left that would change how a work is graded.

{fields}
Refer to a submission only by its 4-digit number. Never write a name, ID number or email. Do not write any file: return `questions`.
"""


# ---------- a role's answer ----------
def _options(raw, names) -> list[str]:
    """The ready decisions of a question, clean and without doubles: two or three, or none (one decision is not a choice)."""
    texts = [privacy.scrub(x, names).strip() for x in (raw if isinstance(raw, list) else []) if isinstance(x, str)]
    got = list(dict.fromkeys(t for t in texts if t))[:3]
    return got if len(got) > 1 else []


def clean(raw, names) -> list[dict]:
    """Questions for a person from a role's answer, `{q, letter, text, options}`: no personal details, and none without a text."""
    got = []
    for x in raw if isinstance(raw, list) else []:
        x = {"text": x} if isinstance(x, str) else x if isinstance(x, dict) else {}      # a string: an answer saved before 2026-12-25
        q, letter, text = (privacy.scrub(str(x.get(k) or ""), names).strip() for k in ("q", "letter", "text"))
        if text:
            got.append({"q": q, "letter": letter, "text": text, "options": _options(x.get("options"), names)})
    return got


def place(r: dict, labels: list[str], q: str, letter: str) -> tuple[str, str]:
    """(the question's `n` in rubric.json, the section's letter or ""): `q` is an `n`, or a label of the grading through the one mapping
    (`deliver.label_matches`). A letter the question does not have, or a question that is not found, = no section."""
    entries = [e for e in r.get("questions") or [] if isinstance(e, dict)]
    found = next((e for e in entries if str(e.get("n", "")).strip() == q), None)
    if found is None:
        for e in entries:
            match = next((m for m in deliver.label_matches(e, labels) if m["label"] == q), None)
            if match is not None:
                found, letter = e, letter or match["letter"]
                break
    if found is None:
        return q, ""
    letters = {x.strip() for s in found.get("sections") or [] if isinstance(s, dict)
               for x in str(s.get("letter") or "").split(",") if x.strip()}
    return str(found.get("n", "")).strip(), letter if letter in letters else ""


def item(r: dict, labels: list[str], source: str, x: dict, **more) -> dict:
    """A clean question as a dilemma of its section in `r`, or of the whole question or assignment."""
    q, letter = place(r, labels, x["q"], x["letter"])
    return {"source": source, "q": q, "section": {"q": q, "letter": letter} if q and letter else None,
            "text": x["text"], "options": x["options"], **more}


# ---------- "עוד 10 שאלות" ----------
def refuse(a_dir: Path) -> str:
    """Why questions cannot be asked now, or ""."""
    state = draft.read_state(a_dir)
    return NO_DRAFT if state is None else BUILDING if state.get("step") == "building" else ""


def _already(items: list[dict]) -> list[dict]:
    return [{"q": i.get("q") or "", "letter": (i.get("section") or {}).get("letter") or "", "question": i.get("text"),
             "answer": (i.get("decision") or {}).get("text") or "not answered: the first option holds", "options": i.get("options") or []}
            for i in items]


def more(a_dir: Path, job: claude_jobs.Job, *, by: str, role: Callable[..., dict] = claude_jobs.run_role) -> dict:
    """Asks for the next questions and adds them to the dilemmas: {"added": how many}. The draft goes back to its questions when there
    are new ones. `ValueError` (no draft, a build that stopped), `draft.Busy` / `draft.Conflict`, `claude_jobs.RoleFailed` (nothing
    was written)."""
    a_dir = Path(a_dir)
    with draft.holding(a_dir) as lock:
        job.step("questions", 0, 1, "Claude עובר על המכוון ומחפש מה עוד לשאול")
        why = refuse(a_dir)
        if why:
            raise ValueError(why)
        details = grade.read_details(a_dir) or {}
        folder, table = draft.draft_dir(a_dir), draft.read_rubric(a_dir)
        every = grade.student_names(a_dir)
        numbers = work.sample_numbers(str(details["id"]) if details.get("id") else None)
        names = sorted({n for num in numbers for n in every.get(num, [])}, key=len, reverse=True)
        scratch = Path(tempfile.mkdtemp(prefix="rubric-questions-")).absolute()
        try:
            texts = {"asked.json": json.dumps(_already(dilemmas.read(a_dir)), ensure_ascii=False, indent=1)}
            if table is not None:
                texts["rubric.json"] = json.dumps(table, ensure_ascii=False, indent=1)
            files = [folder / draft.FINDINGS, folder / paths.GRADING_NOTES_MD, *sorted((folder / draft.AGENTS).glob("*.md"))]
            if table is None:
                files.insert(0, folder / paths.RUBRIC_MD)                # an imported rubric has no table
            for f in files:
                if f.is_file():
                    texts[f.name] = f.read_text(encoding="utf-8-sig")
            for name, text in texts.items():
                (scratch / name).write_text(privacy.scrub(text, names), encoding="utf-8", newline="\n")
            answer = role(PROMPT.format(block=BLOCK, fields=FIELDS) + team_words.section(details), [scratch / name for name in texts],
                          schemas.QUESTIONS, model=grade.default_model(), effort="medium", tools="Read", purpose="rubric-questions")
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        draft.keep(lock)
        asked = clean((answer if isinstance(answer, dict) else {}).get("questions"), names)[:BLOCK]
        labels = list(edit.table_points(a_dir, table))
        added = dilemmas.add(a_dir, [item(table or {}, labels, "chair", x) for x in asked]) if asked else []
        if added:
            draft.write_state(a_dir, step="dilemmas")
        job.step("questions", 1, 1, "השאלות מוכנות" if added else "אין עוד שאלות")
        return {"added": len(added)}
