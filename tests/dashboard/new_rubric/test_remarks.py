"""Remarks on the rubric and the committee's rounds on them (item 17)."""
from __future__ import annotations

import json
import threading
from datetime import datetime

import pytest

from dashboard import new_jobs, new_rubric_jobs
from moodle import paths
from rubric import draft
from tests.dashboard.new_rubric.helpers import LABELS5, act, approve_it, finished, notes, remark_it, round_it, state


SECRET_NAME, SECRET_ID, SECRET_EMAIL = "Dana Levi", "123456782", "dana.levi@example.com"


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
    monkeypatch.setattr(new_rubric_jobs, "role", broke)
    rid = remark_it(server)[1]["remark"]["id"]
    assert round_it(server, [rid])[0] == 202
    job = finished(server, "round")
    assert job["limit"] is True and "המכסה" in job["error"]
    got = state(server)[1]
    assert [r["id"] for r in got["remarks"]["open"]] == [rid] and got["rounds"] == [] and got["lock"] is None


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
