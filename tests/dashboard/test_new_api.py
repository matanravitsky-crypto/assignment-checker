"""/api/new/: the endpoints of the new interface (who went over which work, the course's settings)."""
from __future__ import annotations

from urllib.parse import quote

from tests.dashboard.helpers import BODY, COURSE, HDR, HW, call, hw

# the keys of one assignment in /api/state, copied from dashboard/actions._assignment_view on 2026-12-21
ASSIGNMENT_KEYS = sorted([
    "id", "courseId", "course", "courseFolder", "folder", "title", "n", "due", "questions", "questionLabels",
    "pulledAt", "returnedAt", "moodleId", "gradedAt", "rubric", "noRubric", "maxGrade", "coursePolicy", "solution",
    "rubricFile", "officialKey", "notes", "rules", "warnings", "subs", "log", "owners", "copying", "gradesToSend",
    "sig"])  # "sig" is added to each view when /api/state is built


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


def test_course_name_is_resolved_only_to_a_course_folder(server):
    for bad in ("..", "../x", "a/b", "a\\b", "Nope", ""):
        st, got = call(server, "GET", "/api/new/course-settings?course=" + quote(bad, safe=""))
        assert st == 404 and got["error"], bad
        st, got = call(server, "POST", "/api/new/course-settings", {"course": bad, "settings": {}}, HDR)
        assert st == 404, bad


def test_a_write_without_the_header_is_refused(server):
    assert call(server, "POST", "/api/new/reviewed", {**BODY, "numbers": ["0001"], "seen": True})[0] == 403
    assert call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {}})[0] == 403


def test_an_unknown_new_path_is_404(server):
    assert call(server, "GET", "/api/new/nothing")[0] == 404
    assert call(server, "POST", "/api/new/nothing", {}, HDR)[0] == 404


def test_the_state_endpoint_is_unchanged(server):
    st, state = call(server, "GET", "/api/state")
    assert st == 200
    assert sorted(hw(state)) == ASSIGNMENT_KEYS
