"""/api/new/: the endpoints of the new interface (who went over which work, the course's settings)."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote

import pytest

from moodle import course_settings, paths
from tests.dashboard.helpers import BODY, COURSE, HDR, HW, call, hw
from tests.layout import DISCRETE_ID, LINEAR, PERIOD

# the keys of one assignment in /api/state, copied from dashboard/actions._assignment_view on 2026-12-21; "empty" since
# #201 (2026-12-22: a folder the site opened ahead of its first pull, with no Moodle id)
ASSIGNMENT_KEYS = sorted([
    "id", "courseId", "course", "courseFolder", "folder", "title", "n", "due", "questions", "questionLabels",
    "pulledAt", "returnedAt", "moodleId", "gradedAt", "rubric", "noRubric", "maxGrade", "coursePolicy", "solution",
    "rubricFile", "officialKey", "notes", "rules", "warnings", "subs", "log", "owners", "copying", "gradesToSend",
    "empty", "sig"])  # "sig" is added to each view when /api/state is built


def test_reviewed_round_trip(server):
    q = f"?course={quote(COURSE)}&assignment={quote(HW)}"
    st, got = call(server, "GET", "/api/new/reviewed" + q)
    assert st == 200 and got == {"all": {}, "mine": []}
    st, got = call(server, "POST", "/api/new/reviewed", {**BODY, "numbers": ["0001", "0002"], "seen": True}, HDR)
    assert st == 200 and got["mine"] == ["0001", "0002"] and set(got["all"]) == {"0001", "0002"}
    st, got = call(server, "POST", "/api/new/reviewed", {**BODY, "numbers": ["0001"], "seen": False}, HDR)
    assert st == 200 and got["mine"] == ["0002"]
    st, got = call(server, "GET", "/api/new/reviewed" + q)
    assert got["mine"] == ["0002"] and list(got["all"]) == ["0002"]


def test_reviewed_refuses_a_bad_number(server):
    for numbers in (["abc"], "0001", [1], None):
        st, got = call(server, "POST", "/api/new/reviewed", {**BODY, "numbers": numbers, "seen": True}, HDR)
        assert st == 400 and got["error"], numbers
    st, got = call(server, "POST", "/api/new/reviewed", {**BODY, "numbers": ["0001"], "seen": "yes"}, HDR)
    assert st == 400
    st, got = call(server, "POST", "/api/new/reviewed", {"numbers": ["0001"], "seen": True}, HDR)
    assert st == 400
    st, got = call(server, "POST", "/api/new/reviewed", {"course": COURSE, "assignment": "nope", "numbers": ["0001"], "seen": True}, HDR)
    assert st == 404 and got["error"]
    st, got = call(server, "GET", f"/api/new/reviewed?course={quote(COURSE)}&assignment=nope")
    assert st == 404


def test_course_settings_round_trip_and_bad_level(server):
    st, got = call(server, "GET", f"/api/new/course-settings?course={quote(COURSE)}")
    assert st == 200 and got["level"] == "normal"
    st, got = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {"level": "strict"}}, HDR)
    assert st == 200 and got["level"] == "strict" and got["by"]
    st, got = call(server, "GET", f"/api/new/course-settings?course={quote(COURSE)}")
    assert got["level"] == "strict"
    st, got = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {"level": "wild"}}, HDR)
    assert st == 400 and got["error"]
    st, got = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": "x"}, HDR)
    assert st == 400


def _details(a_dir, text):
    a_dir.mkdir(exist_ok=True)
    (a_dir / paths.INFO).write_text(text, encoding="utf-8")


def test_course_settings_say_which_assignments_keep_their_own_moodle_policy(server, root):
    """ownPolicy: the assignments whose details have a truthy moodle_grade, the condition on which grades.to_moodle
    leaves them out of the course's Moodle setting; the rest of the answer is course_settings.read as before."""
    q = f"/api/new/course-settings?course={quote(COURSE)}"
    st, got = call(server, "GET", q)
    assert st == 200 and got["ownPolicy"] == []  # the test assignment has no moodle_grade
    info = root / COURSE / HW / paths.INFO
    d = json.loads(info.read_text(encoding="utf-8"))
    info.write_text(json.dumps({**d, "moodle_grade": {"basis": "submission"}}, ensure_ascii=False), encoding="utf-8")
    c = root / COURSE
    _details(c / "Assignment 1 - Vectors", json.dumps({"id": "1", "title": "הגשה 1 - וקטורים"}, ensure_ascii=False))
    _details(c / "Assignment 2", "{not json")                       # broken: no policy, no error
    _details(c / "Assignment 3", "[1, 2]")                          # not an object
    _details(c / "Assignment 4", json.dumps({"moodle_grade": {}}))  # empty: to_moodle uses the course's setting
    (c / "Assignment 5" / paths.INFO).mkdir(parents=True)           # a details "file" that can't be read
    _details(c / "Assignment 6", json.dumps({"moodle_grade": {"basis": "submission", "per_question": "any"}}))
    _details(c / "Extra work", json.dumps({"moodle_grade": "rubric"}))  # truthy, not a policy, no slot in its name
    st, got = call(server, "GET", q)
    assert st == 200
    assert got["ownPolicy"] == [
        {"folder": HW, "slot": 0, "title": "הגשה 0 - קבוצות ומרוכבים"},
        {"folder": "Assignment 6", "slot": 6, "title": "הגשה 6"},
        {"folder": "Extra work", "slot": None, "title": "Extra work"},
    ]
    assert {k: v for k, v in got.items() if k != "ownPolicy"} == course_settings.read(c)
    st, saved = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {"level": "strict"}}, HDR)
    assert st == 200 and "ownPolicy" not in saved  # the save's answer is course_settings.read, unchanged


