"""/api/new/: the endpoints of the new interface, next to the existing ones (nothing here changes them).

`get` and `post` take what the server already has (the data root, the path, the query or body) and return
(answer, status). Errors are {"error": <Hebrew text>}. Who may call an address: dashboard/permissions.py, before it comes here.

| address                                   | what                                                        | where               |
|-------------------------------------------|-------------------------------------------------------------|---------------------|
| /api/new/reviewed                         | which works each person went over (moodle/reviewed.py)       | here                |
| /api/new/reviewed-sections                | which sections of a work I went over (the same file)        | here                |
| /api/new/regrade                          | grading some works again                                    | here                |
| /api/new/course-settings                  | the course's settings (moodle/course_settings.py)           | here                |
| /api/new/course-settings/understand       | "Claude, מה הבנת?" about the course's free text             | new_understand.py   |
| /api/new/details                          | the questions, rules and points of an assignment            | new_details.py      |
| /api/new/material                         | the exercise sheet and the official solution                | new_material.py     |
| /api/new/moodle-count                     | how many works Moodle has, and the script that counts them  | new_moodle_count.py |
| /api/new/marked, /api/new/marked-page     | a graded work as the student gets it (the page: a picture)  | new_marked.py       |
| /api/new/rubric*, /api/new/tex*           | building a rubric in the site                               | new_rubric.py       |
"""
from __future__ import annotations

from http import HTTPStatus
from pathlib import Path

from grading import grade as grading
from moodle import claims, course_settings, grades, reviewed

from . import actions, folder_view, new_details, new_marked, new_material, new_moodle_count, new_rubric, new_rubric_skill, new_understand
from .new_requests import (ACCEPTED, BAD, CONFLICT, NO_ASSIGNMENT_HERE, NOT_FOUND, NOT_HERE, OK, UNPROCESSABLE, assignment_dir,
                           course_dir_of, err, grading_here, me)

MAX_NUMBERS = 5000
MAX_SECTIONS = 200


def _reviewed_view(a_dir: Path, who: str) -> dict:
    """sections: only of the works I did not finish (in a finished one every section counts as gone over)."""
    mine = reviewed.mine(a_dir, who)
    return {"all": reviewed.read_all(a_dir), "mine": sorted(mine),
            "sections": {n: labels for n, labels in reviewed.my_sections(a_dir, who).items() if n not in mine}}


def _review_sections(root: Path, body: dict) -> tuple[dict, HTTPStatus]:
    labels, seen = body.get("sections"), body.get("seen")
    if not isinstance(labels, list) or not 1 <= len(labels) <= MAX_SECTIONS or not all(isinstance(x, str) and x.strip() and len(x) <= 80 for x in labels):
        return err("רשימת הסעיפים לא תקינה")
    if not isinstance(seen, bool):
        return err("חסר אם הסעיפים נבדקו")
    a_dir = assignment_dir(root, body.get("course"), body.get("assignment"))
    who = me()
    reviewed.set_sections(a_dir, who, body.get("number"), labels, seen)
    return _reviewed_view(a_dir, who), OK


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
    a_dir = assignment_dir(root, body.get("course"), body.get("assignment"))
    raw = body.get("ids")
    if not isinstance(raw, list) or not raw or len(raw) > MAX_NUMBERS or not all(isinstance(i, str) and i.isdigit() for i in raw):
        return err("רשימת העבודות לא תקינה")
    ids = list(dict.fromkeys(grading.number_key(i) for i in raw))
    known = set(grading.submission_numbers(a_dir))
    missing = [i for i in ids if i not in known]
    if missing:
        return err(f"עבודה לא נמצאה: {', '.join(missing)}", NOT_FOUND)
    rows = grading.read_grades(a_dir)
    approved = [i for i in ids if grading.is_approved(rows.get(i))]
    if approved:
        return err(f"עבודה שאושרה לא נבדקת שוב: {', '.join(approved)}")
    options = _grade_options(body)
    queue = set(grading.review_queue(a_dir))
    others = set(ids) <= queue
    if not others:
        mine = me()
        held = {grading.number_key(n): h["who"] for n, h in claims.read_all(a_dir).items()}
        theirs = [f"{i} אצל {held[i]}" for i in ids if i in held and held[i] != mine]
        if theirs:
            return err("עבודות שבודק אחר לקח לא נבדקות שוב כאן: " + ", ".join(theirs), CONFLICT)
    try:
        job = actions.start_grading(root, body["course"], body["assignment"], ids, others=others, whole=True, **options)
    except grading.NoApiKey as e:
        return {"error": str(e), "noKey": True}, BAD
    except grading.NoRubric as e:
        return {"error": str(e), "noRubric": True}, UNPROCESSABLE
    except RuntimeError as e:  # a run is going
        return err(str(e), CONFLICT)
    return job, ACCEPTED


