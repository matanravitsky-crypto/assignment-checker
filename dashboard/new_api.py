"""/api/new/: the endpoints of the new interface, next to the existing ones (nothing here changes them).

`get` and `post` take what the server already has (the data root, the path, the query or body) and return
(answer, status). Errors are {"error": <Hebrew text>}.
"""
from __future__ import annotations

from http import HTTPStatus
from pathlib import Path

from moodle import course_settings, grades, reviewed

from . import actions, folder_view

OK, BAD, NOT_FOUND = HTTPStatus.OK, HTTPStatus.BAD_REQUEST, HTTPStatus.NOT_FOUND
MAX_NUMBERS = 5000


def _err(text: str, status=BAD):
    return {"error": text}, status


def _reviewed_view(a_dir: Path, who: str) -> dict:
    return {"all": reviewed.read_all(a_dir), "mine": sorted(reviewed.mine(a_dir, who))}


def _course_dir(root: Path, course) -> Path:
    """The course FOLDER directly under the data root; anything else is FileNotFoundError, before a path is built."""
    if not isinstance(course, str) or not course or "/" in course or "\\" in course or ".." in course:
        raise FileNotFoundError("הקורס לא נמצא בתיקייה")
    d = root / course
    if not d.is_dir() or d.resolve().parent != Path(root).resolve():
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
    if not isinstance(course, str) or not isinstance(assignment, str) or not course or not assignment:
        raise ValueError("חסרים קורס ומטלה")
    return actions.find_assignment(root, course, assignment).dir


def get(root: Path, path: str, query: dict) -> tuple[dict, HTTPStatus]:
    """query: {name: [values]} as parse_qs gives it."""
    first = lambda k: (query.get(k) or [""])[0]
    try:
        if path == "/api/new/reviewed":
            a_dir = _assignment(root, first("course"), first("assignment"))
            return _reviewed_view(a_dir, actions.me()["name"]), OK
        if path == "/api/new/course-settings":
            course_dir = _course_dir(root, first("course"))
            return {**course_settings.read(course_dir), "ownPolicy": _own_policy(course_dir)}, OK
    except FileNotFoundError as e:
        return _err(str(e), NOT_FOUND)
    except ValueError as e:
        return _err(str(e))
    return _err("הכתובת לא נמצאה", NOT_FOUND)


def post(root: Path, path: str, body: dict) -> tuple[dict, HTTPStatus]:
    if not isinstance(body, dict):
        return _err("גוף הבקשה לא תקין")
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
        if path == "/api/new/course-settings":
            course_dir = _course_dir(root, body.get("course"))
            return course_settings.save(course_dir, actions.me()["name"], body.get("settings")), OK
    except FileNotFoundError as e:
        return _err(str(e), NOT_FOUND)
    except ValueError as e:
        return _err(str(e))
    except OSError as e:
        return _err(f"השמירה נכשלה: {e}", HTTPStatus.CONFLICT)
    return _err("הכתובת לא נמצאה", NOT_FOUND)
