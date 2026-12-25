"""/api/new/rubric*, /api/new/tex*: the rubric engine of the new interface (the rubric screen, `#rubric`).

`new_api.get/post` hand every path of these two prefixes (`handles`) to `get` and `post` here, with the same arguments and
the same answers: (body, status), errors as {"error": <Hebrew text>}. The course and the assignment are checked by
`new_api._assignment`, the one check of every route of the new interface.

`state(root, a_dir)` is what the screen reads, and it only reads (nothing is written, nothing is started):
- `moodleId`: the assignment's, or None;
- `materials`: rubric.materials (the one "ready" rule): sheet, solution, key, points, pointsBy, pointsConfirmed, submissions;
- `file`: actions.rubric_file_state (the delivered rubric: pdf, md, rounds...), whose `approved` is "a מאושר line AFTER the
  last נמסר line" when the changelog has delivery lines (rubric.draft.approved_after_delivery), so a new delivery needs a
  new approval;
- `draft`: None, or {"kind", "step", "by", "at", "y", "rendered", "syncing", "report"} of Draft/State.json, or {"error": <text>} when
  that file exists and cannot be read (the state still answers: the screen shows the text). `syncing`: State.json and rubric.json say
  the files were rendered, but the Rubric.md / Rubric.pdf on this disk are not the ones it recorded (OneDrive still brings them);
- `lock`: None, or {"who", "since"} of another computer's (or process's) fresh run lock;
- `job`: None, or the Job view of this computer's job of the assignment (dashboard/new_jobs.py);
- `work`: {"pages": the page files kept in the local work folder, "deletesOn": when they will be deleted, or None}.
- `tex`: tex_view(): rubric.tex.ready() ({found, checked, ok, message}) with `install` and `check`, the views of this computer's
  MiKTeX install and check jobs (None when none ran; they are computer-wide, so never the `job` field).
- `dilemmas`: {"open", "decided"} of Working notes/Dilemmas.json (`error` when it cannot be read).
- `remarks`: {"open": [remark...], "handled": n} of every writer's file in Working notes/Rubric remarks/ (rubric/remarks.py), or `error`;
- `rounds`: the remark rounds of the draft (Draft/Rounds/round-N.json: n, at, by, remarks, voices, patches, questions, accepted,
  withoutPages), oldest first; `roundsError` says when a file cannot be read.
- `samples`: rubric.samples.view without its results (count, numbers, at, by, failed, stopped, finished, touched, older, next, cost,
  error?):
  the last run of sample works on THIS computer (they are kept in its local work folder, never in the shared one).
- `skill`: skill_state(): {"names": the published packages of the assignment, "published": there is one, "behind": {name: [what changed
  since it was built]} (tools.assignment_skill.stale: hashes the few files of the assignment's folder, so it is computed only when a
  package exists), "approved", "canPublish": a Moodle id, a delivered Rubric.md and an APPROVED rubric, "error"?: why the packages cannot be read}.
- `calibration`: calibration.view: {graded, needed, ok, cost, imported, open, last, uncounted} (rubric/calibration.py): how many works of the CURRENT rubric were graded,
  how many more until the round may run (50, or all of them), the cost line, whether the delivered rubric is an import (no calibration)
  the last round saved in the draft, and how many works graded with no fingerprint do not count (graded before the site delivered the
  rubric); `error` when the grading material cannot be read now. Memoised on the notes folder's listing, so
  a poll reads no note it has read. Later tasks add the rest.

The table editor, reopening and approve (rubric/edit.py), all `can:rubric`:
- GET  /api/new/rubric/table: {rubric, problems (block a save), warnings, points (what grading uses now), rendered, pdf, pdfAt};
- POST /api/new/rubric/table {rubric}: save and render (rubric.edit.save_table; 400 with the lines it refuses, 409 while another
  computer builds); POST .../render builds the PDF again from the saved table; both answer as the engine does;
- POST /api/new/rubric/open: a draft from the approved rubric ("פתיחה לעריכה"); POST .../step {step}: dilemmas, samples or approve;
- POST /api/new/rubric/approve {confirmPoints?}: the checks that need no write run in the request (409 first when a job of the
  assignment runs here or another computer's run holds it; a PDF of an older table or one still syncing, the
  blocking line of deliver.precheck, 409 {pointsChange: {count, now, new}} until confirmPoints is that count), then a job of kind
  "approve" (202) that delivers, writes the approval line, deletes the pages and throws the draft away; what only the delivery
  finds (the official key, zero points) is the job's error;
- POST /api/new/rubric/calibrate {confirm: true} (`can:rubric`): the calibration round of the approved rubric (Step 7), as a job of kind "calibrate"
  (202 {job}; rubric/calibration.py `run_calibration` on its own thread: one Claude run reads the grading notes of the works graded by the
  current rubric and its patches and questions go to the dilemma screen, where they apply only on a person's yes). Only after the person's
  yes (the cost is shown first, ruling 12). 400 without `confirm: true`, for an imported rubric, before 50 graded works (or all of them), with
  no rubric or on a draft whose build stopped; 409 while a job runs here or another computer holds the assignment;
- POST /api/new/rubric/publish (`can:rubric`): "לבנות שוב": a job of kind "publish" (202 {job}) that builds the assignment's grading skill package
  from the delivered rubric (tools.assignment_skill.build: into the course's Grading skills folder, assembled into SKILLS_DIR, default
  ~/.claude/skills) and answers {skill, version, installed}. The approve job calls the same function after the delivery: a failed build
  keeps the approval and is the result's `skill: {error}`. A FIRST publish writes the standard `grading_options` into the assignment's
  details; an assignment with a published skill keeps its rules (the factory's own rule). The job holds the run lock. 400 before a job when
  `canPublish` is false (no Moodle id, nothing delivered, a rubric nobody approved); 409 while a grading part runs or grading runs here, as the other jobs.
  `publish` itself refuses the same (`grading_runs`, Ruling F1-publish-guard), so the approve job never builds mid-grading either;
- GET /api/new/rubric/dilemmas: {items, open, decided}; POST {action: "decide", id, text, scope: section | assignment | course} |
  {action: "add", q, text} (a dilemma of my own) | {action: "remove", id} (rubric/dilemmas.py; 400 with the line it refuses, 409
  while another computer builds or on a conflict copy of Dilemmas.json, and 409 when a patch no longer fits the table);
- GET/POST /api/new/rubric/learned (a COURSE's, like the course settings: `course` and never `assignment`, which is refused with 400): GET
  (`can:rubric`) {proposals} (rubric/learned.py: course-wide dilemma decisions and grade edits repeated on one question; it only reads,
  one pass over each assignment's Dilemmas.json and `grade_edit` log); POST {course, id, action: "accept", text} | {course, id,
  action: "dismiss"} (`permissions.COURSE_MANAGE`: the admin, or a manager of this course) answers {proposals} and, for an accept,
  also {settings: the new course settings, skillsBehind: as the course-settings save} since a rule changes how the course is graded.
  409 when another person's newer settings win (the rule did not take; the proposal waits); 400 in Hebrew for an empty, unfinished or too long text, a full list, an id that is not waiting or an unknown action; 404 for a course the site
  does not show;
- POST /api/new/rubric/build {y, confirm: true}: a build from y works on this computer, as a job of kind "build" (202 {job}; the
  job calls rubric.build.run on its own thread). 400 when y is not a whole number from 5 to the works pulled or confirm is not
  true (before anything starts); 409 with the Hebrew list of what is missing (`missing`), with who and since while another
  computer's run holds the assignment, and while a job runs here. A draft stopped at step "building" resumes with the same y
  (the same route; build.run refuses another y). POST .../stop: asks the running job to stop, {"stopped": true | false}; what was
  done is kept and the draft waits at "building";
- POST /api/new/rubric/remark {text, number?, q?, letter?, source?} (`can:review`, as grading's own edit is): a remark on the rubric,
  written in the writer's own file (400 for an empty or over-long text or an unknown source; 409 with who and since while another
  computer builds, or the names of an OneDrive conflict copy); the text loses the names of its work, emails and ID numbers;
- POST /api/new/rubric/remark-remove {id} (`can:rubric`): an open remark written by mistake leaves the list (rubric.remarks.remove);
- POST /api/new/rubric/round {ids, confirm: true} (`can:rubric`): a committee round on those open remarks, as a job of kind "round"
  (202 {job}; rubric/rounds.py `run_round` on its own thread: it opens a draft when the rubric is approved and none is open).
  Only after the person's yes (the cost is shown first, ruling 12). 400 for ids that are not open remarks, 409 while a job runs here
  or another computer holds the assignment;
- POST /api/new/rubric/patches {round, accept: [index...]} (`can:rubric`): applies the ticked patches of a round to the draft
  (rubric/patches.py, the PDF is built again in the request) and answers {lines, round, rounds}; 409 when a patch no longer fits;
- POST /api/new/rubric/import {name, data (base64), confirm: true, restart?} (`can:rubric`): an existing rubric (PDF, image, Word, Markdown,
  text) becomes a draft, as a job of kind "import" (202 {job}; rubric/importing.py `run_import` on its own thread: one Claude run
  transcribes it, Python lints it and matches its points to the assignment's). 400 for a file type not accepted, an empty or over-large
  file, bad base64, or no `confirm: true` (the cost is shown first, ruling 12); 400 while a draft exists unless `restart` (the old draft
  then goes to Working notes/Earlier drafts); 409 while a job runs here or another computer holds the assignment. The original is kept in
  the draft's Source/ and delivered, on approve, to Working notes/Imported/;
- POST /api/new/rubric/import-text {markdown} (`can:rubric`): saves an edit of the imported Rubric.md (names removed) and answers
  rubric.importing.review (the points against the details, `unmatched`, `problems`); a label that matches no question is told here at once
  and is what GET table shows and approve refuses, naming it and linking the details screen. GET table of an imported draft answers
  {kind: "imported", markdown, noTable, points: [{label, points, match}] (read from the saved Rubric.md), now, unmatched, unsure, problems, warnings, source, file, pdf, rendered}.
  GET state has `imported`: the delivered rubric came from an import, so /open and /round answer 400 (it changes by importing again);
- POST /api/new/rubric/discard {yes: true}: throws the draft away (the delivered rubric stays as it is) and brings back open the
  remarks its rounds handled (rubric.rounds.discard: a reopen entry in the discarder's own remarks file); answers {draft, reopened};
  409 while another computer's run holds it or a job here runs.

Five sample works graded by the draft (rubric/samples.py, item 19), both `can:rubric`:
- POST /api/new/rubric/samples {confirm: true, numbers? (at most samples.N)}: a job of kind "samples" (202 {job}; rubric.samples.run_samples on its own
  thread) that grades the works (default: samples.pick, first of all works the build did not read) exactly as grading would after the draft is
  delivered, and writes nothing to the assignment's folder (a real Claude Code run adds its usage line, tokens and cost only, to
  the data folder's Grading usage.jsonl, as every Claude run does). Only after the person's yes (the cost per work is shown first,
  ruling 12).
  400 without a draft, for numbers that are not works of the assignment, when no work is left, or no `confirm: true`; 409 while a job
  runs here or another computer holds the assignment;
- GET /api/new/rubric/samples: rubric.samples.view with the results (by work number only: grade, points, comments, marks, unsure,
  review, feedback, questions). The marked PDFs stay on this computer and are not served.
"""
from __future__ import annotations

