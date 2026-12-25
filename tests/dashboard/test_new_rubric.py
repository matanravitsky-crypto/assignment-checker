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


# ---------- the table editor, reopening and approve (Task 6) ----------
LABELS5 = ["דף קבוצות 11", "דף קבוצות 12", "דף מספרים מרוכבים 6", "דף מספרים מרוכבים 7", "דף מספרים מרוכבים 8"]


def rubric_of(points=(20, 20, 20, 20, 20)) -> dict:
    """A made-up rubric.json for the test assignment's five labels (one section each, two steps)."""
    return {"course": "x", "max_grade": 100, "questions": [{"n": label, "points": p, "sections": [
        {"letter": "א", "points": p, "title": "t", "answer": "a",
         "steps": [{"desc": "שלב ראשון", "points": p - 5}, {"desc": "שלב שני", "points": 5}],
         "errors": [{"desc": "טעות", "type": "חישוב", "regular": "2", "strict": "3"}]}]} for label, p in zip(LABELS5, points)]}


class Render:
    """pdf.render without TeX: Rubric.md from the skill's render_md.py and a one-page Rubric.pdf; `fail` makes it raise."""
    fail = None

    def __call__(self, r, out):
        from rubric import skill
        if self.fail is not None:
            raise self.fail
        out.mkdir(parents=True, exist_ok=True)
        (out / "Rubric.md").write_text(skill.load("render_md").render(r), encoding="utf-8")
        _pdf(out / "Rubric.pdf")
        return out / "Rubric.md", out / "Rubric.pdf"


@pytest.fixture
def render(monkeypatch):
    from rubric import pdf
    fake = Render()
    monkeypatch.setattr(pdf, "render", fake)
    return fake