def test_an_empty_course_keeps_no_own_policy(server):
    st, got = call(server, "GET", "/api/new/course-settings?course=" + quote(DISCRETE_ID))
    assert st == 200 and got["ownPolicy"] == [] and got["level"] == "normal"


def test_course_name_is_resolved_only_to_a_course_folder(server):
    for bad in ("..", "../x", "a/b", "a\\b", "Nope", "", LINEAR, PERIOD, f"{PERIOD}/Nope", f"{PERIOD}/{LINEAR}/{HW}"):
        st, got = call(server, "GET", "/api/new/course-settings?course=" + quote(bad, safe=""))
        assert st == 404 and got["error"], bad
        st, got = call(server, "POST", "/api/new/course-settings", {"course": bad, "settings": {}}, HDR)
        assert st == 404, bad


def test_a_write_without_the_header_is_refused(server):
    assert call(server, "POST", "/api/new/reviewed", {**BODY, "numbers": ["0001"], "seen": True})[0] == 403
    assert call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {}})[0] == 403


# ---------- the final review (2026-12-21): what reaches /api/new/ and where it may write ----------
REVIEWED_BODY = {**BODY, "numbers": ["0001"], "seen": True}
SETTINGS_BODY = {"course": COURSE, "settings": {"level": "strict"}}


def _nothing_written(root):
    assert not (root / COURSE / HW / paths.REVIEWED).exists()
    assert not (root / COURSE / paths.COURSE_SETTINGS).exists()


def test_a_write_from_another_site_is_refused_and_writes_nothing(server, root):
    """As the other writes (web_server._write_ok): only the public site, or no Origin, with X-Assignment-Checker."""
    for origin in ("https://evil.example", "https://bodek-hacham-git-new-ui-team.vercel.app", "null",
                   "http://192.168.1.20:8765"):
        for path, body in (("/api/new/reviewed", REVIEWED_BODY), ("/api/new/course-settings", SETTINGS_BODY)):
            st, _ = call(server, "POST", path, body, {**HDR, "Origin": origin})
            assert st == 403, (origin, path)
            st, _ = call(server, "POST", path, body, {"Origin": origin})
            assert st == 403, (origin, path)
    for path, body in (("/api/new/reviewed", REVIEWED_BODY), ("/api/new/course-settings", SETTINGS_BODY)):
        assert call(server, "POST", path, body)[0] == 403  # no header
        assert call(server, "POST", path, body, {"X-Assignment-Checker": "0"})[0] == 403
    _nothing_written(root)
    # the same writes from this computer's own pages and from the public site go through
    assert call(server, "POST", "/api/new/reviewed", REVIEWED_BODY, {**HDR, "Origin": "https://bodek-hacham.vercel.app"})[0] == 200
    assert call(server, "POST", "/api/new/course-settings", SETTINGS_BODY, {**HDR, "Origin": f"http://localhost:{server}"})[0] == 200


