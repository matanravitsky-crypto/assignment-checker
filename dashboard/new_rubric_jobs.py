"""The rubric screen's jobs: what takes minutes, or runs this computer's Claude, and so runs in the background.

Each `start_*` here is one POST address of new_rubric.py. Everything that can be refused is refused in the request, before a job
starts (400 the request, 409 a job here or another computer's run: `nothing_runs`); then `started` hands the work to
dashboard/new_jobs.py on its own thread and answers 202 {job}. The screen follows it in GET /api/new/rubric (`job`). What costs money
starts only with `confirm: true`, a person's yes after they saw the price.

- POST /api/new/rubric/build {y?, confirm: true}: a build on this computer, as a job of kind "build" (202 {job}; the
  job calls rubric.build.run on its own thread), from build.WORKS works (all of them when there are fewer; nobody is asked how many: `y` is
  only for a caller that says so). No material is required. When the draft is ready the same job goes on, as kind "samples", to the first 5
  works of the committee (rubric.samples). 400 when y is not a number of works that are there or confirm is not true (before anything
  starts); 409 when there is nothing at all to build from, with who and since while another
  computer's run holds the assignment, and while a job runs here. A draft stopped at step "building" resumes with its own y
  (the same route; build.run refuses another y). POST .../stop: asks the running job to stop, {"stopped": true | false}; what was
  done is kept and the draft waits at "building";
- POST /api/new/rubric/next {ids?, confirm: true} (`can:rubric`): the next round of 5 works, as a job of kind "samples" (202 {job}): first a committee
  round on the open remarks `ids` (rubric/rounds.py), whose changes all go into the draft (`take_all`; grading reads nothing of it before
  the approval), then the next 5 works by the changed draft (rubric/samples.py `pick`). Without ids, only the works. 400 without a draft, on a
  build that stopped, for ids that are not open remarks, for an imported rubric with ids, or no `confirm: true`; 409 as the others;
- POST /api/new/rubric/round {ids, confirm: true} (`can:rubric`): a committee round on those open remarks, as a job of kind "round"
  (202 {job}; rubric/rounds.py `run_round` on its own thread: it opens a draft when the rubric is approved and none is open).
  Only after the person's yes (the cost is shown first, ruling 12). 400 for ids that are not open remarks, 409 while a job runs here
  or another computer holds the assignment;
- POST /api/new/rubric/import {name, data (base64), confirm: true, restart?} (`can:rubric`): an existing rubric (PDF, image, Word, Markdown,
  text) becomes a draft, as a job of kind "import" (202 {job}; rubric/importing.py `run_import` on its own thread: one Claude run
  transcribes it, Python lints it and matches its points to the assignment's). 400 for a file type not accepted, an empty or over-large
  file, bad base64, or no `confirm: true` (the cost is shown first, ruling 12); 400 while a draft exists unless `restart` (the old draft
  then goes to Working notes/Earlier drafts); 409 while a job runs here or another computer holds the assignment. The original is kept in
  the draft's Source/ and delivered, on approve, to Working notes/Imported/;
- POST /api/new/rubric/samples {confirm: true, numbers? (at most samples.N)}: a job of kind "samples" (202 {job}; rubric.samples.run_samples on its own
  thread) that grades the works (default: samples.pick, first of all works the build did not read) exactly as grading would after the draft is
  delivered, and writes nothing to the assignment's folder (a real Claude Code run adds its usage line, tokens and cost only, to
  the data folder's Grading usage log, as every Claude run does). Only after the person's yes (the cost per work is shown first,
  ruling 12).
  400 without a draft, for numbers that are not works of the assignment, when no work is left, or no `confirm: true`; 409 while a job
  runs here or another computer holds the assignment;
- GET /api/new/rubric/samples: rubric.samples.view with the results (by work number only: grade, points, comments, marks, unsure,
  review, feedback, questions). The marked PDFs stay on this computer and are not served.
- POST /api/new/rubric/calibrate {confirm: true} (`can:rubric`): the calibration round of the approved rubric (Step 7), as a job of kind "calibrate"
  (202 {job}; rubric/calibration.py `run_calibration` on its own thread: one Claude run reads the grading notes of the works graded by the
  current rubric and its patches and questions go to the dilemma screen, where they apply only on a person's yes). Only after the person's
  yes (the cost is shown first, ruling 12). 400 without `confirm: true`, for an imported rubric, before 50 graded works (or all of them), with
  no rubric or on a draft whose build stopped; 409 while a job runs here or another computer holds the assignment;
- POST /api/new/rubric/questions {confirm: true} (`can:rubric`): "עוד 10 שאלות" on the open draft, as a job of kind "questions" (202 {job};
  rubric/questions.py `more` on its own thread: one Claude run reads the draft, the reports and what was asked, and up to 10 new questions
  join the dilemmas; the result is {added}). The button says the cost, so pressing it is the yes. 400 without `confirm: true`, without a
  draft or while its build stopped; 409 while a job runs here or another computer holds the assignment;
- POST /api/new/rubric/approve {confirmPoints?}: the checks that need no write run in the request (409 first when a job of the
  assignment runs here or another computer's run holds it; a PDF of an older table or one still syncing, the
  blocking line of deliver.precheck, 409 {pointsChange: {count, now, new}} until confirmPoints is that count), then a job of kind
  "approve" (202) that delivers, writes the approval line, deletes the pages and throws the draft away; what only the delivery
  finds (the official key, zero points) is the job's error;
- POST /api/new/rubric/publish (`can:rubric`): "לבנות שוב": a job of kind "publish" (202 {job}) that builds the assignment's grading skill package
  from the delivered rubric (tools.assignment_skill.build: into the course's Grading skills folder, assembled into SKILLS_DIR, default
  ~/.claude/skills) and answers {skill, version, installed}. The approve job calls the same function after the delivery: a failed build
  keeps the approval and is the result's `skill: {error}`. A FIRST publish writes the standard `grading_options` into the assignment's
  details; an assignment with a published skill keeps its rules (the factory's own rule). The job holds the run lock. 400 before a job when
  `canPublish` is false (no Moodle id, nothing delivered, a rubric nobody approved); 409 while a grading part runs or grading runs here, as the other jobs.
  `publish` itself refuses the same (`new_rubric_skill.grading_runs`, Ruling F1-publish-guard), so the approve job never builds mid-grading either;
"""
from __future__ import annotations