def _details(root: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """Questions, rules, max grade and points of one assignment (new_details.save, its guards in order: a run here
    first). The answer is the new view with `course` and `assignment` exactly as the request gave them."""
    course, assignment = body.get("course"), body.get("assignment")
    a_dir = assignment_dir(root, course, assignment)
    saved = new_details.save(a_dir, body, me(), grading_here(course, assignment))
    return {"course": course, "assignment": assignment, **saved}, OK


def _material(root: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """The exercise sheet or the official solution of one assignment (new_material.save); the answer is the new view."""
    course, assignment = body.get("course"), body.get("assignment")
    a_dir = assignment_dir(root, course, assignment)
    return new_material.save(a_dir, body, grading_here(course, assignment)), OK


def _understand(root: Path, body: dict) -> tuple[dict, HTTPStatus]:
    """"Claude, מה הבנת?" (dashboard/new_understand.py): the course's free text, line by line, as this computer's Claude
    reads it. Only `course` and `text` (1 to MAX_TEXT characters after strip); nothing is read from the course and
    nothing is written. Claude not installed, not signed in or failing: 422 with its Hebrew message."""
    if "assignment" in body:
        return err(NO_ASSIGNMENT_HERE)
    course_dir_of(root, body.get("course"))   # a course the site shows, the one the gate checked
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        return err(new_understand.EMPTY)
    if len(text.strip()) > new_understand.MAX_TEXT:
        return err(new_understand.too_long(text.strip()))
    try:
        return {"items": new_understand.understand(text.strip())}, OK
    except RuntimeError as e:
        return err(str(e), UNPROCESSABLE)


def get(root: Path, path: str, query: dict) -> tuple[dict, HTTPStatus]:
    """query: {name: [values]} as parse_qs gives it."""
    if new_rubric.handles(path):
        return new_rubric.get(root, path, query)
    first = lambda k: (query.get(k) or [""])[0]
    try:
        if path == "/api/new/reviewed":
            a_dir = assignment_dir(root, first("course"), first("assignment"))
            return _reviewed_view(a_dir, me()), OK
        if path == "/api/new/regrade":
            return {"queue": grading.review_queue(assignment_dir(root, first("course"), first("assignment")))}, OK
        if path == "/api/new/course-settings":
            if "assignment" in query:
                return err(NO_ASSIGNMENT_HERE)
            course_dir = course_dir_of(root, first("course"))
            return {**course_settings.read(course_dir), "ownPolicy": _own_policy(course_dir)}, OK
        if path == "/api/new/details":
            a_dir = assignment_dir(root, first("course"), first("assignment"))
            return {"course": first("course"), "assignment": first("assignment"), **new_details.view(a_dir)}, OK
        if path == "/api/new/material":
            a_dir = assignment_dir(root, first("course"), first("assignment"))
            return new_material.view(a_dir), OK
        if path == "/api/new/marked":   # its pages, /api/new/marked-page, are pictures: web_server sends them
            return new_marked.info(root, first("course"), first("assignment"), first("number"), ahead=first("ahead") == "1"), OK
    except FileNotFoundError as e:
        return err(str(e), NOT_FOUND)
    except ValueError as e:
        return err(str(e))
    return err(NOT_HERE, NOT_FOUND)


def post(root: Path, path: str, body: dict) -> tuple[dict, HTTPStatus]:
    if not isinstance(body, dict):
        return err("גוף הבקשה לא תקין")
    if new_rubric.handles(path):
        return new_rubric.post(root, path, body)
    try:
        if path == "/api/new/reviewed":
            numbers, seen = body.get("numbers"), body.get("seen")
            if not isinstance(numbers, list) or len(numbers) > MAX_NUMBERS or not all(isinstance(n, str) for n in numbers):
                return err("רשימת העבודות לא תקינה")
            if not isinstance(seen, bool):
                return err("חסר אם העבודות נבדקו")
            a_dir = assignment_dir(root, body.get("course"), body.get("assignment"))
            who = me()
            reviewed.set_seen(a_dir, who, numbers, seen)
            return _reviewed_view(a_dir, who), OK
        if path == "/api/new/reviewed-sections":
            return _review_sections(root, body)
        if path == "/api/new/regrade":
            return _regrade(root, body)
        if path == "/api/new/course-settings":
            if "assignment" in body:
                return err(NO_ASSIGNMENT_HERE)
            course_dir = course_dir_of(root, body.get("course"))
            saved = course_settings.save(course_dir, me(), body.get("settings"))
            return {**saved, "skillsBehind": new_rubric_skill.skills_behind(course_dir)}, OK   # the grading skills that do not have these settings yet
        if path == "/api/new/details":
            return _details(root, body)
        if path == "/api/new/course-settings/understand":
            return _understand(root, body)
        if path == "/api/new/material":
            return _material(root, body)
        if path == "/api/new/moodle-count":
            return new_moodle_count.post(root, body)
    except new_details.Refused as e:
        return {"error": e.text, **e.extra}, e.status
    except new_material.Refused as e:
        return {"error": e.text}, e.status
    except FileNotFoundError as e:
        return err(str(e), NOT_FOUND)
    except ValueError as e:
        return err(str(e))
    except OSError as e:
        return err(f"השמירה נכשלה: {e}", HTTPStatus.CONFLICT)
    return err(NOT_HERE, NOT_FOUND)