NOT_COURSE_FOLDERS = (paths.STATISTICS, paths.ACCESS, ".hidden", "from nadav", paths.COURSE_SETTINGS)


def test_a_folder_that_is_not_a_course_is_refused_and_nothing_is_written_in_it(server, root):
    """Folders that the site does not show as a course, at the data root and inside a semester: Statistics, the
    permissions list's Access, a hidden one, leftovers with no assignment ("from nadav"), "Course settings" made there
    by mistake, and a file. Named by an id (year/semester/name) or, as before the semesters, by a plain name."""
    for where in (root, root / PERIOD):
        for name in NOT_COURSE_FOLDERS:
            (where / name).mkdir()
        (where / "notes.txt").write_text("x", encoding="utf-8")
    names = NOT_COURSE_FOLDERS + ("notes.txt", "Linear Algebra:x", "C:x")
    for bad in names + tuple(f"{PERIOD}/{n}" for n in names):
        st, got = call(server, "GET", "/api/new/course-settings?course=" + quote(bad, safe=""))
        assert st == 404 and got["error"], bad
        st, got = call(server, "POST", "/api/new/course-settings", {"course": bad, "settings": {"level": "strict"}}, HDR)
        assert st == 404 and got["error"], bad
        st, got = call(server, "POST", "/api/new/reviewed", {"course": bad, "assignment": HW, "numbers": ["0001"], "seen": True}, HDR)
        assert st == 404, bad
    for where in (root, root / PERIOD):
        for name in NOT_COURSE_FOLDERS:
            assert not (where / name / paths.COURSE_SETTINGS).exists(), name
            assert list((where / name).iterdir()) == [], name
        assert (where / "notes.txt").read_text(encoding="utf-8") == "x"
    _nothing_written(root)


def test_a_folder_that_is_not_a_course_is_refused_in_any_case_of_its_name(server, root):
    """Windows and macOS find "access" as the Access folder, so NOT_COURSES is compared by casefold: even an Access
    folder that holds something that looks like an assignment (so folder_view.is_course would show it) is no course."""
    for name in (paths.ACCESS, paths.STATISTICS):
        (root / PERIOD / name / "Assignment 0").mkdir(parents=True)
        (root / PERIOD / name / "Assignment 0" / paths.INFO).write_text("{}", encoding="utf-8")
    for bad in ("access", "ACCESS", "aCCess", "statistics", "STATISTICS", paths.ACCESS, paths.STATISTICS):
        bad = f"{PERIOD}/{bad}"
        st, got = call(server, "GET", "/api/new/course-settings?course=" + quote(bad, safe=""))
        assert st == 404 and got["error"], bad
        st, got = call(server, "POST", "/api/new/course-settings", {"course": bad, "settings": {"level": "strict"}}, HDR)
        assert st == 404 and got["error"], bad
        st, got = call(server, "POST", "/api/new/reviewed", {"course": bad, "assignment": "Assignment 0", "numbers": ["0001"], "seen": True}, HDR)
        assert st == 404, bad
    for name in (paths.ACCESS, paths.STATISTICS):
        assert sorted(p.name for p in (root / PERIOD / name).iterdir()) == ["Assignment 0"], name
        assert [p.name for p in (root / PERIOD / name / "Assignment 0").iterdir()] == [paths.INFO], name


