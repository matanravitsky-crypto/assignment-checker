"""The Claude sign-in ends 30 days after it was made: the site says so early and renews it in one click, and a person's own
year-long key serves the grading only, never Chrome. Everything here is a fake: no test starts `claude`."""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timedelta, timezone

import pytest

from dashboard import actions
from grading import claude_cli
from moodle import claude_code, claude_driver

REAL_DRIVER, REAL_STATUS = claude_driver.ClaudeChromeDriver, claude_driver.auth_status  # tests/dashboard/conftest.py fakes both

NOW = datetime(2027, 1, 20, 12, 0, tzinfo=timezone.utc)


def iso(**ahead) -> str:
    return (datetime.now(timezone.utc) + timedelta(**ahead)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def status_run(seen: list, **data):
    """subprocess.run of `claude auth status --json` with this answer; keeps how it was called."""
    def run(cmd, **kwargs):
        seen.append((cmd, kwargs))
        return subprocess.CompletedProcess(cmd, 0, json.dumps(data), "")
    return run


@pytest.mark.parametrize("ends, day", [
    ("2027-01-29T17:31:31.328Z", "2027-01-26"),   # nine days ahead: the first of the two days Claude Code names
    ("2027-01-31T17:31:31.328Z", None),            # eleven days ahead: not yet
    ("2027-01-20T13:00:00Z", "2027-01-17"),        # today
    (None, None), ("", None), ("soon", None), ("2027-01-25", None),  # nothing, or not a time with a zone: say nothing
])
def test_ends_soon(ends, day):
    assert claude_code.ends_soon({"logged_in": True, "ends": ends}, NOW) == day
    assert claude_code.ends_soon(None, NOW) is None


def test_auth_status_passes_on_only_when_the_sign_in_ends():
    run = status_run([], loggedIn=True, loginExpiresAt="2027-01-29T17:31:31.328Z", email="someone@example.com")
    assert claude_code.auth_status(run, "claude") == {
        "logged_in": True, "message": "Claude Code מחובר.", "ends": "2027-01-29T17:31:31.328Z"}
    for data in ({"loggedIn": True}, {"loggedIn": True, "loginExpiresAt": None}):
        assert claude_code.auth_status(status_run([], **data), "claude") == {"logged_in": True, "message": "Claude Code מחובר."}
    out = claude_code.auth_status(status_run([], loggedIn=False, loginExpiresAt=None), "claude")
    assert out == {"logged_in": False, "message": claude_code.NOT_LOGGED_IN}


def test_without_a_year_key_no_run_gets_an_environment_of_its_own():
    seen = []
    claude_code.auth_status(status_run(seen, loggedIn=True), "claude")
    assert claude_code.login_env() == {} and "env" not in seen[0][1] and claude_code.has_year_key() is False


def test_chrome_and_the_sign_in_check_never_see_the_year_key(monkeypatch, tmp_path):
    monkeypatch.setenv(claude_code.YEAR_KEY, "a-key")
    monkeypatch.setenv("SOMETHING_ELSE", "1")
    seen = []
    REAL_STATUS(status_run(seen, loggedIn=False), "claude")
    REAL_DRIVER(run=status_run(seen), claude="claude").execute("claude", "x", tmp_path, {}, 1, 5)
    assert len(seen) == 2
    for _, kwargs in seen:
        assert claude_code.YEAR_KEY not in kwargs["env"] and kwargs["env"]["SOMETHING_ELSE"] == "1"


def test_the_year_key_serves_the_grading_when_the_sign_in_ended(monkeypatch):
    signed_out = {"logged_in": False, "message": claude_code.NOT_LOGGED_IN}
    for m in (claude_code, claude_driver):
        monkeypatch.setattr(m, "find_claude", lambda: "claude")
        monkeypatch.setattr(m, "auth_status", lambda *a, **k: signed_out)
    monkeypatch.setattr(actions, "_moodle_cache", None)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert (actions.grading_via(), claude_cli.available()) == (None, False)
    monkeypatch.setenv(claude_code.YEAR_KEY, "a-key")
    assert (actions.grading_via(), actions.quick_via(), claude_cli.available()) == ("code", "code", True)
    assert actions.moodle_status()["logged_in"] is False  # Chrome still needs the person's own sign-in


@pytest.fixture
def login(monkeypatch):
    """The background `claude auth login`: what was started, and nothing really runs."""
    made = []
    monkeypatch.setattr(claude_driver, "find_claude", lambda: "claude")
    monkeypatch.setattr(actions._login, "start", lambda cmd, restart=False: made.append(cmd) or True)
    return made


def test_a_sign_in_that_ends_soon_can_be_renewed_and_a_fresh_one_is_left_alone(monkeypatch, login):
    state = {"logged_in": True, "message": "x", "ends": iso(days=20)}
    monkeypatch.setattr(claude_driver, "auth_status", lambda *a, **k: state)
    assert actions.start_claude_login()["started"] is False and login == []
    state["ends"] = iso(days=4)
    assert actions.start_claude_login(restart=True)["started"] is True and login == [["claude", "auth", "login"]]


def test_the_site_hears_the_day_only_when_it_is_close(monkeypatch):
    monkeypatch.setattr(actions, "quick_status", lambda: {"logged_in": True, "ends": iso(days=4)})
    assert actions.claude_ends_soon() == (datetime.now(timezone.utc) + timedelta(days=1)).date().isoformat()
    for key in (claude_code.YEAR_KEY, "ANTHROPIC_API_KEY"):  # a key of their own: nothing to renew, so no reminder
        with monkeypatch.context() as m:
            m.setattr(claude_driver, "find_claude", lambda: "claude")
            m.setenv(key, "a-key")
            assert actions.claude_ends_soon() is None
    monkeypatch.setattr(actions, "quick_status", lambda: {"logged_in": True, "ends": iso(days=25)})
    assert actions.claude_ends_soon() is None
    monkeypatch.setattr(actions, "quick_status", lambda: None)  # not known yet
    assert actions.claude_ends_soon() is None
