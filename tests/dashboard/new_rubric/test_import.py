"""Bringing in a rubric that exists already (item 18)."""
from __future__ import annotations

import threading
from datetime import datetime
from urllib.parse import quote

import pytest

from dashboard import new_jobs
from moodle import paths
from rubric import draft
from tests.dashboard.helpers import HDR, call
from tests.dashboard.new_rubric.helpers import (LABELS5, _import_md, act, finished, import_it, notes, remark_it, round_it, state, table_url)


def table_of(server):
    return call(server, "GET", table_url(), headers=HDR)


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


def test_an_imported_draft_has_no_round_and_the_answer_says_to_change_the_text(server, importable, fake_claude):
    import_it(server)
    finished(server, "import")
    rid = remark_it(server)[1]["remarks"]["open"][0]["id"]
    st, answer = round_it(server, [rid])
    assert st == 400 and "מתקנים את הטקסט" in answer["error"] and new_jobs.get(new_jobs.key_of(importable)).kind == "import"


def test_a_transcription_with_no_table_is_kept_and_the_review_says_what_approve_needs(server, importable, fake_claude):
    assert import_it(server, "# מחוון בלי טבלה\n\nרק טקסט\n")[0] == 202
    assert finished(server, "import")["error"] == ""
    st, got = table_of(server)
    assert st == 200 and got["markdown"].startswith("# מחוון בלי טבלה") and got["noTable"] is True and got["points"] == []
    assert any("אין טבלת ניקוד" in p and "#details" in p for p in got["problems"])
    st, answer = act(server, "approve")
    assert st == 409 and "#details" in answer["error"]                              # refused with the link until the details' points are confirmed
