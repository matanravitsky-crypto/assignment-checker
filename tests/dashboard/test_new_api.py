"""/api/new/: the endpoints of the new interface (who went over which work, the course's settings)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import pytest

from moodle import course_settings, paths
from tests.dashboard.helpers import BODY, COURSE, HDR, HW, MID, call, hw
from tests.layout import DISCRETE_ID, LINEAR, PERIOD

# the keys of one assignment in /api/state, copied from dashboard/actions._assignment_view on 2026-12-21; "empty" since
# #201 (2026-12-22: a folder the site opened ahead of its first pull, with no Moodle id)
ASSIGNMENT_KEYS = sorted([
    "id", "courseId", "course", "courseFolder", "folder", "title", "n", "due", "questions", "questionLabels",
    "pulledAt", "returnedAt", "moodleId", "gradedAt", "rubric", "noRubric", "maxGrade", "coursePolicy", "solution",
    "rubricFile", "officialKey", "notes", "rules", "warnings", "subs", "log", "owners", "copying", "gradesToSend",
    "empty", "feedbackOnly", "handInGrade", "pulls", "moodle", "sig"])  # "pulls": who pulled how many works, for the new interface (2026-12-30); "sig" is added to each view when /api/state is built


def test_reviewed_round_trip(server):
    q = f"?course={quote(COURSE)}&assignment={quote(HW)}"
    st, got = call(server, "GET", "/api/new/reviewed" + q)
    assert st == 200 and got == {"all": {}, "mine": [], "sections": {}}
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


def test_saved_course_settings_reach_the_assignments_and_the_other_pages_at_once(server):
    """The settings' folder is watched (actions._watched_dirs) and is part of each view's signature: a save changes what
    /api/changes answers, and the next /api/state has the new Moodle policy, not up to VIEW_TTL_S later."""
    seen = lambda: (call(server, "GET", "/api/changes")[1]["sig"],
                    next(a for a in call(server, "GET", "/api/state")[1]["assignments"] if a["folder"] == HW))
    before, a = seen()
    assert a["coursePolicy"] is None and seen()[0] == before
    st, _ = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {"moodle": {"mode": "share"}}}, HDR)
    assert st == 200
    after, b = seen()
    assert after != before and b["sig"] != a["sig"] and b["coursePolicy"]["perQuestion"] == "share"


def test_the_current_site_links_to_the_new_one_only_when_this_server_knows_it(server):
    """The public site is updated at once and each computer's server an hour later: the link waits for newSite."""
    assert call(server, "GET", "/api/health")[1]["newSite"] is True
    site = Path(__file__).resolve().parents[2] / "website"
    link = next(l for l in (site / "index.html").read_text(encoding="utf-8").splitlines() if 'id="new-site"' in l)
    assert 'href="new/"' in link and " hidden" in link
    assert '$("#new-site").hidden = !LOCAL.health?.newSite;' in (site / "app.js").read_text(encoding="utf-8")
    # the way back names a page, so it stays there also when the new interface is the main page (NEW_IS_MAIN)
    back = [l for f in (site / "new").rglob("*.js") for l in f.read_text(encoding="utf-8").splitlines() if '"../' in l and "import" not in l and "from" not in l]
    assert back and all('"../#/"' in l for l in back), back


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


def test_the_sections_of_a_work_i_went_over(server, root):
    body = {**BODY, "number": "0001", "sections": ["2א", "2ב"], "seen": True}
    st, got = call(server, "POST", "/api/new/reviewed-sections", body, HDR)
    assert st == 200 and sorted(got["sections"]["0001"]) == ["2א", "2ב"] and got["mine"] == []
    assert call(server, "GET", f"/api/new/reviewed?course={quote(COURSE)}&assignment={quote(HW)}")[1] == got
    # a finished work gives no list: all of it counts. Taking that back brings the sections back
    assert call(server, "POST", "/api/new/reviewed", {**BODY, "numbers": ["0001"], "seen": True}, HDR)[1]["sections"] == {}
    st, got = call(server, "POST", "/api/new/reviewed", {**BODY, "numbers": ["0001"], "seen": False}, HDR)
    assert st == 200 and sorted(got["sections"]["0001"]) == ["2א", "2ב"]
    st, got = call(server, "POST", "/api/new/reviewed-sections", {**body, "sections": ["2ב"], "seen": False}, HDR)
    assert st == 200 and got["sections"] == {"0001": ["2א"]}
    for bad in ({"sections": []}, {"sections": "2א"}, {"sections": [1]}, {"sections": ["א" * 81]}, {"seen": "yes"}, {"number": "../1"}, {"number": 1}):
        assert call(server, "POST", "/api/new/reviewed-sections", {**body, **bad}, HDR)[0] == 400, bad
    assert call(server, "POST", "/api/new/reviewed-sections", body)[0] == 403       # without the header
    assert call(server, "GET", f"/api/new/reviewed-sections?course={quote(COURSE)}&assignment={quote(HW)}")[0] == 404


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
    from dashboard import new_api, new_requests
    year, sem = PERIOD.split("/")
    _case_insensitive_disk(monkeypatch, root)
    assert (root / year / sem / "linear algebra").is_dir()  # the simulated disk opens it, like APFS
    assert new_requests.course_dir_of(root, COURSE) == root / COURSE
    for bad in (f"{year}/{sem}/linear algebra", f"{year}/{sem}/LINEAR ALGEBRA", f"{year}/{sem}/Linear algebra",
                f"{year}/{sem}/discrete mathematics", f"{year}/{sem}/{LINEAR}."):
        try:
            new_requests.course_dir_of(root, bad)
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