import base64
import binascii
from http import HTTPStatus
from pathlib import Path
from typing import Callable

from grading import claude_jobs
from grading import grade as grading
from moodle import paths
from rubric import build, calibration, deliver, draft, edit, importing, questions, remarks, rounds, samples, tex

from . import new_jobs, new_rubric_skill
from .new_requests import ACCEPTED, CONFLICT, OK, err, grading_here, me
from .new_rubric_state import TEX_CHECK_KEY, TEX_INSTALL_KEY

CALIBRATE_NOT_APPROVED = "כיול רק למכוון מאושר: מאשרים את המכוון לפני כיול (הכיול מתחיל ממה שאושר)"
NEXT_NEEDS_YES = ("סבב של עוד עבודות מתחיל רק אחרי כן: צריך לשלוח {\"confirm\": true}, והוא עולה ממנוי ה-Claude של מי שלוחץ "
                  f"({samples.COST})")
BUILD_NEEDS_YES = "בנייה מתחילה רק אחרי כן: צריך לשלוח {\"confirm\": true}, והיא עולה ממנוי ה-Claude של מי שלוחץ"
ROUND_NEEDS_YES = "סבב הערות מתחיל רק אחרי כן: צריך לשלוח {\"confirm\": true}, והוא עולה ממנוי ה-Claude של מי שלוחץ"
IMPORT_NEEDS_YES = "ייבוא מתחיל רק אחרי כן: צריך לשלוח {\"confirm\": true}, והוא עולה ממנוי ה-Claude של מי שלוחץ"
SAMPLES_NEEDS_YES = ("בדיקה של עבודות לדוגמה מתחילה רק אחרי כן: צריך לשלוח {\"confirm\": true}, והיא עולה ממנוי ה-Claude של מי "
                     f"שלוחץ ({samples.COST})")
CALIBRATE_NEEDS_YES = ("כיול מתחיל רק אחרי כן: צריך לשלוח {\"confirm\": true}, והוא עולה ממנוי ה-Claude של מי שלוחץ "
                       f"({calibration.COST})")
QUESTIONS_NEED_YES = ("שאלות נוספות נשאלות רק אחרי כן: צריך לשלוח {\"confirm\": true}, והן עולות ממנוי ה-Claude של מי שלוחץ "
                      f"({questions.COST})")