def set_points(a_dir, points=20):
    info = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    info["rubric"] = {"questions": [{"label": l, "points": points} for l in LABELS5]}
    (a_dir / paths.INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def hw_draft(a_dir, render):
    """A built draft for the test assignment (the details give each label 20 points), rendered from its rubric.json."""
    set_points(a_dir)
    r = rubric_of()
    sha = draft.save_rubric(a_dir, r)
    render(r, draft.draft_dir(a_dir))
    draft.write_state(a_dir, kind="built", step="approve", by="מתן", opened_at="2026-12-23T09:00:00", rendered_from=sha)
    return r


def table_url(course=COURSE, assignment=HW):
    return f"/api/new/rubric/table?course={quote(course)}&assignment={quote(assignment)}"


def act(server, what, **body):
    return call(server, "POST", f"/api/new/rubric/{what}", {"course": COURSE, "assignment": HW, **body}, headers=HDR)


def finished(server, kind="approve"):
    """The job's final view. It waits on the registry, not on HTTP polls: a build or an approval replaces Assignment details.json
    (the first publish writes the standard options through a temp file), and on Windows a request that has the file open at that
    instant makes the replace fail. One request after the job has ended."""
    for _ in range(1500):
        jobs = [j for j in list(new_jobs._jobs.values()) if j.kind == kind]
        if jobs and not any(j.running for j in jobs):
            job = state(server)[1]["job"]
            if job and job["kind"] == kind and not job["running"]:
                return job
        threading.Event().wait(0.02)
    raise AssertionError(state(server)[1]["job"])




def test_the_table_of_a_draft_with_its_points_and_pdf(server, a_dir, hw_draft):
    st, got = call(server, "GET", table_url(), headers=HDR)
    assert st == 200 and got["rubric"] == hw_draft and got["problems"] == [] and got["warnings"] == []
    assert got["points"] == {l: 20 for l in LABELS5} and got["rendered"] is True
    assert got["matches"] == [[{"label": l, "letter": ""}] for l in LABELS5]                  # question-level labels: no letter
    assert got["pdf"].endswith("/Draft/Rubric.pdf") and call(server, "GET", f"/api/file?path={quote(got['pdf'])}", headers=HDR)[0] == 200


LA1 = {"8א": 7, "8ב": 8, "11א": 7, "11ב": 7, "11ג": 7}    # made-up points; the shape of LA1's labels, no sheet name (Ruling L1b)


def la1_rubric(extra_11: bool = False) -> dict:
    """A valid rubric.json for LA1-style labels: n "וקטורים 8" (א, ב) and "וקטורים 11" (א, ב, ג, and ד when asked)."""
    sec = lambda letter, p: {"letter": letter, "points": p, "title": "t", "answer": "a",
                             "steps": [{"desc": "שלב ראשון", "points": p - 2}, {"desc": "שלב שני", "points": 2}],
                             "errors": [{"desc": "טעות", "type": "חישוב", "regular": "1", "strict": "2"}]}
    q8 = {"n": "וקטורים 8", "points": 15, "sections": [sec("א", 7), sec("ב", 8)]}
    s11 = [sec(x, 7) for x in "אבג"] + ([sec("ד", 5)] if extra_11 else [])
    q11 = {"n": "וקטורים 11", "points": sum(s["points"] for s in s11), "sections": s11}
    return {"course": "x", "max_grade": q8["points"] + q11["points"], "questions": [q8, q11]}


def la1_draft(a_dir, render, labels: dict, r: dict) -> None:
    info = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    info["max_grade"] = sum(labels.values())
    info["rubric"] = {"questions": [{"label": l, "points": p} for l, p in labels.items()]}
    (a_dir / paths.INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    sha = draft.save_rubric(a_dir, r)
    render(r, draft.draft_dir(a_dir))
    draft.write_state(a_dir, kind="built", step="approve", by="מתן", opened_at="2026-12-23T09:00:00", rendered_from=sha)


def test_the_table_of_an_la1_style_assignment_says_which_section_each_label_is(server, a_dir, render):
    la1_draft(a_dir, render, LA1, la1_rubric())
    st, got = call(server, "GET", table_url(), headers=HDR)
    assert st == 200 and got["problems"] == [] and got["warnings"] == [] and got["coverage"] == []
    assert got["points"] == LA1
    assert got["matches"] == [[{"label": "8א", "letter": "א"}, {"label": "8ב", "letter": "ב"}],
                              [{"label": "11א", "letter": "א"}, {"label": "11ב", "letter": "ב"}, {"label": "11ג", "letter": "ג"}]]


def test_the_table_tells_a_section_with_no_label_and_a_label_with_no_section_as_warnings(server, a_dir, render):
    la1_draft(a_dir, render, {**LA1, "12א": 6}, la1_rubric(extra_11=True))
    st, got = call(server, "GET", table_url(), headers=HDR)
    lines = ["סעיף ד של וקטורים 11 במחוון ואין לו שאלה בפרטי המטלה", "12א בפרטי המטלה ואין לו סעיף במחוון"]
    assert st == 200 and got["problems"] == [] and got["coverage"] == lines and got["warnings"][:2] == lines
    assert [m["label"] for m in got["matches"][1]] == ["11א", "11ב", "11ג"]                  # ד has no label: nothing to compare
    st, saved = act(server, "table", rubric=got["rubric"])                                     # warnings never stop a save
    assert st == 200 and saved["saved"] is True and saved["warnings"][:2] == lines


def test_only_the_drafts_pdf_is_served_from_the_draft_folder(server, a_dir, hw_draft):
    got = call(server, "GET", table_url(), headers=HDR)[1]["pdf"]
    folder = got.rsplit("/", 1)[0]
    for name in ("rubric.json", "Rubric.md", "State.json"):
        assert call(server, "GET", f"/api/file?path={quote(folder + '/' + name)}", headers=HDR)[0] == 404


def test_the_table_needs_a_draft(server, a_dir):
    st, got = call(server, "GET", table_url(), headers=HDR)
    assert st == 404 and "טיוטה" in got["error"]


def test_saving_the_table_renders_it_and_the_state_follows(server, a_dir, hw_draft):
    r = rubric_of((15, 25, 20, 20, 20))
    st, got = act(server, "table", rubric=r)
    assert st == 200 and got["saved"] is True and got["rendered"] is True and got["error"] == ""
    assert got["warnings"] == ["דף קבוצות 11: 15 בטבלה, 20 בפרטי המטלה", "דף קבוצות 12: 25 בטבלה, 20 בפרטי המטלה"]
    assert draft.read_rubric(a_dir) == r and state(server)[1]["draft"]["rendered"] is True


def test_a_failed_render_is_told_and_the_state_says_the_pdf_is_not_the_table(server, a_dir, hw_draft, render):
    from rubric import pdf
    render.fail = pdf.RenderFailed("missing", "MiKTeX חסר במחשב הזה")
    r = rubric_of((15, 25, 20, 20, 20))
    st, got = act(server, "table", rubric=r)
    assert st == 200 and got["saved"] is True and got["rendered"] is False and "MiKTeX" in got["error"]
    assert draft.read_rubric(a_dir) == r and state(server)[1]["draft"]["rendered"] is False
    render.fail = None
    assert act(server, "render") == (200, {"rendered": True, "error": ""})
    assert state(server)[1]["draft"]["rendered"] is True


def test_a_table_that_is_refused_says_why_and_writes_nothing(server, a_dir, hw_draft):
    bad = rubric_of()
    bad["questions"][0]["sections"][0]["steps"][0]["points"] = 1
    before = (draft.draft_dir(a_dir) / paths.RUBRIC_JSON).read_bytes()
    st, got = act(server, "table", rubric=bad)
    assert st == 400 and "שלבים מסתכמים" in got["error"]
    assert (draft.draft_dir(a_dir) / paths.RUBRIC_JSON).read_bytes() == before
    assert act(server, "table", rubric="not a rubric")[0] == 400 and act(server, "table")[0] == 400


def test_a_table_save_during_anothers_build_is_a_409_with_who_and_since(server, a_dir, hw_draft):
    (notes(a_dir) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    before = (draft.draft_dir(a_dir) / paths.RUBRIC_JSON).read_bytes()
    st, got = act(server, "table", rubric=rubric_of((15, 25, 20, 20, 20)))
    assert st == 409 and got["who"] == "נועה (OTHER-PC-9)" and got["since"]
    assert (draft.draft_dir(a_dir) / paths.RUBRIC_JSON).read_bytes() == before


def test_a_rubric_is_opened_for_editing_and_then_the_draft_is_the_approved_one(server, a_dir, draft_for_hw, render):
    assert act(server, "open")[0] == 400                                                   # nothing delivered: nothing to open
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="מתן", line="- מאושר (מתן, 2026-12-23)")
    assert state(server)[1]["file"]["approved"] is True
    st, got = act(server, "open")
    assert st == 200 and got["draft"]["kind"] == "reopened" and got["draft"]["step"] == "approve" and got["draft"]["by"] == "מתן"
    assert state(server)[1]["draft"]["kind"] == "reopened"
    assert act(server, "open")[0] == 200                                                   # again: the same draft, untouched
    assert call(server, "GET", table_url(), headers=HDR)[1]["rubric"]["questions"][0]["n"] == LABELS5[0]


def test_the_step_of_the_draft_is_moved_only_to_a_known_one(server, a_dir, hw_draft):
    st, got = act(server, "step", step="samples")
    assert st == 200 and got["draft"]["step"] == "samples" == state(server)[1]["draft"]["step"]
    for step in ("building", "", None, 3):
        assert act(server, "step", step=step)[0] == 400
    assert state(server)[1]["draft"]["step"] == "samples"


def test_a_step_without_a_draft_is_refused(server, a_dir):
    assert act(server, "step", step="approve")[0] == 400 and not draft.draft_dir(a_dir).exists()


def _grade_three(a_dir):
    from moodle import grades
    grades.write_file(a_dir / "Grades.csv", {f"{n:04d}": {"grade": "80", "feedback": "x"} for n in (1, 2, 3)})


def test_approve_asks_for_the_count_when_the_points_change_and_then_delivers(server, root, a_dir, hw_draft):
    from dashboard import actions
    from rubric import work
    _grade_three(a_dir)                                                                    # three works graded on the old points
    assert act(server, "table", rubric=rubric_of((15, 25, 20, 20, 20)))[1]["rendered"] is True
    pages = work.pages_dir("3438636")
    pages.mkdir(parents=True)
    (pages / "0001-1.png").write_bytes(b"x")
    st, got = act(server, "approve")
    assert st == 409 and got["pointsChange"]["count"] == 3 and "3" in got["error"]
    assert got["pointsChange"]["now"]["דף קבוצות 11"] == 20 and got["pointsChange"]["new"]["דף קבוצות 11"] == 15
    assert act(server, "approve", confirmPoints=2)[0] == 409 and act(server, "approve", confirmPoints="3")[0] == 400
    assert state(server)[1]["job"] is None and draft.draft_dir(a_dir).is_dir()              # nothing started
    st, got = act(server, "approve", confirmPoints=3)
    assert st == 202 and got["job"]["kind"] == "approve"
    job = finished(server)
    assert job["error"] == "" and job["result"]["line"].startswith("- מאושר (מתן, ") and "Rubric.md" in job["result"]["delivered"]
    now = state(server)[1]
    assert now["draft"] is None and now["file"]["approved"] is True and now["work"]["pages"] == 0
    assert actions.rubric_file_state(a_dir, root)["approved"] is True                       # the site's old reader sees it too
    assert not pages.exists() and not (notes(a_dir) / paths.RUBRIC_LOCK).exists()


def test_approve_is_refused_before_a_job_when_the_pdf_is_of_an_older_table(server, a_dir, hw_draft, render):
    from rubric import pdf
    render.fail = pdf.RenderFailed("tex", "! Emergency stop")
    assert act(server, "table", rubric=rubric_of((20, 20, 20, 20, 20)) | {"course": "y"})[1]["rendered"] is False
    st, got = act(server, "approve")
    assert st == 409 and "לא נבנו מהטבלה האחרונה" in got["error"] and state(server)[1]["job"] is None


def test_approve_is_refused_while_another_computer_builds(server, a_dir, hw_draft):
    (notes(a_dir) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    st, got = act(server, "approve")
    assert st == 409 and "נועה (OTHER-PC-9)" in got["error"] and state(server)[1]["job"] is None


def test_a_refusal_only_the_delivery_finds_reaches_the_screen_as_the_jobs_error(server, a_dir, hw_draft):
    (a_dir / paths.OFFICIAL_KEY_TEXT).write_text("המכוון", encoding="utf-8")
    info = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    info["official_key_points"] = {l: 20 for l in LABELS5}
    (a_dir / paths.INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    draft.save_rubric(a_dir, rubric_of((15, 25, 20, 20, 20)))                              # a table the key does not agree with
    draft.write_state(a_dir, rendered_from=draft.rubric_sha(a_dir))
    st, got = act(server, "approve", confirmPoints=0)                                       # precheck does not know the key's rule
    assert st == 202
    job = finished(server)
    assert "המכוון הרשמי" in job["error"] and job["result"] is None
    assert state(server)[1]["draft"]["step"] == "approve" and draft.draft_dir(a_dir).is_dir()


def test_approving_a_delivered_chat_rubric_only_writes_the_line(server, root, a_dir, draft_for_hw):
    from dashboard import actions
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="אורי")
    assert actions.rubric_file_state(a_dir, root)["approved"] is False and state(server)[1]["draft"] is None
    st, got = act(server, "approve")
    assert st == 202
    job = finished(server)
    assert job["error"] == "" and job["result"]["delivered"] == []
    assert state(server)[1]["file"]["approved"] is True and actions.rubric_file_state(a_dir, root)["approved"] is True


def test_approving_with_nothing_delivered_is_refused(server, a_dir):
    st, got = act(server, "approve")
    assert st == 202                                                                         # the job says it, in the screen's own place
    assert "אין מחוון" in finished(server)["error"]


def test_discard_needs_a_yes_and_throws_the_draft_away(server, a_dir, hw_draft, draft_for_hw):
    for body in ({}, {"yes": False}, {"yes": "true"}):
        assert act(server, "discard", **body)[0] == 400
    assert draft.draft_dir(a_dir).is_dir()
    st, got = act(server, "discard", yes=True)
    assert st == 200 and got["draft"] is None and not draft.draft_dir(a_dir).exists()
    assert act(server, "discard", yes=True)[0] == 200                                        # nothing left: still fine


def test_discard_leaves_the_delivered_rubric_alone(server, a_dir, draft_for_hw):
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="מתן")
    draft.open_draft(a_dir, "נועה")
    delivered = [draft.pedagogy_dir(a_dir) / "Rubric.md", draft.pedagogy_dir(a_dir) / "Rubric.pdf", draft.notes_dir(a_dir) / paths.RUBRIC_JSON]
    before = [p.read_bytes() for p in delivered]
    assert act(server, "discard", yes=True)[0] == 200 and not draft.draft_dir(a_dir).exists()
    assert [p.read_bytes() for p in delivered] == before


def test_discard_is_refused_while_another_computer_builds_and_while_a_job_runs_here(server, a_dir, hw_draft):
    lock = notes(a_dir) / paths.RUBRIC_LOCK
    lock.write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    st, got = act(server, "discard", yes=True)
    assert st == 409 and got["who"] == "נועה (OTHER-PC-9)" and draft.draft_dir(a_dir).is_dir()
    lock.unlink()
    go = threading.Event()
    new_jobs.start("build", new_jobs.key_of(a_dir), lambda job: go.wait(10))
    st, got = act(server, "discard", yes=True)
    assert st == 409 and got["error"] and draft.draft_dir(a_dir).is_dir()
    go.set()


def test_a_draft_folder_without_a_state_file_is_an_orphan_that_can_be_thrown_away(server, a_dir):
    (draft.draft_dir(a_dir)).mkdir(parents=True)
    (draft.draft_dir(a_dir) / "rubric.json").write_text("{}", encoding="utf-8")
    assert state(server)[1]["draft"] == {"orphan": True}
    assert act(server, "open")[0] == 400                                                     # open_draft refuses it, as before
    assert act(server, "discard", yes=True)[0] == 200 and state(server)[1]["draft"] is None


def test_an_unreadable_state_file_can_be_thrown_away_too(server, a_dir):
    draft.write_state(a_dir, kind="new", step="building", by="מתן")
    (draft.draft_dir(a_dir) / draft.STATE).write_text("{not json", encoding="utf-8")
    assert "error" in state(server)[1]["draft"]
    assert act(server, "discard", yes=True)[0] == 200 and state(server)[1]["draft"] is None


def test_the_state_says_rendered_only_for_the_table_as_it_is(server, a_dir, hw_draft):
    assert state(server)[1]["draft"]["rendered"] is True
    draft.write_state(a_dir, rendered_from="0" * 64)
    assert state(server)[1]["draft"]["rendered"] is False
    draft.write_state(a_dir, rendered_from="imported")
    assert state(server)[1]["draft"]["rendered"] is True
    draft.write_state(a_dir, rendered_from=None)
    assert state(server)[1]["draft"]["rendered"] is False


def test_the_table_routes_are_listed_as_full_strings():
    import re
    from pathlib import Path
    text = Path(new_rubric.__file__).read_text(encoding="utf-8")
    for route in ("table", "open", "render", "step", "approve", "discard"):
        assert f'"/api/new/rubric/{route}"' in text


def test_a_draft_that_cannot_be_removed_after_the_approval_reaches_the_state_the_screen_reads(server, a_dir, hw_draft, monkeypatch):
    def locked(a):
        raise PermissionError(13, "הקובץ פתוח בתוכנה אחרת")
    monkeypatch.setattr(draft, "discard", locked)
    assert act(server, "approve")[0] == 202
    job = finished(server)
    assert job["error"] == "" and "הטיוטה לא נמחקה" in job["result"]["draftError"]
    now = state(server)[1]
    assert now["job"]["result"]["draftError"] == job["result"]["draftError"] and now["draft"] is not None   # the draft stays: the discard button is there
    assert now["file"]["approved"] is True


# ---------- dilemmas (Task 7, item 16) ----------
D_ITEM = {"source": "new-grader", "q": LABELS5[0], "section": {"q": LABELS5[0], "letter": "א"}, "seen": 3, "text": "שאלה", "options": ["כן", "לא"]}


@pytest.fixture
def patch_script(monkeypatch):
    """The dashboard tests start no process (conftest), so apply_patches.py runs in this one: the skill's own `apply` and
    validator on the same file the real run reads and writes (the test server's tests/new_ui/serve.py does the same; a dashboard
    test cannot import it, test_modularity). tests/rubric/test_patches.py runs the real script."""
    import subprocess
    from pathlib import Path
    from rubric import skill
    real = skill.run_script

    def run(name, *args, **kw):
        if name != "apply_patches":
            return real(name, *args, **kw)
        src, pfile = Path(args[0]), Path(args[1])
        r = json.loads(src.read_text(encoding="utf-8-sig"))
        try:
            lines = skill.load("apply_patches").apply(r, json.loads(pfile.read_text(encoding="utf-8")))
        except SystemExit as e:
            return subprocess.CompletedProcess(args, 1, "", str(e.code))
        bad = skill.load("validate_rubric").problems(r)
        if bad:
            return subprocess.CompletedProcess(args, 1, "\n".join(bad), "לא נכתב: המחוון אחרי התיקונים לא עובר את הבדיקה")
        src.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        return subprocess.CompletedProcess(args, 0, "\n".join(lines) + "\nOK", "")
    monkeypatch.setattr(skill, "run_script", run)


def dilemmas_of(server):
    return call(server, "GET", f"/api/new/rubric/dilemmas?course={quote(COURSE)}&assignment={quote(HW)}", headers=HDR)


def test_dilemmas_of_an_assignment_without_any_are_empty_and_the_state_counts_them(server, a_dir):
    assert dilemmas_of(server) == (200, {"items": [], "open": 0, "decided": 0})
    assert state(server)[1]["dilemmas"] == {"open": 0, "decided": 0}


def test_a_dilemma_links_to_the_work_it_came_up_in(server, a_dir, hw_draft):
    from grading import grade
    from rubric import dilemmas
    number, files = next(iter(grade.submission_files(a_dir).items()))
    dilemmas.add(a_dir, [{**D_ITEM, "work": number}, {**D_ITEM, "text": "ב", "work": "9999"}, {**D_ITEM, "text": "ג"}])
    one, two, three = dilemmas_of(server)[1]["items"]
    assert one["file"].endswith(f"/{files[0].name}") and one["file"].startswith("2026-2027/")
    assert (a_dir.parents[3] / one["file"]).samefile(files[0])                         # GET api/file reads a path from the data folder
    assert two["file"] is None and "file" not in three


def test_the_state_counts_open_and_decided_dilemmas_for_the_approve_gate(server, a_dir, hw_draft):
    from rubric import dilemmas
    a, b, _ = dilemmas.add(a_dir, [D_ITEM, {**D_ITEM, "text": "ב"}, {**D_ITEM, "text": "ג"}])
    dilemmas.decide(a_dir, a["id"], "כן", "course", "מתן")
    assert state(server)[1]["dilemmas"] == {"open": 2, "decided": 1}
    assert dilemmas_of(server)[1]["open"] == 2 and len(dilemmas_of(server)[1]["items"]) == 3


def test_a_dilemma_of_my_own_is_added_decided_and_removed(server, a_dir, hw_draft, monkeypatch):
    monkeypatch.setattr(new_rubric.actions, "me", lambda: {"name": "מתן"})
    st, got = act(server, "dilemmas", action="add", q=LABELS5[1], text="האם מורידים על סימון?")
    assert st == 200 and got["item"]["source"] == "manual" and got["item"]["by"] == "מתן" and got["open"] == 1
    again = act(server, "dilemmas", action="add", q=LABELS5[1], text="האם מורידים על סימון?")[1]
    assert again["item"]["id"] == got["item"]["id"] and len(again["items"]) == 1
    st, got = act(server, "dilemmas", action="decide", id=got["item"]["id"], text="לא", scope="course")
    assert st == 200 and got["item"]["decision"]["by"] == "מתן" and (got["open"], got["decided"]) == (0, 1)
    st, got = act(server, "dilemmas", action="remove", id=got["item"]["id"])
    assert st == 200 and got["items"] == [] and got["item"] is None


def test_a_section_decision_through_the_site_changes_the_draft_and_the_state_says_rendered(server, a_dir, hw_draft, patch_script):
    from rubric import dilemmas
    d = dilemmas.add(a_dir, [D_ITEM])[0]
    st, got = act(server, "dilemmas", action="decide", id=d["id"], text="לא מורידים על סימון", scope="section")
    assert st == 200 and got["item"]["applied"].startswith("הערה בסעיף")
    assert "לא מורידים על סימון" in draft.read_rubric(a_dir)["questions"][0]["sections"][0]["note"]
    assert state(server)[1]["draft"]["rendered"] is True and state(server)[1]["dilemmas"] == {"open": 0, "decided": 1}


def test_while_deciding_the_pdf_waits_and_is_built_once_when_the_person_moves_on(server, a_dir, hw_draft, patch_script, monkeypatch):
    from rubric import dilemmas, edit
    built, real = [], edit._render
    monkeypatch.setattr(edit, "_render", lambda *a, **k: built.append(1) or real(*a, **k))
    draft.write_state(a_dir, step="dilemmas")
    one, two = dilemmas.add(a_dir, [D_ITEM, {**D_ITEM, "text": "עוד שאלה"}])
    for d in (one, two):
        assert act(server, "dilemmas", action="decide", id=d["id"], text=f"הכרעה {d['id']}", scope="section")[0] == 200
    assert built == [] and state(server)[1]["draft"]["rendered"] is False                 # saved at once, the PDF is known to be behind
    st, got = act(server, "step", step="samples")
    assert st == 200 and got["error"] == "" and got["draft"]["rendered"] is True and built == [1]
    md = (draft.draft_dir(a_dir) / "Rubric.md").read_text(encoding="utf-8")
    assert "הכרעה d1" in md and "הכרעה d2" in md                                          # what grades the samples has both
    assert act(server, "step", step="approve")[1]["draft"]["rendered"] is True and built == [1]


def test_a_stale_patch_decision_is_a_409_and_the_dilemma_stays_open(server, a_dir, hw_draft, patch_script):
    from rubric import dilemmas
    stale = {"q": LABELS5[0], "letter": "א", "action": "reword", "old_desc": "אין כזו", "desc": "x"}
    d = dilemmas.add(a_dir, [{**D_ITEM, "options": ["תקנו", "השאירו"], "patch": stale}])[0]
    st, got = act(server, "dilemmas", action="decide", id=d["id"], text="תקנו", scope="section")
    assert st == 409 and "לא נמצאה שורה" in got["error"] and dilemmas_of(server)[1]["open"] == 1


def test_a_decision_during_anothers_build_is_a_409_with_who_and_since_and_the_file_is_unchanged(server, a_dir, hw_draft):
    from rubric import dilemmas
    d = dilemmas.add(a_dir, [D_ITEM])[0]
    file = notes(a_dir) / paths.DILEMMAS
    (notes(a_dir) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    before = file.read_bytes()
    for scope in ("section", "assignment", "course"):
        st, got = act(server, "dilemmas", action="decide", id=d["id"], text="כן", scope=scope)
        assert st == 409 and got["who"] == "נועה (OTHER-PC-9)" and got["since"]
    assert act(server, "dilemmas", action="add", q=LABELS5[0], text="חדשה")[0] == 409
    assert act(server, "dilemmas", action="remove", id=d["id"])[0] == 409
    assert file.read_bytes() == before
    assert dilemmas_of(server)[0] == 200                                           # reading is never blocked


def test_a_conflict_copy_of_dilemmas_json_is_a_409_with_its_name(server, a_dir, hw_draft):
    from rubric import dilemmas
    d = dilemmas.add(a_dir, [D_ITEM])[0]
    (notes(a_dir) / "Dilemmas-DESKTOP1.json").write_text("{}", encoding="utf-8")
    st, got = act(server, "dilemmas", action="decide", id=d["id"], text="כן", scope="course")
    assert st == 409 and got["names"] == ["Dilemmas-DESKTOP1.json"]


@pytest.mark.parametrize("body", [{}, {"action": "nope"}, {"action": "decide", "text": "x", "scope": "course"},
                                  {"action": "decide", "id": "d1", "scope": "course"}, {"action": "decide", "id": "d1", "text": "x"},
                                  {"action": "decide", "id": "d9", "text": "x", "scope": "course"}, {"action": "add"},
                                  {"action": "add", "q": "x", "text": "כתבה a@b.co"}, {"action": "remove"}, {"action": "remove", "id": "d9"}])
def test_a_wrong_dilemma_request_is_a_400_and_writes_nothing(server, a_dir, hw_draft, body):
    assert act(server, "dilemmas", **body)[0] == 400
    assert not (notes(a_dir) / paths.DILEMMAS).exists()


def test_an_unreadable_dilemmas_file_is_told_by_the_state_and_the_route(server, a_dir, hw_draft):
    (notes(a_dir) / paths.DILEMMAS).write_text("{broken", encoding="utf-8")
    got = state(server)[1]["dilemmas"]
    assert got["open"] == 0 and "לא נקרא" in got["error"]
    assert dilemmas_of(server)[0] == 400


def test_the_dilemmas_route_is_listed_as_a_full_string():
    from pathlib import Path
    assert '"/api/new/rubric/dilemmas"' in Path(new_rubric.__file__).read_text(encoding="utf-8")


# ---------- start, follow, stop and resume a build (item 14) ----------
def _inked(path, pages: int) -> None:
    """A submission the sampler can read (a page of plain text is blank to it): a black block on every page."""
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page(width=595, height=842).draw_rect(pymupdf.Rect(60, 80 + 10 * i, 530, 700), color=(0, 0, 0), fill=(0, 0, 0))
    doc.save(str(path))
    doc.close()


@pytest.fixture
def buildable(root, a_dir):
    """The test assignment with everything a build needs: the sheet, the official solution, the points confirmed, 8 works the
    sampler reads. Claude is the fake of tests/fakes.py, the PDF is not rendered (MiKTeX is hidden by tests/conftest.py)."""
    _pdf(a_dir / "פדגוגי" / "Exercise sheet 1 - Sets.pdf", 2)
    _pdf(a_dir / "Official solution.pdf", 2)
    set_points(a_dir)
    info = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    info["points_confirmed"] = {"by": "מתן", "at": "2026-12-23T09:00:00"}
    (a_dir / paths.INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    for n in range(1, 9):
        _inked(a_dir / paths.TO_GRADE / f"{n:04d}.pdf", 1 + n % 3)
    return a_dir


@pytest.fixture
def fake_claude(monkeypatch):
    """new_rubric.role is what a build job calls: the fake of tests/fakes.py, which records the thread of every call and waits
    at `hold` (a threading.Event) while it is cleared, so a test can look at a build that is in the middle."""
    from tests import fakes

    class Fake:
        calls: list = []
        threads: set = set()
        hold = threading.Event()
        fail = None

        def __call__(self, prompt, inputs, schema, **kw):
            self.threads.add(threading.get_ident())
            self.calls.append(sorted(schema.get("properties", {})))
            self.hold.wait(20)
            if self.fail is not None:
                raise self.fail
            return fakes.fake_role(prompt, inputs, schema, **kw)
    fake = Fake()
    fake.calls, fake.threads, fake.hold = [], set(), threading.Event()
    fake.hold.set()
    monkeypatch.setattr(new_rubric, "role", fake)
    return fake


def build_it(server, **body):
    return act(server, "build", **{"y": 5, "confirm": True, **body})


@pytest.mark.parametrize("body,code", [({"y": 4, "confirm": True}, 400), ({"y": 99, "confirm": True}, 400), ({"y": 5}, 400),
                                       ({"y": 5, "confirm": "yes"}, 400), ({"y": "5", "confirm": True}, 400),
                                       ({"y": True, "confirm": True}, 400), ({"confirm": True}, 400)])
def test_build_request_is_checked(server, buildable, fake_claude, body, code):
    st, got = act(server, "build", **body)
    assert st == code and got["error"]
    assert new_jobs.get(new_jobs.key_of(buildable)) is None and draft.read_state(buildable) is None and fake_claude.calls == []


def test_a_build_without_its_materials_is_a_409_with_what_is_missing(server, buildable, fake_claude):
    (buildable / "Official solution.pdf").unlink()
    st, got = build_it(server)
    assert st == 409 and "בלי פתרון רשמי אין בנייה" in got["error"] and got["missing"] == ["בלי פתרון רשמי אין בנייה"]
    assert new_jobs.get(new_jobs.key_of(buildable)) is None and fake_claude.calls == [] and draft.read_state(buildable) is None


def test_a_build_runs_to_dilemmas_with_a_fake_claude(server, buildable, fake_claude):
    st, got = build_it(server)
    assert st == 202 and got["job"]["kind"] == "build" and got["job"]["running"] is True
    job = finished(server, "build")
    assert job["error"] == "" and job["limit"] is False and job["result"]["report"]
    got = state(server)[1]
    assert got["draft"]["step"] == "dilemmas" and got["draft"]["kind"] == "built" and got["draft"]["y"] == 5
    assert got["draft"]["by"] == "מתן" and got["dilemmas"]["open"] >= 1 and got["lock"] is None
    assert (draft.draft_dir(buildable) / paths.RUBRIC_JSON).is_file()
    assert ["findings", "methods", "rubric"] in fake_claude.calls and ["guesses", "fixes"] in [sorted(c, reverse=True) for c in fake_claude.calls]
    assert threading.get_ident() not in fake_claude.threads and fake_claude.threads    # the roles ran on the job's own thread
    assert (draft.draft_dir(buildable) / paths.RUBRIC_JSON).read_text(encoding="utf-8").count("דף קבוצות 11") >= 1


def test_a_second_build_while_one_runs_is_refused(server, buildable, fake_claude):
    fake_claude.hold.clear()
    assert build_it(server)[0] == 202
    st, got = build_it(server)
    assert st == 409 and got["error"] == new_jobs.RUNNING
    running = state(server)[1]["job"]
    assert running["kind"] == "build" and running["running"] is True
    fake_claude.hold.set()
    assert finished(server, "build")["error"] == ""


def test_a_build_while_another_computer_holds_the_run_is_a_409_with_who_and_since(server, buildable, fake_claude):
    (notes(buildable)).mkdir(parents=True, exist_ok=True)
    (notes(buildable) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    st, got = build_it(server)
    assert st == 409 and got["who"] == "נועה (OTHER-PC-9)" and got["since"]
    assert new_jobs.get(new_jobs.key_of(buildable)) is None and fake_claude.calls == [] and draft.read_state(buildable) is None
    assert act(server, "stop")[1] == {"stopped": False}


def test_a_stopped_build_is_interrupted_and_resumes_from_where_it_stopped(server, buildable, fake_claude):
    fake_claude.hold.clear()
    assert build_it(server)[0] == 202
    assert act(server, "stop") == (200, {"stopped": True})
    fake_claude.hold.set()
    job = finished(server, "build")
    assert "נעצרה" in job["error"] and job["limit"] is False
    got = state(server)[1]
    assert got["draft"]["step"] == "building" and got["draft"]["y"] == 5 and got["lock"] is None
    asked = len(fake_claude.calls)
    st, _ = build_it(server, y=got["draft"]["y"])                                   # "להמשיך מאיפה שנעצר": the draft's own Y
    assert st == 202
    assert finished(server, "build")["error"] == "" and state(server)[1]["draft"]["step"] == "dilemmas"
    assert len(fake_claude.calls) > asked
    assert act(server, "stop") == (200, {"stopped": False})                         # nothing runs now


def test_a_resume_with_another_y_ends_in_the_job_error_and_keeps_the_draft(server, buildable, fake_claude):
    fake_claude.hold.clear()
    assert build_it(server)[0] == 202
    act(server, "stop")
    fake_claude.hold.set()
    finished(server, "build")
    assert build_it(server, y=6)[0] == 202
    job = finished(server, "build")
    assert "5" in job["error"] and state(server)[1]["draft"]["step"] == "building"


def test_the_quota_running_out_is_the_jobs_limit_and_the_draft_waits_to_resume(server, buildable, fake_claude):
    from grading.claude_jobs import RoleFailed
    fake_claude.fail = RoleFailed("נגמרה המכסה של Claude", limit=True)
    assert build_it(server)[0] == 202
    job = finished(server, "build")
    assert job["limit"] is True and "המכסה" in job["error"]
    assert state(server)[1]["draft"]["step"] == "building" and state(server)[1]["lock"] is None
    fake_claude.fail = None
    assert build_it(server)[0] == 202 and finished(server, "build")["error"] == ""


def test_the_self_update_waits_for_a_rubric_job(monkeypatch):
    from dashboard import web_server
    monkeypatch.setattr(web_server.actions, "running_jobs", lambda: [])
    monkeypatch.setattr(web_server.scheduler, "in_night_window", lambda: False)
    go, started = threading.Event(), threading.Event()

    def work(job):
        started.set()
        go.wait(10)
        return {"report": []}
    assert web_server._busy_jobs() == []
    job = new_jobs.start("build", "2026-2027/A/Linear Algebra/Assignment 0", work)
    assert started.wait(10)
    assert web_server._busy_jobs() == ["rubric build"]
    go.set()
    for _ in range(500):
        if not job.running:
            break
        threading.Event().wait(0.01)
    assert not job.running and web_server._busy_jobs() == []


def test_the_build_routes_are_listed_as_full_strings():
    from pathlib import Path
    source = Path(new_rubric.__file__).read_text(encoding="utf-8")
    assert '"/api/new/rubric/build"' in source and '"/api/new/rubric/stop"' in source


# ---------- remarks and remark rounds (Task 10, item 17) ----------
SECRET_NAME, SECRET_ID, SECRET_EMAIL = "Dana Levi", "123456782", "dana.levi@example.com"


def remark_it(server, **body):
    return act(server, "remark", **{"text": "ההורדה על סימון גבוהה מדי", "q": LABELS5[0], "letter": "א", **body})


def round_it(server, ids, **body):
    return act(server, "round", **{"ids": ids, "confirm": True, **body})


def key_with_name(a_dir, number="0001"):
    from tests.dashboard.helpers import write_key
    write_key(a_dir, [{"number": number, "anon_file": f"{number}.pdf", "participant_id": "7001",
                       "original_folder": f"{SECRET_NAME}_7001_assignsubmission_file", "original_file": "hw.pdf"}])


def test_the_state_lists_the_open_remarks_and_no_rounds_before_any(server, a_dir):
    got = state(server)[1]
    assert got["remarks"] == {"open": [], "handled": 0} and got["rounds"] == []


def test_a_remark_is_added_in_my_own_file_and_the_state_lists_it(server, a_dir):
    st, got = remark_it(server, source="sample")
    assert st == 200 and got["remark"]["by"] == "מתן" and got["remark"]["q"] == LABELS5[0] and got["remark"]["source"] == "sample"
    assert [r["id"] for r in got["remarks"]["open"]] == [got["remark"]["id"]]
    assert [p.name for p in (notes(a_dir) / "Rubric remarks").glob("*.json")] == ["מתן.json"]
    assert state(server)[1]["remarks"]["open"][0]["text"] == "ההורדה על סימון גבוהה מדי"
    assert remark_it(server, text="עוד אחת")[1]["remark"]["id"] != got["remark"]["id"]


def test_a_remark_written_by_mistake_leaves_the_list_and_stays_in_its_writers_file(server, a_dir):
    first, second = (remark_it(server, text=t)[1]["remark"]["id"] for t in ("בטעות", "אמיתית"))
    st, got = act(server, "remark-remove", id=first)
    assert st == 200 and [r["id"] for r in got["remarks"]["open"]] == [second]
    assert act(server, "remark-remove", id=first)[0] == 200                              # pressed on two computers
    assert act(server, "remark-remove", id="אין-9")[0] == 400 and act(server, "remark-remove")[0] == 400
    kept = json.loads((notes(a_dir) / "Rubric remarks" / "מתן.json").read_text(encoding="utf-8"))
    assert [r["text"] for r in kept["remarks"]] == ["בטעות", "אמיתית"] and kept["handled"] == {first: 0}


def test_a_remark_on_a_work_loses_the_name_the_id_number_and_the_email(server, a_dir):
    key_with_name(a_dir)
    st, got = remark_it(server, number="0001", source="review", text=f"אצל {SECRET_NAME} ({SECRET_EMAIL}, {SECRET_ID}) ההורדה גבוהה")
    assert st == 200 and "ההורדה גבוהה" in got["remark"]["text"]
    stored = "".join(p.read_text(encoding="utf-8") for p in (notes(a_dir) / "Rubric remarks").glob("*.json"))
    for secret in ("Dana", "Levi", SECRET_ID, SECRET_EMAIL):
        assert secret not in stored and secret not in json.dumps(state(server)[1]["remarks"], ensure_ascii=False)


@pytest.mark.parametrize("body", [{"text": ""}, {"text": "א" * 1001}, {"text": 5}, {"source": "other"}, {"number": "12ab"},
                                  {"q": 7}, {"number": 1}])
def test_a_wrong_remark_is_a_400_and_writes_nothing(server, a_dir, body):
    st, got = remark_it(server, **body)
    assert st == 400 and got["error"] and not (notes(a_dir) / "Rubric remarks").exists()


def test_only_a_refusal_of_the_text_itself_is_marked_as_content_and_an_unreadable_own_file_is_not(server, a_dir):
    for body in ({"text": "א" * 1001}, {"text": "123456782"}, {"source": "other"}, {"number": "12ab"}, {"text": 5}, {"q": 7}):
        st, got = remark_it(server, **body)
        assert st == 400 and got["kind"] == "content", (body, st, got)
    assert remark_it(server)[0] == 200
    (notes(a_dir) / "Rubric remarks" / "מתן.json").write_text("{not json", encoding="utf-8")          # half-synced own file
    st, got = remark_it(server)
    assert st == 400 and "קובץ ההערות" in got["error"] and "kind" not in got                         # a refusal that may pass: the site keeps the remark


def test_a_remark_while_another_computer_builds_is_added_and_a_conflict_copy_is_a_409_with_its_name(server, a_dir):
    notes(a_dir).mkdir(parents=True, exist_ok=True)
    (notes(a_dir) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    st, got = remark_it(server)                                              # T10-remark-lock: no draft lock for a remark
    assert st == 200 and got["remark"]["id"] == "מתן-1" and (notes(a_dir) / "Rubric remarks" / "מתן.json").is_file()
    (notes(a_dir) / paths.RUBRIC_LOCK).unlink()
    assert remark_it(server)[0] == 200
    mine = notes(a_dir) / "Rubric remarks" / "מתן.json"
    (notes(a_dir) / "Rubric remarks" / "מתן-DESKTOP1.json").write_text(mine.read_text(encoding="utf-8"), encoding="utf-8")
    before = mine.read_bytes()
    st, got = remark_it(server, text="אחרי העתק מתנגש")
    assert st == 409 and got["names"] == ["מתן-DESKTOP1.json"] and mine.read_bytes() == before


@pytest.fixture
def fake_round(monkeypatch):
    """The same fake Claude of a build (new_rubric.role), recording the threads, with `hold` to look at a round in the middle."""
    from tests import fakes

    class Fake:
        threads: set = set()
        calls: list = []
        hold = threading.Event()

        def __call__(self, prompt, inputs, schema, **kw):
            self.threads.add(threading.get_ident())
            self.calls.append(sorted(schema.get("properties", {})))
            self.hold.wait(20)
            return fakes.fake_role(prompt, inputs, schema, **kw)
    fake = Fake()
    fake.threads, fake.calls, fake.hold = set(), [], threading.Event()
    fake.hold.set()
    monkeypatch.setattr(new_rubric, "role", fake)
    return fake


def test_a_round_is_a_job_that_needs_a_yes_and_a_ticked_patch_goes_into_the_draft(server, a_dir, hw_draft, patch_script, fake_round):
    rid = remark_it(server)[1]["remark"]["id"]
    st, got = act(server, "round", ids=[rid])
    assert st == 400 and "confirm" in got["error"] and fake_round.calls == []            # the yes comes first
    st, got = round_it(server, [rid])
    assert st == 202 and got["job"]["kind"] == "round"
    job = finished(server, "round")
    assert job["error"] == "" and job["result"]["n"] == 1
    assert threading.get_ident() not in fake_round.threads and fake_round.calls == [["patches", "questions", "voices"]]
    now = state(server)[1]
    assert now["remarks"]["open"] == [] and now["remarks"]["handled"] == 1 and now["lock"] is None
    [rnd] = now["rounds"]
    assert rnd["n"] == 1 and rnd["remarks"] == [rid] and rnd["voices"] and len(rnd["patches"]) == 2 and rnd["accepted"] == []
    assert rnd["questions"] and rnd["by"] == "מתן"
    # tick the second patch (a note) only
    before = draft.read_rubric(a_dir)["questions"][0]["sections"][0]
    st, got = act(server, "patches", **{"round": 1, "accept": [1]})
    assert st == 200 and got["lines"][0].startswith("*") and got["rounds"][0]["accepted"] == [1]
    after = draft.read_rubric(a_dir)["questions"][0]["sections"][0]
    assert after["note"].endswith("הערה חדשה מהוועדה.") and after["errors"] == before["errors"] and after["points"] == before["points"]
    assert state(server)[1]["draft"]["rendered"] is True
    assert act(server, "patches", **{"round": 1, "accept": [1]})[0] == 400                 # already in


def test_a_round_request_is_checked_before_a_job_starts(server, a_dir, hw_draft, fake_round):
    rid = remark_it(server)[1]["remark"]["id"]
    for body, why in (({"ids": []}, "ids"), ({"ids": "x"}, "ids"), ({"ids": [5]}, "ids"), ({"ids": ["nobody-9"]}, "לא פתוחות")):
        st, got = round_it(server, **{"ids": [rid], **body})
        assert st == 400 and why in got["error"], (body, got)
    assert new_jobs.get(new_jobs.key_of(a_dir)) is None and fake_round.calls == []
    for body in ({"round": "1", "accept": [0]}, {"round": 1, "accept": "0"}, {"round": 1}, {"accept": [0]}, {"round": 1, "accept": []},
                 {"round": 4, "accept": [0]}):
        assert act(server, "patches", **body)[0] == 400


def test_a_round_with_no_rubric_at_all_is_a_400_before_a_job_starts(server, a_dir, fake_round):
    rid = remark_it(server)[1]["remarks"]["open"][0]["id"]
    st, got = round_it(server, [rid])
    assert st == 400 and "אין מחוון" in got["error"] and new_jobs.get(new_jobs.key_of(a_dir)) is None


def test_a_second_round_while_one_runs_is_refused_but_a_remark_is_added_and_stays_open(server, a_dir, hw_draft, fake_round):
    rid = remark_it(server)[1]["remark"]["id"]
    fake_round.hold.clear()
    assert round_it(server, [rid])[0] == 202
    other = remark_it(server, text="עוד אחת")                                              # T10-remark-lock: a remark needs no draft lock
    assert other[0] == 200
    st, got = round_it(server, [rid])
    assert st == 409 and got["error"] == new_jobs.RUNNING
    assert state(server)[1]["job"]["kind"] == "round" and state(server)[1]["job"]["running"] is True
    fake_round.hold.set()
    assert finished(server, "round")["error"] == ""
    assert [r["id"] for r in state(server)[1]["remarks"]["open"]] == [other[1]["remark"]["id"]]    # the round marked only the id it read
    assert remark_it(server, text="אחרי הסבב")[0] == 200


def test_a_round_while_another_computer_holds_the_run_is_a_409_with_who_and_since(server, a_dir, hw_draft, fake_round):
    rid = remark_it(server)[1]["remark"]["id"]
    (notes(a_dir) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    st, got = round_it(server, [rid])
    assert st == 409 and got["who"] == "נועה (OTHER-PC-9)" and fake_round.calls == [] and new_jobs.get(new_jobs.key_of(a_dir)) is None


def test_a_failed_round_is_the_jobs_error_and_the_remark_stays_open(server, a_dir, hw_draft, monkeypatch):
    from grading.claude_jobs import RoleFailed

    def broke(*a, **k):
        raise RoleFailed("נגמרה המכסה של Claude", limit=True)
    monkeypatch.setattr(new_rubric, "role", broke)
    rid = remark_it(server)[1]["remark"]["id"]
    assert round_it(server, [rid])[0] == 202
    job = finished(server, "round")
    assert job["limit"] is True and "המכסה" in job["error"]
    got = state(server)[1]
    assert [r["id"] for r in got["remarks"]["open"]] == [rid] and got["rounds"] == [] and got["lock"] is None


def test_the_remark_round_and_patches_routes_are_listed_as_full_strings():
    from pathlib import Path
    source = Path(new_rubric.__file__).read_text(encoding="utf-8")
    for route in ('"/api/new/rubric/remark"', '"/api/new/rubric/round"', '"/api/new/rubric/patches"'):
        assert route in source


# ---------- bringing an existing rubric (Task 11, item 18) ----------
def _import_md(extra: str = "", points=(20, 20, 20, 20, 20), tails=None) -> str:
    """A rubric as a lecturer writes it: the points table (labels without the sheet word "דף"), then one error row."""
    tails = tails or [l.removeprefix("דף ") for l in LABELS5]
    rows = "\n".join(f"| {t} | {p} |" for t, p in zip(tails, points))
    return f"# מחוון מיובא\n\n| שאלה | נק' |\n|---|---|\n{rows}\n{extra}\n"


def import_it(server, text=None, name="rubric.md", **body):
    import base64
    data = base64.b64encode((_import_md() if text is None else text).encode("utf-8")).decode()
    return act(server, "import", **{"name": name, "data": data, "confirm": True, **body})


def table_of(server):
    return call(server, "GET", table_url(), headers=HDR)


@pytest.fixture
def importable(a_dir):
    set_points(a_dir)
    return a_dir


@pytest.mark.parametrize("body", [{"confirm": False}, {"confirm": "yes"}, {"name": "rubric.exe"}, {"data": "%%%not base64"},
                                  {"restart": "yes"}, {"name": 5}, {"data": 5}, {"name": ".md"}])
def test_an_import_request_is_checked_before_anything_is_written(server, importable, fake_claude, body):
    st, got = import_it(server, **body)
    assert st == 400 and got["error"]
    assert draft.read_state(importable) is None and not draft.draft_dir(importable).exists()
    assert new_jobs.get(new_jobs.key_of(importable)) is None and fake_claude.calls == []


def test_an_import_without_a_yes_says_what_it_costs_to_ask(server, importable, fake_claude):
    st, got = import_it(server, confirm=None)
    assert st == 400 and "confirm" in got["error"] and fake_claude.calls == []


def test_an_import_runs_as_a_job_of_its_own_kind_to_the_review(server, importable, fake_claude):
    st, got = import_it(server)
    assert st == 202 and got["job"]["kind"] == "import" and got["job"]["running"] is True
    job = finished(server, "import")
    assert job["error"] == "" and job["result"]["unmatched"] == []
    assert threading.get_ident() not in fake_claude.threads and fake_claude.threads             # the role ran on the job's own thread
    assert fake_claude.calls == [["markdown", "points", "total", "unsure"]]
    now = state(server)[1]
    assert now["draft"]["kind"] == "imported" and now["draft"]["step"] == "dilemmas" and now["lock"] is None and now["draft"]["rendered"] is True
    st, got = table_of(server)
    assert st == 200 and got["kind"] == "imported" and got["rubric"] is None and got["problems"] == [] and got["unmatched"] == []
    assert got["markdown"].startswith("# מחוון מיובא") and got["unsure"] == [] and got["source"] == "rubric.md"
    assert got["points"] == [{"label": t, "points": 20, "match": l} for t, l in zip((l.removeprefix("דף ") for l in LABELS5), LABELS5)]
    assert got["now"] == {l: 20 for l in LABELS5} and got["pdf"] is None
    assert call(server, "GET", f"/api/file?path={quote(got['file'])}", headers=HDR)[0] == 200        # the original, to open


def test_an_unmatched_label_is_refused_at_the_import_review(server, importable, fake_claude):
    text = _import_md(tails=["קבוצות 11", "קבוצות 12", "מרוכבים 6", "מרוכבים 7", "שאלה 9"])
    assert import_it(server, text)[0] == 202
    finished(server, "import")
    st, got = table_of(server)                                       # the review says it at once: before any approve
    assert st == 200 and got["unmatched"] == ["שאלה 9"] and "שאלה 9" in "\n".join(got["problems"])
    assert [p["match"] for p in got["points"]][-1] is None
    saved = act(server, "import-text", markdown=text)                  # a save that keeps it says so too (and is saved: that is how it is fixed)
    assert saved[0] == 200 and saved[1]["unmatched"] == ["שאלה 9"] and saved[1]["problems"]
    st, got = act(server, "approve")                                 # and approve is refused before a job starts, naming it
    assert st == 409 and "שאלה 9" in got["error"] and "#details" in got["error"]
    assert new_jobs.get(new_jobs.key_of(importable)).kind == "import"
    assert not (importable / "פדגוגי" / "Rubric.md").exists() and draft.read_state(importable) is not None
    fixed = act(server, "import-text", markdown=_import_md())
    assert fixed[0] == 200 and fixed[1]["unmatched"] == [] and fixed[1]["problems"] == []
    assert table_of(server)[1]["unmatched"] == []


def test_the_text_is_saved_through_its_own_route(server, importable, fake_claude):
    assert act(server, "import-text", markdown="x")[0] == 400                       # no imported draft yet
    import_it(server)
    finished(server, "import")
    assert act(server, "import-text", markdown=_import_md("\n| 11.1 | חדש | −3 |\n"))[0] == 200
    assert "| 11.1 | חדש | −3 |" in table_of(server)[1]["markdown"]
    for body in ({}, {"markdown": 5}, {"markdown": "  "}, {"markdown": "x" * 600_000}):
        st, got = act(server, "import-text", **body)
        assert st == 400 and got["error"], body
    assert "| 11.1 | חדש | −3 |" in table_of(server)[1]["markdown"]               # a refused save changed nothing


def test_a_second_import_while_one_runs_is_refused_and_a_draft_needs_restart(server, importable, fake_claude):
    fake_claude.hold.clear()
    assert import_it(server)[0] == 202
    st, got = import_it(server)
    assert st == 409 and got["error"] == new_jobs.RUNNING
    assert act(server, "import-text", markdown=_import_md())[0] in (400, 409)       # the draft waits for the run
    fake_claude.hold.set()
    finished(server, "import")
    st, got = import_it(server)
    assert st == 400 and "טיוטה" in got["error"]                                   # a draft exists: only a restart sets it aside
    assert import_it(server, restart=True)[0] == 202
    finished(server, "import")
    assert len(list((notes(importable) / "Earlier drafts").iterdir())) == 1


def test_an_import_while_another_computer_holds_the_run_is_a_409_with_who_and_since(server, importable, fake_claude):
    notes(importable).mkdir(parents=True, exist_ok=True)
    (notes(importable) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    st, got = import_it(server)
    assert st == 409 and got["who"] == "נועה (OTHER-PC-9)" and draft.read_state(importable) is None and fake_claude.calls == []


def test_a_failed_import_waits_for_a_person_and_can_start_again(server, importable, fake_claude):
    from grading.claude_jobs import RoleFailed
    fake_claude.fail = RoleFailed("נגמרה המכסה של Claude", limit=True)
    assert import_it(server)[0] == 202
    job = finished(server, "import")
    assert job["limit"] is True and "המכסה" in job["error"]
    got = state(server)[1]
    assert got["draft"]["kind"] == "imported" and got["draft"]["step"] == "importing" and got["lock"] is None
    fake_claude.fail = None
    assert import_it(server, restart=True)[0] == 202 and finished(server, "import")["error"] == ""
    assert state(server)[1]["draft"]["step"] == "dilemmas"


def test_an_imported_rubric_is_approved_through_the_route_with_the_points_yes(server, importable, fake_claude):
    text = _import_md(points=(25, 20, 20, 20, 20))
    import_it(server, text)
    finished(server, "import")
    st, got = act(server, "approve")
    assert st == 409 and got["pointsChange"]["new"][LABELS5[0]] == 25 and got["pointsChange"]["count"] == 0     # the yes path, not a refusal
    st, got = act(server, "approve", confirmPoints=0)
    assert st == 202 and got["job"]["kind"] == "approve"
    job = finished(server, "approve")
    assert job["error"] == "" and "Working notes/Imported/rubric.md" in job["result"]["delivered"]
    ped = importable / "פדגוגי"
    assert (ped / "Rubric.md").read_text(encoding="utf-8") == text.strip() + "\n"
    assert (notes(importable) / "Imported" / "rubric.md").read_text(encoding="utf-8") == text
    assert state(server)[1]["draft"] is None


def test_a_delivered_imported_rubric_says_so_and_cannot_be_reopened_or_run_in_a_round(server, importable, fake_claude):
    import_it(server)
    finished(server, "import")
    assert state(server)[1]["imported"] is False                                    # a draft, not delivered yet
    assert act(server, "approve", confirmPoints=0)[0] in (202, 409)
    finished(server, "approve")
    got = state(server)[1]
    assert got["imported"] is True and got["draft"] is None
    rid = remark_it(server)[1]["remarks"]["open"][0]["id"]
    st, answer = act(server, "open")
    assert st == 400 and "בייבוא מחדש" in answer["error"] and draft.read_state(importable) is None
    st, answer = round_it(server, [rid])
    assert st == 400 and "בייבוא מחדש" in answer["error"] and new_jobs.get(new_jobs.key_of(importable)).kind == "approve"
    assert import_it(server, restart=True)[0] == 202                                # importing again is how it changes
    finished(server, "import")
    assert state(server)[1]["draft"]["kind"] == "imported"


def test_a_transcription_with_no_table_is_kept_and_the_review_says_what_approve_needs(server, importable, fake_claude):
    assert import_it(server, "# מחוון בלי טבלה\n\nרק טקסט\n")[0] == 202
    assert finished(server, "import")["error"] == ""
    st, got = table_of(server)
    assert st == 200 and got["markdown"].startswith("# מחוון בלי טבלה") and got["noTable"] is True and got["points"] == []
    assert any("אין טבלת ניקוד" in p and "#details" in p for p in got["problems"])
    st, answer = act(server, "approve")
    assert st == 409 and "#details" in answer["error"]                              # refused with the link until the details' points are confirmed


def test_the_import_routes_are_listed_as_full_strings():
    from pathlib import Path
    source = Path(new_rubric.__file__).read_text(encoding="utf-8")
    assert '"/api/new/rubric/import"' in source and '"/api/new/rubric/import-text"' in source


# ---------- five sample works graded by the draft (Task 12, item 19) ----------
@pytest.fixture
def grader(monkeypatch):
    """grading's Claude is the fake of tests/fakes.py (FakeGrader for the five labels at 20): a sample run asks it through
    claude_ask, as a real one asks Claude Code. No zoom pass (LOCATE off)."""
    from grading import grade
    from tests.fakes import FakeGrader
    fake = FakeGrader(LABELS5, points=20)
    monkeypatch.setattr(grade, "claude_ask", lambda schema=None, effort=None: fake)
    monkeypatch.setenv("LOCATE", "off")
    return fake


def samples_of(server):
    return call(server, "GET", f"/api/new/rubric/samples?course={quote(COURSE)}&assignment={quote(HW)}", headers=HDR)


def test_samples_start_only_after_a_yes(server, a_dir, hw_draft, grader):
    for body in ({}, {"confirm": "yes"}, {"confirm": True, "numbers": "0001"}, {"confirm": True, "numbers": ["0042"]},
                 {"confirm": True, "numbers": []}, {"confirm": True, "numbers": ["0001"] * 6}):   # more than samples.N: refused
        st, got = act(server, "samples", **body)
        assert st == 400 and got["error"], body
    assert new_jobs.get(new_jobs.key_of(a_dir)) is None and grader.requests == []
    assert "כן" in act(server, "samples")[1]["error"]


def test_samples_run_as_a_job_and_write_nothing_to_the_shared_folder(server, root, a_dir, hw_draft, grader):
    before = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    got = state(server)[1]["samples"]
    assert got["count"] == 0 and got["next"] == ["0001", "0002", "0003"] and got["cost"]
    st, answer = act(server, "samples", confirm=True)
    assert st == 202 and answer["job"]["kind"] == "samples"
    job = finished(server, "samples")
    assert job["error"] == "" and job["result"]["numbers"] == ["0001", "0002", "0003"]
    assert len(grader.requests) == 3 and all("--- Rubric.md ---" in grader.system(i) for i in range(3))
    after = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert after == before                                                         # no grade, no note, no claim, no lock
    st, got = samples_of(server)
    assert st == 200 and got["count"] == 3 and [r["number"] for r in got["results"]] == ["0001", "0002", "0003"]
    one = got["results"][0]
    assert set(one) >= {"number", "grade", "points", "comments", "marks", "unsure", "questions"} and len(one["points"]) == 5
    text = json.dumps(got, ensure_ascii=False)
    from tests.dashboard.helpers import NAMES
    assert not any(name in text for name in NAMES.values()) and "1001" not in text   # numbers only, never a name or an id
    assert state(server)[1]["samples"]["count"] == 3


def test_samples_of_the_numbers_chosen(server, a_dir, hw_draft, grader):
    assert act(server, "samples", confirm=True, numbers=["0002"])[0] == 202
    assert finished(server, "samples")["result"]["numbers"] == ["0002"]
    assert [r["number"] for r in samples_of(server)[1]["results"]] == ["0002"]


def test_samples_need_a_draft_and_wait_for_a_job(server, a_dir, render, grader):
    st, got = act(server, "samples", confirm=True)
    assert st == 400 and got["error"] and grader.requests == []                   # no draft to grade by
    set_points(a_dir)
    r = rubric_of()
    sha = draft.save_rubric(a_dir, r)
    render(r, draft.draft_dir(a_dir))
    draft.write_state(a_dir, kind="built", step="samples", by="מתן", opened_at="2026-12-23T09:00:00", rendered_from=sha)
    hold = threading.Event()
    new_jobs.start("round", new_jobs.key_of(a_dir), lambda job: hold.wait(20))
    try:
        st, got = act(server, "samples", confirm=True)
        assert st == 409 and got["error"]
    finally:
        hold.set()


def test_the_samples_route_is_listed_as_a_full_string():
    from pathlib import Path
    source = Path(new_rubric.__file__).read_text(encoding="utf-8")
    assert '"/api/new/rubric/samples"' in source and "/api/new/rubric/samples" in new_rubric.WRITES



# ---------- approve publishes the grading skill; the screen says when it is behind (Task 13, item 20) ----------
def skill_of(server):
    return state(server)[1]["skill"]


def approve_it(server, **body):
    st, got = act(server, "approve", **body)
    assert st == 202, got
    return finished(server)


def details_of(a_dir) -> dict:
    return json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))


def test_the_tests_never_reach_the_real_skills_folders(tmp_path):
    from tools import assignment_skill
    assert tmp_path in new_rubric.SKILLS_DIR.parents and tmp_path in assignment_skill.DRAFTS.parents


def test_before_any_approval_nothing_is_published_and_a_first_publish_is_marked(server, a_dir, hw_draft):
    s = skill_of(server)
    assert s["names"] == [] and s["published"] is False and s["behind"] == {} and s["canPublish"] is False
    assert "error" not in s


def test_approve_publishes_the_skill(server, root, a_dir, hw_draft):
    assert "grading_options" not in details_of(a_dir)
    job = approve_it(server)
    assert job["error"] == "" and job["result"]["skill"].get("version") == 1, job["result"]
    name = job["result"]["skill"]["skill"]
    assert name.startswith("grade-linear-0-") and job["result"]["skill"]["installed"] == "installed"
    s = skill_of(server)
    assert s["names"] == [name] and s["published"] is True and s["behind"] == {} and s["canPublish"] is True
    assert (root / COURSE / "Grading skills" / name / "MANIFEST.json").is_file()              # the package is in the course folder
    assert (new_rubric.SKILLS_DIR / name / "SKILL.md").is_file()                                # the skill is on this computer, in the temp folder
    assert "grading_options" in details_of(a_dir)                                              # a FIRST publish writes the standard options (P19)


def test_a_changed_rubric_makes_the_skill_behind_and_building_again_catches_it_up(server, a_dir, hw_draft):
    name = approve_it(server)["result"]["skill"]["skill"]
    options = details_of(a_dir)["grading_options"]
    md = a_dir / "פדגוגי" / "Rubric.md"
    md.write_text(md.read_text(encoding="utf-8") + "\nשורה חדשה\n", encoding="utf-8")
    s = skill_of(server)
    assert list(s["behind"]) == [name] and s["behind"][name] == ["פדגוגי/Rubric.md"]
    st, got = act(server, "publish")
    assert st == 202 and got["job"]["kind"] == "publish"
    job = finished(server, "publish")
    assert job["error"] == "" and job["result"]["version"] == 2 and job["result"]["skill"] == name
    assert job["result"]["installed"] == "updated"
    assert skill_of(server)["behind"] == {}
    assert details_of(a_dir)["grading_options"] == options                                      # an assignment with a skill keeps its rules


def test_a_windows_refusal_of_the_last_rename_is_tried_again_and_the_version_goes_on(server, a_dir, hw_draft, monkeypatch):
    from pathlib import Path
    name = approve_it(server)["result"]["skill"]["skill"]
    real, refused = Path.rename, []

    def rename(self, target):
        if self.name == name + ".tmp" and not refused:       # the indexer holds the new package once
            refused.append(self)
            raise PermissionError(5, "Access is denied")
        return real(self, target)
    monkeypatch.setattr(Path, "rename", rename)
    from tools import assignment_skill
    monkeypatch.setattr(assignment_skill, "RENAME_PAUSE_S", 0)
    assert act(server, "publish")[0] == 202
    job = finished(server, "publish")
    assert refused and job["error"] == "" and job["result"]["version"] == 2 and job["result"]["skill"] == name
    assert skill_of(server)["behind"] == {} and skill_of(server)["names"] == [name]


def test_a_failed_publish_keeps_the_approval(server, a_dir, hw_draft, monkeypatch):
    from tools import assignment_skill

    def refuse(*a, **k):
        raise SystemExit("x")
    monkeypatch.setattr(assignment_skill, "build", refuse)
    job = approve_it(server)
    assert job["error"] == "" and job["result"]["skill"] == {"error": "x"}                      # the approval stands, the error is the result's
    assert "מאושר" in (notes(a_dir) / paths.RUBRIC_LOG).read_text(encoding="utf-8")
    now = state(server)[1]
    assert now["file"]["approved"] is True and now["draft"] is None
    assert now["skill"]["names"] == [] and now["skill"]["published"] is False and now["skill"]["canPublish"] is True
    st, got = act(server, "publish")                                                            # "לבנות שוב" says the same, as its own job
    assert st == 202
    again = finished(server, "publish")
    assert again["error"] == "x" and again["result"] is None


def test_an_assignment_without_a_moodle_id_cannot_publish(server, a_dir, hw_draft):
    approve_it(server)
    info = details_of(a_dir)
    del info["id"]
    (a_dir / paths.INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    assert skill_of(server)["canPublish"] is False
    before = new_jobs.get(new_jobs.key_of(a_dir))
    st, got = act(server, "publish")
    assert st == 400 and "מזהה" in got["error"]
    assert new_jobs.get(new_jobs.key_of(a_dir)) is before                                       # no job started


def test_an_assignment_with_no_delivered_rubric_cannot_publish(server, a_dir):
    assert skill_of(server)["canPublish"] is False
    st, got = act(server, "publish")
    assert st == 400 and "מחוון" in got["error"] and new_jobs.get(new_jobs.key_of(a_dir)) is None


def test_publishing_waits_for_a_job_and_for_another_computer(server, a_dir, hw_draft):
    approve_it(server)
    (notes(a_dir) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    st, got = act(server, "publish")
    assert st == 409 and "נועה (OTHER-PC-9)" in got["error"]
    (notes(a_dir) / paths.RUBRIC_LOCK).unlink()
    job = new_jobs.start("build", new_jobs.key_of(a_dir), lambda j: threading.Event().wait(5))
    assert act(server, "publish")[0] == 409
    job.stop.set()


def test_an_imported_rubric_is_published_though_it_has_no_rubric_json(server, importable, fake_claude):
    text = _import_md(points=(20, 20, 20, 20, 20))
    import_it(server, text)
    finished(server, "import")
    job = approve_it(server, confirmPoints=0)
    assert job["error"] == "" and "skill" in job["result"]["skill"] and "error" not in job["result"]["skill"], job["result"]
    assert not (notes(importable) / paths.RUBRIC_JSON).exists()
    s = skill_of(server)
    assert s["published"] is True and s["behind"] == {} and state(server)[1]["imported"] is True


def test_the_course_settings_save_lists_the_skills_that_are_behind(server, a_dir, hw_draft):
    st, got = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {"level": "normal"}}, HDR)
    assert st == 200 and got["skillsBehind"] == []                                              # no skill yet: nothing behind
    name = approve_it(server)["result"]["skill"]["skill"]
    st, got = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {"level": "normal"}}, HDR)
    assert got["skillsBehind"] == []                                                            # saved the same: no change
    st, got = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {"level": "strict"}}, HDR)
    assert st == 200 and got["level"] == "strict"
    assert got["skillsBehind"] == [{"assignment": HW, "skill": name, "changes": ["Course settings.json"]}]
    assert list(skill_of(server)["behind"]) == [name]


def test_the_publish_route_is_listed_as_a_full_string():
    from pathlib import Path
    source = Path(new_rubric.__file__).read_text(encoding="utf-8")
    assert '"/api/new/rubric/publish"' in source and "/api/new/rubric/publish" in new_rubric.WRITES


# ---------- fix round 1: the run lock, the approved rubric, no retry from outside, a cheap state ----------
def test_the_publish_job_holds_the_run_lock_while_it_builds(server, a_dir, hw_draft, monkeypatch):
    from tools import assignment_skill
    approve_it(server)
    seen = []
    real = assignment_skill.build

    def build(*a, **k):
        seen.append((notes(a_dir) / paths.RUBRIC_LOCK).exists())
        return real(*a, **k)
    monkeypatch.setattr(assignment_skill, "build", build)
    assert act(server, "publish")[0] == 202
    assert finished(server, "publish")["error"] == "" and seen == [True]
    assert not (notes(a_dir) / paths.RUBRIC_LOCK).exists()                 # released when it ends


def test_a_publish_waits_while_a_grading_part_runs_or_grading_runs_here(server, a_dir, hw_draft, monkeypatch):
    from dashboard import actions
    approve_it(server)
    before = new_jobs.get(new_jobs.key_of(a_dir))
    part = a_dir / "Grading part 1 in progress.txt"
    part.write_text("נועה (OTHER-PC-9) 2026-12-23 09:00", encoding="utf-8")
    st, got = act(server, "publish")
    assert st == 409 and "בדיקה רצה על המטלה" in got["error"] and new_jobs.get(new_jobs.key_of(a_dir)) is before
    part.unlink()
    monkeypatch.setattr(actions, "grade_status", lambda: {"running": True, "course": COURSE, "assignment": HW})
    st, got = act(server, "publish")
    assert st == 409 and "רצה עכשיו במחשב הזה" in got["error"] and new_jobs.get(new_jobs.key_of(a_dir)) is before
    monkeypatch.setattr(actions, "grade_status", lambda: {"running": False})
    assert act(server, "publish")[0] == 202
    assert finished(server, "publish")["error"] == ""


def test_a_delivered_rubric_nobody_approved_cannot_publish(server, root, a_dir, draft_for_hw):
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="אורי")
    s = skill_of(server)
    assert s["canPublish"] is False and s["names"] == [] and s["approved"] is False
    before = new_jobs.get(new_jobs.key_of(a_dir))
    st, got = act(server, "publish")
    assert st == 400 and "אושר" in got["error"] and new_jobs.get(new_jobs.key_of(a_dir)) is before
    assert finished(server, "approve") if act(server, "approve")[0] == 202 else False
    assert skill_of(server)["canPublish"] is True and skill_of(server)["published"] is True      # approving publishes


def test_publish_gives_a_failure_of_the_build_as_a_400_in_hebrew_and_no_other_exception_type(server, a_dir, hw_draft, monkeypatch):
    from tools import assignment_skill
    approve_it(server)

    def denied(*a, **k):
        raise PermissionError(5, "Access is denied")
    monkeypatch.setattr(assignment_skill, "build", denied)
    assert act(server, "publish")[0] == 202
    job = finished(server, "publish")
    assert job["error"].startswith("בניית הסקיל נכשלה") and job["result"] is None
    with pytest.raises(ValueError):
        new_rubric.publish(a_dir, "מתן")


def test_the_skill_state_is_not_recomputed_while_nothing_changed(server, a_dir, hw_draft, monkeypatch):
    from tools import assignment_skill
    approve_it(server)
    calls = []
    real = assignment_skill.stale
    monkeypatch.setattr(assignment_skill, "stale", lambda p: calls.append(p) or real(p))
    new_rubric._skill_memo.clear()
    first = skill_of(server)
    for _ in range(3):
        assert skill_of(server) == first
    assert len(calls) == 1 and first["behind"] == {}                          # one scan for four polls
    md = a_dir / "פדגוגי" / "Rubric.md"
    md.write_text(md.read_text(encoding="utf-8") + "\nעוד\n", encoding="utf-8")
    assert list(skill_of(server)["behind"]) == first["names"] and len(calls) == 2     # a changed file is seen at once
    assert skill_of(server) and len(calls) == 2


def test_a_package_with_a_broken_manifest_does_not_break_the_state(server, root, a_dir, hw_draft):
    name = approve_it(server)["result"]["skill"]["skill"]
    manifest = root / COURSE / "Grading skills" / name / "MANIFEST.json"
    info = json.loads(manifest.read_text(encoding="utf-8"))
    del info["files"]
    manifest.write_text(json.dumps(info), encoding="utf-8")
    st, got = state(server)
    assert st == 200 and got["skill"]["error"] and got["skill"]["behind"] == {} and got["file"]["approved"] is True


def test_the_skill_state_does_not_scan_while_a_job_of_the_assignment_runs(server, a_dir, hw_draft, monkeypatch):
    from tools import assignment_skill
    approve_it(server)
    first = skill_of(server)
    calls = []
    real = assignment_skill.stale
    monkeypatch.setattr(assignment_skill, "stale", lambda p: calls.append(p) or real(p))
    md = a_dir / "פדגוגי" / "Rubric.md"
    md.write_text(md.read_text(encoding="utf-8") + "\nעוד\n", encoding="utf-8")        # the inputs changed, but a build replaces them now
    gate = threading.Event()
    job = new_jobs.start("build", new_jobs.key_of(a_dir), lambda j: gate.wait(10))
    try:
        for _ in range(3):
            assert skill_of(server)["behind"] == first["behind"] and calls == []      # the last scan, no hashing under a running job
    finally:
        gate.set()
        job.stop.set()
    for _ in range(300):
        if not new_jobs.get(new_jobs.key_of(a_dir)).running:
            break
        threading.Event().wait(0.02)
    assert list(skill_of(server)["behind"]) == first["names"] and len(calls) == 1      # and it looks again when the job is over


def test_a_poll_that_meets_a_file_being_replaced_is_answered_after_a_moment(server, a_dir, monkeypatch):
    real, refused = new_rubric.state, []

    def state_once_denied(root, a):
        if not refused:
            refused.append(1)
            raise PermissionError(13, "Permission denied")        # the build replaces Assignment details.json at this instant
        return real(root, a)
    monkeypatch.setattr(new_rubric, "state", state_once_denied)
    st, got = state(server)
    assert st == 200 and refused == [1] and got["moodleId"] == "3438636"


def _put_stale(a_dir, n, fp="", approved=False):
    from grading import grade as g
    from moodle import grades
    g.write_notes(a_dir, n, {"points": [1.0], "comments": [""], "mistakes": [[]], "unsure": [False], "marks": [],
                             **({"rubric_fp": fp} if fp else {})})
    grades.update_own(a_dir, n, {"grade": "90", "feedback": "f", "graded_by": "מתן", "graded_at": "2026-12-20T10:00:00",
                                 "approved": "מתן 2026-12-21 10:00" if approved else ""}, who="מתן")


def _stale(server, model="claude-sonnet-5-5"):
    return call(server, "GET", f"/api/new/rubric/stale?course={quote(COURSE)}&assignment={quote(HW)}&model={model}", headers=HDR)


def test_stale_gives_the_works_the_holders_and_the_price_of_one(server, root, a_dir):
    from moodle import claims
    _put_stale(a_dir, "0001", "aaaaaaaaaaaaaaaa", approved=True)
    _put_stale(a_dir, "0002", "aaaaaaaaaaaaaaaa")
    _put_stale(a_dir, "0003")
    claims.take(a_dir, ["0002"], "מתן")
    (root / paths.USAGE_LOG).write_text(
        json.dumps({"at": "2026-12-20T10:00:00", "model": "claude-sonnet-5-5", "purpose": "grade", "cost_usd": 0.4}) + "\n" +
        json.dumps({"at": "2026-12-20T11:00:00", "model": "claude-sonnet-5-5", "purpose": "grade", "cost_usd": 0.6}) + "\n", encoding="utf-8")
    st, got = _stale(server)
    assert st == 200
    assert (got["older"], got["unknown"], got["approved"], got["mine"], got["free"], got["others"]) == (
        ["0002"], ["0003"], 1, ["0002"], ["0003"], {})
    assert got["perWorkUsd"] == 0.5 and len(got["fingerprint"]) == 16


def test_stale_quotes_the_average_of_the_model_asked(server, root, a_dir):
    (root / paths.USAGE_LOG).write_text(
        json.dumps({"at": "2026-12-20T10:00:00", "model": "claude-opus-5-5", "purpose": "grade", "cost_usd": 0.97}) + "\n" +
        json.dumps({"at": "2026-12-20T11:00:00", "model": "claude-sonnet-5-5", "purpose": "grade", "cost_usd": 0.16}) + "\n", encoding="utf-8")
    base = f"/api/new/rubric/stale?course={quote(COURSE)}&assignment={quote(HW)}"
    assert call(server, "GET", base + "&model=claude-opus-5-5", headers=HDR)[1]["perWorkUsd"] == 0.97
    assert call(server, "GET", base + "&model=claude-sonnet-5-5", headers=HDR)[1]["perWorkUsd"] == 0.16
    assert call(server, "GET", base + "&model=claude-haiku-5-5", headers=HDR)[1]["perWorkUsd"] is None


def test_stale_when_a_file_cannot_be_read_says_so_in_hebrew(server, a_dir, monkeypatch):
    from rubric import stale
    def boom(a):
        raise PermissionError("locked")
    monkeypatch.setattr(stale, "stale_works", boom)
    st, got = _stale(server)
    assert st == 400 and "לא נקרא" in got["error"]


def test_stale_without_a_usage_log_has_no_price(server, a_dir):
    st, got = _stale(server)
    assert st == 200 and got["perWorkUsd"] is None and got["older"] == []


def test_stale_reads_only(server, root, a_dir):
    _put_stale(a_dir, "0002", "aaaaaaaaaaaaaaaa")
    before = sorted((p.relative_to(root).as_posix(), p.stat().st_size) for p in root.rglob("*") if p.is_file())
    assert _stale(server)[0] == 200
    assert sorted((p.relative_to(root).as_posix(), p.stat().st_size) for p in root.rglob("*") if p.is_file()) == before


def test_stale_of_another_assignment_that_does_not_exist_is_404(server):
    st, _ = call(server, "GET", f"/api/new/rubric/stale?course={quote(COURSE)}&assignment={quote('Assignment 99')}", headers=HDR)
    assert st == 404


def test_the_stale_address_has_no_post(server):
    st, _ = call(server, "POST", "/api/new/rubric/stale", {"course": COURSE, "assignment": HW}, headers=HDR)
    assert st == 404


# ---------- calibration from graded works (Task 15, item 22) ----------
def _graded_by_current(a_dir, count=3, fp=None):
    """`count` works graded by the material that grades now (their notes carry its fingerprint)."""
    from grading import grade as g
    from moodle import grades
    fp = fp or g.context_fingerprint(a_dir)
    for n in range(1, count + 1):
        g.write_notes(a_dir, f"{n:04d}", {"points": [10.0] * 5, "comments": [""] * 5, "mistakes": [["חיתוך ריק בלי נימוק"]] + [[]] * 4,
                                          "unsure": [False] * 5, "marks": [], "rubric_fp": fp})
        grades.update_own(a_dir, f"{n:04d}", {"grade": "90", "feedback": "f", "graded_by": "מתן", "graded_at": "2026-12-20T10:00:00",
                                              "approved": ""}, who="מתן")


def _calibrate(server, **body):
    return act(server, "calibrate", **body)


def _approved(a_dir):
    """The delivered rubric is approved: a delivery line and an approval line in the changelog (the calibrate route needs both)."""
    log = notes(a_dir) / paths.RUBRIC_LOG
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("- סבב 1: נבנה\n- נמסר (מתן, 2026-12-20)\n- מאושר (מתן, 2026-12-20)\n", encoding="utf-8")


def test_the_state_says_how_many_works_of_the_current_rubric_were_graded(server, a_dir, hw_draft):
    cal = state(server)[1]["calibration"]
    assert cal == {"graded": 0, "needed": 3, "ok": False, "cost": "≈ 15–25K טוקנים", "imported": False, "open": 0, "last": None,
                   "uncounted": 0}   # 3 works in the folder
    _graded_by_current(a_dir, 2)
    assert state(server)[1]["calibration"]["graded"] == 2 and state(server)[1]["calibration"]["needed"] == 1
    _graded_by_current(a_dir, 3)
    assert state(server)[1]["calibration"] == {**cal, "graded": 3, "needed": 0, "ok": True}
    _graded_by_current(a_dir, 3, fp="aaaaaaaaaaaaaaaa")                         # graded by another rubric: none counts now
    assert state(server)[1]["calibration"]["graded"] == 0
    assert state(server)[1]["calibration"]["uncounted"] == 0                     # a fingerprint of another rubric is not "before the site"


def test_the_state_counts_the_works_graded_before_the_site_delivered_the_rubric(server, a_dir, hw_draft):
    # Ruling F-minors (b): no fingerprint and no delivery on record = graded before the site's rubric; the panel says why they do not count
    from grading import grade as g
    _graded_by_current(a_dir, 3)
    for n in ("0001", "0002"):
        note = g.read_notes(a_dir, n)
        note.pop("rubric_fp")
        g.write_notes(a_dir, n, note)
    cal = state(server)[1]["calibration"]
    assert cal["graded"] == 1 and cal["uncounted"] == 2 and cal["ok"] is False


def test_reading_the_calibration_state_writes_nothing(server, root, a_dir, hw_draft):
    _graded_by_current(a_dir)
    before = sorted((p.relative_to(root).as_posix(), p.stat().st_size, p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file())
    assert state(server)[0] == 200 and state(server)[0] == 200
    assert sorted((p.relative_to(root).as_posix(), p.stat().st_size, p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file()) == before


def test_a_calibration_is_a_job_that_needs_a_yes_and_its_patch_applies_only_on_a_yes(server, a_dir, hw_draft, patch_script, fake_round):
    _graded_by_current(a_dir)
    _approved(a_dir)
    st, got = _calibrate(server)
    assert st == 400 and "confirm" in got["error"] and "15–25K" in got["error"] and fake_round.calls == []       # the yes comes first
    st, got = _calibrate(server, confirm=True)
    assert st == 202 and got["job"]["kind"] == "calibrate"
    job = finished(server, "calibrate")
    assert job["error"] == "" and job["result"]["n"] == 1 and job["result"]["works"] == 3
    assert threading.get_ident() not in fake_round.threads and fake_round.calls == [["patches", "questions", "voices"]]
    # nothing is in the table before a person's yes
    assert draft.read_rubric(a_dir) == hw_draft
    got = dilemmas_of(server)[1]
    assert [i["source"] for i in got["items"]] == ["calibration"] * 3 and got["open"] == 3
    add, note, question = got["items"]
    assert add["options"] == ["להוסיף למחוון", "לא"] and add["patch"]["action"] == "add" and note["patch"]["action"] == "note"
    assert question["patch"] is None and question["section"] is None
    now = state(server)[1]
    assert now["draft"]["step"] == "dilemmas" and now["lock"] is None and now["job"]["kind"] == "calibrate"
    assert now["calibration"]["last"]["n"] == 1 and now["calibration"]["last"]["dilemmas"] == 3
    # yes to the row: it is in the draft and the PDF is built again
    st, got = act(server, "dilemmas", action="decide", id=add["id"], text="להוסיף למחוון", scope="section")
    assert st == 200
    rows = [e["desc"] for e in draft.read_rubric(a_dir)["questions"][0]["sections"][0]["errors"]]
    assert "שורה חדשה מהוועדה" in rows and state(server)[1]["draft"]["rendered"] is False     # built once, when moving on
    assert act(server, "step", step="approve")[1]["draft"]["rendered"] is True
    log = draft.draft_dir(a_dir) / paths.RUBRIC_LOG
    assert "כיול מ-" not in (log.read_text(encoding="utf-8") if log.is_file() else "")        # two dilemmas are still open
    after_yes, md = draft.read_rubric(a_dir), (draft.draft_dir(a_dir) / paths.RUBRIC_MD).read_bytes()
    grader_notes = draft.draft_dir(a_dir) / paths.GRADING_NOTES_MD
    notes_before = grader_notes.read_bytes() if grader_notes.is_file() else None
    # "לא" from the screen: scope "section" (what the UI sends for a card with a section), records the decision and writes nothing
    st, got = act(server, "dilemmas", action="decide", id=note["id"], text="לא", scope="section")
    assert st == 200 and next(i for i in got["items"] if i["id"] == note["id"])["applied"] == "נדחה"
    assert draft.read_rubric(a_dir) == after_yes and (draft.draft_dir(a_dir) / paths.RUBRIC_MD).read_bytes() == md
    assert (grader_notes.read_bytes() if grader_notes.is_file() else None) == notes_before
    st, got = act(server, "dilemmas", action="decide", id=question["id"], text="להשאיר", scope="assignment")
    assert st == 200 and got["open"] == 0
    assert (grader_notes.read_bytes() if grader_notes.is_file() else None) == notes_before       # a points answer is no line for the grader
    assert "כיול מ-3 דוחות: +1 שורות, 0 ניסוחים" in log.read_text(encoding="utf-8")            # the last decision closes the round
    points = lambda r: [(q["points"], [s["points"] for s in q["sections"]]) for q in r["questions"]]
    assert points(draft.read_rubric(a_dir)) == points(hw_draft)                                   # a points question changed no points


def test_a_calibration_before_enough_graded_works_is_a_400_before_a_job_starts(server, a_dir, hw_draft, fake_round):
    _graded_by_current(a_dir, 1)
    st, got = _calibrate(server, confirm=True)
    assert st == 400 and "עוד 2 עבודות" in got["error"]
    assert new_jobs.get(new_jobs.key_of(a_dir)) is None and fake_round.calls == []


def test_an_imported_rubric_is_a_400_with_the_briefs_line_and_the_state_says_so(server, a_dir, fake_round):
    _graded_by_current(a_dir)
    imported = draft.notes_dir(a_dir) / "Imported"
    imported.mkdir(parents=True, exist_ok=True)
    (imported / "Rubric.pdf").write_bytes(b"%PDF-1.4\n")
    assert state(server)[1]["calibration"]["imported"] is True
    st, got = _calibrate(server, confirm=True)
    assert st == 400 and got["error"] == "כיול צריך מחוון שנבנה מ-rubric.json"
    assert new_jobs.get(new_jobs.key_of(a_dir)) is None and fake_round.calls == []


def test_a_calibration_without_any_rubric_is_a_400(server, a_dir, fake_round):
    _graded_by_current(a_dir)
    st, got = _calibrate(server, confirm=True)
    assert st == 400 and "אין מחוון" in got["error"] and fake_round.calls == []


def test_a_calibration_while_another_computer_holds_the_run_is_a_409_with_who_and_since(server, a_dir, hw_draft, fake_round):
    _graded_by_current(a_dir)
    _approved(a_dir)
    (notes(a_dir) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    st, got = _calibrate(server, confirm=True)
    assert st == 409 and got["who"] == "נועה (OTHER-PC-9)" and fake_round.calls == [] and new_jobs.get(new_jobs.key_of(a_dir)) is None


def test_a_second_calibration_while_one_runs_is_refused_and_the_phase_is_not_misread(server, a_dir, hw_draft, fake_round):
    _graded_by_current(a_dir)
    _approved(a_dir)
    fake_round.hold.clear()
    assert _calibrate(server, confirm=True)[0] == 202
    st, got = _calibrate(server, confirm=True)
    assert st == 409 and "רצה" in got["error"]
    running = state(server)[1]
    assert running["job"]["kind"] == "calibrate" and running["job"]["running"] is True and running["lock"] is None
    fake_round.hold.set()
    assert finished(server, "calibrate")["error"] == ""


def test_a_failed_calibration_is_the_jobs_error_and_leaves_the_draft_as_it_was(server, a_dir, hw_draft, monkeypatch):
    from grading.claude_jobs import RoleFailed

    def broke(*a, **k):
        raise RoleFailed("נגמרה המכסה של Claude", limit=True)
    monkeypatch.setattr(new_rubric, "role", broke)
    _graded_by_current(a_dir)
    _approved(a_dir)
    before = draft.read_rubric(a_dir)
    assert _calibrate(server, confirm=True)[0] == 202
    job = finished(server, "calibrate")
    assert job["limit"] is True and "המכסה" in job["error"]
    got = state(server)[1]
    assert got["lock"] is None and dilemmas_of(server)[1]["items"] == [] and draft.read_rubric(a_dir) == before


def test_when_the_grading_material_cannot_be_read_the_state_still_answers(server, a_dir, hw_draft, monkeypatch):
    from rubric import calibration

    def boom(a):
        raise PermissionError("locked")
    monkeypatch.setattr(calibration, "eligible", boom)
    got = state(server)
    assert got[0] == 200 and got[1]["calibration"]["ok"] is False and "locked" in got[1]["calibration"]["error"]


def test_the_calibrate_route_is_listed_as_a_full_string():
    from pathlib import Path
    source = Path(new_rubric.__file__).read_text(encoding="utf-8")
    assert '"/api/new/rubric/calibrate"' in source and source.count('"/api/new/rubric/calibrate"') >= 2


def test_a_delivered_but_unapproved_rubric_is_a_400_for_a_calibration(server, a_dir, hw_draft, fake_round):
    """Ruling T15-carry: like the publish of Task 13, the round starts from an APPROVED rubric."""
    _graded_by_current(a_dir)
    st, got = _calibrate(server, confirm=True)
    assert st == 400 and got["error"] == new_rubric.CALIBRATE_NOT_APPROVED and fake_round.calls == []
    log = notes(a_dir) / paths.RUBRIC_LOG
    log.write_text("- נמסר (מתן, 2026-12-20)\n", encoding="utf-8")                       # delivered, nobody approved
    st, got = _calibrate(server, confirm=True)
    assert st == 400 and got["error"] == new_rubric.CALIBRATE_NOT_APPROVED and new_jobs.get(new_jobs.key_of(a_dir)) is None


def test_a_stopped_build_has_its_own_line_for_a_calibration(server, a_dir, hw_draft, fake_round):
    _graded_by_current(a_dir)
    _approved(a_dir)
    draft.write_state(a_dir, step="building")
    st, got = _calibrate(server, confirm=True)
    assert st == 400 and got["error"] == calibration_text("BUILDING") and "סבב הערות" not in got["error"] and fake_round.calls == []


def calibration_text(name):
    from rubric import calibration
    return getattr(calibration, name)


def test_a_calibration_waits_while_the_last_ones_dilemmas_are_open_and_the_state_says_so(server, a_dir, hw_draft, patch_script, fake_round):
    """Ruling T15-second: approval discards the draft but Dilemmas.json stays; a second run would add the same cards again."""
    _graded_by_current(a_dir)
    _approved(a_dir)
    assert state(server)[1]["calibration"]["open"] == 0
    assert _calibrate(server, confirm=True)[0] == 202 and finished(server, "calibrate")["error"] == ""
    assert state(server)[1]["calibration"]["open"] == 3
    calls = len(fake_round.calls)
    st, got = _calibrate(server, confirm=True)
    assert st == 400 and got["error"] == calibration_text("OPEN") and len(fake_round.calls) == calls
    assert len(dilemmas_of(server)[1]["items"]) == 3                                       # no second set of cards
    for i in dilemmas_of(server)[1]["items"]:                                              # every card decided (or removed): it may run again
        assert act(server, "dilemmas", action="decide", id=i["id"], text="לא" if i["patch"] else "x", scope="section" if i["section"] else "assignment")[0] == 200
    assert state(server)[1]["calibration"]["open"] == 0
    assert _calibrate(server, confirm=True)[0] == 202


# ---------- learned-rule proposals (rubric/learned.py, item 23): the course's routes ----------
LEARNED = "/api/new/rubric/learned"


def _learned_events(a_dir, count=3, reason="לא טעות"):
    from activity_log import record
    for i in range(1, count + 1):
        record(a_dir, "grade_edit", "בודק (PC)", number=f"{i:04d}", **{"from": 70, "to": 65}, points_from="20;20", points_to="15;20",
               reason=reason, kind="graded")


def _course_files(root):
    return sorted(p.relative_to(root).as_posix() for p in (root / COURSE).rglob("*")
                  if p.is_file() and (paths.COURSE_SETTINGS in p.parts or paths.LEARNED_PROPOSALS in p.parts))


def test_the_proposals_of_a_course_and_nothing_written_by_asking(server, root, a_dir):
    _learned_events(a_dir, reason="הסימון [v]B לא טעות")
    before = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    st, got = call(server, "GET", f"{LEARNED}?course={quote(COURSE)}", headers=HDR)
    assert st == 200 and list(got) == ["proposals"] and len(got["proposals"]) == 1, got
    p = got["proposals"][0]
    assert (p["kind"], p["count"], p["direction"], p["from"], p["label"]) == ("edits", 3, "down", HW, "דף קבוצות 11")
    assert p["reasons"] == ["הסימון [v]B לא טעות"] and "0001" not in json.dumps(got, ensure_ascii=False)
    assert sorted(p.relative_to(root).as_posix() for p in root.rglob("*")) == before


def test_accept_saves_the_rule_and_answers_with_the_settings_and_the_skills_behind(server, root, a_dir, monkeypatch):
    _learned_events(a_dir)
    pid = call(server, "GET", f"{LEARNED}?course={quote(COURSE)}", headers=HDR)[1]["proposals"][0]["id"]
    behind = [{"assignment": HW, "skill": "grade-linear-0", "changes": ["settings"]}]
    monkeypatch.setattr(new_rubric, "skills_behind", lambda course_dir: behind)
    st, got = call(server, "POST", LEARNED, {"course": COURSE, "id": pid, "action": "accept", "text": "מורידים פחות על סימון"}, headers=HDR)
    assert st == 200 and got["proposals"] == [] and got["skillsBehind"] == behind, got
    assert [x["text"] for x in got["settings"]["learned"]] == ["מורידים פחות על סימון"] and got["settings"]["learned"][0]["by"] == "מתן"
    assert call(server, "GET", f"/api/new/course-settings?course={quote(COURSE)}", headers=HDR)[1]["learned"][0]["text"] == "מורידים פחות על סימון"
    assert call(server, "GET", f"{LEARNED}?course={quote(COURSE)}", headers=HDR)[1]["proposals"] == []
    assert _course_files(root) == [f"{COURSE}/{paths.COURSE_SETTINGS}/מתן.json", f"{COURSE}/{paths.LEARNED_PROPOSALS}/מתן.json"]


def test_dismiss_leaves_the_settings_alone(server, root, a_dir):
    _learned_events(a_dir)
    pid = call(server, "GET", f"{LEARNED}?course={quote(COURSE)}", headers=HDR)[1]["proposals"][0]["id"]
    st, got = call(server, "POST", LEARNED, {"course": COURSE, "id": pid, "action": "dismiss"}, headers=HDR)
    assert st == 200 and got == {"proposals": []}
    assert _course_files(root) == [f"{COURSE}/{paths.LEARNED_PROPOSALS}/מתן.json"]


@pytest.mark.parametrize("body", [{"action": "accept", "text": "כלל"}, {"id": "x", "action": "nothing"}, {"id": "x", "action": "accept", "text": " "},
                                  {"id": "x", "action": "accept"}, {"id": "x", "action": "accept", "text": 5}, {"id": "gone", "action": "accept", "text": "כלל"}])
def test_a_bad_learned_request_is_a_400_in_hebrew_and_writes_nothing(server, root, a_dir, body):
    _learned_events(a_dir)
    st, got = call(server, "POST", LEARNED, {"course": COURSE, **body}, headers=HDR)
    assert st == 400 and got["error"] and any("א" <= c <= "ת" for c in got["error"]), got
    assert _course_files(root) == []


def test_a_course_the_site_does_not_show_is_404_and_an_assignment_key_is_400(server, root):
    assert call(server, "GET", f"{LEARNED}?course={quote('2026-2027/A/No Such Course')}", headers=HDR)[0] == 404
    assert call(server, "POST", LEARNED, {"course": "2026-2027/A/No Such Course", "id": "x", "action": "dismiss"}, headers=HDR)[0] == 404
    assert call(server, "GET", f"{LEARNED}?course={quote(COURSE)}&assignment={quote(HW)}", headers=HDR)[0] == 400
    assert call(server, "POST", LEARNED, {"course": COURSE, "assignment": HW, "id": "x", "action": "dismiss"}, headers=HDR)[0] == 400
    assert _course_files(root) == []


def test_an_unfinished_stub_is_400_and_a_rule_another_computer_overrode_is_409_and_waits(server, root, a_dir):
    _learned_events(a_dir)
    p = call(server, "GET", f"{LEARNED}?course={quote(COURSE)}", headers=HDR)[1]["proposals"][0]
    st, got = call(server, "POST", LEARNED, {"course": COURSE, "id": p["id"], "action": "accept", "text": p["text"]}, headers=HDR)
    assert st == 400 and "הכלל" in got["error"] and _course_files(root) == []
    folder = root / COURSE / paths.COURSE_SETTINGS
    folder.mkdir(parents=True)
    (folder / "אחר.json").write_text(json.dumps({"level": "strict", "at": "2099-01-01T00:00:00+00:00", "by": "אחר"}), encoding="utf-8")
    st, got = call(server, "POST", LEARNED, {"course": COURSE, "id": p["id"], "action": "accept", "text": "מורידים פחות"}, headers=HDR)
    assert st == 409 and "נשארה" in got["error"], got
    assert [x["id"] for x in call(server, "GET", f"{LEARNED}?course={quote(COURSE)}", headers=HDR)[1]["proposals"]] == [p["id"]]
    assert not (root / COURSE / paths.LEARNED_PROPOSALS).exists()


# ---------- the final fix wave (final-review.md: Important #1-#3, the approve route's up-front refusals) ----------
def _skill_packages(root) -> list[str]:
    folder = root / COURSE / "Grading skills"
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


def test_approving_as_is_while_a_grading_part_runs_keeps_the_approval_and_builds_no_skill(server, root, a_dir, draft_for_hw):
    # Ruling F1-publish-guard: a delivered rubric with NO draft (the chat's), approved as it is, while grading runs
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="אורי")
    part = a_dir / "Grading part 1 in progress.txt"
    part.write_text("נועה (OTHER-PC-9) 2026-12-23 09:00", encoding="utf-8")
    assert state(server)[1]["draft"] is None
    st, got = act(server, "approve")
    assert st == 202, got
    job = finished(server)
    assert job["error"] == "" and job["result"]["delivered"] == []
    why = job["result"]["skill"]["error"]
    assert "בדיקה רצה על המטלה" in why and "לבנות שוב" in why, why                    # the screen shows it with "לבנות שוב"
    assert "grading_options" not in details_of(a_dir)                                         # the details are not touched mid-run
    assert _skill_packages(root) == [] and not any(new_rubric.SKILLS_DIR.glob("*"))           # no package was built
    assert state(server)[1]["file"]["approved"] is True                                        # the approval stands
    st, got = act(server, "publish")                                                           # the publish route: 409 as before
    assert st == 409 and "בדיקה רצה על המטלה" in got["error"]
    part.unlink()
    assert act(server, "publish")[0] == 202                                                    # after the run: "לבנות שוב" builds it
    assert finished(server, "publish")["error"] == "" and "grading_options" in details_of(a_dir) and _skill_packages(root)


def test_approving_as_is_while_grading_runs_on_this_computer_builds_no_skill(server, root, a_dir, draft_for_hw, monkeypatch):
    from dashboard import actions
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="אורי")
    monkeypatch.setattr(actions, "grade_status", lambda: {"running": True, "course": COURSE, "assignment": HW})
    assert act(server, "approve")[0] == 202
    job = finished(server)
    assert job["error"] == "" and "רצה עכשיו במחשב הזה" in job["result"]["skill"]["error"]
    assert "grading_options" not in details_of(a_dir) and _skill_packages(root) == []
    monkeypatch.setattr(actions, "grade_status", lambda: {"running": True, "course": COURSE, "assignment": "Assignment 9"})
    assert act(server, "publish")[0] == 202                                                    # grading of another assignment: no reason to wait
    assert finished(server, "publish")["error"] == "" and "grading_options" in details_of(a_dir)


def test_publish_itself_refuses_while_grading_runs_for_any_caller(server, root, a_dir, hw_draft):
    approve_it(server)
    options = details_of(a_dir)["grading_options"]
    packages = _skill_packages(root)
    md = a_dir / "פדגוגי" / "Rubric.md"
    md.write_text(md.read_text(encoding="utf-8") + "\nשורה חדשה\n", encoding="utf-8")
    (a_dir / "Grading part 2 in progress.txt").write_text("נועה (OTHER-PC-9) 2026-12-23 09:00", encoding="utf-8")
    with pytest.raises(ValueError, match="בדיקה רצה על המטלה"):
        new_rubric.publish(a_dir, "מתן")
    assert details_of(a_dir)["grading_options"] == options and _skill_packages(root) == packages
    assert json.loads((root / COURSE / "Grading skills" / packages[0] / "MANIFEST.json").read_text(encoding="utf-8"))["version"] == 1


def _rendered_table(server, a_dir):
    """The draft's table saved through the site: the render records what it wrote (State.json's hashes)."""
    st, got = act(server, "table", rubric=rubric_of())
    assert st == 200 and got["rendered"] is True, got
    return draft.read_state(a_dir)


def test_a_draft_whose_rubric_md_is_not_the_rendered_one_is_refused_at_approve_and_nothing_is_delivered(server, a_dir, hw_draft):
    # Ruling F2-render-hash: OneDrive brought State.json and rubric.json, but Rubric.md is still the older one
    s = _rendered_table(server, a_dir)
    assert s["rendered_md"] and s["rendered_pdf"] and s["rendered_from"] == draft.rubric_sha(a_dir)
    assert state(server)[1]["draft"]["rendered"] is True and state(server)[1]["draft"]["syncing"] is False
    md = draft.draft_dir(a_dir) / "Rubric.md"
    md.write_text(md.read_text(encoding="utf-8").replace("טעות", "טעות ישנה"), encoding="utf-8")
    now = state(server)[1]["draft"]
    assert now["rendered"] is False and now["syncing"] is True
    st, got = act(server, "approve")
    assert st == 409 and "מסתנכרנת" in got["error"], got
    assert state(server)[1]["job"] is None and not (draft.pedagogy_dir(a_dir) / "Rubric.md").exists()
    assert draft.draft_dir(a_dir).is_dir()


def test_discarding_a_draft_brings_back_the_remarks_its_rounds_handled(server, a_dir, hw_draft, patch_script, fake_round):
    # Ruling F3-discard-remarks: the round marked it handled; throwing the draft away must not make it vanish
    rid = remark_it(server)[1]["remark"]["id"]
    kept = remark_it(server, text="הערה שלא נכנסה לסבב")[1]["remark"]["id"]
    assert round_it(server, [rid])[0] == 202 and finished(server, "round")["error"] == ""
    now = state(server)[1]
    assert [r["id"] for r in now["remarks"]["open"]] == [kept] and now["rounds"][0]["remarks"] == [rid]
    st, got = act(server, "discard", yes=True)
    assert st == 200 and got["draft"] is None and got["reopened"] == 1, got
    after = state(server)[1]
    assert sorted(r["id"] for r in after["remarks"]["open"]) == sorted([rid, kept]) and after["remarks"]["handled"] == 0
    assert after["rounds"] == [] and not draft.draft_dir(a_dir).exists()


def test_approving_a_draft_keeps_the_remarks_its_rounds_handled(server, a_dir, hw_draft, patch_script, fake_round):
    rid = remark_it(server)[1]["remark"]["id"]
    assert round_it(server, [rid])[0] == 202 and finished(server, "round")["error"] == ""
    assert approve_it(server)["error"] == ""
    now = state(server)[1]
    assert now["draft"] is None and now["remarks"]["open"] == [] and now["remarks"]["handled"] == 1


def test_approve_refuses_another_computers_run_up_front_also_without_a_draft(server, a_dir, draft_for_hw):
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="אורי")                     # the chat's rubric: no draft, no precheck
    (notes(a_dir) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    st, got = act(server, "approve")
    assert st == 409 and got["who"] == "נועה (OTHER-PC-9)" and state(server)[1]["job"] is None
    assert state(server)[1]["file"]["approved"] is False


def test_approve_refuses_a_job_running_here_up_front(server, a_dir, draft_for_hw):
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="אורי")
    go = threading.Event()
    job = new_jobs.start("samples", new_jobs.key_of(a_dir), lambda j: go.wait(10))
    st, got = act(server, "approve")
    assert st == 409 and got["error"] and new_jobs.get(new_jobs.key_of(a_dir)) is job
    go.set()
    assert state(server)[1]["file"]["approved"] is False
