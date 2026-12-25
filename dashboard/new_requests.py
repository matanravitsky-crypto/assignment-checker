"""What every address of the new interface starts with: which course and assignment a request names, and how an error is told.

A request names a course by its id ("2026-2027/A/Linear Algebra") and an assignment by its folder's name. `course_dir_of` and
`assignment_dir` are the ONE place that turns those into folders: whatever is not a course or an assignment the site shows is
FileNotFoundError before anything is read or written there. Errors are ({"error": <Hebrew text>}, status).
"""
from __future__ import annotations

import os
from http import HTTPStatus
from pathlib import Path

from moodle import paths

from . import actions, folder_view

OK, ACCEPTED = HTTPStatus.OK, HTTPStatus.ACCEPTED
BAD, NOT_FOUND, CONFLICT, UNPROCESSABLE = (HTTPStatus.BAD_REQUEST, HTTPStatus.NOT_FOUND, HTTPStatus.CONFLICT,
                                           HTTPStatus.UNPROCESSABLE_ENTITY)
NOT_HERE = "הכתובת לא נמצאה"
# The course settings belong to a course, never to an assignment. The gate (permissions.course_of) takes the course of
# course + "/" + assignment after "..", so an `assignment` that climbs ("../<another course>") would be gated as one
# course while these act on `course`, another one. A request for them that carries `assignment` at all is refused.
NO_ASSIGNMENT_HERE = "להגדרות הקורס לא שולחים מטלה, רק קורס"


def err(text: str, status=BAD, **extra) -> tuple[dict, HTTPStatus]:
    return {"error": text, **extra}, status


def me() -> str:
    """The name of the person at this computer, as it is written beside what they change."""
    return actions.me()["name"]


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


def course_dir_of(root: Path, course) -> Path:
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


def assignment_dir(root: Path, course, assignment) -> Path:
    """An assignment FOLDER directly in a course folder (course_dir_of), one with its Assignment details.json as
    folder_view.assignments lists them; anything else (a path, "..", "Course settings", "Who reviewed what", a file)
    is FileNotFoundError before anything is written."""
    if not isinstance(course, str) or not isinstance(assignment, str) or not course or not assignment:
        raise ValueError("חסרים קורס ומטלה")
    course_dir = course_dir_of(root, course)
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


def grading_here(course: str, assignment: str) -> bool:
    """A grading run of this assignment is going on this computer now (actions.grade_status), named as the run was
    started and as /api/state compares it (course id and assignment folder)."""
    st = actions.grade_status()
    return bool(st.get("running")) and st.get("course") == course and st.get("assignment") == assignment