NEEDS_YES = "ההתקנה מתחילה רק אחרי כן: צריך לשלוח {\"yes\": true}"


def nothing_runs(a_dir: Path) -> None:
    """Raises what holds the assignment: a job of it on this computer (`new_jobs.Running`), or another computer's run (`draft.Busy`)."""
    key = new_jobs.key_of(a_dir)
    running = new_jobs.get(key)
    if running is not None and running.running:
        raise new_jobs.Running(key)
    held = draft.busy(a_dir)
    if held is not None:
        raise draft.Busy(*held)


def started(kind: str, a_dir: Path, run: Callable) -> tuple[dict, HTTPStatus]:
    """Starts `run(job)` as the assignment's job and answers 202 with its view."""
    moodle_id = (grading.read_details(a_dir) or {}).get("id")
    job = new_jobs.start(kind, new_jobs.key_of(a_dir), run, str(moodle_id) if moodle_id else None)
    return {"job": job.view()}, ACCEPTED


def role(prompt: str, inputs: list, schema: dict, **kwargs) -> dict:
    """The one role call of a build job (`claude_jobs.run_role`: a locked-down `claude -p`). Looked up at every call, so the
    test server (tests/new_ui/serve.py) and the tests put a fake Claude in its place."""
    return claude_jobs.run_role(prompt, inputs, schema, **kwargs)


