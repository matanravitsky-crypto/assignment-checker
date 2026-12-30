"""The rubric screen's work on a draft that is answered at once: the table, the dilemmas, the remarks, the steps, learned rules.

Each function here is one address of new_rubric.py (GET or POST), and answers (body, status) or raises what new_rubric_errors.error_of
tells. What takes minutes, or asks Claude, is a job: new_rubric_jobs.py.

- GET  /api/new/rubric/table: {rubric, problems (block a save), warnings, points (what grading uses now), rendered, pdf, pdfAt};
- POST /api/new/rubric/table {rubric}: save and render (rubric.edit.save_table; 400 with the lines it refuses, 409 while another
  computer builds); POST .../render builds the PDF again from the saved table; both answer as the engine does;
- POST /api/new/rubric/open: a draft from the approved rubric ("פתיחה לעריכה"); POST .../step {step}: dilemmas, samples or approve
  (moving on from the questions gives each one nobody answered its default, rubric.dilemmas.settle);
- GET /api/new/rubric/dilemmas: {items, open, decided, block (how many questions are shown at a time), cost (of asking for more)}; POST {action: "decide", id, text, scope: section | assignment | course} |
  {action: "add", q, text} (a dilemma of my own) | {action: "remove", id} (rubric/dilemmas.py; 400 with the line it refuses, 409
  while another computer builds or on a conflict copy of Dilemmas.json, and 409 when a patch no longer fits the table);
- POST /api/new/rubric/remark {text, number?, q?, letter?, source?} (`can:review`, as grading's own edit is): a remark on the rubric,
  written in the writer's own file (400 for an empty or over-long text or an unknown source; 409 with who and since while another
  computer builds, or the names of an OneDrive conflict copy); the text loses the names of its work, emails and ID numbers;
- POST /api/new/rubric/note-why {why, note?, number?, q?, missed?} (`can:review`): why a note of the system is not good (new_teach.py,
  rubric/taught.py): a proposal for a rule of the course, which waits in GET learned; the same refusals as a remark, answers {taught};
- POST /api/new/rubric/remark-remove {id} (`can:rubric`): an open remark written by mistake leaves the list (rubric.remarks.remove);
- POST /api/new/rubric/patches {round, accept: [index...]} (`can:rubric`): applies the ticked patches of a round to the draft
  (rubric/patches.py, the PDF is built again in the request) and answers {lines, round, rounds}; 409 when a patch no longer fits;
- POST /api/new/rubric/import-text {markdown} (`can:rubric`): saves an edit of the imported Rubric.md (names removed) and answers
  rubric.importing.review (the points against the details, `unmatched`, `problems`); a label that matches no question is told here at once
  and is what GET table shows and approve refuses, naming it and linking the details screen. GET table of an imported draft answers
  {kind: "imported", markdown, noTable, points: [{label, points, match}] (read from the saved Rubric.md), now, unmatched, unsure, problems, warnings, source, file, pdf, rendered}.
  GET state has `imported`: the delivered rubric came from an import, so /open and /round answer 400 (it changes by importing again);
- POST /api/new/rubric/discard {yes: true}: throws the draft away (the delivered rubric stays as it is) and brings back open the
  remarks its rounds handled (rubric.rounds.discard: a reopen entry in the discarder's own remarks file); answers {draft, reopened};
  409 while another computer's run holds it or a job here runs.
- GET/POST /api/new/rubric/learned (a COURSE's, like the course settings: `course` and never `assignment`, which is refused with 400): GET
  (`can:rubric`) {proposals} (rubric/learned.py: explanations of a person, course-wide dilemma decisions and grade edits repeated on one question; it only reads,
  one pass over each assignment's Dilemmas.json and `grade_edit` log); POST {course, id, action: "accept", text} | {course, id,
  action: "dismiss"} (`permissions.COURSE_MANAGE`: the admin, or a manager of this course) answers {proposals} and, for an accept,
  also {settings: the new course settings, skillsBehind: as the course-settings save} since a rule changes how the course is graded.
  409 when another person's newer settings win (the rule did not take; the proposal waits); 400 in Hebrew for an empty, unfinished or too long text, a full list, an id that is not waiting or an unknown action; 404 for a course the site
  does not show;
"""
from __future__ import annotations

from http import HTTPStatus
from pathlib import Path

from grading import grade as grading
from moodle import paths
from rubric import calibration, dilemmas, draft, edit, importing, learned, pdf, questions, remarks, rounds

from . import new_jobs, new_teach
from .new_requests import NO_ASSIGNMENT_HERE, OK, course_dir_of, err, me
from .new_rubric_skill import skills_behind
from .new_rubric_state import draft_view, remarks_view

DISCARD_NEEDS_YES = "זריקת הטיוטה רק אחרי כן: צריך לשלוח {\"yes\": true}"
LEARNED_ACTIONS = ("accept", "dismiss")