def test_only_the_new_interface_asks_again_for_a_half_written_answer(server, root, calls):
    """The current site's request starts exactly the run it always did (no `whole`); the new one's asks for it."""
    _queue(root)
    old = {**BODY, "ids": ["0001"], "model": "claude-x", "parallel": 2, "sendSolution": True, "instructions": "הנחיה"}  # website/app.js
    assert call(server, "POST", "/api/grade", old, HDR)[0] == 202
    assert calls[-1] == {"course": COURSE, "assignment": HW, "numbers": ["0001"], "model": "claude-x", "parallel": 2,
                         "instructions": "הנחיה", "send_solution": True}
    assert call(server, "POST", "/api/grade", {**old, "wholeAnswer": True}, HDR)[0] == 202 and calls[-1]["whole"] is True
    assert _post(server, ids=["0001"])[0] == 202 and calls[-1]["whole"] is True


def test_regrade_of_an_unknown_assignment_or_course_is_404(server, root, calls):
    assert call(server, "POST", "/api/new/regrade", {"course": COURSE, "assignment": "nope", "ids": ["0001"]}, HDR)[0] == 404
    assert call(server, "POST", "/api/new/regrade", {"course": "x/y/z", "assignment": HW, "ids": ["0001"]}, HDR)[0] == 404
    assert call(server, "GET", f"/api/new/regrade?course={quote(COURSE)}&assignment=nope")[0] == 404
    assert calls == []


# ---------- the assignment's details (A5, B4): questions, rules, max grade, points ----------
# the root fixture's assignment: five labels, no rubric, no grades, and keys this route never writes (id, due, notes...)
LABELS = ["דף קבוצות 11", "דף קבוצות 12", "דף מספרים מרוכבים 6", "דף מספרים מרוכבים 7", "דף מספרים מרוכבים 8"]
RUNNING_HERE = "בדיקה של המטלה הזאת רצה עכשיו"
KEY_REFUSAL = "למטלה יש מכוון מהמרצה: הניקוד נלקח ממנו"
TABLE_REFUSAL = "במטלה יש מכוון: הניקוד נלקח ממנו; משנים אותו שם"
SECTIONS_IN_KEY = "הסעיפים מוגדרים גם במכוון המרצה; משנים אותם שם"
SECTIONS_IN_RUBRIC = "הסעיפים מוגדרים גם במכוון של המטלה; משנים אותם שם"
TABLE = "| שאלה | ניקוד |\n|---|---|\n" + "".join(f"| {l.split(' ', 1)[1]} | 20 |\n" for l in LABELS)


def get_details(server, course=COURSE, assignment=HW):
    return call(server, "GET", f"/api/new/details?course={quote(course)}&assignment={quote(assignment)}")


def post_details(server, **body):
    return call(server, "POST", "/api/new/details", {**BODY, **body}, HDR)


def read_info(root):
    return json.loads((_a_dir(root) / paths.INFO).read_text(encoding="utf-8"))


