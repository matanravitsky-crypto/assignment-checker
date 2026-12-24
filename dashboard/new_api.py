"""/api/new/: the endpoints of the new interface, next to the existing ones (nothing here changes them).

`get` and `post` take what the server already has (the data root, the path, the query or body) and return
(answer, status). Errors are {"error": <Hebrew text>}.
"""
from __future__ import annotations

import os
from http import HTTPStatus
from pathlib import Path

from grading import grade as grading
from moodle import claims, course_settings, grades, paths, reviewed

from . import actions, folder_view, new_details, new_material, new_understand

OK, BAD, NOT_FOUND = HTTPStatus.OK, HTTPStatus.BAD_REQUEST, HTTPStatus.NOT_FOUND
ACCEPTED, CONFLICT, UNPROCESSABLE = HTTPStatus.ACCEPTED, HTTPStatus.CONFLICT, HTTPStatus.UNPROCESSABLE_ENTITY
MAX_NUMBERS = 5000
# The course settings belong to a course, never to an assignment. The gate (permissions.course_of) takes the course of
# course + "/" + assignment after "..", so an `assignment` that climbs ("../<another course>") would be gated as one
# course while these act on `course`, another one. A request for them that carries `assignment` at all is refused.
NO_ASSIGNMENT_HERE = "להגדרות הקורס לא שולחים מטלה, רק קורס"


def _err(text: str, status=BAD):
    return {"error": text}, status


def _reviewed_view(a_dir: Path, who: str) -> dict:
    return {"all": reviewed.read_all(a_dir), "mine": sorted(reviewed.mine(a_dir, who))}


def _plain_name(name) -> bool:
    """One folder's name: no separator, no "..", no drive or stream (":"), not hidden. Checked before any path is
    built from it."""
    return (isinstance(name, str) and bool(name) and not any(c in name for c in "/\\:\0") and ".." not in name
            and not name.startswith("."))


def _course_parts(course) -> tuple[str, str, str] | None:
    """(year, semester, name) of a course id spelled exactly as /api/state gives it (courseFolder, paths.course_id):
    "2026-2027/A/Linear Algebra". Three plain names (_plain_name) joined by single "/": no "..", no "\\", no leading,
    trailing or doubled "/", no drive. The year is YYYY-YYYY in ASCII digits, the semester one of paths.SEMESTERS (in
    its case), and the course not Statistics or Access (paths.NOT_COURSES) in any case of its name. Else None."""
    parts = course.split("/") if isinstance(course, str) else []
    if len(parts) != 3 or not all(_plain_name(p) for p in parts):
        return None
    year, semester, name = parts
    if not (year.isascii() and paths.YEAR_FOLDER.fullmatch(year)) or semester not in paths.SEMESTERS:
        return None
    if name.casefold() in {n.casefold() for n in paths.NOT_COURSES}:
        return None
    return year, semester, name


def _course_dir(root: Path, course) -> Path:
    """The course FOLDER of one semester, `<year>/<semester>/<course>` under the data root, named by its id (_course_parts)
    and one the site shows as a course (folder_view.courses and is_course: not hidden, a known course or one with an
    assignment). The folder on disk must carry exactly these names (a case or a trailing dot that Windows or macOS
    would still open is refused), so the course the gate checks (permissions.course_of: paths.course_name of this same
    string) is the one read or written here. Anything else is FileNotFoundError before anything is written.
    Each name is looked up in its parent's listing, which gives the names as stored on every OS: resolve() gives back
    the stored case on Windows only (macOS keeps the case as typed, and its disks are case-insensitive). resolve() is
    still checked, so a link out of the data folder is refused."""
    parts = _course_parts(course)
    if parts is None:
        raise FileNotFoundError("הקורס לא נמצא בתיקייה")
    d = Path(root).joinpath(*parts)
    try:
        listed, here = True, Path(root)
        for name in parts:  # one listing per level: year in the root, semester in the year, course in the semester
            listed = listed and name in os.listdir(here)
            here = here / name
        real = d.resolve()
        ok = (listed and d.is_dir() and real.parts[-3:] == parts and real.parent.parent.parent == Path(root).resolve()
              and folder_view.is_course(d))
    except OSError:
        ok = False
    if not ok:
        raise FileNotFoundError(f"הקורס {course} לא נמצא בתיקייה")
    return d


def _own_policy(course_dir: Path) -> list[dict]:
    """The course's assignments whose Assignment details.json has a truthy `moodle_grade`: the condition on which
    grades.to_moodle leaves an assignment out of the course's Moodle setting (fixed, table, share). Each one is
    {"folder", "slot" (its number in "Assignment N", or None), "title" (its Hebrew title, else "הגשה N", else the folder)}.
    The details are read as grades.details reads them, so a missing or broken file counts as no policy; nothing raises."""
    try:
        items = folder_view.assignments(course_dir)
    except OSError:
        return []
    out = []
    for a in items:
        try:
            d = grades.details(a.dir)
            if not d.get("moodle_grade"):
                continue
            n = folder_view.slot(a.dir.name)
            title = d.get("title") if isinstance(d.get("title"), str) and d.get("title").strip() else None
            out.append({"folder": a.dir.name, "slot": n,
                        "title": title or (folder_view.slot_title(n) if n is not None else a.dir.name)})
        except (OSError, ValueError, TypeError, AttributeError):
            continue
    return out