def test_a_course_id_is_taken_only_as_the_state_spells_it(server, root):
    """A course is "<year>/<semester>/<course>" exactly: the gate (permissions.course_of) judges the same string, so
    any other spelling that the disk would still open (a case, a trailing dot or space, doubled or leading slashes,
    backslashes, a "." or ".." part, a path through another folder) is refused here, and nothing is written."""
    year, sem = PERIOD.split("/")
    for bad in (f"{year}/a/{LINEAR}", f"{year}/{sem}/linear algebra", f"{year}/{sem}/LINEAR ALGEBRA", f"{COURSE}.",
                f"{COURSE} ", f" {COURSE}", f"{year}//{sem}/{LINEAR}", f"/{COURSE}", f"{COURSE}/", f"{COURSE}//",
                f"{year}\\{sem}\\{LINEAR}", f"{year}/./{sem}/{LINEAR}", f"{year}/{sem}/./{LINEAR}",
                f"{DISCRETE_ID}/../{LINEAR}", f"{year}/{sem}/../{sem}/{LINEAR}", str(root / COURSE),
                (root / COURSE).as_posix(), f"2026-2027 /{sem}/{LINEAR}", f"\u0662\u0660\u0662\u0666-\u0662\u0660\u0662\u0667/{sem}/{LINEAR}",
                f"{year}/{sem}", year, f"{year}/{sem}/{LINEAR}/{HW}"):
        st, got = call(server, "GET", "/api/new/course-settings?course=" + quote(bad, safe=""))
        assert st == 404 and got["error"], bad
        st, got = call(server, "POST", "/api/new/course-settings", {"course": bad, "settings": {"level": "strict"}}, HDR)
        assert st == 404 and got["error"], bad
        st, got = call(server, "POST", "/api/new/reviewed", {"course": bad, "assignment": HW, "numbers": ["0001"], "seen": True}, HDR)
        assert st == 404, bad
    _nothing_written(root)
    assert call(server, "GET", f"/api/new/course-settings?course={quote(COURSE)}")[0] == 200


def _case_insensitive_disk(monkeypatch, root):
    """The data folder as macOS sees it (APFS, case-insensitive): any case of a name opens the folder, and
    Path.resolve() keeps the case as typed (posixpath.realpath resolves links only, unlike Windows' ntpath). A listing
    still gives the names as stored. Built on this disk, so the property holds on every OS, not only on the Mac runner."""
    import os

    from dashboard import folder_view
    root_abs = Path(os.path.abspath(root))
    is_dir, is_course = Path.is_dir, folder_view.is_course

    def stored(p: Path) -> Path | None:  # the folder a case-insensitive disk opens for p, or None
        rel = os.path.relpath(os.path.abspath(p), root_abs)
        if rel == "." or rel.startswith(".."):
            return Path(os.path.abspath(p))
        cur = root_abs
        for part in Path(rel).parts:
            try:
                found = [n for n in os.listdir(cur) if n.casefold() == part.casefold()]
            except OSError:
                return None
            if not found:
                return None
            cur = cur / found[0]
        return cur

    monkeypatch.setattr(Path, "resolve", lambda self, strict=False: Path(os.path.abspath(self)))
    monkeypatch.setattr(Path, "is_dir", lambda self: (lambda s: s is not None and is_dir(s))(stored(self)))
    monkeypatch.setattr(folder_view, "is_course", lambda d: (lambda s: s is not None and is_course(s))(stored(d)))


def test_a_course_id_in_another_case_is_refused_also_where_the_disk_keeps_the_typed_case(root, monkeypatch):
    """macOS: "2026-2027/A/linear algebra" opens the Linear Algebra folder and resolve() gives it back as typed, so a
    check by resolve() alone lets it through. The names are checked against the folder's listing instead."""
    from dashboard import new_api
    year, sem = PERIOD.split("/")
    _case_insensitive_disk(monkeypatch, root)
    assert (root / year / sem / "linear algebra").is_dir()  # the simulated disk opens it, like APFS
    assert new_api._course_dir(root, COURSE) == root / COURSE
    for bad in (f"{year}/{sem}/linear algebra", f"{year}/{sem}/LINEAR ALGEBRA", f"{year}/{sem}/Linear algebra",
                f"{year}/{sem}/discrete mathematics", f"{year}/{sem}/{LINEAR}."):
        try:
            new_api._course_dir(root, bad)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError(f"{bad} was taken for a course folder")
        got, st = new_api.get(root, "/api/new/course-settings", {"course": [bad]})
        assert st == 404 and got["error"], bad
        got, st = new_api.post(root, "/api/new/course-settings", {"course": bad, "settings": {"level": "strict"}})
        assert st == 404 and got["error"], bad
        got, st = new_api.post(root, "/api/new/reviewed", {"course": bad, "assignment": HW, "numbers": ["0001"], "seen": True})
        assert st == 404, bad
    _nothing_written(root)


