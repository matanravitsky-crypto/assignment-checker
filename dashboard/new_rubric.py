"""/api/new/rubric* and /api/new/tex*: building a rubric in the site (the rubric screen, `#rubric`). This file only knows who answers what.

`new_api.get/post` hand every path of these two prefixes (`handles`) to `get` and `post` here, with the same arguments and the same
answers: (body, status), errors as {"error": <Hebrew text>}. The engine itself is the part rubric/; what the site needs around it:

- new_rubric_state.py   what the screen reads (GET): the materials, the draft, the job, the remarks...;
- new_rubric_draft.py   what is answered at once: the table, the dilemmas, the remarks, the steps, learned rules;
- new_rubric_jobs.py    what runs in the background: a build, more questions, a round, an import, sample works, a calibration, the approval;
- new_rubric_skill.py   the grading skill built from the approved rubric;
- new_guidance.py       what the team wrote about the assignment in its own words, for the rubric, the grading and the skill;
- new_rubric_errors.py  the engine's exceptions as answers;
- new_requests.py       which course and assignment a request names (`assignment_dir`, the one check of every route of the new interface).

A new address: a function (a_dir, body) in one of these, a line in GET or POST here, and both tables of dashboard/permissions.py.
"""
from __future__ import annotations

from http import HTTPStatus
from pathlib import Path

from rubric import learned, samples

from . import new_guidance
from . import new_rubric_draft as on_draft
from . import new_rubric_jobs as jobs
from . import new_rubric_state as reads
from .new_requests import CONFLICT, NOT_FOUND, NOT_HERE, OK, assignment_dir, err
from .new_rubric_errors import error_of

RUBRIC, TEX = "/api/new/rubric", "/api/new/tex"
LEARNED = "/api/new/rubric/learned"              # a COURSE's address: `course` and never `assignment`

# address -> what answers it, for one assignment: GET (root, a_dir, model) gives the body, POST (a_dir, body) gives (body, status)
GET = {
    "/api/new/rubric": lambda root, a_dir, model: reads.state_again(root, a_dir),
    "/api/new/rubric/table": lambda root, a_dir, model: on_draft.table(root, a_dir),
    "/api/new/rubric/dilemmas": lambda root, a_dir, model: on_draft.dilemma_list(a_dir),
    "/api/new/rubric/samples": lambda root, a_dir, model: samples.view(a_dir),
    "/api/new/rubric/stale": lambda root, a_dir, model: reads.stale_view(root, a_dir, model),
}
POST = {
    "/api/new/rubric/table": on_draft.save_table,
    "/api/new/rubric/render": on_draft.render_again,
    "/api/new/rubric/open": on_draft.open_draft,
    "/api/new/rubric/step": on_draft.move_step,
    "/api/new/rubric/discard": on_draft.discard,
    "/api/new/rubric/dilemmas": on_draft.dilemma_act,
    "/api/new/rubric/remark": on_draft.remark,
    "/api/new/rubric/remark-remove": on_draft.remark_remove,
    "/api/new/rubric/note-why": on_draft.note_why,
    "/api/new/rubric/guidance": new_guidance.save,
    "/api/new/rubric/patches": on_draft.accept_patches,
    "/api/new/rubric/import-text": on_draft.import_text,
    "/api/new/rubric/build": jobs.start_build,
    "/api/new/rubric/stop": jobs.stop,
    "/api/new/rubric/round": jobs.start_round,
    "/api/new/rubric/next": jobs.start_next,
    "/api/new/rubric/import": jobs.start_import,
    "/api/new/rubric/questions": jobs.start_questions,
    "/api/new/rubric/samples": jobs.start_samples,
    "/api/new/rubric/calibrate": jobs.start_calibration,
    "/api/new/rubric/approve": jobs.start_approve,
    "/api/new/rubric/publish": jobs.rebuild_skill,
}


def handles(path: str) -> bool:
    """The paths that are answered here: the two addresses and what is under them."""
    return any(path == p or path.startswith(p + "/") for p in (RUBRIC, TEX))


def _named_assignment_exists(root: Path, course, assignment) -> None:
    """The tex addresses are about this computer, not a course, but a request that names a course or an assignment must name
    one the site shows (the gate has already checked the person's right to it)."""
    if course or assignment:
        assignment_dir(root, course or "", assignment or "")


def _told(e: Exception) -> tuple[dict, HTTPStatus]:
    """The answer to an exception of the engine; any other one goes on to the server."""
    answer = error_of(e)
    if answer is None:
        raise e
    return answer


def get(root: Path, path: str, query: dict) -> tuple[dict, HTTPStatus]:
    first = lambda k: (query.get(k) or [""])[0]
    try:
        if path == "/api/new/tex":
            _named_assignment_exists(root, first("course"), first("assignment"))
            return reads.tex_view(), OK
        if path == LEARNED:
            return on_draft.learned_get(root, query), OK
        if path in GET:
            return GET[path](root, assignment_dir(root, first("course"), first("assignment")), first("model")), OK
    except Exception as e:
        return _told(e)
    return err(NOT_HERE, NOT_FOUND)


def post(root: Path, path: str, body: dict) -> tuple[dict, HTTPStatus]:
    try:
        if path in ("/api/new/tex/check", "/api/new/tex/install"):
            _named_assignment_exists(root, body.get("course"), body.get("assignment"))
            return jobs.check_tex() if path == "/api/new/tex/check" else jobs.install_tex(body)
        if path == LEARNED:
            try:
                return on_draft.learned_post(root, body), OK
            except learned.NotTaken as e:
                return err(str(e), CONFLICT)
        if path in POST:
            return POST[path](assignment_dir(root, body.get("course"), body.get("assignment")), body)
    except Exception as e:
        return _told(e)
    return err(NOT_HERE, NOT_FOUND)
