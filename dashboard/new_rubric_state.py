"""What the rubric screen reads (GET /api/new/rubric and /api/new/tex): nothing here writes or starts anything.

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
- `skill`: new_rubric_skill.skill_state: {"names": the published packages of the assignment, "published": there is one, "behind": {name: [what changed
  since it was built]} (tools.assignment_skill.stale: hashes the few files of the assignment's folder, so it is computed only when a
  package exists), "approved", "canPublish": a Moodle id, a delivered Rubric.md and an APPROVED rubric, "error"?: why the packages cannot be read}.
- `guidance`: new_guidance.view: {text, level, by, at, max}, what the team wrote about this assignment.
- `calibration`: calibration.view: {graded, needed, ok, cost, imported, open, last, uncounted} (rubric/calibration.py): how many works of the CURRENT rubric were graded,
  how many more until the round may run (50, or all of them), the cost line, whether the delivered rubric is an import (no calibration)
  the last round saved in the draft, and how many works graded with no fingerprint do not count (graded before the site delivered the
  rubric); `error` when the grading material cannot be read now. Memoised on the notes folder's listing, so
  a poll reads no note it has read.
"""
from __future__ import annotations

import time
from pathlib import Path

from grading import grade as grading
from rubric import calibration, dilemmas, draft, edit, importing, materials, remarks, rounds, samples, stale, tex, work

from . import actions, new_guidance, new_jobs, usage
from .new_rubric_skill import skill_state

TEX_INSTALL_KEY, TEX_CHECK_KEY = "tex/install", "tex/check"      # computer-wide jobs: no assignment's key, not the `job` of a state


def draft_view(a_dir: Path) -> dict | None:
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


def remarks_view(a_dir: Path) -> dict:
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


def state(root: Path, a_dir: Path) -> dict:
    moodle_id = (grading.read_details(a_dir) or {}).get("id")
    moodle_id = str(moodle_id) if moodle_id else None
    file = actions.rubric_file_state(a_dir, root)
    approved = draft.approved_after_delivery(a_dir)
    if approved is not None:
        file["approved"] = approved
    job = new_jobs.get(new_jobs.key_of(a_dir))
    out = {"moodleId": moodle_id, "materials": materials.materials(a_dir), "file": file, "draft": draft_view(a_dir),
           "lock": _lock_view(a_dir), "job": job.view() if job else None, "work": _work_view(moodle_id), "tex": tex_view(),
           "dilemmas": _dilemmas_view(a_dir), "remarks": remarks_view(a_dir), "rounds": [], "samples": _samples_view(a_dir),
           "calibration": _calibration_view(a_dir), "guidance": new_guidance.view(a_dir),
           "imported": importing.delivered_import(a_dir)}      # the delivered rubric came from an import: no table to reopen, no round
    out["skill"] = skill_state(a_dir, scan=not (job is not None and job.running))
    try:
        out["rounds"] = rounds.read_all(a_dir)
    except ValueError as e:
        out["roundsError"] = str(e)
    return out


def state_again(root: Path, a_dir: Path, tries: int = 5) -> dict:
    """`state`, again after a moment when Windows refuses a file that a job is replacing right now (the build writes the details
    through a temp file): the screen polls every few seconds, and a poll that hit that instant must not fail."""
    for attempt in range(tries):
        try:
            return state(root, a_dir)
        except PermissionError:
            if attempt + 1 == tries:
                raise
            time.sleep(0.05)


def stale_view(root: Path, a_dir: Path, model: str = "") -> dict:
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