def _file_link(root: Path, file: Path) -> tuple[str | None, int | None]:
    """(the path from the data root, mtime in ns) of a draft file the screen links to, or (None, None)."""
    try:
        return (file.relative_to(root).as_posix(), file.stat().st_mtime_ns) if file.is_file() else (None, None)
    except (ValueError, OSError):
        return None, None


def _imported_table(root: Path, a_dir: Path) -> dict:
    """GET table of an imported draft: the review of rubric.importing (the points against the details, what matches no question), and
    links to the original file and, when it is a PDF, to the PDF people read. No rubric.json: `rubric` is None."""
    got = importing.review(a_dir)
    folder = draft.draft_dir(a_dir)
    original = next(iter(sorted((folder / draft.SOURCE).glob("*"))), None) if (folder / draft.SOURCE).is_dir() else None
    pdf_path, pdf_at = _file_link(root, folder / paths.RUBRIC_PDF)
    file_path, _ = _file_link(root, original) if original is not None else (None, None)
    return {**got, "rubric": None, "file": file_path, "pdf": pdf_path, "pdfAt": pdf_at, "rendered": edit.rendered(a_dir)}


def table(root: Path, a_dir: Path) -> dict:
    state = draft.read_state(a_dir)
    if state is None:
        raise FileNotFoundError(edit.NO_DRAFT)
    if state.get("kind") == importing.KIND and draft.read_rubric(a_dir) is None:
        return _imported_table(root, a_dir)
    r = draft.read_rubric(a_dir)
    blocking, warnings = edit.check_table(a_dir, r) if r is not None else ([], [])
    file = draft.draft_dir(a_dir) / paths.RUBRIC_PDF
    try:
        rel, at = (file.relative_to(root).as_posix(), file.stat().st_mtime_ns) if file.is_file() else (None, None)
    except (ValueError, OSError):
        rel, at = None, None
    return {"rubric": r, "problems": blocking, "warnings": warnings + (list(pdf.warnings(r)) if r is not None and not blocking else []),
            "points": edit.question_points(a_dir),
            "matches": edit.question_matches(a_dir, r) if r is not None else [],
            "coverage": edit.coverage(a_dir, r) if r is not None else [],          # Ruling L1c: shown with the other warnings
            "rendered": edit.rendered(a_dir), "pdf": rel, "pdfAt": at}


