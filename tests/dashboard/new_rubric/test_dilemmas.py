"""The dilemmas a person decides (item 16)."""
from __future__ import annotations

from datetime import datetime

import pytest

from dashboard import actions
from moodle import paths
from rubric import draft
from tests.dashboard.new_rubric.helpers import LABELS5, act, dilemmas_of, finished, notes, state


D_ITEM = {"source": "new-grader", "q": LABELS5[0], "section": {"q": LABELS5[0], "letter": "א"}, "seen": 3, "text": "שאלה", "options": ["כן", "לא"]}


def test_dilemmas_of_an_assignment_without_any_are_empty_and_the_state_counts_them(server, a_dir):
    from rubric import questions
    assert dilemmas_of(server) == (200, {"items": [], "open": 0, "decided": 0, "block": 10, "cost": questions.COST})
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
    monkeypatch.setattr(actions, "me", lambda: {"name": "מתן"})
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


# ---------- "עוד 10 שאלות" ----------
def test_more_questions_are_a_job_that_needs_a_yes_and_join_the_list(server, a_dir, hw_draft, fake_round):
    st, got = act(server, "questions")
    assert st == 400 and "30–80K" in got["error"] and fake_round.calls == []                     # the yes comes first
    st, got = act(server, "questions", confirm=True)
    assert st == 202 and got["job"]["kind"] == "questions"
    job = finished(server, "questions")
    assert job["error"] == "" and job["result"] == {"added": 2} and fake_round.calls == [["questions"]]
    got = dilemmas_of(server)[1]
    assert got["open"] == 2 and got["items"][0]["section"] == {"q": LABELS5[0], "letter": "א"} and got["items"][1]["section"] is None
    assert state(server)[1]["draft"]["step"] == "dilemmas" and state(server)[1]["lock"] is None
    act(server, "questions", confirm=True)
    assert finished(server, "questions")["result"] == {"added": 0}                                # nothing is left to ask


def test_more_questions_need_an_open_draft(server, a_dir, fake_round):
    st, got = act(server, "questions", confirm=True)
    assert st == 400 and "אין טיוטה" in got["error"] and fake_round.calls == []


def test_moving_on_gives_the_questions_nobody_answered_their_default_and_the_pdf_has_it(server, a_dir, hw_draft, patch_script):
    from rubric import dilemmas
    draft.write_state(a_dir, step="dilemmas")
    dilemmas.add(a_dir, [{**D_ITEM, "options": ["חץ חסר: הערה בלבד", "חץ חסר: מורידים 1"]}])
    assert act(server, "step", step="dilemmas")[0] == 200 and dilemmas_of(server)[1]["open"] == 1      # still at the questions
    assert act(server, "step", step="approve")[1]["draft"]["rendered"] is True
    got = dilemmas_of(server)[1]
    assert got["open"] == 0 and got["items"][0]["decision"]["default"] is True
    assert "חץ חסר: הערה בלבד" in (draft.draft_dir(a_dir) / "Rubric.md").read_text(encoding="utf-8")