def write_info(root, d):
    (_a_dir(root) / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def info_bytes(root):
    return (_a_dir(root) / paths.INFO).read_bytes()


def test_details_round_trip(server, root):
    original = read_info(root)
    st, got = get_details(server)
    assert st == 200 and got["labels"] == LABELS
    assert got["graded"] == 0 and got["approved"] == 0 and got["pointsConfirmed"] is None and got["key"] is False
    assert got["pedagogyRubric"] is False
    assert {p["from"] for p in got["points"]} == {""} and [p["label"] for p in got["points"]] == LABELS
    assert all(p["points"] is None for p in got["points"])
    assert got["questions"] == original["questions"] and got["rules"] == [] and got["maxGrade"] == 100
    assert got["course"] == COURSE and got["assignment"] == HW            # echoed as asked (P4)
    st, got = post_details(server, points=[20, 20, 20, 20, 20], rules=["PDF אחד"], maxGrade=100, confirm=True)
    assert st == 200 and [p["points"] for p in got["points"]] == [20] * 5 and got["pointsConfirmed"]["by"]
    assert {p["from"] for p in got["points"]} == {"rubric"} and got["rules"] == ["PDF אחד"] and got["maxGrade"] == 100
    assert got["course"] == COURSE and got["assignment"] == HW
    d = read_info(root)
    assert d["rubric"]["questions"][0] == {"label": "דף קבוצות 11", "points": 20} and d["submission_rules"] == ["PDF אחד"]
    assert [q["label"] for q in d["rubric"]["questions"]] == LABELS and d["max_grade"] == 100
    assert d["id"] == MID and d["due"] == "2026-10-26T23:59:00+02:00"           # untouched
    for k in ("name", "course", "title", "notes", "questions", "course_title", "course_id"):
        assert d[k] == original[k], k
    assert d["points_confirmed"] == {"by": "מתן", "at": d["points_confirmed"]["at"]} and d["details_by"] == "מתן"
    assert datetime.fromisoformat(d["details_at"]) and datetime.fromisoformat(d["points_confirmed"]["at"])
    assert len(d["details_at"]) == len("2026-12-23T10:00:00")                  # to the second
    assert get_details(server)[1]["pointsConfirmed"] == d["points_confirmed"]
    # fields left out stay as they are
    st, got = post_details(server, rules=["PDF אחד", "כל שאלה בעמוד משלה"])
    assert st == 200 and read_info(root)["rubric"] == d["rubric"] and read_info(root)["max_grade"] == 100
    assert read_info(root)["submission_rules"] == ["PDF אחד", "כל שאלה בעמוד משלה"]
    # new questions with their points: the labels follow, and the rest stays
    questions = [{"sheet": "  דף וקטורים ", "numbers": [3, 1]}, {"sheet": "דף מטריצות", "numbers": [2]}]
    st, got = post_details(server, questions=questions, points=[30, 30, 40])
    assert st == 200 and got["labels"] == ["דף וקטורים 3", "דף וקטורים 1", "דף מטריצות 2"]
    assert got["questions"] == [{"sheet": "דף וקטורים", "numbers": [3, 1]}, {"sheet": "דף מטריצות", "numbers": [2]}]
    assert read_info(root)["questions"] == got["questions"] and read_info(root)["id"] == MID


def test_details_refuse_bad_input_and_write_nothing(server, root):
    same = lambda: info_bytes(root)
    before = same()
    one = lambda **q: {"questions": [{"sheet": "דף קבוצות", "numbers": [11], **q}]}
    bad = [
        {"questions": [{"sheet": "דף קבוצות", "numbers": [11]}, {"sheet": "דף קבוצות", "numbers": [11, 12]}]},  # a label twice
        one(numbers=[]), one(numbers=[1000]), one(numbers=[True]), one(numbers=[0]), one(numbers=[11, 11]),
        one(numbers=["11"]), one(numbers=[1.5]), one(numbers=list(range(1, 42))), one(numbers=11),
        one(sheet=""), one(sheet="   "), one(sheet="א" * 61), one(sheet="דף\nקבוצות"), one(sheet="דף\u2028קבוצות"),
        one(sheet=5), {"questions": []}, {"questions": "דף קבוצות 11"}, {"questions": ["דף קבוצות"]},
        {"questions": [{"sheet": f"דף {i}", "numbers": [1]} for i in range(41)]},
        {"points": [0.3, 20, 20, 20, 20]}, {"points": [20, 20]}, {"points": [0, 25, 25, 25, 25]},
        {"points": [1000.5, 20, 20, 20, 20]}, {"points": [True, 20, 20, 20, 20]}, {"points": ["20", 20, 20, 20, 20]},
        {"points": [float("nan"), 20, 20, 20, 20]}, {"points": [float("inf"), 20, 20, 20, 20]}, {"points": 100},
        {"questions": [{"sheet": "דף קבוצות", "numbers": [11, 12]}], "points": [20] * 5},  # five points, two labels after
        {"maxGrade": 0}, {"maxGrade": 1001}, {"maxGrade": True}, {"maxGrade": "100"}, {"maxGrade": float("nan")},
        {"rules": ["כלל"] * 31}, {"rules": ["א" * 501]}, {"rules": "PDF אחד"}, {"rules": [5]}, {"rules": ["   "]},
        {"confirm": "yes"}, {"ack": "2"}, {"ack": True}, {"ack": -1}, {"sumAck": "yes"},
        {},                                                                     # nothing to save
    ]
    for body in bad:
        st, got = post_details(server, **body)
        assert st == 400 and isinstance(got["error"], str) and got["error"], (body, st, got)
        assert same() == before, body
    st, got = post_details(server, questions=bad[0]["questions"])
    assert got["error"] == "סעיף כפול: דף קבוצות 11"
    # the bounds themselves are taken
    edge = {"questions": [{"sheet": "א" * 60, "numbers": list(range(960, 1000))}] + [{"sheet": f"דף {i}", "numbers": [1]} for i in range(39)],
            "rules": ["א" * 500] * 30, "maxGrade": 1000}
    st, got = post_details(server, **edge)
    assert st == 200 and len(got["labels"]) == 79 and got["maxGrade"] == 1000 and len(got["rules"]) == 30, got
    st, got = post_details(server, rules=[], maxGrade=1)
    assert st == 200 and got["rules"] == [] and got["maxGrade"] == 1


def test_points_after_grading_need_the_count_acknowledged(server, root, monkeypatch):
    assert post_details(server, points=[20] * 5, maxGrade=100, confirm=True)[0] == 200
    _graded(root, "0001")
    _graded(root, "0002", approved="יוסי (PC) 2026-12-02T09:00:00")
    rows = grading.read_grades(_a_dir(root))
    monkeypatch.setattr(actions, "start_grading", lambda *a, **k: pytest.fail("nothing is regraded"))
    st, got = get_details(server)
    assert st == 200 and got["graded"] == 2 and got["approved"] == 1
    before = info_bytes(root)
    new = [10, 30, 20, 20, 20]
    st, got = post_details(server, points=new)
    assert st == 409 and got["needsAck"] == 2 and got["approved"] == 1, got
    assert "2 עבודות" in got["error"] and "שאושרו נשארות" in got["error"] and "לא נבדקת מחדש" in got["error"]
    assert info_bytes(root) == before
    for ack in (0, 1, 3):
        st, got = post_details(server, points=new, ack=ack)
        assert st == 409 and got["needsAck"] == 2 and info_bytes(root) == before, ack
    st, got = post_details(server, maxGrade=90, sumAck=True)          # the max grade is the same kind of change
    assert st == 409 and got["needsAck"] == 2 and info_bytes(root) == before
    st, got = post_details(server, points=new, ack=2)
    assert st == 200 and [p["points"] for p in got["points"]] == new and got["graded"] == 2
    assert got["pointsConfirmed"] is None                               # points changed without confirm
    assert post_details(server, points=new)[0] == 200                   # the same points again: nothing to acknowledge
    st, got = post_details(server, maxGrade=90, sumAck=True, ack=2)
    assert st == 200 and got["maxGrade"] == 90
    assert post_details(server, rules=["PDF אחד"])[0] == 200            # rules never need it
    # a change of questions (labels): refused whatever the ack
    before = info_bytes(root)
    two = [{"sheet": "דף קבוצות", "numbers": [11, 12]}]
    for extra in ({}, {"ack": 0}, {"ack": 1}, {"ack": 2}, {"ack": 3}, {"ack": 2, "sumAck": True, "confirm": True}):
        st, got = post_details(server, questions=two, points=[45, 45], **extra)
        assert st == 409 and "כבר נבדקו 2 עבודות לפי הסעיפים האלה" in got["error"], (extra, got)
        assert "needsAck" not in got and info_bytes(root) == before, extra
    reordered = [{"sheet": "דף מספרים מרוכבים", "numbers": [6, 7, 8]}, {"sheet": "דף קבוצות", "numbers": [11, 12]}]
    st, got = post_details(server, questions=reordered, points=[20] * 5, ack=2)   # another order is another list of labels
    assert st == 409 and info_bytes(root) == before
    assert grading.read_grades(_a_dir(root)) == rows                    # nothing regraded, nothing re-approved


def test_details_are_refused_while_grading_runs(server, root, monkeypatch):
    status = {"course": COURSE, "assignment": HW, "numbers": ["0001"], "running": True, "done": {}, "report": None,
              "summary": "", "error": "", "started_at": "2026-12-23T10:00:00", "finished_at": "", "stopping": False, "total": 1}
    monkeypatch.setattr(actions, "grade_status", lambda: dict(status))
    before = info_bytes(root)
    for body in ({"rules": ["PDF אחד"]}, {"points": [20] * 5}, {"confirm": True}, {"maxGrade": 0}, {"questions": "x"}, {}):
        st, got = post_details(server, **body)                          # before anything else, bad input too
        assert st == 409 and got["error"].startswith(RUNNING_HERE), (body, got)
    assert info_bytes(root) == before
    assert get_details(server)[0] == 200                                # reading is fine
    for other in ({"assignment": "Assignment 1"}, {"course": DISCRETE_ID}, {"running": False}):
        status.update({"course": COURSE, "assignment": HW, "running": True, **other})
        st, got = post_details(server, rules=["PDF אחד"])
        assert st == 200 and got["rules"] == ["PDF אחד"], other


def _official_key(root, points: dict):
    (_a_dir(root) / paths.OFFICIAL_KEY_TEXT).write_text("מכוון: 20 נקודות לכל סעיף", encoding="utf-8")
    write_info(root, {**read_info(root), "official_key_points": points})


def test_points_come_from_the_key_when_there_is_one(server, root):
    _official_key(root, {l: 20 for l in LABELS})
    st, got = get_details(server)
    assert st == 200 and got["key"] is True
    assert [(p["label"], p["points"], p["from"]) for p in got["points"]] == [(l, 20, "key") for l in LABELS]
    before = info_bytes(root)
    for points in ([20] * 5, [10, 30, 20, 20, 20]):
        st, got = post_details(server, points=points)
        assert st == 400 and got["error"] == KEY_REFUSAL and info_bytes(root) == before
    st, got = post_details(server, points=[20] * 5, rules=["PDF אחד"])  # nothing of a refused request is written
    assert st == 400 and info_bytes(root) == before
    st, got = post_details(server, confirm=True)                        # confirm alone is allowed
    assert st == 200 and got["pointsConfirmed"]["by"] == "מתן" and {p["from"] for p in got["points"]} == {"key"}
    d = read_info(root)
    assert d["official_key_points"] == {l: 20 for l in LABELS} and "rubric" not in d
    # a key with points for some questions: the others have no points source, and points are still not written here
    _official_key(root, {LABELS[0]: 30, LABELS[1]: 30})
    st, got = get_details(server)
    assert [p["from"] for p in got["points"]] == ["key", "key", "", "", ""]
    assert [p["points"] for p in got["points"]] == [30, 30, None, None, None]
    st, got = post_details(server, points=[30, 30, 10, 15, 15])
    assert st == 400 and got["error"] == KEY_REFUSAL
    # the details' own points under a key are shadowed by it: a new max grade asks no sum tick for them
    write_info(root, {**read_info(root), "rubric": {"questions": [{"label": l, "points": 20} for l in LABELS]}})
    st, got = get_details(server)
    assert [p["from"] for p in got["points"]] == ["key", "key", "rubric", "rubric", "rubric"]
    st, got = post_details(server, maxGrade=90)
    assert st == 200 and got["maxGrade"] == 90
    assert post_details(server, points=[20] * 5)[1]["error"] == KEY_REFUSAL
    # the details' own rubric.questions under a key: their questions change in the key, with points or without (one
    # answer, not "send points" and then "points come from the key")
    before = info_bytes(root)
    two = [{"sheet": "דף קבוצות", "numbers": [11, 12]}]
    for extra in ({}, {"points": [50, 50]}, {"points": [50, 50], "sumAck": True, "confirm": True}):
        st, got = post_details(server, questions=two, **extra)
        assert st == 400 and got["error"] == SECTIONS_IN_KEY and info_bytes(root) == before, (extra, got)
    # with no rubric.questions of their own the questions change alone: the key holds the points, none are asked for
    write_info(root, {**read_info(root), "rubric": None})
    st, got = post_details(server, questions=two)
    assert st == 200 and got["labels"] == LABELS[:2] and [p["from"] for p in got["points"]] == ["key", "key"]
    assert read_info(root)["rubric"] is None and read_info(root)["questions"] == two


def test_points_come_from_the_rubric_in_the_pedagogy_folder(server, root):
    """A rubric in פדגוגי holds the points (ruling A): with none of the details' own, grading takes the points from it
    (grading.load_context); with them, grading still sends it to Claude as text next to the details' numbers. Either
    way the points are not written here, and the view says so (pedagogyRubric)."""
    ped = _a_dir(root) / paths.PEDAGOGY[1]
    ped.mkdir()
    (ped / paths.RUBRIC_MD).write_text("# מחוון\n\n" + TABLE, encoding="utf-8")
    st, got = get_details(server)
    assert [(p["points"], p["from"]) for p in got["points"]] == [(20, "table")] * 5 and got["key"] is False
    assert got["pedagogyRubric"] is True
    before = info_bytes(root)
    st, got = post_details(server, points=[20] * 5)
    assert st == 400 and got["error"] == TABLE_REFUSAL and info_bytes(root) == before
    st, got = post_details(server, confirm=True)
    assert st == 200 and got["pointsConfirmed"] and "rubric" not in read_info(root)
    # with no rubric.questions of their own the questions change alone: the folder holds the points, none are asked for
    st, got = post_details(server, questions=[{"sheet": "דף קבוצות", "numbers": [11, 12, 13]}])
    assert st == 200 and len(got["labels"]) == 3 and {p["from"] for p in got["points"]} == {"table"}
    assert post_details(server, questions=[{"sheet": "דף קבוצות", "numbers": [11, 12]},
                                           {"sheet": "דף מספרים מרוכבים", "numbers": [6, 7, 8]}])[0] == 200
    # the committee's rubric.json alone (Rubric.md not rendered yet): still the rubric's, though no points are read
    (ped / paths.RUBRIC_MD).unlink()
    (ped / paths.RUBRIC_NOTES).mkdir()
    (ped / paths.RUBRIC_NOTES / paths.RUBRIC_JSON).write_text('{"questions": []}', encoding="utf-8")
    st, got = get_details(server)
    assert [(p["points"], p["from"]) for p in got["points"]] == [(None, "table")] * 5 and got["pedagogyRubric"] is True
    before = info_bytes(root)
    st, got = post_details(server, points=[20] * 5)
    assert st == 400 and got["error"] == TABLE_REFUSAL and info_bytes(root) == before
    # a points table in another file of the folder is a source too: grading reads it
    (ped / paths.RUBRIC_NOTES / paths.RUBRIC_JSON).unlink()
    (ped / "Points.md").write_text(TABLE, encoding="utf-8")
    st, got = get_details(server)
    assert [(p["points"], p["from"]) for p in got["points"]] == [(20, "table")] * 5
    assert post_details(server, points=[20] * 5)[1]["error"] == TABLE_REFUSAL and info_bytes(root) == before
    # with no table and no rubric file, nothing gives points: they are written
    (ped / "Points.md").write_text("פתרונות בלבד", encoding="utf-8")
    st, got = get_details(server)
    assert {p["from"] for p in got["points"]} == {""} and got["pedagogyRubric"] is False
    st, got = post_details(server, points=[20] * 5)
    assert st == 200 and {p["from"] for p in got["points"]} == {"rubric"} and got["pedagogyRubric"] is False
    # a rubric in the folder while the details have rubric.questions of their own: grading takes the numbers from the
    # details ("rubric") and sends Claude the folder's too, so they change only there (ruling A)
    for where, text in ((ped / paths.RUBRIC_MD, TABLE), (ped / paths.RUBRIC_NOTES / paths.RUBRIC_JSON, '{"questions": []}')):
        where.write_text(text, encoding="utf-8")
        st, got = get_details(server)
        assert [(p["points"], p["from"]) for p in got["points"]] == [(20, "rubric")] * 5 and got["pedagogyRubric"] is True
        before = info_bytes(root)
        st, got = post_details(server, points=[10, 30, 20, 20, 20])
        assert st == 400 and got["error"] == TABLE_REFUSAL and info_bytes(root) == before, where.name
        # and their questions: the rubric's questions too, changed there, with points or without
        for extra in ({}, {"points": [50, 50]}):
            st, got = post_details(server, questions=[{"sheet": "דף קבוצות", "numbers": [11, 12]}], **extra)
            assert st == 400 and got["error"] == SECTIONS_IN_RUBRIC and info_bytes(root) == before, (where.name, extra)
        st, got = post_details(server, confirm=True, rules=["PDF אחד"])   # what is not points still saves
        assert st == 200 and got["pointsConfirmed"]["by"] == "מתן" and read_info(root)["rubric"]["questions"][0]["points"] == 20
        where.unlink()


def test_a_string_rubric_moves_to_notes(server, root):
    write_info(root, {**read_info(root), "rubric": "טקסט"})
    st, got = get_details(server)
    assert {p["from"] for p in got["points"]} == {""}
    st, got = post_details(server, points=[20] * 5)
    assert st == 200
    assert read_info(root)["rubric"] == {"notes": "טקסט", "questions": [{"label": l, "points": 20} for l in LABELS]}


def test_a_rubric_by_section_shows_each_question_with_the_sum_of_its_sections(server, root):
    # every assignment of the team is like this: until 2026-12-25 the screen said none of its questions had points
    rows = [{"label": "11א", "points": 5}, {"label": "11ב", "points": 7.5}, {"label": "קבוצות 12", "points": 20}] + [{"label": l, "points": 20} for l in LABELS[2:]]
    write_info(root, {**read_info(root), "rubric": {"questions": rows}})
    got = get_details(server)[1]
    assert [(p["points"], p["from"]) for p in got["points"]] == [(12.5, "rubric")] + [(20, "rubric")] * 4
    assert got["points"][0]["parts"] == [{"label": "11א", "points": 5}, {"label": "11ב", "points": 7.5}] and "parts" not in got["points"][1]
    # details of the rubric-builder skill have no `questions`: they are read from the rows, and only shown
    d = {k: v for k, v in read_info(root).items() if k != "questions"}
    write_info(root, {**d, "rubric": {"questions": [{"label": l, "points": 25} for l in ("1א", "1ב", "2", "10א")]}})
    got = get_details(server)[1]
    assert got["questions"] == [{"sheet": "", "numbers": [1, 2, 10]}] and [(p["label"], p["points"]) for p in got["points"]] == [("1", 50), ("2", 25), ("10", 25)]
    st, got = post_details(server, rules=["PDF אחד"])
    assert st == 200 and "questions" not in read_info(root) and len(read_info(root)["rubric"]["questions"]) == 4


def test_points_keep_the_rest_of_each_question_and_follow_the_questions(server, root):
    rubric = {"notes": "הערות", "source": "ידני",
              "questions": [{"label": l, "points": 20, **({"criteria": "נימוק מלא", "deductions": [{"text": "חסר נימוק", "points": 2}]}
                                                          if i == 0 else {})} for i, l in enumerate(LABELS)]}
    write_info(root, {**read_info(root), "rubric": rubric})
    st, got = post_details(server, points=[30, 10, 20, 20, 20])
    assert st == 200
    r = read_info(root)["rubric"]
    assert r["notes"] == "הערות" and r["source"] == "ידני"
    assert r["questions"][0] == {"label": LABELS[0], "points": 30, "criteria": "נימוק מלא",
                                 "deductions": [{"text": "חסר נימוק", "points": 2}]}
    assert r["questions"][1] == {"label": LABELS[1], "points": 10}
    # the questions change while the rubric has questions: points are needed for the new labels
    two = [{"sheet": "דף קבוצות", "numbers": [11, 12]}]
    before = info_bytes(root)
    st, got = post_details(server, questions=two)
    assert st == 400 and got["error"] and info_bytes(root) == before
    st, got = post_details(server, questions=two, points=[50, 50])
    assert st == 200 and got["labels"] == LABELS[:2]
    r = read_info(root)["rubric"]
    assert [q["label"] for q in r["questions"]] == LABELS[:2] and r["questions"][0]["criteria"] == "נימוק מלא"
    assert [q["points"] for q in r["questions"]] == [50, 50] and r["notes"] == "הערות"
    # with no rubric questions, the questions change alone
    write_info(root, {**read_info(root), "rubric": None})
    st, got = post_details(server, questions=[{"sheet": "דף קבוצות", "numbers": [11]}])
    assert st == 200 and got["labels"] == [LABELS[0]] and read_info(root)["rubric"] is None


def test_points_never_erase_the_criteria_of_a_question_whose_label_goes(server, root):
    """Writing points rebuilds rubric.questions by label: a question whose label goes (a sheet renamed, say) would go
    with its criteria and deductions, so that is refused and names them; one with nothing but its points just goes."""
    extras = {LABELS[0]: {"deductions": [{"text": "חסר נימוק", "points": 2}]},
              LABELS[1]: {"criteria": "נימוק מלא", "deductions": [{"text": "חשבון", "points": 1}]},
              LABELS[2]: {"criteria": "הצגה קוטבית"}}
    write_info(root, {**read_info(root), "rubric": {"questions": [{"label": l, "points": 20, **extras.get(l, {})} for l in LABELS]}})
    renamed = [{"sheet": "דף הקבוצות", "numbers": [11, 12]}, {"sheet": "דף מספרים מרוכבים", "numbers": [6, 7, 8]}]
    before = info_bytes(root)
    st, got = post_details(server, questions=renamed, points=[20] * 5)
    assert st == 400 and got["error"] == "לסעיפים האלה יש במכוון קריטריונים והורדות שיימחקו: דף קבוצות 11, דף קבוצות 12"
    assert info_bytes(root) == before
    st, got = post_details(server, questions=[{"sheet": "דף קבוצות", "numbers": [11, 12]}], points=[50, 50])
    assert st == 400 and got["error"].endswith(": דף מספרים מרוכבים 6") and info_bytes(root) == before
    # empty criteria and deductions hold nothing to lose: the rename goes through, and the kept question keeps its own
    d = read_info(root)
    for q in d["rubric"]["questions"][:2]:
        q.update({"criteria": "", "deductions": []})
    write_info(root, d)
    st, got = post_details(server, questions=renamed, points=[20] * 5)
    assert st == 200 and got["labels"] == ["דף הקבוצות 11", "דף הקבוצות 12"] + LABELS[2:]
    qs = read_info(root)["rubric"]["questions"]
    assert qs[0] == {"label": "דף הקבוצות 11", "points": 20} and qs[2] == {"label": LABELS[2], "points": 20, "criteria": "הצגה קוטבית"}


def test_a_points_sum_other_than_the_max_grade_needs_its_own_tick(server, root):
    before = info_bytes(root)
    st, got = post_details(server, points=[20, 20, 20, 20, 25], maxGrade=100)
    assert st == 409 and got["needsSumAck"] is True and got["sum"] == 105 and got["maxGrade"] == 100, got
    assert got["error"] == ("סכום הנקודות (105) שונה מהציון המקסימלי (100): הציון יחושב באופן יחסי — "
                            "הנקודות שהתקבלו חלקי 105, כפול 100. לאשר?")
    assert info_bytes(root) == before
    st, got = post_details(server, points=[20, 20, 20, 20, 25])               # the max grade as it is (100 by default)
    assert st == 409 and got["sum"] == 105 and got["maxGrade"] == 100 and info_bytes(root) == before
    st, got = post_details(server, points=[10, 10, 10, 10, 10.5], maxGrade=60)  # the max grade after the change
    assert st == 409 and got["sum"] == 50.5 and got["maxGrade"] == 60 and info_bytes(root) == before
    st, got = post_details(server, points=[20, 20, 20, 20, 25], sumAck=True)  # said yes: grades scale by 100/105
    assert st == 200 and [p["points"] for p in got["points"]] == [20, 20, 20, 20, 25]
    # the same points or max grade sent again change nothing, so the question is not asked again
    for body in ({"points": [20, 20, 20, 20, 25]}, {"maxGrade": 100}, {"points": [20, 20, 20, 20, 25], "maxGrade": 100},
                 {"points": [20, 20, 20, 20, 25], "rules": ["PDF אחד"], "confirm": True}):
        st, got = post_details(server, **body)
        assert st == 200, (body, got)
    st, got = post_details(server, points=[20, 20, 20, 25, 20])            # the same sum, other points: asked again
    assert st == 409 and got["sum"] == 105
    # a max grade changed under the details' own points is the same mismatch
    before = info_bytes(root)
    st, got = post_details(server, maxGrade=110)
    assert st == 409 and got["needsSumAck"] is True and got["sum"] == 105 and got["maxGrade"] == 110
    assert info_bytes(root) == before
    assert post_details(server, maxGrade=105)[0] == 200
    st, got = post_details(server, points=[10] * 5, maxGrade=50)
    assert st == 200 and got["maxGrade"] == 50 and post_details(server, rules=["x"])[0] == 200


def test_a_change_of_labels_or_points_without_confirm_removes_the_confirmation(server, root):
    confirmed = lambda: get_details(server)[1]["pointsConfirmed"]
    assert post_details(server, points=[20] * 5, confirm=True)[0] == 200 and confirmed()
    for body in ({"rules": ["PDF אחד"]}, {"maxGrade": 100}, {"points": [20] * 5}, {"confirm": False, "rules": []}):
        assert post_details(server, **body)[0] == 200 and confirmed(), body   # no change of labels or points
    assert post_details(server, points=[30, 10, 20, 20, 20])[0] == 200 and confirmed() is None
    assert "points_confirmed" not in read_info(root) and read_info(root)["details_by"] == "מתן"
    assert post_details(server, confirm=True)[0] == 200 and confirmed()["by"] == "מתן"
    two = [{"sheet": "דף קבוצות", "numbers": [11, 12]}]
    assert post_details(server, questions=two, points=[50, 50])[0] == 200 and confirmed() is None
    st, got = post_details(server, questions=[{"sheet": "דף קבוצות", "numbers": [11]}], points=[100], confirm=True)
    assert st == 200 and got["pointsConfirmed"]["by"] == "מתן"


def test_a_details_file_that_cannot_be_read_or_fails_the_schema_is_never_overwritten(server, root):
    info = _a_dir(root) / paths.INFO
    for text in ("{not json", "[1, 2]", ""):
        info.write_text(text, encoding="utf-8")
        st, got = post_details(server, rules=["PDF אחד"])
        assert st == 409 and got["error"] and info.read_text(encoding="utf-8") == text, text
    # a valid file with a value the schema refuses (an id that is not a number): no write fixes or keeps it by the way
    info.write_text(json.dumps({"id": "x12", "questions": []}), encoding="utf-8")
    before = info.read_bytes()
    st, got = post_details(server, rules=["PDF אחד"])
    assert st == 400 and "מזהה" in got["error"] and info.read_bytes() == before


def test_details_of_an_unknown_assignment_or_without_the_header_are_refused(server, root):
    before = info_bytes(root)
    assert call(server, "POST", "/api/new/details", {**BODY, "rules": ["x"]})[0] == 403
    assert post_details(server, assignment="nope", rules=["x"])[0] == 404
    assert post_details(server, course=f"{COURSE}/..", rules=["x"])[0] == 404
    assert get_details(server, assignment="nope")[0] == 404
    assert get_details(server, assignment=f"../{HW}")[0] == 404
    assert info_bytes(root) == before


# ---------- the exercise sheet and the official solution (B1, B2) ----------
import base64  # noqa: E402

import pymupdf  # noqa: E402

from dashboard import new_material  # noqa: E402
from grading import grade as grading_mod  # noqa: E402

SHEET_NAME = "Exercise sheet 9 - Vector spaces.pdf"


def pdf(n):
    d = pymupdf.open()
    for i in range(1, n + 1):
        d.new_page().insert_text((72, 72), f"page {i}")
    out = d.tobytes()
    d.close()
    return out


def b64(raw):
    return base64.b64encode(raw).decode()


def page_texts(path):
    with pymupdf.open(path) as d:
        return [p.get_text().strip() for p in d]


def post_material(server, **body):
    return call(server, "POST", "/api/new/material", {**BODY, **body}, HDR)


def material_files(root):
    return {p.relative_to(_a_dir(root)).as_posix(): p.read_bytes() for p in _a_dir(root).rglob("*") if p.is_file()}


def test_a_sheet_and_a_cut_solution_round_trip(server, root):
    st, got = post_material(server, kind="sheet", fileName="sheet9.pdf", data=b64(pdf(3)), sheet=9, topic="Vector spaces")
    assert st == 200 and got["sheets"] == [{"file": SHEET_NAME, "sheet": 9, "topic": "Vector spaces"}], got
    assert got["solution"] is None and got["earlier"] == 0
    assert (_a_dir(root) / paths.PEDAGOGY[1] / SHEET_NAME).is_file() or (_a_dir(root) / paths.PEDAGOGY[0] / SHEET_NAME).is_file()
    st, got = post_material(server, kind="solution", fileName="sol.pdf", data=b64(pdf(10)), pages=[7, 3, 4])
    assert st == 200 and got["solution"]["pages"] == 3 and got["solution"]["file"] == grading_mod.SOLUTION, got
    assert page_texts(_a_dir(root) / "Official solution.pdf") == ["page 3", "page 4", "page 7"]
    st, again = call(server, "GET", f"/api/new/material?course={quote(COURSE)}&assignment={quote(HW)}")
    assert st == 200 and again == got | {"sheets": got["sheets"]}
    whole = pdf(2)
    st, got = post_material(server, kind="solution", fileName="SOL.PDF", data=b64(whole))
    assert st == 200 and got["solution"]["pages"] == 2
    assert grading_mod.pedagogy_files(_a_dir(root)) == []


def test_a_replaced_file_is_archived_not_deleted(server, root):
    a_dir = _a_dir(root)
    first, second = pdf(1), pdf(2)
    assert post_material(server, kind="sheet", fileName="a.pdf", data=b64(first), sheet=9, topic="Old topic")[0] == 200
    st, got = post_material(server, kind="sheet", fileName="a.pdf", data=b64(second), sheet=9, topic="New topic")
    assert st == 200 and [s["topic"] for s in got["sheets"]] == ["New topic"] and got["earlier"] == 1
    assert post_material(server, kind="sheet", fileName="a.pdf", data=b64(pdf(3)), sheet=10, topic="Other")[0] == 200
    assert post_material(server, kind="solution", fileName="s.pdf", data=b64(first))[0] == 200
    st, got = post_material(server, kind="solution", fileName="s.pdf", data=b64(second))
    assert st == 200
    archived = {p.name: p.read_bytes() for p in (a_dir / paths.EARLIER_MATERIAL).rglob("*.pdf")}
    assert archived == {"Exercise sheet 9 - Old topic.pdf": first, "Official solution.pdf": first}
    assert (a_dir / "Official solution.pdf").read_bytes() == second
    assert got["earlier"] == 2
    # two archives in the same second do not overwrite each other
    stamps = {p.parent.name for p in (a_dir / paths.EARLIER_MATERIAL).rglob("*.pdf")}
    assert all(len(s) >= 19 for s in stamps)
    for i in range(3):
        assert post_material(server, kind="solution", fileName="s.pdf", data=b64(pdf(3 + i)))[0] == 200
    kept = [p.read_bytes() for p in (a_dir / paths.EARLIER_MATERIAL).rglob("Official solution*.pdf")]
    assert len(kept) == 4 and second in kept and first in kept


def test_a_bad_file_is_refused_and_nothing_changes(server, root):
    ok = b64(pdf(10))
    assert post_material(server, kind="sheet", fileName="a.pdf", data=ok, sheet=1, topic="Keep")[0] == 200
    before = material_files(root)
    MAX = new_material.MAX_MATERIAL_BYTES
    big = b64(b"%PDF-" + b"0" * (MAX - 4))   # MAX + 1 bytes
    sheet = {"kind": "sheet", "sheet": 2, "topic": "T"}
    bad = [
        {**sheet, "fileName": "notes.md", "data": ok}, {**sheet, "fileName": "RULES.TXT", "data": ok},
        {**sheet, "fileName": "a.docx", "data": ok}, {**sheet, "fileName": "x.pdf", "data": b64(b"hello")},
        {**sheet, "fileName": "x.pdf", "data": ""}, {**sheet, "fileName": "x.pdf", "data": big},
        {**sheet, "fileName": "x.pdf", "data": "!!not base64!!"}, {**sheet, "fileName": "x.pdf", "data": b64(b"%PDF-1.4 broken")},
        {**sheet, "fileName": "x.pdf", "data": 5}, {**sheet, "fileName": 5, "data": ok},
        {**sheet, "fileName": "x.pdf", "data": ok, "topic": "a/b"}, {**sheet, "fileName": "x.pdf", "data": ok, "topic": "  "},
        {**sheet, "fileName": "x.pdf", "data": ok, "topic": "x" * 81}, {**sheet, "fileName": "x.pdf", "data": ok, "topic": "a\nb"},
        {**sheet, "fileName": "x.pdf", "data": ok, "sheet": 100}, {**sheet, "fileName": "x.pdf", "data": ok, "sheet": -1},
        {**sheet, "fileName": "x.pdf", "data": ok, "sheet": True}, {**sheet, "fileName": "x.pdf", "data": ok, "sheet": "2"},
        {"kind": "other", "fileName": "x.pdf", "data": ok},
        {"kind": "solution", "fileName": "x.pdf", "data": ok, "pages": [0]}, {"kind": "solution", "fileName": "x.pdf", "data": ok, "pages": [11]},
        {"kind": "solution", "fileName": "x.pdf", "data": ok, "pages": [1, 1]}, {"kind": "solution", "fileName": "x.pdf", "data": ok, "pages": "1"},
        {"kind": "solution", "fileName": "x.pdf", "data": ok, "pages": [True]},
    ]
    for body in bad:
        st, got = post_material(server, **body)
        assert st == 400 and isinstance(got["error"], str) and got["error"], (list(body.items())[:4], st, got)
        assert material_files(root) == before, body
    assert "נשלח ל-Claude" in post_material(server, **bad[0])[1]["error"]
    assert post_material(server, **bad[2])[1]["error"] == "הקובץ צריך להיות PDF"
    assert "11" in post_material(server, **bad[19 + 1])[1]["error"]
    assert post_material(server, course=COURSE, assignment="nope", kind="sheet", fileName="a.pdf", data=ok, sheet=1, topic="T")[0] == 404


def test_a_solution_is_refused_while_grading_runs(server, root, monkeypatch):
    status = {"course": COURSE, "assignment": HW, "running": True}
    monkeypatch.setattr(actions, "grade_status", lambda: dict(status))
    before = material_files(root)
    st, got = post_material(server, kind="solution", fileName="s.pdf", data=b64(pdf(2)))
    assert st == 409 and got["error"] and material_files(root) == before
    st, got = post_material(server, kind="sheet", fileName="s.pdf", data=b64(pdf(2)), sheet=3, topic="During")   # grading never reads it
    assert st == 200 and got["sheets"][0]["topic"] == "During"
    status["assignment"] = "Assignment 1"
    assert post_material(server, kind="solution", fileName="s.pdf", data=b64(pdf(2)))[0] == 200


def test_no_text_file_ever_lands_in_pedagogy(server, root):
    a_dir = _a_dir(root)
    assert post_material(server, kind="sheet", fileName="a.pdf", data=b64(pdf(1)), sheet=1, topic="T")[0] == 200
    assert any((a_dir / n).is_dir() for n in paths.PEDAGOGY)               # the folder exists, so the check below means something
    for name in ("notes.md", "rules.txt", "A.MD"):
        assert post_material(server, kind="sheet", fileName=name, data=b64(pdf(1)), sheet=1, topic="T")[0] == 400
        assert grading_mod.pedagogy_files(a_dir) == []
    assert post_material(server, kind="sheet", fileName="b.pdf", data=b64(pdf(1)), sheet=1, topic="U")[0] == 200
    assert grading_mod.pedagogy_files(a_dir) == []
    assert not [p for p in a_dir.rglob("*") if p.suffix.lower() in (".md", ".txt") and p.name != paths.README
                and p.name != "Official key.txt" and paths.EARLIER_MATERIAL not in p.parts and "פדגוגי" in p.parts]