def _assignment(root: Path, course, assignment) -> Path:
    """An assignment FOLDER directly in a course folder (_course_dir), one with its Assignment details.json as
    folder_view.assignments lists them; anything else (a path, "..", "Course settings", "Who reviewed what", a file)
    is FileNotFoundError before anything is written."""
    if not isinstance(course, str) or not isinstance(assignment, str) or not course or not assignment:
        raise ValueError("חסרים קורס ומטלה")
    course_dir = _course_dir(root, course)
    missing = FileNotFoundError(f"המטלה {course} / {assignment} לא נמצאה בתיקייה")
    if not _plain_name(assignment):
        raise missing
    d = course_dir / assignment
    try:
        ok = d.is_dir() and d.resolve().parent == course_dir.resolve() and (d / paths.INFO).exists()
    except OSError:
        ok = False
    if not ok:
        raise missing
    return actions.find_assignment(root, course, assignment).dir


def _grade_options(body: dict) -> dict:
    """model, parallel, instructions and sendSolution of a grading request, as the keyword arguments of
    actions.start_grading. ONE copy for this module's routes, the same rules as the copy in web_server.py's /api/grade
    (which stays as it is): a model name starts with "claude-"; parallel is 1 to 20 (clamped, the default when it is
    missing or not a number); instructions are cut at 5000 characters; the solution is sent unless sendSolution is false.
    A model that is not one raises ValueError (400)."""
    model = body.get("model") or grading.default_model()
    if not (isinstance(model, str) and model.startswith("claude-")):
        raise ValueError("מודל לא מוכר")
    try:
        parallel = max(1, min(int(body.get("parallel") or grading.DEFAULT_PARALLEL), 20))
    except (TypeError, ValueError):
        parallel = grading.DEFAULT_PARALLEL
    return {"model": model, "parallel": parallel, "instructions": str(body.get("instructions") or "")[:5000],
            "send_solution": body.get("sendSolution", True) is not False}