def test_course_settings_and_their_own_policy_are_per_semester(server, root):
    """The same course in another semester is another folder: its settings and the assignments that keep their own
    Moodle policy are its own, and saving one semester's settings leaves the other's as it was."""
    later = f"2026-2027/B/{LINEAR}"
    a = root / later / "Assignment 0"
    a.mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({"id": "3500000", "title": "הגשה 0 - סמסטר ב", "moodle_grade": {"basis": "submission"}},
                                           ensure_ascii=False), encoding="utf-8")
    st, got = call(server, "POST", "/api/new/course-settings", {"course": later, "settings": {"level": "lenient"}}, HDR)
    assert st == 200 and got["level"] == "lenient"
    assert (root / later / paths.COURSE_SETTINGS).is_dir() and not (root / COURSE / paths.COURSE_SETTINGS).exists()
    st, here = call(server, "GET", f"/api/new/course-settings?course={quote(COURSE)}")
    assert st == 200 and here["level"] == "normal" and here["at"] is None and here["ownPolicy"] == []
    st, there = call(server, "GET", f"/api/new/course-settings?course={quote(later)}")
    assert st == 200 and there["level"] == "lenient"
    assert there["ownPolicy"] == [{"folder": "Assignment 0", "slot": 0, "title": "הגשה 0 - סמסטר ב"}]
    st, got = call(server, "POST", "/api/new/reviewed", {"course": later, "assignment": "Assignment 0", "numbers": ["0001"], "seen": True}, HDR)
    assert st == 200 and (a / paths.REVIEWED).is_dir() and not (root / COURSE / HW / paths.REVIEWED).exists()


def test_course_settings_take_a_course_and_never_an_assignment(server, root):
    """The gate takes the course of course + "/" + assignment, these act on `course`: any `assignment` is refused."""
    st, got = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "assignment": HW, "settings": {"level": "strict"}}, HDR)
    assert st == 400 and got["error"] == "להגדרות הקורס לא שולחים מטלה, רק קורס"
    st, got = call(server, "GET", f"/api/new/course-settings?course={quote(COURSE)}&assignment={quote('../' + LINEAR)}")
    assert st == 400 and got["error"]
    assert not (root / COURSE / paths.COURSE_SETTINGS).exists()
    assert call(server, "GET", f"/api/new/course-settings?course={quote(COURSE)}")[0] == 200


def test_an_assignment_name_that_leaves_its_course_folder_is_refused_and_writes_nothing(server, root):
    """The assignment is a folder directly in the course folder, with its details: not a path into another course,
    not the course itself, not the course's settings or another folder of the system."""
    (root / COURSE / paths.COURSE_SETTINGS).mkdir()
    (root / COURSE / "Leftovers").mkdir()  # a folder with no Assignment details.json
    other = root / DISCRETE_ID / "Assignment 0"
    other.mkdir()
    (other / paths.INFO).write_text(json.dumps({"id": "1"}), encoding="utf-8")
    for bad in ("..", ".", "../Discrete Mathematics/Assignment 0", f"{HW}/..", f"..\\Discrete Mathematics\\Assignment 0",
                f"../../../{DISCRETE_ID}/Assignment 0", f"{HW}/{paths.MARKED}", paths.COURSE_SETTINGS, "Leftovers",
                f"{HW}:x", ".git", str(other), other.as_posix(), f"/{HW}"):
        st, got = call(server, "POST", "/api/new/reviewed", {"course": COURSE, "assignment": bad, "numbers": ["0001"], "seen": True}, HDR)
        assert st == 404 and got["error"], bad
        st, got = call(server, "GET", f"/api/new/reviewed?course={quote(COURSE)}&assignment={quote(bad, safe='')}")
        assert st == 404, bad
    # a path through the course name is refused too, even when it would end at a real assignment
    for course in (f"{DISCRETE_ID}/../{LINEAR}", f"{PERIOD}/Discrete Mathematics/../{LINEAR}"):
        st, _ = call(server, "POST", "/api/new/reviewed", {"course": course, "assignment": HW, "numbers": ["0001"], "seen": True}, HDR)
        assert st == 404, course
    assert not (other / paths.REVIEWED).exists()
    assert list((root / COURSE / paths.COURSE_SETTINGS).iterdir()) == []
    assert list((root / COURSE / "Leftovers").iterdir()) == []
    assert not (root / paths.REVIEWED).exists() and not (root / COURSE / paths.REVIEWED).exists()
    assert not (root / COURSE / HW / paths.REVIEWED).exists()
    # the real assignment still works
    assert call(server, "POST", "/api/new/reviewed", REVIEWED_BODY, HDR)[0] == 200