import base64
import binascii
import time
from http import HTTPStatus
from pathlib import Path

from grading import claude_jobs
from grading import grade as grading
from moodle import paths
from rubric import build, calibration, deliver, dilemmas, draft, edit, importing, learned, materials, patches, pdf, remarks, rounds, samples, stale, tex, work

from . import actions, new_jobs, usage

OK, BAD, NOT_FOUND, CONFLICT = HTTPStatus.OK, HTTPStatus.BAD_REQUEST, HTTPStatus.NOT_FOUND, HTTPStatus.CONFLICT
ACCEPTED = HTTPStatus.ACCEPTED
RUBRIC, TEX = "/api/new/rubric", "/api/new/tex"
SKILLS_DIR: Path | None = None     # where a published skill is installed on this computer (None: ~/.claude/skills); the tests point it at a temp folder
PUBLISH_TRIES = 3                  # the last rename of a build is tried this many times (Windows: an indexer holds the new folder)
NO_ID = "אי אפשר לפרסם סקיל: למטלה אין מזהה במודל (Moodle id)"
CALIBRATE_NOT_APPROVED = "כיול רק למחוון מאושר: מאשרים את המחוון לפני כיול (הכיול מתחיל ממה שאושר)"
NOT_APPROVED = "אי אפשר לפרסם סקיל: המחוון עוד לא אושר (הסקיל נבנה באישור)"
NOT_READ = "אי אפשר לפרסם סקיל: קובצי המטלה לא נקראו עכשיו (אולי נכתבים ברגע זה)"
NOT_DELIVERED = "אי אפשר לפרסם סקיל: עדיין אין מחוון שנמסר (פדגוגי/Rubric.md)"
NOT_HERE = "הכתובת לא נמצאה"
TEX_INSTALL_KEY, TEX_CHECK_KEY = "tex/install", "tex/check"      # computer-wide jobs: no assignment's key, not the `job` of a state
DISCARD_NEEDS_YES = "זריקת הטיוטה רק אחרי כן: צריך לשלוח {\"yes\": true}"
WRITES = ("/api/new/rubric/table", "/api/new/rubric/render", "/api/new/rubric/open", "/api/new/rubric/step",
          "/api/new/rubric/approve", "/api/new/rubric/discard", "/api/new/rubric/dilemmas", "/api/new/rubric/build",
          "/api/new/rubric/stop", "/api/new/rubric/remark", "/api/new/rubric/remark-remove", "/api/new/rubric/round",
          "/api/new/rubric/patches", "/api/new/rubric/import", "/api/new/rubric/import-text",
          "/api/new/rubric/samples", "/api/new/rubric/publish", "/api/new/rubric/calibrate")      # the POST addresses of the rubric screen (each a full string, T4-M3)
