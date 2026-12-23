"""GET /api/new/rubric: the state the rubric screen reads (dashboard/new_rubric.py), and how its errors are told."""
from __future__ import annotations

import json
import threading
from datetime import datetime
from http import HTTPStatus
from urllib.parse import quote

import pytest

from dashboard import new_jobs, new_rubric
from rubric import tex
from moodle import paths
from rubric import deliver, draft
from tests.dashboard.helpers import COURSE, HDR, HW, call
import pymupdf



def _pdf(path, pages: int = 1) -> None:
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 72), f"page {i}")
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    doc.close()


def _md_for(points: dict) -> str:
    """A Rubric.md as the rubric builder renders it: `rubric.json` in its first lines, then the points table."""
    rows = "\n".join(f"| {label} | {p} | א {p} |" for label, p in points.items())
    return ("# מחוון\n\n> הקובץ הזה נוצר מ-`rubric.json` על ידי הסקיל rubric-builder.\n\n## חלוקת הנקודות\n\n"
            f"| שאלה | נק' | סעיפים |\n|---|---|---|\n{rows}\n")


KEYS = {"moodleId", "materials", "file", "draft", "lock", "job", "work", "tex"}


@pytest.fixture(autouse=True)
def empty_registry():
    new_jobs._jobs.clear()
    new_jobs._ids.clear()
    yield
    for job in list(new_jobs._jobs.values()):
        job.stop.set()
    new_jobs._jobs.clear()
    new_jobs._ids.clear()


@pytest.fixture
def a_dir(root):
    return root / COURSE / HW


def state(server, course=COURSE, assignment=HW):
    return call(server, "GET", f"/api/new/rubric?course={quote(course)}&assignment={quote(assignment)}", headers=HDR)


def notes(a):
    return a / "Pedagogy" / paths.RUBRIC_NOTES if (a / "Pedagogy").is_dir() else a / "פדגוגי" / paths.RUBRIC_NOTES


def test_rubric_state_of_an_assignment(server, root):
    st, got = state(server)
    assert st == 200 and set(got) >= KEYS
    assert got["materials"]["submissions"] == 3 and got["draft"] is None
    assert got["moodleId"] == "3438636" and got["lock"] is None and got["job"] is None
    assert got["file"]["md"] is None and got["file"]["approved"] is False and got["file"]["pdf"] is False
    assert got["materials"]["sheet"] == [] and got["materials"]["solution"] is None
    assert got["materials"]["key"] is False and got["materials"]["points"] is False
    assert got["work"] == {"pages": 0, "deletesOn": None}


def test_reading_the_state_writes_nothing(server, root):
    before = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    assert state(server)[0] == 200
    assert sorted(p.relative_to(root).as_posix() for p in root.rglob("*")) == before


def test_the_materials_the_start_screen_lists(server, a_dir):
    ped = a_dir / "פדגוגי"
    _pdf(ped / "Exercise sheet 1 - Sets.pdf")
    _pdf(a_dir / "Official solution.pdf")
    info = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    info["rubric"] = {"questions": [{"label": "דף קבוצות 11", "points": 10}, {"label": "דף קבוצות 12", "points": 10},
                                    {"label": "דף מספרים מרוכבים 6", "points": 10}, {"label": "דף מספרים מרוכבים 7", "points": 10},
                                    {"label": "דף מספרים מרוכבים 8", "points": 10}]}
    info["points_confirmed"] = {"by": "מתן", "at": "2026-12-23T09:00:00"}
    (a_dir / paths.INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    got = state(server)[1]["materials"]
    assert got["sheet"] == ["Exercise sheet 1 - Sets.pdf"] and got["solution"] == "Official solution.pdf"
    assert got["points"] is True and set(got["pointsBy"].values()) == {10} and got["pointsConfirmed"]["by"] == "מתן"


def test_a_delivered_rubric_and_its_approval(server, a_dir, draft_for_hw):
    from rubric import draft
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="מתן")
    got = state(server)[1]
    assert got["file"]["md"] == "rendered" and got["file"]["pdf"] is True and got["file"]["approved"] is False
    log = notes(a_dir) / paths.RUBRIC_LOG
    log.write_text(log.read_text(encoding="utf-8").rstrip("\n") + "\n- מאושר (מתן, 2026-12-23)\n", encoding="utf-8")
    assert state(server)[1]["file"]["approved"] is True
    draft.open_draft(a_dir, "נועה")                                      # a change through the site: a changelog line, then delivery
    d = draft.draft_dir(a_dir)
    (d / paths.RUBRIC_LOG).write_text((d / paths.RUBRIC_LOG).read_text(encoding="utf-8").rstrip("\n") + "\n- סבב 2: שינוי\n",
                                      encoding="utf-8")
    deliver.deliver(a_dir, deliver.from_draft(d), by="נועה")             # a new delivery needs a new approval
    assert state(server)[1]["file"]["approved"] is False


