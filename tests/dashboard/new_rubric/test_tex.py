"""/api/new/tex: MiKTeX on this computer, its install and its check."""
from __future__ import annotations

import threading
from urllib.parse import quote

from dashboard import new_jobs
from rubric import tex
from tests.dashboard.helpers import COURSE, HDR, HW, call
from tests.dashboard.new_rubric.helpers import state


def _wait(server, done, path="/api/new/tex"):
    for _ in range(400):
        got = call(server, "GET", path, headers=HDR)[1]
        if done(got):
            return got
        threading.Event().wait(0.02)
    raise AssertionError(got)


def test_the_tex_state_without_miktex(server):
    status, got = call(server, "GET", "/api/new/tex", headers=HDR)
    assert status == 200 and (got["found"], got["checked"], got["ok"]) == (False, False, False)
    assert got["message"] == tex.MISSING and got["install"] is None and got["check"] is None
    assert state(server)[1]["tex"] == got                                      # the rubric state carries the same view


def test_the_tex_state_of_a_computer_with_a_checked_miktex(server, monkeypatch):
    monkeypatch.setattr(tex, "ready", lambda: {"found": True, "checked": True, "ok": True, "message": "MiKTeX מוכן"})
    got = call(server, "GET", "/api/new/tex", headers=HDR)[1]
    assert (got["found"], got["checked"], got["ok"], got["message"]) == (True, True, True, "MiKTeX מוכן")


def test_install_needs_a_yes(server, monkeypatch):
    started = []
    monkeypatch.setattr(tex, "install", lambda job: started.append(job) or {"ok": True})
    for body in ({}, {"yes": False}, {"yes": "true"}, {"yes": 1}):
        status, got = call(server, "POST", "/api/new/tex/install", body, headers=HDR)
        assert status == 400 and got["error"], body
    assert started == [] and new_jobs.running_jobs() == []
    status, got = call(server, "POST", "/api/new/tex/install", {"yes": True}, headers=HDR)
    assert status == 202 and got["install"]["kind"] == "tex-install"
    _wait(server, lambda g: g["install"] and not g["install"]["running"])
    assert len(started) == 1


def test_a_second_install_while_one_runs_is_a_conflict_and_the_job_is_not_the_assignments(server, monkeypatch, a_dir):
    go = threading.Event()
    def slow_install(job):
        job.step("install", 1, 3, "מתקין")
        go.wait(10)
        return {"ok": True}
    monkeypatch.setattr(tex, "install", slow_install)
    assert call(server, "POST", "/api/new/tex/install", {"yes": True}, headers=HDR)[0] == 202
    got = _wait(server, lambda g: g["install"] and g["install"]["phase"] == "install")
    assert got["install"]["running"] is True and got["install"]["message"] == "מתקין"
    status, err = call(server, "POST", "/api/new/tex/install", {"yes": True}, headers=HDR)
    assert status == 409 and err["error"]
    assert call(server, "POST", "/api/new/tex/check", {}, headers=HDR)[0] == 409       # no check while it installs
    assert state(server)[1]["job"] is None and new_jobs.running_jobs() == ["rubric tex-install"]   # the self-update waits for it
    go.set()
    got = _wait(server, lambda g: not g["install"]["running"])
    assert got["install"]["error"] == "" and got["install"]["result"] == {"ok": True}


def test_a_failed_install_shows_its_error(server, monkeypatch):
    def fail(job):
        raise RuntimeError("ההתקנה נכשלה: winget")
    monkeypatch.setattr(tex, "install", fail)
    call(server, "POST", "/api/new/tex/install", {"yes": True}, headers=HDR)
    got = _wait(server, lambda g: g["install"] and not g["install"]["running"])
    assert got["install"]["error"] == "ההתקנה נכשלה: winget"


def test_the_check_runs_in_the_background_and_the_state_follows(server, monkeypatch):
    seen = []
    monkeypatch.setattr(tex, "check", lambda: seen.append(1) or {"found": True, "checked": True, "ok": True, "message": "MiKTeX מוכן"})
    status, got = call(server, "POST", "/api/new/tex/check", {}, headers=HDR)
    assert status == 202 and got["check"]["kind"] == "tex-check"
    got = _wait(server, lambda g: g["check"] and not g["check"]["running"])
    assert seen == [1] and got["check"]["result"]["ok"] is True and got["check"]["error"] == ""


def test_an_address_with_a_course_names_a_course_that_exists(server):
    q = f"?course={quote(COURSE)}&assignment={quote(HW)}"
    assert call(server, "GET", "/api/new/tex" + q, headers=HDR)[0] == 200
    assert call(server, "GET", "/api/new/tex?course=2026-2027/A/Nothing&assignment=x", headers=HDR)[0] == 404
