"""Calibration from graded works (item 22)."""
from __future__ import annotations

import threading
from datetime import datetime

from dashboard import new_jobs, new_rubric_jobs
from moodle import paths
from rubric import draft
from tests.dashboard.new_rubric.helpers import act, dilemmas_of, finished, notes, state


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
    monkeypatch.setattr(new_rubric_jobs, "role", broke)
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


def test_a_delivered_but_unapproved_rubric_is_a_400_for_a_calibration(server, a_dir, hw_draft, fake_round):
    """Ruling T15-carry: like the publish of Task 13, the round starts from an APPROVED rubric."""
    _graded_by_current(a_dir)
    st, got = _calibrate(server, confirm=True)
    assert st == 400 and got["error"] == new_rubric_jobs.CALIBRATE_NOT_APPROVED and fake_round.calls == []
    log = notes(a_dir) / paths.RUBRIC_LOG
    log.write_text("- נמסר (מתן, 2026-12-20)\n", encoding="utf-8")                       # delivered, nobody approved
    st, got = _calibrate(server, confirm=True)
    assert st == 400 and got["error"] == new_rubric_jobs.CALIBRATE_NOT_APPROVED and new_jobs.get(new_jobs.key_of(a_dir)) is None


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
