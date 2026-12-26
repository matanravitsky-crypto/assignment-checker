"""GET /api/new/rubric: the state the rubric screen reads (dashboard/new_rubric_state.py), and how errors are told."""
from __future__ import annotations

import json
import threading
from datetime import datetime
from http import HTTPStatus
from urllib.parse import quote

from dashboard import new_jobs, new_rubric, new_rubric_errors, new_rubric_state
from moodle import paths
from rubric import deliver, draft
from tests.dashboard.helpers import COURSE, HDR, HW, call
from tests.dashboard.new_rubric.helpers import _pdf, notes, state


KEYS = {"moodleId", "materials", "file", "draft", "lock", "job", "work", "tex"}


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


def test_errors_are_told_like_new_api_does():
    since = datetime(2026, 12, 23, 10, 5)
    body, status = new_rubric_errors.error_of(draft.Busy("נועה (PC-2)", since))
    assert status == HTTPStatus.CONFLICT and body["who"] == "נועה (PC-2)" and body["since"] == "2026-12-23T10:05:00"
    body, status = new_rubric_errors.error_of(draft.Conflict(["Rubric-PC.md"]))
    assert status == HTTPStatus.CONFLICT and body["names"] == ["Rubric-PC.md"]
    body, status = new_rubric_errors.error_of(new_jobs.Running("k"))
    assert status == HTTPStatus.CONFLICT and body["error"]
    body, status = new_rubric_errors.error_of(deliver.NotDelivered("לא נמסר"))
    assert (status, body) == (HTTPStatus.CONFLICT, {"error": "לא נמסר"})
    body, status = new_rubric_errors.error_of(deliver.PartlyDelivered(["a"], ["b"], OSError("נעול")))
    assert status == HTTPStatus.CONFLICT and body["written"] == ["a"] and body["notWritten"] == ["b"]
    body, status = new_rubric_errors.error_of(deliver.PointsChange(3, {"x": 50}, {"x": 45}))
    assert status == HTTPStatus.CONFLICT and (body["count"], body["now"], body["new"]) == (3, {"x": 50}, {"x": 45})
    assert new_rubric_errors.error_of(FileNotFoundError("חסר"))[1] == HTTPStatus.NOT_FOUND
    assert new_rubric_errors.error_of(ValueError("רע")) == ({"error": "רע"}, HTTPStatus.BAD_REQUEST)
    assert new_rubric_errors.error_of(KeyError("x")) is None                                  # not ours: the caller raises it


def test_a_poll_that_meets_a_file_being_replaced_is_answered_after_a_moment(server, a_dir, monkeypatch):
    real, refused = new_rubric_state.state, []

    def state_once_denied(root, a):
        if not refused:
            refused.append(1)
            raise PermissionError(13, "Permission denied")        # the build replaces Assignment details.json at this instant
        return real(root, a)
    monkeypatch.setattr(new_rubric_state, "state", state_once_denied)
    st, got = state(server)
    assert st == 200 and refused == [1] and got["moodleId"] == "3438636"