def start_build(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST build {y?, confirm: true}: everything that can be refused is refused here, before a job starts (400 the request, 409
    nothing to build from, another computer's run, a job here); the job then runs `build.run` (a new build, or the resume of a
    stopped one) and goes on to the committee's first works."""
    m = build.materials(a_dir)
    works = m["ready"].get("submissions") or 0
    y = build.works_for(a_dir, works) if body.get("y") is None else body["y"]
    if isinstance(y, bool) or not isinstance(y, int) or not min(1, works) <= y <= works:
        return err(f"y הוא מספר העבודות לבנייה: מספר שלם מ-1 עד {works} (העבודות שנמשכו)")
    if body.get("confirm") is not True:
        return err(BUILD_NEEDS_YES)
    lacking = build.missing(m)
    if lacking:
        return err("\n".join(lacking), CONFLICT)
    nothing_runs(a_dir)
    by = me()

    def run(job):
        got = build.run(a_dir, y, job, by=by, role=role)
        return {**got, **_next_works(a_dir, job, by)} if works and not job.stop.is_set() else got
    return started("build", a_dir, run)


def _next_works(a_dir: Path, job, by: str) -> dict:
    """The committee's next works, as the rest of a job that changed the draft. The job says from here on that it is a run of works: the
    screen shows its progress there, and an error of it is told there (the draft is saved already)."""
    job.kind = "samples"
    return samples.run_samples(a_dir, job, by=by)


def start_next(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST next {ids?, confirm: true}: "לשלוח את ההערות ולעבור על עוד 5". Everything that can be refused is refused here."""
    ids = body.get("ids") or []
    if not isinstance(ids, list) or not all(isinstance(i, str) and i for i in ids):
        return err("ids הם רשימה של מזהי הערות פתוחות")
    if body.get("confirm") is not True:
        return err(NEXT_NEEDS_YES)
    state = draft.read_state(a_dir)
    if state is None:
        return err(samples.NO_DRAFT)
    if state.get("step") == "building":
        return err(samples.BUILDING)
    why = _not_open(a_dir, ids)
    if why:
        return err(why)
    if ids and draft.read_rubric(a_dir) is None:
        return err(importing.NO_ROUND)
    if not samples.pick(a_dir):
        return err(samples.NONE_LEFT)
    nothing_runs(a_dir)
    by = me()

    def run(job):
        got = {}
        if ids:
            n = rounds.run_round(a_dir, ids, job, by=by, role=role)["n"]
            job.step("apply", 0, 0, "מעדכנים את המכוון לפי ההערות")
            rounds.take_all(a_dir, n, by)
            got = {"round": n}
        return got if job.stop.is_set() else {**got, **_next_works(a_dir, job, by)}
    return started("samples", a_dir, run)


def _not_open(a_dir: Path, ids: list[str]) -> str:
    """Why `ids` cannot go to the committee: the ones that are not open remarks; "" when all are."""
    have = {r.get("id") for r in remarks.open_remarks(a_dir)} if ids else set()
    gone = [i for i in ids if i not in have]
    return f"ההערות האלה לא פתוחות (אולי כבר טופלו): {', '.join(gone)}" if gone else ""


def stop(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    return {"stopped": new_jobs.stop(new_jobs.key_of(a_dir))}, OK


def start_round(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST round {ids, confirm: true}: everything that can be refused is refused here, before a job starts; the job then runs
    `rounds.run_round` (it opens a draft when the rubric is approved and none is open)."""
    ids = body.get("ids")
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i for i in ids):
        return err("ids הם רשימה של מזהי הערות פתוחות")
    if body.get("confirm") is not True:
        return err(ROUND_NEEDS_YES)
    why = _not_open(a_dir, ids)
    if why:
        return err(why)
    if draft.read_state(a_dir) is None and importing.delivered_import(a_dir):
        return err(importing.REIMPORT)
    if (draft.read_state(a_dir) or {}).get("kind") == importing.KIND and draft.read_rubric(a_dir) is None:
        return err(importing.NO_ROUND)
    if draft.read_state(a_dir) is None and not (draft.notes_dir(a_dir) / paths.RUBRIC_JSON).is_file():
        return err(rounds.NO_TABLE)
    nothing_runs(a_dir)
    by = me()

    def run(job):
        return rounds.run_round(a_dir, ids, job, by=by, role=role)
    return started("round", a_dir, run)


def start_import(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST import {name, data, confirm: true, restart?}: everything that can be refused is refused here, before anything is written
    (400 the request, the file type or size; 409 a job here or another computer's run), then the file is saved and a job of kind
    "import" runs `importing.run_import` on its own thread."""
    name, data = body.get("name"), body.get("data")
    restart = body.get("restart")
    if not isinstance(name, str) or not isinstance(data, str):
        return err("חסרים שם הקובץ והקובץ עצמו (name, data)")
    if restart is not None and not isinstance(restart, bool):
        return err("restart הוא כן או לא")
    if body.get("confirm") is not True:
        return err(IMPORT_NEEDS_YES)
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        return err("הקובץ לא הגיע שלם")
    importing.check_upload(name, len(raw))
    nothing_runs(a_dir)
    by = me()
    source = importing.save_source(a_dir, name, raw, by, restart=restart is True)

    def run(job):
        return importing.run_import(a_dir, source, job, by=by, role=role)
    return started("import", a_dir, run)


def start_samples(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST samples {confirm: true, numbers?}: everything that can be refused is refused here, before a job starts; the job then
    runs `samples.run_samples` on its own thread, with this computer's own Claude (grading's claude_ask, as a grading run)."""
    numbers = body.get("numbers")
    if numbers is not None and (not isinstance(numbers, list) or not numbers
                                or not all(isinstance(n, str) and n.strip() for n in numbers)):
        return err("numbers היא רשימה של מספרי עבודות")
    if numbers is not None and len(numbers) > samples.N:
        return err(f"עבודות לדוגמה: עד {samples.N} עבודות בריצה אחת")
    if body.get("confirm") is not True:
        return err(SAMPLES_NEEDS_YES)
    if draft.read_state(a_dir) is None:
        return err(samples.NO_DRAFT)
    if numbers is not None:
        have = set(grading.submission_numbers(a_dir))
        unknown = [n for n in (grading.number_key(x) for x in numbers) if n not in have]
        if unknown:
            return err(f"אין במטלה עבודות כאלה: {', '.join(unknown[:10])}")
    elif not samples.pick(a_dir):
        return err(samples.NONE_LEFT)
    nothing_runs(a_dir)
    by = me()

    def run(job):
        return samples.run_samples(a_dir, job, by=by, numbers=numbers)
    return started("samples", a_dir, run)


def start_calibration(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST calibrate {confirm: true}: everything that can be refused is refused here, before a job starts; the job then runs
    `calibration.run_calibration` on its own thread (it opens a draft from the approved rubric when none is open)."""
    if body.get("confirm") is not True:
        return err(CALIBRATE_NEEDS_YES)
    state = draft.read_state(a_dir)
    if state is not None and state.get("step") == "building":
        return err(calibration.BUILDING)
    if calibration.imported(a_dir):
        return err(calibration.IMPORTED)
    try:
        got = calibration.eligible(a_dir)
    except grading.GradingError as e:
        raise ValueError(str(e)) from e
    if not got["ok"]:
        return err(calibration.NOT_YET.format(min=calibration.MIN_GRADED, n=got["needed"]))
    if state is None and not (draft.notes_dir(a_dir) / paths.RUBRIC_JSON).is_file():
        return err(rounds.NO_TABLE)
    if not new_rubric_skill.is_approved(a_dir):
        return err(CALIBRATE_NOT_APPROVED)
    if calibration.open_count(a_dir):
        return err(calibration.OPEN)
    nothing_runs(a_dir)
    by = me()

    def run(job):
        return calibration.run_calibration(a_dir, job, by=by, role=role)
    return started("calibrate", a_dir, run)


def start_questions(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST questions {confirm: true}: the next questions of Claude on the open draft (`questions.more`)."""
    if body.get("confirm") is not True:
        return err(QUESTIONS_NEED_YES)
    why = questions.refuse(a_dir)
    if why:
        return err(why)
    nothing_runs(a_dir)
    by = me()

    def run(job):
        return questions.more(a_dir, job, by=by, role=role)
    return started("questions", a_dir, run)


def start_approve(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    confirm = body.get("confirmPoints")
    if confirm is not None and (isinstance(confirm, bool) or not isinstance(confirm, int)):
        return err("מספר העבודות לאישור לא תקין")
    nothing_runs(a_dir)                                        # refused up front like every job route
    here = grading_here(body.get("course"), body.get("assignment"))
    check = edit.precheck(a_dir, grading_now=here)           # NotDelivered when the PDF is of an older table, or still syncing
    if check is not None:
        if check.blocking:
            return err(check.blocking, CONFLICT)
        if check.changes_points and confirm != check.graded:
            told = deliver.PointsChange(check.graded, check.points_now, check.points_new)
            return err(str(told), CONFLICT, pointsChange={"count": told.count, "now": told.now, "new": told.new})
    by = me()

    def run(job):
        job.step("publishing", 0, 0, "מוסרים את המכוון לתיקיית פדגוגי…")
        return edit.approve(a_dir, by, confirm_points=confirm, grading_now=here, publish=lambda d, b: new_rubric_skill.publish(d, b))
    return started("approve", a_dir, run)


def rebuild_skill(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """POST publish: "לבנות שוב". Refused before a job starts when nothing can be built, and (409, as a delivery is) while a grading part
    runs or grading runs here: a first publish writes the standard grading options into the details, which the works graded after it
    would follow."""
    why = new_rubric_skill.can_publish(a_dir)
    if why:
        return err(why)
    grading_now = new_rubric_skill.grading_runs(a_dir)      # publish() refuses it too, for every caller; here it is a 409 before a job starts
    if grading_now:
        return err(f"{grading_now}: מחכים שתסתיים לפני שבונים את הסקיל", CONFLICT)
    nothing_runs(a_dir)
    by = me()

    def run(job):
        job.step("publishing", 0, 0, "בונים את סקיל הבדיקה…")
        return new_rubric_skill.publish(a_dir, by)
    return started("publish", a_dir, run)


def _tex_job(kind: str, key: str, other: str, fn) -> tuple[dict, HTTPStatus]:
    """Starts a computer-wide MiKTeX job; not while the other one (install / check) runs, and not twice."""
    running = new_jobs.get(other)
    if running is not None and running.running:
        raise new_jobs.Running(other)
    job = new_jobs.start(kind, key, fn)
    return {kind.removeprefix("tex-"): job.view()}, ACCEPTED


def check_tex() -> tuple[dict, HTTPStatus]:
    """POST /api/new/tex/check: a real build of a tiny rubric."""
    return _tex_job("tex-check", TEX_CHECK_KEY, TEX_INSTALL_KEY, lambda job: tex.check())


def install_tex(body: dict) -> tuple[dict, HTTPStatus]:
    """POST /api/new/tex/install {"yes": true}."""
    if body.get("yes") is not True:
        return err(NEEDS_YES)
    return _tex_job("tex-install", TEX_INSTALL_KEY, TEX_CHECK_KEY, lambda job: tex.install(job))