def test_an_unknown_new_path_is_404(server):
    assert call(server, "GET", "/api/new/nothing")[0] == 404
    assert call(server, "POST", "/api/new/nothing", {}, HDR)[0] == 404


def test_the_state_endpoint_is_unchanged(server):
    st, state = call(server, "GET", "/api/state")
    assert st == 200
    assert sorted(hw(state)) == ASSIGNMENT_KEYS


# ---------- regrade one work or the manual queue (F4, F6) ----------
from dashboard import actions  # noqa: E402
from grading import grade as grading  # noqa: E402
from moodle import claims, grades  # noqa: E402


def _a_dir(root):
    return root / COURSE / HW


def _graded(root, number, **row):
    grades.update_own(_a_dir(root), number, {"grade": "70", "feedback": "x", "graded_at": "2026-12-01T10:00:00",
                                               "graded_by": "מתן", **row})


def _queue(root):
    """0001 graded and not approved; 0002 graded with a note for a person; 0003 failed: the queue is 0002, 0003."""
    a = _a_dir(root)
    _graded(root, "0001")
    _graded(root, "0002")
    grading.write_notes(a, "0002", {"review": "כתב יד לא קריא בסעיף 2"})
    grading.write_notes(a, "0003", {"error": "Claude לא ענה"})


@pytest.fixture
def calls(monkeypatch):
    got = []

    def start(root, course, assignment, numbers=None, **opts):
        got.append({"course": course, "assignment": assignment, "numbers": numbers, **opts})
        return {"running": True}
    monkeypatch.setattr(actions, "start_grading", start)
    return got


def _post(server, **body):
    return call(server, "POST", "/api/new/regrade", {**BODY, **body}, HDR)


