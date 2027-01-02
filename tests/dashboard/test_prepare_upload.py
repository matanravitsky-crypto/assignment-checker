"""The preparation of an upload in the background (actions.start_prepare): it belongs to the server, not to the page."""
import threading
import time

import pytest

from dashboard import actions

from tests.dashboard.helpers import BODY, COURSE, HDR, HW, call


@pytest.fixture(autouse=True)
def clean():
    actions.forget_prepare()
    yield
    done()
    actions.forget_prepare()


def done():
    end = time.time() + 10
    while actions.prepare_status()["running"] and time.time() < end:
        time.sleep(0.01)
    return actions.prepare_status()


def test_the_page_sees_the_percent_and_then_the_ready_batch(server, monkeypatch):
    go, calls = threading.Event(), []

    def prepare(root, course, assignment, by_script, on_progress):
        calls.append(assignment)
        on_progress(0.4)
        on_progress(0.3)  # another thread, late: the percent never goes back
        go.wait(5)
        return {"id": "b1", "zips": [{"name": "x"}], "files": 1, "grades": 0}
    monkeypatch.setattr(actions, "prepare_send", prepare)
    assert call(server, "POST", "/api/upload/prepare/start", BODY, HDR)[0] == 202
    while actions.prepare_status()["percent"] < 40:
        time.sleep(0.01)
    st, now = call(server, "GET", "/api/upload/preparing", None, HDR)
    assert st == 200 and now["running"] and now["percent"] == 40
    st, again = call(server, "POST", "/api/upload/prepare/start", BODY, HDR)  # a second click
    assert st == 202 and again["percent"] == 40 and calls == [HW]
    assert call(server, "POST", "/api/upload/prepare", BODY, HDR)[0] == 409   # no other step meanwhile
    assert "prepare upload" in actions.running_jobs()                         # the self-update waits
    go.set()
    end = done()
    assert end["batch"]["id"] == "b1" and end["percent"] == 100
    assert call(server, "GET", "/api/upload/preparing", None, HDR)[1]["batch"]["id"] == "b1"  # after a reload too


def test_a_failure_is_told_and_the_next_click_starts_again(server, monkeypatch):
    def refuse(*a, **k):
        raise actions.UserError("אין טבלת מפתח")
    monkeypatch.setattr(actions, "prepare_send", refuse)
    for _ in range(2):
        assert call(server, "POST", "/api/upload/prepare/start", BODY, HDR)[0] == 202
        assert done()["error"] == "אין טבלת מפתח" and actions.prepare_status()["batch"] is None
        time.sleep(0.02)


def test_an_assignment_that_is_not_there_leaves_nothing_locked(server):
    assert call(server, "POST", "/api/upload/prepare/start", {"course": COURSE, "assignment": "nope"}, HDR)[0] == 404
    assert call(server, "POST", "/api/upload/prepare/start", {"course": COURSE, "assignment": "nope"}, HDR)[0] == 404


def test_no_script_when_nothing_waits_for_one(server):
    assert call(server, "POST", "/api/upload/paste", BODY, HDR)[0] == 409