LEARNED_ACTIONS = ("accept", "dismiss")
BUILD_NEEDS_YES = "בנייה מתחילה רק אחרי כן: צריך לשלוח {\"confirm\": true}, והיא עולה ממנוי ה-Claude של מי שלוחץ"
MIN_Y = 5                   # below it the committee has nothing to compare (the skill's "Y works", Y >= 5)
ROUND_NEEDS_YES = "סבב הערות מתחיל רק אחרי כן: צריך לשלוח {\"confirm\": true}, והוא עולה ממנוי ה-Claude של מי שלוחץ"
IMPORT_NEEDS_YES = "ייבוא מתחיל רק אחרי כן: צריך לשלוח {\"confirm\": true}, והוא עולה ממנוי ה-Claude של מי שלוחץ"
SAMPLES_NEEDS_YES = ("בדיקה של עבודות לדוגמה מתחילה רק אחרי כן: צריך לשלוח {\"confirm\": true}, והיא עולה ממנוי ה-Claude של מי "
                     f"שלוחץ ({samples.COST})")
CALIBRATE_NEEDS_YES = ("כיול מתחיל רק אחרי כן: צריך לשלוח {\"confirm\": true}, והוא עולה ממנוי ה-Claude של מי שלוחץ "
                       f"({calibration.COST})")
NEEDS_YES = "ההתקנה מתחילה רק אחרי כן: צריך לשלוח {\"yes\": true}"


def handles(path: str) -> bool:
    """The paths that are answered here: the two addresses and what is under them."""
    return any(path == p or path.startswith(p + "/") for p in (RUBRIC, TEX))


def _err(text: str, status=BAD, **extra):
    return {"error": text, **extra}, status


def error_of(e: Exception):
    """(body, status) of the errors of the rubric engine, or None for any other exception (the caller raises it).
    FileNotFoundError 404, ValueError 400; a run held by someone else (`draft.Busy`: who, since), an OneDrive conflict copy
    (`draft.Conflict`: names), a patch of a dilemma that no longer fits the table (`patches.PatchFailed`), a job running here (`new_jobs.Running`), a delivery that did not happen (`NotDelivered`),
    one that happened in part (`PartlyDelivered`: written, notWritten) and one that changes the points of graded works
    (`PointsChange`: count, now, new) are all 409."""
    if isinstance(e, draft.Busy):
        return _err(str(e), CONFLICT, who=e.who, since=e.since.isoformat(timespec="seconds"))
    if isinstance(e, patches.PatchFailed):
        return _err(str(e), CONFLICT)
    if isinstance(e, draft.Conflict):
        return _err(str(e), CONFLICT, names=e.names)
    if isinstance(e, new_jobs.Running):
        return _err(str(e), CONFLICT)
    if isinstance(e, deliver.PointsChange):
        return _err(str(e), CONFLICT, count=e.count, now=e.now, new=e.new)
    if isinstance(e, deliver.PartlyDelivered):
        return _err(str(e), CONFLICT, written=e.written, notWritten=e.not_written)
    if isinstance(e, deliver.NotDelivered):
        return _err(str(e), CONFLICT)
    if isinstance(e, FileNotFoundError):
        return _err(str(e), NOT_FOUND)
    if isinstance(e, remarks.Rejected):
        return _err(str(e), kind="content")                 # the remark itself is refused: the site never sends it again
    if isinstance(e, ValueError):
        return _err(str(e))
    return None


def _draft_view(a_dir: Path) -> dict | None:
    """None (no draft), {"orphan": True} (a Draft folder with no State.json: open_draft refuses it and only a discard clears it),
    {"error"} (State.json cannot be read) or the draft. `rendered`: the PDF and Rubric.md are of the table as it is now, and the files on
    this disk are the ones the render wrote; `syncing`: they are not yet (OneDrive still brings them, Ruling F2-render-hash)."""
    try:
        s = draft.read_state(a_dir)
    except ValueError as e:
        return {"error": str(e)}
    if s is None:
        return {"orphan": True} if draft.draft_dir(a_dir).exists() else None
    return {"kind": s.get("kind"), "step": s.get("step"), "by": s.get("by"), "at": s.get("opened_at"), "y": s.get("y"),
            "rendered": edit.rendered(a_dir, s), "syncing": edit.syncing(a_dir, s), "report": s.get("report")}


def _lock_view(a_dir: Path) -> dict | None:
    held = draft.busy(a_dir)
    return {"who": held[0], "since": held[1].isoformat(timespec="seconds")} if held else None


def _work_view(moodle_id: str | None) -> dict:
    try:
        folder = work.pages_dir(moodle_id) if moodle_id else None
        pages = sum(1 for p in folder.rglob("*") if p.is_file()) if folder is not None and folder.is_dir() else 0
        return {"pages": pages, "deletesOn": work.deletes_on(moodle_id) if moodle_id else None}
    except (ValueError, OSError):
        return {"pages": 0, "deletesOn": None}       # an id that is not digits has no folder here


def tex_view() -> dict:
    """MiKTeX on this computer (rubric.tex.ready) and its two computer-wide jobs, the install and the check."""
    install, check = new_jobs.get(TEX_INSTALL_KEY), new_jobs.get(TEX_CHECK_KEY)
    return {**tex.ready(), "install": install.view() if install else None, "check": check.view() if check else None}


def _dilemmas_view(a_dir: Path) -> dict:
    """{"open", "decided"} of Working notes/Dilemmas.json (the approve gate reads "open"); a file that cannot be read says so."""
    try:
        return dilemmas.counts(dilemmas.read(a_dir))
    except ValueError as e:
        return {"open": 0, "decided": 0, "error": str(e)}


def _remarks_view(a_dir: Path) -> dict:
    """{"open", "handled"} of the remarks of every writer; a file that cannot be read says so."""
    try:
        every, handled = remarks.read(a_dir)
    except ValueError as e:
        return {"open": [], "handled": 0, "error": str(e)}
    return {"open": [r for r in every if r.get("id") not in handled], "handled": len(handled)}