def _grade_files(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def test_regrade_passes_others_only_for_the_manual_queue(server, root, calls):
    _queue(root)
    st, got = call(server, "GET", f"/api/new/regrade?course={quote(COURSE)}&assignment={quote(HW)}")
    assert st == 200 and got == {"queue": ["0002", "0003"]}
    assert _post(server, ids=["0002", "0003"])[0] == 202 and calls[-1]["others"] is True
    st, got = _post(server, ids=["0001", "0002"])
    assert st == 202 and got == {"running": True} and calls[-1]["others"] is False
    assert calls[-1]["numbers"] == ["0001", "0002"] and calls[-1]["model"].startswith("claude-")
    assert calls[-1]["course"] == COURSE and calls[-1]["assignment"] == HW
    assert _post(server, ids=["2", "0003"])[0] == 202 and calls[-1]["numbers"] == ["0002", "0003"]  # "2" is 0002
    assert calls[-1]["others"] is True


def test_regrade_refuses_approved_works_and_unknown_numbers(server, root, calls):
    _queue(root)
    _graded(root, "0001", approved="יוסי (PC) 2026-12-02T09:00:00")
    st, got = _post(server, ids=["0001", "0002"])
    assert st == 400 and "0001" in got["error"] and "0002" not in got["error"]
    st, got = _post(server, ids=["1"])                       # the same work spelled short
    assert st == 400 and "0001" in got["error"]
    st, got = _post(server, ids=["0099"])
    assert st == 404 and got["error"]
    for ids in ([], ["1a"], "0001", None, [1], ["0001", "x"]):
        st, got = _post(server, ids=ids)
        assert st == 400 and got["error"], ids
    st, got = _post(server, ids=["0002", "0003"], parallel=3)
    assert st == 202                                         # the rest still works: nothing above left a state behind
    calls.clear()
    assert _post(server, ids=["0001"])[0] == 400 and calls == []


def test_regrade_refuses_while_grading_runs(server, root, monkeypatch):
    _queue(root)
    before = _grade_files(root)

    def busy(*a, **k):
        raise RuntimeError("בדיקה אחרת כבר רצה. כדאי לחכות שתסתיים.")
    monkeypatch.setattr(actions, "start_grading", busy)
    st, got = _post(server, ids=["0002"])
    assert st == 409 and got["error"] == "בדיקה אחרת כבר רצה. כדאי לחכות שתסתיים."
    assert _grade_files(root) == before


def test_regrade_says_why_a_run_cannot_start(server, root, monkeypatch):
    _queue(root)

    def raising(exc):
        def start(*a, **k):
            raise exc
        return start
    monkeypatch.setattr(actions, "start_grading", raising(grading.NoRubric("אין מחוון")))
    st, got = _post(server, ids=["0002"])
    assert st == 422 and got == {"error": "אין מחוון", "noRubric": True}
    monkeypatch.setattr(actions, "start_grading", raising(grading.NoApiKey()))
    st, got = _post(server, ids=["0002"])
    assert st == 400 and got == {"error": grading.NO_KEY, "noKey": True}


def test_regrade_refuses_a_work_another_grader_holds_unless_it_is_the_queue(server, root, calls):
    _queue(root)
    claims.take(_a_dir(root), ["0001", "0003"], who="יוסי")
    st, got = _post(server, ids=["0001", "0002"])
    assert st == 409 and "0001 אצל יוסי" in got["error"] and "0002" not in got["error"] and calls == []
    assert _post(server, ids=["0002", "0003"])[0] == 202    # 0003 is held by יוסי but is in the queue
    assert calls[-1]["others"] is True
    claims.take(_a_dir(root), ["0002"], who="מתן")           # mine: no holder to name
    assert _post(server, ids=["0001"])[0] == 409
    assert _post(server, ids=["2"])[0] == 202 and calls[-1]["numbers"] == ["0002"]


def test_regrade_validates_model_parallel_and_instructions_like_grade(server, root, calls):
    """/api/grade (web_server.py) and /api/new/regrade take the same options with the same answers."""
    _queue(root)
    cases = [{"model": "gpt-4"}, {"model": 7}, {"parallel": 0}, {"parallel": 21}, {"parallel": "x"},
             {"instructions": "ש" * 5001}, {"sendSolution": False}, {}]
    for extra in cases:
        calls.clear()
        old = call(server, "POST", "/api/grade", {**BODY, "ids": ["0001"], **extra}, HDR)
        old_call = dict(calls[-1]) if calls else None
        calls.clear()
        new = _post(server, ids=["0001"], **extra)
        new_call = dict(calls[-1]) if calls else None
        assert new[0] == old[0], extra
        if old[0] == 202:
            for k in ("model", "parallel", "instructions", "send_solution"):
                assert new_call[k] == old_call[k], (extra, k)
        else:
            assert new[1]["error"] == old[1]["error"], extra
    assert _post(server, ids=["0001"], model="gpt-4")[0] == 400
    assert _post(server, ids=["0001"], parallel=21)[0] == 202 and calls[-1]["parallel"] == 20
    assert _post(server, ids=["0001"], instructions="ש" * 5001)[0] == 202 and len(calls[-1]["instructions"]) == 5000


def test_regrade_of_an_unknown_assignment_or_course_is_404(server, root, calls):
    assert call(server, "POST", "/api/new/regrade", {"course": COURSE, "assignment": "nope", "ids": ["0001"]}, HDR)[0] == 404
    assert call(server, "POST", "/api/new/regrade", {"course": "x/y/z", "assignment": HW, "ids": ["0001"]}, HDR)[0] == 404
    assert call(server, "GET", f"/api/new/regrade?course={quote(COURSE)}&assignment=nope")[0] == 404
    assert calls == []
