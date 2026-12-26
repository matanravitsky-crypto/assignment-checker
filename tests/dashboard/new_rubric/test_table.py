"""The table editor, reopening, throwing away and approving (new_rubric_draft.py, new_rubric_jobs.start_approve)."""
from __future__ import annotations

import json
import threading
from datetime import datetime
from urllib.parse import quote

from dashboard import actions, new_jobs
from moodle import paths
from rubric import deliver, draft
from tests.dashboard.helpers import HDR, call
from tests.dashboard.new_rubric.helpers import LABELS5, act, finished, notes, rubric_of, state, table_url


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