def save_table(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST table {rubric}: the table is saved and rendered."""
    r = body.get("rubric")
    if not isinstance(r, dict):
        return err("חסרה טבלה (rubric)")
    return edit.save_table(a_dir, r, me()), OK


def render_again(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST render: the PDF again, from the table that is saved."""
    return edit.render_again(a_dir), OK


def open_draft(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST open ("פתיחה לעריכה"): a draft from the approved rubric; an imported one has no table to open."""
    if draft.read_state(a_dir) is None and importing.delivered_import(a_dir):
        return err(importing.REIMPORT)
    draft.open_draft(a_dir, me())
    return {"draft": draft_view(a_dir)}, OK


def move_step(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    step = body.get("step")
    if step not in edit.STEPS:
        return err("השלב לא מוכר: " + ", ".join(edit.STEPS))
    if draft.read_state(a_dir) is None:
        return err(edit.NO_DRAFT)
    if step != "dilemmas":
        dilemmas.settle(a_dir, me())                                  # what nobody answered gets its default, before the PDF is built
    draft.write_state(a_dir, step=step)
    built = edit.render_if_stale(a_dir) if step != "dilemmas" else {"error": ""}      # the decisions since the last build
    return {"draft": draft_view(a_dir), "error": built["error"]}, OK


def discard(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    if body.get("yes") is not True:
        return err(DISCARD_NEEDS_YES)
    running = new_jobs.get(new_jobs.key_of(a_dir))
    if running is not None and running.running:
        raise new_jobs.Running(new_jobs.key_of(a_dir))
    done = rounds.discard(a_dir, me())         # the remarks its rounds handled come back open (Ruling F3-discard-remarks)
    return {"draft": draft_view(a_dir), "reopened": done["reopened"]}, OK


def _work_file(a_dir: Path, files: list[Path] | None) -> str | None:
    """The address (GET api/file?path=) of the work a dilemma came up in, or None when it is not here."""
    try:
        return files[0].relative_to(paths.period_dir_of(a_dir).parent.parent).as_posix() if files else None
    except ValueError:
        return None


def dilemma_list(a_dir: Path, **extra) -> dict:
    items = dilemmas.read(a_dir)
    files = grading.submission_files(a_dir) if any(i.get("work") for i in items) else {}
    shown = [{**i, "file": _work_file(a_dir, files.get(i["work"]))} if i.get("work") else i for i in items]
    return {"items": shown, **dilemmas.counts(items), "block": questions.BLOCK, "cost": questions.COST, **extra}


def dilemma_act(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST dilemmas {action: "decide" | "add" | "remove", id?, text?, scope?, q?}: the answer is the list as it is now (and
    `item`, the one decided or added)."""
    action, text = body.get("action"), body.get("text")
    if action not in ("decide", "add", "remove"):
        return err("הפעולה לא מוכרת: decide, add, remove")
    if action != "add" and not isinstance(body.get("id"), str):
        return err("חסר מזהה של דילמה (id)")
    if action != "remove" and not isinstance(text, str):
        return err("חסר טקסט")
    if action == "decide":
        # while the dilemmas are being decided the PDF waits: it is built once, when the person moves on (`move_step`)
        later = (draft.read_state(a_dir) or {}).get("step") == "dilemmas"
        item = dilemmas.decide(a_dir, body["id"], text, body.get("scope"), me(), build=not later)
    elif action == "add":
        item = dilemmas.add_manual(a_dir, str(body.get("q") or ""), text, me())
    else:
        dilemmas.remove(a_dir, body["id"])
        item = None
    if action != "add":
        try:
            calibration.close_decided(a_dir)        # the changelog line of a calibration round whose dilemmas are all decided now
        except (draft.Busy, draft.Conflict, ValueError, OSError):
            pass                                    # the decision stands; the line is written by the next decision
    return dilemma_list(a_dir, item=item), OK


def _text_or_none(body: dict, key: str):
    value = body.get(key)
    if value is not None and not isinstance(value, str):
        raise remarks.Rejected(f"{key} הוא טקסט")       # (the other routes' ValueError handling is the same: a 400)
    return value


def remark(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST remark {text, number?, q?, letter?, source?}: the remark as saved, and the open list as it is now."""
    text = body.get("text")
    if not isinstance(text, str):
        return err("חסר טקסט להערה", kind="content")
    got = remarks.add(a_dir, me(), text, number=_text_or_none(body, "number"), q=_text_or_none(body, "q"),
                      letter=_text_or_none(body, "letter"), source=_text_or_none(body, "source") or "rubric")
    return {"remark": got, "remarks": remarks_view(a_dir)}, OK


def note_why(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST note-why {why, note?, number?, q?, missed?}: the explanation as saved; its general wording comes in the background."""
    got = new_teach.teach(a_dir, me(), body.get("why"), note=_text_or_none(body, "note") or "", number=_text_or_none(body, "number"),
                          q=_text_or_none(body, "q"), missed=body.get("missed") is True)
    return {"taught": got}, OK


def remark_remove(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST remark-remove {id}: the open list as it is now."""
    id = body.get("id")
    if not isinstance(id, str) or not id:
        return err("id הוא מזהה של הערה פתוחה")
    remarks.remove(a_dir, me(), id)
    return {"remarks": remarks_view(a_dir)}, OK


def accept_patches(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST patches {round, accept}: the ticked patches of the round go into the draft (the PDF is built again here)."""
    n, picked = body.get("round"), body.get("accept")
    if isinstance(n, bool) or not isinstance(n, int) or not isinstance(picked, list):
        return err("round הוא מספר הסבב ו-accept רשימה של מספרי תיקונים")
    done = rounds.accept(a_dir, n, picked, me())
    return {**done, "rounds": rounds.read_all(a_dir)}, OK


def import_text(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST import-text {markdown}: the edited Rubric.md of an imported draft; the answer is the review as it is now."""
    markdown = body.get("markdown")
    if not isinstance(markdown, str):
        return err("חסר טקסט של המכוון (markdown)")
    running = new_jobs.get(new_jobs.key_of(a_dir))
    if running is not None and running.running:
        raise new_jobs.Running(new_jobs.key_of(a_dir))
    return importing.save_text(a_dir, markdown, me()), OK


def _learned_course(root: Path, course, has_assignment: bool) -> Path:
    """The course folder of a learned-rule request: like the course settings, a course's and never an assignment's (an `assignment` key
    in the request, even an empty one, is refused: the gate would take the course of course + "/" + assignment after "..")."""
    if has_assignment:
        raise ValueError(NO_ASSIGNMENT_HERE)
    return course_dir_of(root, course)


def learned_get(root: Path, query: dict) -> dict:
    course_dir = _learned_course(root, (query.get("course") or [""])[0], "assignment" in query)
    return {"proposals": learned.proposals(course_dir)}


def learned_post(root: Path, body: dict) -> dict:
    course_dir = _learned_course(root, body.get("course"), "assignment" in body)
    action, id = body.get("action"), body.get("id")
    if action not in LEARNED_ACTIONS or not isinstance(id, str) or not id:
        raise ValueError("צריך הצעה ופעולה: לקבל או לדחות")
    if action == "dismiss":
        learned.dismiss(course_dir, id, me())
        return {"proposals": learned.proposals(course_dir)}
    text = body.get("text")
    if not isinstance(text, str):
        raise ValueError(learned.NO_TEXT)
    saved = learned.accept(course_dir, id, text, me())
    return {"proposals": learned.proposals(course_dir), "settings": saved, "skillsBehind": skills_behind(course_dir)}