def _samples_view(a_dir: Path) -> dict:
    """The last sample run of this computer, without its results (GET samples has them); what cannot be read says so."""
    try:
        got = samples.view(a_dir)
    except (ValueError, OSError) as e:
        return {"count": 0, "next": [], "cost": samples.COST, "error": str(e)}
    return {k: v for k, v in got.items() if k != "results"}


def _calibration_view(a_dir: Path) -> dict:
    """rubric.calibration.view; when the grading material cannot be read right now the screen gets the text, not a failed state."""
    try:
        return calibration.view(a_dir)
    except (grading.GradingError, ValueError, OSError) as e:
        return {"graded": 0, "needed": calibration.MIN_GRADED, "ok": False, "cost": calibration.COST, "imported": False, "open": 0, "last": None,
                "uncounted": 0, "error": str(e) or f"קובץ של חומר הבדיקה לא נקרא כרגע ({type(e).__name__})"}


def _is_approved(a_dir: Path) -> bool:
    """The delivered rubric is approved: a מאושר line after the last delivery (rubric.draft.approved_after_delivery), and for a rubric
    delivered in the chat, which has no delivery line, the changelog's own say (what the factory writes in the manifest)."""
    from tools import assignment_skill
    got = draft.approved_after_delivery(a_dir)
    return got if got is not None else assignment_skill._approved(a_dir) is True


def can_publish(a_dir: Path) -> str | None:
    """None when the assignment's grading skill can be built, else the Hebrew line that says why not: a Moodle id, a delivered Rubric.md,
    and an APPROVED rubric (spec decision 4: the approval is the delivery and the build)."""
    if not (grading.read_details(a_dir) or {}).get("id"):
        return NO_ID
    if not (draft.pedagogy_dir(a_dir) / paths.RUBRIC_MD).is_file():
        return NOT_DELIVERED
    if not _is_approved(a_dir):
        return NOT_APPROVED
    return None


_skill_memo: dict[str, tuple[tuple, dict]] = {}      # assignment folder -> (signature of what the scan read, its answer)


def _skill_signature(a_dir: Path) -> tuple:
    """Size and mtime of everything the scan reads, without reading any of it: the files grading reads (assignment_skill.sources),
    the course's settings files, and each package's manifest and frozen settings. The scan runs again only when this changes."""
    from tools import assignment_skill

    def stat(p: Path):
        try:
            x = Path(p).stat()
            return (str(p), x.st_mtime_ns, x.st_size)
        except OSError:
            return (str(p), None, None)
    course = Path(a_dir).parent
    parts = [stat(f) for f in assignment_skill.sources(a_dir).values()]
    parts += [stat(f) for f in sorted((course / paths.COURSE_SETTINGS).glob("*.json"))]
    packages = assignment_skill.packages_dir_of(a_dir)
    for d in sorted(packages.iterdir()) if packages.is_dir() else []:
        parts += [stat(d / assignment_skill.MANIFEST), stat(d / assignment_skill.SNAPSHOT / assignment_skill.course_rules.FROZEN)]
    return tuple(parts)


def _skill_scan(a_dir: Path) -> dict:
    """{"names", "behind", "error"?}: the published packages and what changed since each was built (`stale` finds the assignment by its
    id: it reads every Assignment details.json of the data folder, hence the memo)."""
    from tools import assignment_skill
    out: dict = {"names": [], "behind": {}}
    try:
        out["names"] = assignment_skill.published_for(a_dir)
        root = assignment_skill.packages_dir_of(a_dir)
        for name in out["names"]:
            changes = assignment_skill.stale(root / name)
            if changes:
                out["behind"][name] = changes
    except (Exception, SystemExit) as e:        # noqa: BLE001 - a broken package is a line on the side panel, never a failed state
        out["behind"] = {}
        out["error"] = str(e) or type(e).__name__
    return out


def _publishable(a_dir: Path) -> tuple[str | None, bool]:
    """(can_publish's line, approved), never raising: a file that is being replaced right now reads as "not yet" on this poll."""
    try:
        return can_publish(a_dir), _is_approved(a_dir)
    except (Exception, SystemExit):     # noqa: BLE001
        return NOT_READ, False


def skill_state(a_dir: Path, scan: bool = True) -> dict:
    """The assignment's grading skill (tools/assignment_skill.py): the packages published for it, which of them are behind the
    assignment's folder now (stale: files whose bytes differ, and the course's settings), whether the rubric is approved, and whether
    one can be built. It reads only, on every poll of the screen, so the scan is kept until the signature of its inputs changes, and
    `scan=False` (a job of this assignment runs here, and a build replaces the files the scan would hash) answers with the last scan."""
    why, approved = _publishable(a_dir)
    base = {"canPublish": why is None, "approved": approved}
    key = str(a_dir)
    memo = _skill_memo.get(key)
    try:
        if scan:
            sig = _skill_signature(a_dir)
            if memo is None or memo[0] != sig:
                memo = _skill_memo[key] = (sig, _skill_scan(a_dir))
    except (Exception, SystemExit) as e:        # noqa: BLE001
        return {"names": [], "published": False, "behind": {}, **base, "error": str(e) or type(e).__name__}
    got = memo[1] if memo else {"names": [], "behind": {}}
    out = {"names": list(got["names"]), "published": bool(got["names"]), "behind": {k: list(v) for k, v in got["behind"].items()}, **base}
    if "error" in got:
        out["error"] = got["error"]
    return out


def skills_behind(course_dir: Path) -> list[dict]:
    """The grading skills of a course that are behind their assignments or the course's settings: [{assignment, skill, changes}],
    for the course-settings save (a change of the settings is a change the skills do not have yet)."""
    from tools import assignment_skill
    out = []
    root = Path(course_dir) / paths.GRADING_SKILLS
    for package in sorted(root.iterdir()) if root.is_dir() else []:
        try:
            m = assignment_skill._manifest(package)
            if m is None:
                continue
            changes = assignment_skill.stale(package)
        except (Exception, SystemExit):        # noqa: BLE001
            continue
        if changes:
            out.append({"assignment": str(m.get("assignment", "")).rsplit("/", 1)[-1], "skill": package.name, "changes": changes})
    return out


def grading_runs(a_dir: Path) -> str:
    """Why no skill may be built now, "" when nothing stops it: a grading part runs on the assignment (its `Grading part * in
    progress.txt`, from any computer) or grading of it runs on this computer (actions.grade_status, named as the run was started). A
    first build writes the standard grading options into the details, and the works graded after that would follow other rules than
    the works graded before it in the same run (Ruling F1-publish-guard)."""
    parts = sorted(Path(a_dir).glob("Grading part * in progress.txt"))
    if parts:
        return f"בדיקה רצה על המטלה ({parts[0].name})"
    st = actions.grade_status()
    if st.get("running") and st.get("assignment") == Path(a_dir).name and paths.is_course(a_dir, str(st.get("course") or "")):
        return "בדיקה של המטלה רצה עכשיו במחשב הזה"
    return ""