def test_a_chat_skill_approval_before_its_delivery_shows_as_approved(server, a_dir, draft_for_hw, tmp_path):
    w = tmp_path / "work"
    (w / "agents").mkdir(parents=True)
    for src, dst in (("rubric.json", "rubric.json"), ("Rubric.md", "Rubric.md"), ("Rubric.pdf", "rubric.pdf")):
        (w / dst).write_bytes((draft_for_hw / src).read_bytes())
    (w / "CHANGELOG.md").write_text("- סבב 1: נבנה\n- מאושר (אורי, 2026-12-23)\n", encoding="utf-8")
    deliver.deliver(a_dir, deliver.from_work(w), by="אורי")
    assert state(server)[1]["file"]["approved"] is True


@pytest.fixture
def draft_for_hw(tmp_path, a_dir):
    """A draft folder for the test assignment: its labels, a rendered Rubric.md and a PDF."""
    info = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    labels = ["דף קבוצות 11", "דף קבוצות 12", "דף מספרים מרוכבים 6", "דף מספרים מרוכבים 7", "דף מספרים מרוכבים 8"]
    d = tmp_path / "draft"
    d.mkdir()
    r = {"course": "x", "max_grade": 100, "questions": [{"n": l, "points": 20, "sections": [
        {"letter": "א", "points": 20, "title": "t", "answer": "a", "steps": [{"desc": "s", "points": 20}], "errors": []}]} for l in labels]}
    (d / "rubric.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    (d / "Rubric.md").write_text(_md_for({l: 20 for l in labels}), encoding="utf-8")
    _pdf(d / "Rubric.pdf")
    (d / "Rubric PDF changelog.md").write_text("סבב 1: נבנה\n", encoding="utf-8")
    assert info["questions"]
    return d


def test_an_open_draft_is_shown(server, a_dir):
    draft.write_state(a_dir, kind="new", step="dilemmas", by="מתן", opened_at="2026-12-23T09:00:00", y=12)
    got = state(server)[1]["draft"]
    assert got["kind"] == "new" and got["step"] == "dilemmas" and got["by"] == "מתן" and got["at"] == "2026-12-23T09:00:00"
    assert got["y"] == 12 and "rendered" in got and "report" in got


def test_a_state_file_that_cannot_be_read_is_an_error_in_the_state_not_a_failure(server, a_dir):
    draft.write_state(a_dir, kind="new", step="building", by="מתן")
    (draft.draft_dir(a_dir) / draft.STATE).write_text("{not json", encoding="utf-8")
    st, got = state(server)
    assert st == 200 and set(got["draft"]) == {"error"} and "State.json" in got["draft"]["error"]
    assert set(got) >= KEYS


def test_a_run_of_another_computer_shows_as_a_lock(server, a_dir):
    folder = notes(a_dir)
    folder.mkdir(parents=True)
    (folder / paths.RUBRIC_LOCK).write_text("נועה (OTHER-PC-9) 2026-12-23 10:00", encoding="utf-8")
    got = state(server)[1]["lock"]
    assert got["who"] == "נועה (OTHER-PC-9)" and datetime.fromisoformat(got["since"])


def test_a_job_of_this_computer_is_shown_with_its_progress(server, a_dir):
    go = threading.Event()

    def work(job):
        job.step("pages", 2, 5, "מצייר עמודים")
        go.wait(10)

    new_jobs.start("build", new_jobs.key_of(a_dir), work)
    for _ in range(300):
        got = state(server)[1]["job"]
        if got and got["phase"] == "pages":
            break
    assert got["kind"] == "build" and got["running"] is True and (got["current"], got["total"]) == (2, 5)
    go.set()


def test_the_work_folder_of_this_computer_is_counted(server, a_dir):
    from rubric import work
    pages = work.pages_dir("3438636")
    pages.mkdir(parents=True)
    (pages / "0001-1.png").write_bytes(b"x")
    (pages / "0001-2.png").write_bytes(b"x")
    got = state(server)[1]["work"]
    assert got["pages"] == 2 and datetime.strptime(got["deletesOn"], "%Y-%m-%d")


# ---------- the address ----------
def test_a_bad_assignment_is_told(server):
    assert state(server, assignment="nope")[0] == 404
    assert state(server, course="2026-2027/A/Nothing")[0] == 404
    assert call(server, "GET", "/api/new/rubric", headers=HDR)[0] == 400                # no course, no assignment
    st, got = state(server, assignment="../Assignment 0")
    assert st == 404 and "error" in got and "moodleId" not in got


def test_addresses_that_are_not_here_yet_are_not_found(server):
    q = f"?course={quote(COURSE)}&assignment={quote(HW)}"
    assert call(server, "GET", "/api/new/tex/other" + q, headers=HDR)[0] == 404
    assert call(server, "GET", "/api/new/rubric/other" + q, headers=HDR)[0] == 404
    assert call(server, "POST", "/api/new/rubric", {"course": COURSE, "assignment": HW}, headers=HDR)[0] == 404
    assert call(server, "POST", "/api/new/tex", {"course": COURSE, "assignment": HW}, headers=HDR)[0] == 404
    assert new_rubric.handles("/api/new/rubric") and new_rubric.handles("/api/new/tex/x") and not new_rubric.handles("/api/new/rubrics")


# ---------- the errors, as every later route will tell them ----------
def test_errors_are_told_like_new_api_does():
    since = datetime(2026, 12, 23, 10, 5)
    body, status = new_rubric.error_of(draft.Busy("נועה (PC-2)", since))
    assert status == HTTPStatus.CONFLICT and body["who"] == "נועה (PC-2)" and body["since"] == "2026-12-23T10:05:00"
    body, status = new_rubric.error_of(draft.Conflict(["Rubric-PC.md"]))
    assert status == HTTPStatus.CONFLICT and body["names"] == ["Rubric-PC.md"]
    body, status = new_rubric.error_of(new_jobs.Running("k"))
    assert status == HTTPStatus.CONFLICT and body["error"]
    body, status = new_rubric.error_of(deliver.NotDelivered("לא נמסר"))
    assert (status, body) == (HTTPStatus.CONFLICT, {"error": "לא נמסר"})
    body, status = new_rubric.error_of(deliver.PartlyDelivered(["a"], ["b"], OSError("נעול")))
    assert status == HTTPStatus.CONFLICT and body["written"] == ["a"] and body["notWritten"] == ["b"]
    body, status = new_rubric.error_of(deliver.PointsChange(3, {"x": 50}, {"x": 45}))
    assert status == HTTPStatus.CONFLICT and (body["count"], body["now"], body["new"]) == (3, {"x": 50}, {"x": 45})
    assert new_rubric.error_of(FileNotFoundError("חסר"))[1] == HTTPStatus.NOT_FOUND
    assert new_rubric.error_of(ValueError("רע")) == ({"error": "רע"}, HTTPStatus.BAD_REQUEST)
    assert new_rubric.error_of(KeyError("x")) is None                                  # not ours: the caller raises it


# ---------- MiKTeX: /api/new/tex (Task 5) ----------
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
