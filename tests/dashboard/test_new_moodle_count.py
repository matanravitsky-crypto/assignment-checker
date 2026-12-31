"""POST /api/new/moodle-count: the script that counts in Moodle, and the numbers it found (dashboard/new_moodle_count.py)."""
import json

import pytest

from moodle import moodle_count, paths
from tests.dashboard.helpers import BODY, COURSE, HDR, HW, MID, call

URL, HOME = "/api/new/moodle-count", "https://bodek-hacham.vercel.app"


def test_the_script_is_for_this_assignment_and_answers_only_this_page(server):
    st, got = call(server, "POST", URL, {**BODY, "script": True, "origin": HOME}, HDR)
    assert st == 200 and got["id"] == MID and f"id={MID}" in got["url"]
    assert f'const ORIGINS = ["{HOME}"], TOKEN = "{got["token"]}"' in got["script"]
    st, again = call(server, "POST", URL, {**BODY, "script": True, "origin": "http://127.0.0.1:8765"}, HDR)
    assert st == 200 and again["token"] != got["token"]


@pytest.mark.parametrize("origin", [None, "https://evil.example", "https://bodek-hacham.vercel.app.evil.example", "http://127.0.0.1.evil.example", 'http://localhost";x', 5])
def test_another_site_gets_no_script(server, origin):
    st, got = call(server, "POST", URL, {**BODY, "script": True, "origin": origin}, HDR)
    assert st == 400 and "script" not in got


def test_the_script_leaves_out_who_was_already_pulled(server, root):
    moodle_count.pulled((root / COURSE / HW), {"users": 9, "submitted": 9, "available": 9, "limit": 2, "taken": ["41", "42"], "read_at": 1_700_000_000_000})
    st, got = call(server, "POST", URL, {**BODY, "script": True, "origin": HOME}, HDR)
    assert st == 200 and '{"1700000000000":[41,42]}' in got["script"]
    st, got = call(server, "POST", "/api/pull", {**BODY, "script": True, "rest": True}, HDR)
    assert st == 200 and '{"1700000000000":[41,42]}' in got["script"]
    st, got = call(server, "POST", "/api/pull", {**BODY, "script": True}, HDR)          # the current site asks as it always did
    assert st == 200 and "41,42" not in got["script"]


def test_the_numbers_are_kept_and_reach_the_site(server, root):
    st, got = call(server, "POST", URL, {**BODY, "count": {"users": 50, "submitted": 40, "waiting": 12}}, HDR)
    assert st == 200 and (got["moodle"]["submitted"], got["moodle"]["waiting"]) == (40, 12)
    st, state = call(server, "GET", "/api/state")
    a = next(a for a in state["assignments"] if a["courseFolder"] == COURSE and a["folder"] == HW)
    assert a["moodle"] == got["moodle"]
    assert "Student" not in ((root / COURSE / HW) / paths.MOODLE_COUNT).read_text(encoding="utf-8")


@pytest.mark.parametrize("count", [None, {}, {"users": 5, "submitted": 6, "waiting": 0}, {"users": 5, "submitted": 4, "waiting": "1"}, [1, 2, 3]])
def test_numbers_that_are_not_a_count_are_refused(server, root, count):
    st, got = call(server, "POST", URL, {**BODY, "count": count}, HDR)
    assert st == 400 and got["error"] and not ((root / COURSE / HW) / paths.MOODLE_COUNT).exists()


def test_an_assignment_that_was_never_pulled_is_counted_by_its_link_and_not_kept(server, root):
    slot = root / COURSE / "Assignment 7"
    slot.mkdir()
    (slot / paths.INFO).write_text(json.dumps({"name": "Assignment 7"}), encoding="utf-8")
    body = {**BODY, "assignment": "Assignment 7", "origin": HOME, "script": True}
    st, got = call(server, "POST", URL, body, HDR)
    assert st == 422 and "הקישור" in got["error"]
    assert call(server, "POST", URL, {**body, "moodleId": "12x"}, HDR)[0] == 400
    st, got = call(server, "POST", URL, {**body, "moodleId": "777"}, HDR)
    assert st == 200 and got["id"] == "777"
    st, got = call(server, "POST", URL, {**BODY, "assignment": "Assignment 7", "count": {"users": 5, "submitted": 4, "waiting": 4}}, HDR)
    assert st == 200 and got["moodle"]["submitted"] == 4
    assert not (slot / paths.MOODLE_COUNT).exists()                                     # the link may be the wrong one: nothing is written yet