def publish(a_dir: Path, by: str) -> dict:
    """Builds the assignment's grading skill from its delivered rubric and installs it on this computer (SKILLS_DIR), holding the
    assignment's run lock like every rubric job (approve holds it already: the same thread takes it again). The refusals of the factory
    (SystemExit with a text) and what Windows refuses are ValueErrors here, so the route and the approve job tell them like any other 400.
    It refuses (ValueError, nothing built or written) while grading runs (`grading_runs`): every caller gets the guard, the publish route
    and the approve job alike; the approval stands and the screen offers "לבנות שוב"."""
    from tools import assignment_skill
    moodle_id = (grading.read_details(a_dir) or {}).get("id")
    if not moodle_id:
        raise ValueError(NO_ID)
    with draft.holding(a_dir):
        why = grading_runs(a_dir)
        if why:
            raise ValueError(f"{why}: סקיל הבדיקה לא נבנה עכשיו, כי בנייה ראשונה משנה את כללי הבדיקה בפרטי המטלה באמצע הבדיקה. "
                             "בונים אותו (\"לבנות שוב\") אחרי שהבדיקה מסתיימת")
        try:
            built = assignment_skill.build(str(moodle_id), by=by, install_to=SKILLS_DIR, rename_tries=PUBLISH_TRIES)
        except SystemExit as e:
            raise ValueError(str(e.code) if e.code else "בניית הסקיל נכשלה") from e
        except OSError as e:
            raise ValueError(f"בניית הסקיל נכשלה: {e}. אפשר לנסות שוב") from e
    return {"skill": built["skill"], "version": built["version"], "installed": built["installed"]}