def _regrade(root: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """A new check of some works of one assignment, from `ids`. Approved works are refused (they are the TA's decision);
    a work another grader holds is refused too, unless every id is in the manual queue (grading.review_queue), which is
    graded again with `others` (they stay registered to their holders). Numbers are compared as grading.number_key
    spells them ("2" is "0002")."""
    a_dir = _assignment(root, body.get("course"), body.get("assignment"))
    raw = body.get("ids")
    if not isinstance(raw, list) or not raw or len(raw) > MAX_NUMBERS or not all(isinstance(i, str) and i.isdigit() for i in raw):
        return _err("רשימת העבודות לא תקינה")
    ids = list(dict.fromkeys(grading.number_key(i) for i in raw))
    known = set(grading.submission_numbers(a_dir))
    missing = [i for i in ids if i not in known]
    if missing:
        return _err(f"עבודה לא נמצאה: {', '.join(missing)}", NOT_FOUND)
    rows = grading.read_grades(a_dir)
    approved = [i for i in ids if grading.is_approved(rows.get(i))]
    if approved:
        return _err(f"עבודה שאושרה לא נבדקת שוב: {', '.join(approved)}")
    options = _grade_options(body)
    queue = set(grading.review_queue(a_dir))
    others = set(ids) <= queue
    if not others:
        me = actions.me()["name"]
        held = {grading.number_key(n): h["who"] for n, h in claims.read_all(a_dir).items()}
        theirs = [f"{i} אצל {held[i]}" for i in ids if i in held and held[i] != me]
        if theirs:
            return _err("עבודות שבודק אחר לקח לא נבדקות שוב כאן: " + ", ".join(theirs), CONFLICT)
    try:
        job = actions.start_grading(root, body["course"], body["assignment"], ids, others=others, **options)
    except grading.NoApiKey as e:
        return {"error": str(e), "noKey": True}, BAD
    except grading.NoRubric as e:
        return {"error": str(e), "noRubric": True}, UNPROCESSABLE
    except RuntimeError as e:  # a run is going
        return _err(str(e), CONFLICT)
    return job, ACCEPTED


def _grading_here(course: str, assignment: str) -> bool:
    """A grading run of this assignment is going on this computer now (actions.grade_status), named as the run was
    started and as /api/state compares it (course id and assignment folder)."""
    st = actions.grade_status()
    return bool(st.get("running")) and st.get("course") == course and st.get("assignment") == assignment


def _details(root: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """Questions, rules, max grade and points of one assignment (new_details.save, its guards in order: a run here
    first). The answer is the new view with `course` and `assignment` exactly as the request gave them."""
    course, assignment = body.get("course"), body.get("assignment")
    a_dir = _assignment(root, course, assignment)
    saved = new_details.save(a_dir, body, actions.me()["name"], _grading_here(course, assignment))
    return {"course": course, "assignment": assignment, **saved}, OK


def _material(root: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """The exercise sheet or the official solution of one assignment (new_material.save); the answer is the new view."""
    course, assignment = body.get("course"), body.get("assignment")
    a_dir = _assignment(root, course, assignment)
    return new_material.save(a_dir, body, _grading_here(course, assignment)), OK


def _understand(root: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """"Claude, מה הבנת?" (dashboard/new_understand.py): the course's free text, line by line, as this computer's Claude
    reads it. Only `course` and `text` (1 to MAX_TEXT characters after strip); nothing is read from the course and
    nothing is written. Claude not installed, not signed in or failing: 422 with its Hebrew message."""
    if "assignment" in body:
        return _err(NO_ASSIGNMENT_HERE)
    _course_dir(root, body.get("course"))   # a course the site shows, the one the gate checked
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        return _err(new_understand.EMPTY)
    if len(text.strip()) > new_understand.MAX_TEXT:
        return _err(new_understand.too_long(text.strip()))
    try:
        return {"items": new_understand.understand(text.strip())}, OK
    except RuntimeError as e:
        return _err(str(e), UNPROCESSABLE)


def get(root: Path, path: str, query: dict) -> tuple[dict, HTTPStatus]:
    """query: {name: [values]} as parse_qs gives it."""
    from . import new_rubric         # the rubric engine's addresses (/api/new/rubric*, /api/new/tex*); new_rubric reads _assignment from here
    if new_rubric.handles(path):
        return new_rubric.get(root, path, query)
    first = lambda k: (query.get(k) or [""])[0]
    try:
        if path == "/api/new/reviewed":
            a_dir = _assignment(root, first("course"), first("assignment"))
            return _reviewed_view(a_dir, actions.me()["name"]), OK
        if path == "/api/new/regrade":
            return {"queue": grading.review_queue(_assignment(root, first("course"), first("assignment")))}, OK
        if path == "/api/new/course-settings":
            if "assignment" in query:
                return _err(NO_ASSIGNMENT_HERE)
            course_dir = _course_dir(root, first("course"))
            return {**course_settings.read(course_dir), "ownPolicy": _own_policy(course_dir)}, OK
        if path == "/api/new/details":
            a_dir = _assignment(root, first("course"), first("assignment"))
            return {"course": first("course"), "assignment": first("assignment"), **new_details.view(a_dir)}, OK
        if path == "/api/new/material":
            a_dir = _assignment(root, first("course"), first("assignment"))
            return new_material.view(a_dir), OK
    except FileNotFoundError as e:
        return _err(str(e), NOT_FOUND)
    except ValueError as e:
        return _err(str(e))
    return _err("הכתובת לא נמצאה", NOT_FOUND)


def post(root: Path, path: str, body: dict) -> tuple[dict, HTTPStatus]:
    from . import new_rubric
    if not isinstance(body, dict):
        return _err("גוף הבקשה לא תקין")
    if new_rubric.handles(path):
        return new_rubric.post(root, path, body)
    try:
        if path == "/api/new/reviewed":
            numbers, seen = body.get("numbers"), body.get("seen")
            if not isinstance(numbers, list) or len(numbers) > MAX_NUMBERS or not all(isinstance(n, str) for n in numbers):
                return _err("רשימת העבודות לא תקינה")
            if not isinstance(seen, bool):
                return _err("חסר אם העבודות נבדקו")
            a_dir = _assignment(root, body.get("course"), body.get("assignment"))
            who = actions.me()["name"]
            reviewed.set_seen(a_dir, who, numbers, seen)
            return _reviewed_view(a_dir, who), OK
        if path == "/api/new/regrade":
            return _regrade(root, body)
        if path == "/api/new/course-settings":
            if "assignment" in body:
                return _err(NO_ASSIGNMENT_HERE)
            course_dir = _course_dir(root, body.get("course"))
            from . import new_rubric
            saved = course_settings.save(course_dir, actions.me()["name"], body.get("settings"))
            return {**saved, "skillsBehind": new_rubric.skills_behind(course_dir)}, OK   # the grading skills that do not have these settings yet
        if path == "/api/new/details":
            return _details(root, body)
        if path == "/api/new/course-settings/understand":
            return _understand(root, body)
        if path == "/api/new/material":
            return _material(root, body)
    except new_details.Refused as e:
        return {"error": e.text, **e.extra}, e.status
    except new_material.Refused as e:
        return {"error": e.text}, e.status
    except FileNotFoundError as e:
        return _err(str(e), NOT_FOUND)
    except ValueError as e:
        return _err(str(e))
    except OSError as e:
        return _err(f"השמירה נכשלה: {e}", HTTPStatus.CONFLICT)
    return _err("הכתובת לא נמצאה", NOT_FOUND)