def _publish(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST publish: "לבנות שוב". Refused before a job starts when nothing can be built, and (409, as a delivery is) while a grading part
    runs or grading runs here: a first publish writes the standard grading options into the details, which the works graded after it
    would follow."""
    why = can_publish(a_dir)
    if why:
        return _err(why)
    grading_now = grading_runs(a_dir)              # publish() refuses it too (every caller); here it is a 409 before a job starts
    if grading_now:
        return _err(f"{grading_now}: מחכים שתסתיים לפני שבונים את הסקיל", CONFLICT)
    key = new_jobs.key_of(a_dir)
    running = new_jobs.get(key)
    if running is not None and running.running:
        raise new_jobs.Running(key)
    held = draft.busy(a_dir)
    if held is not None:
        raise draft.Busy(*held)
    by, moodle_id = _name(), (grading.read_details(a_dir) or {}).get("id")

    def run(job):
        job.step("publishing", 0, 0, "בונים את סקיל הבדיקה…")
        return publish(a_dir, by)
    job = new_jobs.start("publish", key, run, str(moodle_id) if moodle_id else None)
    return {"job": job.view()}, ACCEPTED


def state(root: Path, a_dir: Path) -> dict:
    moodle_id = (grading.read_details(a_dir) or {}).get("id")
    moodle_id = str(moodle_id) if moodle_id else None
    file = actions.rubric_file_state(a_dir, root)
    approved = draft.approved_after_delivery(a_dir)
    if approved is not None:
        file["approved"] = approved
    job = new_jobs.get(new_jobs.key_of(a_dir))
    out = {"moodleId": moodle_id, "materials": materials.materials(a_dir), "file": file, "draft": _draft_view(a_dir),
           "lock": _lock_view(a_dir), "job": job.view() if job else None, "work": _work_view(moodle_id), "tex": tex_view(),
           "dilemmas": _dilemmas_view(a_dir), "remarks": _remarks_view(a_dir), "rounds": [], "samples": _samples_view(a_dir),
           "calibration": _calibration_view(a_dir),
           "imported": importing.delivered_import(a_dir)}      # the delivered rubric came from an import: no table to reopen, no round
    out["skill"] = skill_state(a_dir, scan=not (job is not None and job.running))
    try:
        out["rounds"] = rounds.read_all(a_dir)
    except ValueError as e:
        out["roundsError"] = str(e)
    return out


def _named_assignment_exists(root: Path, course, assignment) -> None:
    """The tex addresses are about this computer, not a course, but a request that names a course or an assignment must name
    one the site shows (the gate has already checked the person's right to it)."""
    from . import new_api
    if course or assignment:
        new_api._assignment(root, course or "", assignment or "")


def _state_again(root: Path, a_dir: Path, tries: int = 5) -> dict:
    """`state`, again after a moment when Windows refuses a file that a job is replacing right now (the build writes the details
    through a temp file): the screen polls every few seconds, and a poll that hit that instant must not fail."""
    for attempt in range(tries):
        try:
            return state(root, a_dir)
        except PermissionError:
            if attempt + 1 == tries:
                raise
            time.sleep(0.05)


def get(root: Path, path: str, query: dict) -> tuple[dict, HTTPStatus]:
    from . import new_api            # new_api hands its paths to this module, so it is read here and not at the top
    first = lambda k: (query.get(k) or [""])[0]
    try:
        if path == "/api/new/tex":
            _named_assignment_exists(root, first("course"), first("assignment"))
            return tex_view(), OK
        if path == RUBRIC:
            return _state_again(root, new_api._assignment(root, first("course"), first("assignment"))), OK
        if path == "/api/new/rubric/table":
            return _table(root, new_api._assignment(root, first("course"), first("assignment"))), OK
        if path == "/api/new/rubric/dilemmas":
            return _dilemmas(new_api._assignment(root, first("course"), first("assignment"))), OK
        if path == "/api/new/rubric/learned":
            return _learned_get(root, query), OK
        if path == "/api/new/rubric/samples":
            return samples.view(new_api._assignment(root, first("course"), first("assignment"))), OK
        if path == "/api/new/rubric/stale":
            return _stale(root, new_api._assignment(root, first("course"), first("assignment")), first("model")), OK
    except Exception as e:
        told = error_of(e)
        if told is None:
            raise
        return told
    return _err(NOT_HERE, NOT_FOUND)


def _stale(root: Path, a_dir: Path, model: str = "") -> dict:
    """The unapproved works graded with an older rubric (rubric/stale.py) and `perWorkUsd`, what one grading run of a work cost
    on average here (usage.average of "grade"; None before any run): the screen shows the price before its yes (item 21).
    Reads only: a regrade is started only by POST /api/new/regrade, after a person's yes."""
    try:
        found = stale.stale_works(a_dir)
    except grading.GradingError as e:
        raise ValueError(str(e)) from e
    except OSError as e:     # a file of the material cannot be read now (OneDrive, a lock): the screen says so and asks again later
        raise ValueError(f"קובץ של חומר הבדיקה לא נקרא כרגע ({type(e).__name__}); נסו שוב בעוד רגע") from e
    return {**found, "perWorkUsd": usage.average(root, "grade", model if model.startswith("claude-") else grading.default_model())}


def _tex_job(kind: str, key: str, other: str, fn) -> tuple[dict, HTTPStatus]:
    """Starts a computer-wide MiKTeX job; not while the other one (install / check) runs, and not twice."""
    running = new_jobs.get(other)
    if running is not None and running.running:
        raise new_jobs.Running(other)
    job = new_jobs.start(kind, key, fn)
    return {kind.removeprefix("tex-"): job.view()}, ACCEPTED


def _name() -> str:
    return actions.me()["name"]


def _learned_course(root: Path, course, has_assignment: bool) -> Path:
    """The course folder of a learned-rule request: like the course settings, a course's and never an assignment's (an `assignment` key
    in the request, even an empty one, is refused: the gate would take the course of course + "/" + assignment after "..")."""
    from . import new_api
    if has_assignment:
        raise ValueError(new_api.NO_ASSIGNMENT_HERE)
    return new_api._course_dir(root, course)


def _learned_get(root: Path, query: dict) -> dict:
    course_dir = _learned_course(root, (query.get("course") or [""])[0], "assignment" in query)
    return {"proposals": learned.proposals(course_dir)}


def _learned_post(root: Path, body: dict) -> dict:
    course_dir = _learned_course(root, body.get("course"), "assignment" in body)
    action, id = body.get("action"), body.get("id")
    if action not in LEARNED_ACTIONS or not isinstance(id, str) or not id:
        raise ValueError("צריך הצעה ופעולה: לקבל או לדחות")
    if action == "dismiss":
        learned.dismiss(course_dir, id, _name())
        return {"proposals": learned.proposals(course_dir)}
    text = body.get("text")
    if not isinstance(text, str):
        raise ValueError(learned.NO_TEXT)
    saved = learned.accept(course_dir, id, text, _name())
    return {"proposals": learned.proposals(course_dir), "settings": saved, "skillsBehind": skills_behind(course_dir)}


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


def _table(root: Path, a_dir: Path) -> dict:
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


def _work_file(a_dir: Path, files: list[Path] | None) -> str | None:
    """The address (GET api/file?path=) of the work a dilemma came up in, or None when it is not here."""
    try:
        return files[0].relative_to(paths.period_dir_of(a_dir).parent.parent).as_posix() if files else None
    except ValueError:
        return None


def _dilemmas(a_dir: Path, **extra) -> dict:
    items = dilemmas.read(a_dir)
    files = grading.submission_files(a_dir) if any(i.get("work") for i in items) else {}
    shown = [{**i, "file": _work_file(a_dir, files.get(i["work"]))} if i.get("work") else i for i in items]
    return {"items": shown, **dilemmas.counts(items), **extra}


def _dilemma_action(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST dilemmas {action: "decide" | "add" | "remove", id?, text?, scope?, q?}: the answer is the list as it is now (and
    `item`, the one decided or added)."""
    action, text = body.get("action"), body.get("text")
    if action not in ("decide", "add", "remove"):
        return _err("הפעולה לא מוכרת: decide, add, remove")
    if action != "add" and not isinstance(body.get("id"), str):
        return _err("חסר מזהה של דילמה (id)")
    if action != "remove" and not isinstance(text, str):
        return _err("חסר טקסט")
    if action == "decide":
        # while the dilemmas are being decided the PDF waits: it is built once, when the person moves on (`_step`)
        later = (draft.read_state(a_dir) or {}).get("step") == "dilemmas"
        item = dilemmas.decide(a_dir, body["id"], text, body.get("scope"), _name(), build=not later)
    elif action == "add":
        item = dilemmas.add_manual(a_dir, str(body.get("q") or ""), text, _name())
    else:
        dilemmas.remove(a_dir, body["id"])
        item = None
    if action != "add":
        try:
            calibration.close_decided(a_dir)        # the changelog line of a calibration round whose dilemmas are all decided now
        except (draft.Busy, draft.Conflict, ValueError, OSError):
            pass                                    # the decision stands; the line is written by the next decision
    return _dilemmas(a_dir, item=item), OK


def _text_or_none(body: dict, key: str):
    value = body.get(key)
    if value is not None and not isinstance(value, str):
        raise remarks.Rejected(f"{key} הוא טקסט")       # (the other routes' ValueError handling is the same: a 400)
    return value


def _remark(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST remark {text, number?, q?, letter?, source?}: the remark as saved, and the open list as it is now."""
    text = body.get("text")
    if not isinstance(text, str):
        return _err("חסר טקסט להערה", kind="content")
    got = remarks.add(a_dir, _name(), text, number=_text_or_none(body, "number"), q=_text_or_none(body, "q"),
                      letter=_text_or_none(body, "letter"), source=_text_or_none(body, "source") or "rubric")
    return {"remark": got, "remarks": _remarks_view(a_dir)}, OK


def _remark_remove(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST remark-remove {id}: the open list as it is now."""
    id = body.get("id")
    if not isinstance(id, str) or not id:
        return _err("id הוא מזהה של הערה פתוחה")
    remarks.remove(a_dir, _name(), id)
    return {"remarks": _remarks_view(a_dir)}, OK


def _round(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST round {ids, confirm: true}: everything that can be refused is refused here, before a job starts; the job then runs
    `rounds.run_round` (it opens a draft when the rubric is approved and none is open)."""
    ids = body.get("ids")
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i for i in ids):
        return _err("ids הם רשימה של מזהי הערות פתוחות")
    if body.get("confirm") is not True:
        return _err(ROUND_NEEDS_YES)
    have = {r.get("id") for r in remarks.open_remarks(a_dir)}
    gone = [i for i in ids if i not in have]
    if gone:
        return _err(f"ההערות האלה לא פתוחות (אולי כבר טופלו): {', '.join(gone)}")
    if draft.read_state(a_dir) is None and importing.delivered_import(a_dir):
        return _err(importing.REIMPORT)
    if draft.read_state(a_dir) is None and not (draft.notes_dir(a_dir) / paths.RUBRIC_JSON).is_file():
        return _err(rounds.NO_TABLE)
    key = new_jobs.key_of(a_dir)
    running = new_jobs.get(key)
    if running is not None and running.running:
        raise new_jobs.Running(key)
    held = draft.busy(a_dir)
    if held is not None:
        raise draft.Busy(*held)
    by, moodle_id = _name(), (grading.read_details(a_dir) or {}).get("id")

    def run(job):
        return rounds.run_round(a_dir, ids, job, by=by, role=role)
    job = new_jobs.start("round", key, run, str(moodle_id) if moodle_id else None)
    return {"job": job.view()}, ACCEPTED


def _import(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST import {name, data, confirm: true, restart?}: everything that can be refused is refused here, before anything is written
    (400 the request, the file type or size; 409 a job here or another computer's run), then the file is saved and a job of kind
    "import" runs `importing.run_import` on its own thread."""
    name, data = body.get("name"), body.get("data")
    restart = body.get("restart")
    if not isinstance(name, str) or not isinstance(data, str):
        return _err("חסרים שם הקובץ והקובץ עצמו (name, data)")
    if restart is not None and not isinstance(restart, bool):
        return _err("restart הוא כן או לא")
    if body.get("confirm") is not True:
        return _err(IMPORT_NEEDS_YES)
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        return _err("הקובץ לא הגיע שלם")
    importing.check_upload(name, len(raw))
    key = new_jobs.key_of(a_dir)
    running = new_jobs.get(key)
    if running is not None and running.running:
        raise new_jobs.Running(key)
    held = draft.busy(a_dir)
    if held is not None:
        raise draft.Busy(*held)
    by, moodle_id = _name(), (grading.read_details(a_dir) or {}).get("id")
    source = importing.save_source(a_dir, name, raw, by, restart=restart is True)

    def run(job):
        return importing.run_import(a_dir, source, job, by=by, role=role)
    job = new_jobs.start("import", key, run, str(moodle_id) if moodle_id else None)
    return {"job": job.view()}, ACCEPTED


def _import_text(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST import-text {markdown}: the edited Rubric.md of an imported draft; the answer is the review as it is now."""
    markdown = body.get("markdown")
    if not isinstance(markdown, str):
        return _err("חסר טקסט של המחוון (markdown)")
    running = new_jobs.get(new_jobs.key_of(a_dir))
    if running is not None and running.running:
        raise new_jobs.Running(new_jobs.key_of(a_dir))
    return importing.save_text(a_dir, markdown, _name()), OK


def _patches(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST patches {round, accept}: the ticked patches of the round go into the draft (the PDF is built again here)."""
    n, picked = body.get("round"), body.get("accept")
    if isinstance(n, bool) or not isinstance(n, int) or not isinstance(picked, list):
        return _err("round הוא מספר הסבב ו-accept רשימה של מספרי תיקונים")
    done = rounds.accept(a_dir, n, picked, _name())
    return {**done, "rounds": rounds.read_all(a_dir)}, OK


def _approve(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    from . import new_api
    confirm = body.get("confirmPoints")
    if confirm is not None and (isinstance(confirm, bool) or not isinstance(confirm, int)):
        return _err("מספר העבודות לאישור לא תקין")
    key = new_jobs.key_of(a_dir)
    running = new_jobs.get(key)                                # refused up front like every job route: a job here, another computer's run
    if running is not None and running.running:
        raise new_jobs.Running(key)
    held = draft.busy(a_dir)
    if held is not None:
        raise draft.Busy(*held)
    here = new_api._grading_here(body.get("course"), body.get("assignment"))
    check = edit.precheck(a_dir, grading_now=here)           # NotDelivered when the PDF is of an older table, or still syncing
    if check is not None:
        if check.blocking:
            return _err(check.blocking, CONFLICT)
        if check.changes_points and confirm != check.graded:
            told = deliver.PointsChange(check.graded, check.points_now, check.points_new)
            return _err(str(told), CONFLICT, pointsChange={"count": told.count, "now": told.now, "new": told.new})
    by = _name()
    moodle_id = (grading.read_details(a_dir) or {}).get("id")

    def run(job):
        job.step("publishing", 0, 0, "מוסרים את המחוון לתיקיית פדגוגי…")
        return edit.approve(a_dir, by, confirm_points=confirm, grading_now=here, publish=lambda d, b: publish(d, b))
    job = new_jobs.start("approve", key, run, str(moodle_id) if moodle_id else None)
    return {"job": job.view()}, ACCEPTED


def _samples(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST samples {confirm: true, numbers?}: everything that can be refused is refused here, before a job starts; the job then
    runs `samples.run_samples` on its own thread, with this computer's own Claude (grading's claude_ask, as a grading run)."""
    numbers = body.get("numbers")
    if numbers is not None and (not isinstance(numbers, list) or not numbers
                                or not all(isinstance(n, str) and n.strip() for n in numbers)):
        return _err("numbers היא רשימה של מספרי עבודות")
    if numbers is not None and len(numbers) > samples.N:
        return _err(f"עבודות לדוגמה: עד {samples.N} עבודות בריצה אחת")
    if body.get("confirm") is not True:
        return _err(SAMPLES_NEEDS_YES)
    if draft.read_state(a_dir) is None:
        return _err(samples.NO_DRAFT)
    if numbers is not None:
        have = set(grading.submission_numbers(a_dir))
        unknown = [n for n in (grading.number_key(x) for x in numbers) if n not in have]
        if unknown:
            return _err(f"אין במטלה עבודות כאלה: {', '.join(unknown[:10])}")
    elif not samples.pick(a_dir):
        return _err(samples.NONE_LEFT)
    key = new_jobs.key_of(a_dir)
    running = new_jobs.get(key)
    if running is not None and running.running:
        raise new_jobs.Running(key)
    held = draft.busy(a_dir)
    if held is not None:
        raise draft.Busy(*held)
    by, moodle_id = _name(), (grading.read_details(a_dir) or {}).get("id")

    def run(job):
        return samples.run_samples(a_dir, job, by=by, numbers=numbers)
    job = new_jobs.start("samples", key, run, str(moodle_id) if moodle_id else None)
    return {"job": job.view()}, ACCEPTED


def _calibrate(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST calibrate {confirm: true}: everything that can be refused is refused here, before a job starts; the job then runs
    `calibration.run_calibration` on its own thread (it opens a draft from the approved rubric when none is open)."""
    if body.get("confirm") is not True:
        return _err(CALIBRATE_NEEDS_YES)
    state = draft.read_state(a_dir)
    if state is not None and state.get("step") == "building":
        return _err(calibration.BUILDING)
    if calibration.imported(a_dir):
        return _err(calibration.IMPORTED)
    try:
        got = calibration.eligible(a_dir)
    except grading.GradingError as e:
        raise ValueError(str(e)) from e
    if not got["ok"]:
        return _err(calibration.NOT_YET.format(min=calibration.MIN_GRADED, n=got["needed"]))
    if state is None and not (draft.notes_dir(a_dir) / paths.RUBRIC_JSON).is_file():
        return _err(rounds.NO_TABLE)
    if not _is_approved(a_dir):
        return _err(CALIBRATE_NOT_APPROVED)
    if calibration.open_count(a_dir):
        return _err(calibration.OPEN)
    key = new_jobs.key_of(a_dir)
    running = new_jobs.get(key)
    if running is not None and running.running:
        raise new_jobs.Running(key)
    held = draft.busy(a_dir)
    if held is not None:
        raise draft.Busy(*held)
    by, moodle_id = _name(), (grading.read_details(a_dir) or {}).get("id")

    def run(job):
        return calibration.run_calibration(a_dir, job, by=by, role=role)
    job = new_jobs.start("calibrate", key, run, str(moodle_id) if moodle_id else None)
    return {"job": job.view()}, ACCEPTED


def role(prompt: str, inputs: list, schema: dict, **kwargs) -> dict:
    """The one role call of a build job (`claude_jobs.run_role`: a locked-down `claude -p`). Looked up at every call, so the
    test server (tests/new_ui/serve.py) and the tests put a fake Claude in its place."""
    return claude_jobs.run_role(prompt, inputs, schema, **kwargs)


def _build(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST build {y, confirm: true}: everything that can be refused is refused here, before a job starts (400 the request, 409
    the materials, another computer's run, a job here); the job then runs `build.run` (a new build, or the resume of a stopped one)."""
    m = build.materials(a_dir)
    y, works = body.get("y"), m["ready"].get("submissions") or 0
    if isinstance(y, bool) or not isinstance(y, int) or not MIN_Y <= y <= works:
        return _err(f"y הוא מספר העבודות לבנייה: מספר שלם מ-{MIN_Y} עד {works} (העבודות שנמשכו)")
    if body.get("confirm") is not True:
        return _err(BUILD_NEEDS_YES)
    lacking = build.missing(m)
    if lacking:
        return _err("\n".join(lacking), CONFLICT, missing=lacking)
    key = new_jobs.key_of(a_dir)
    running = new_jobs.get(key)
    if running is not None and running.running:
        raise new_jobs.Running(key)
    held = draft.busy(a_dir)
    if held is not None:
        raise draft.Busy(*held)
    by, moodle_id = _name(), (grading.read_details(a_dir) or {}).get("id")

    def run(job):
        return build.run(a_dir, y, job, by=by, role=role)
    job = new_jobs.start("build", key, run, str(moodle_id) if moodle_id else None)
    return {"job": job.view()}, ACCEPTED


def _stop(a_dir: Path) -> tuple[dict, HTTPStatus]:
    return {"stopped": new_jobs.stop(new_jobs.key_of(a_dir))}, OK


def _discard(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    if body.get("yes") is not True:
        return _err(DISCARD_NEEDS_YES)
    running = new_jobs.get(new_jobs.key_of(a_dir))
    if running is not None and running.running:
        raise new_jobs.Running(new_jobs.key_of(a_dir))
    done = rounds.discard(a_dir, _name())         # the remarks its rounds handled come back open (Ruling F3-discard-remarks)
    return {"draft": _draft_view(a_dir), "reopened": done["reopened"]}, OK


def _step(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    step = body.get("step")
    if step not in edit.STEPS:
        return _err("השלב לא מוכר: " + ", ".join(edit.STEPS))
    if draft.read_state(a_dir) is None:
        return _err(edit.NO_DRAFT)
    draft.write_state(a_dir, step=step)
    built = edit.render_if_stale(a_dir) if step != "dilemmas" else {"error": ""}      # the decisions since the last build
    return {"draft": _draft_view(a_dir), "error": built["error"]}, OK


def post(root: Path, path: str, body: dict) -> tuple[dict, HTTPStatus]:
    """POST /api/new/tex/check (a real build of a tiny rubric, in the background) and /api/new/tex/install (after {"yes": true}),
    the build, its stop, the table editor's routes and the remarks, rounds and patches (the top of this file). The rest is not
    written from here yet: it comes with its task."""
    from . import new_api
    try:
        if path in ("/api/new/tex/check", "/api/new/tex/install"):
            _named_assignment_exists(root, body.get("course"), body.get("assignment"))
        if path == "/api/new/tex/check":
            return _tex_job("tex-check", TEX_CHECK_KEY, TEX_INSTALL_KEY, lambda job: tex.check())
        if path == "/api/new/tex/install":
            if body.get("yes") is not True:
                return _err(NEEDS_YES)
            return _tex_job("tex-install", TEX_INSTALL_KEY, TEX_CHECK_KEY, lambda job: tex.install(job))
        if path == "/api/new/rubric/learned":
            try:
                return _learned_post(root, body), OK
            except learned.NotTaken as e:
                return _err(str(e), CONFLICT)
        if path.startswith("/api/new/rubric/") and path in WRITES:
            a_dir = new_api._assignment(root, body.get("course"), body.get("assignment"))
            if path == "/api/new/rubric/table":
                r = body.get("rubric")
                if not isinstance(r, dict):
                    return _err("חסרה טבלה (rubric)")
                return edit.save_table(a_dir, r, _name()), OK
            if path == "/api/new/rubric/render":
                return edit.render_again(a_dir), OK
            if path == "/api/new/rubric/open":
                if draft.read_state(a_dir) is None and importing.delivered_import(a_dir):
                    return _err(importing.REIMPORT)
                draft.open_draft(a_dir, _name())
                return {"draft": _draft_view(a_dir)}, OK
            if path == "/api/new/rubric/step":
                return _step(a_dir, body)
            if path == "/api/new/rubric/approve":
                return _approve(a_dir, body)
            if path == "/api/new/rubric/build":
                return _build(a_dir, body)
            if path == "/api/new/rubric/stop":
                return _stop(a_dir)
            if path == "/api/new/rubric/discard":
                return _discard(a_dir, body)
            if path == "/api/new/rubric/remark":
                return _remark(a_dir, body)
            if path == "/api/new/rubric/remark-remove":
                return _remark_remove(a_dir, body)
            if path == "/api/new/rubric/round":
                return _round(a_dir, body)
            if path == "/api/new/rubric/patches":
                return _patches(a_dir, body)
            if path == "/api/new/rubric/dilemmas":
                return _dilemma_action(a_dir, body)
            if path == "/api/new/rubric/import":
                return _import(a_dir, body)
            if path == "/api/new/rubric/import-text":
                return _import_text(a_dir, body)
            if path == "/api/new/rubric/samples":
                return _samples(a_dir, body)
            if path == "/api/new/rubric/publish":
                return _publish(a_dir, body)
            if path == "/api/new/rubric/calibrate":
                return _calibrate(a_dir, body)
    except Exception as e:
        told = error_of(e)
        if told is None:
            raise
        return told
    return _err(NOT_HERE, NOT_FOUND)
