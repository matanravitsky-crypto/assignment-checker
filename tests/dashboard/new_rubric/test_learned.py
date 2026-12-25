"""Learned-rule proposals, the course's addresses (item 23)."""
from __future__ import annotations

import json
from urllib.parse import quote

import pytest

from dashboard import new_rubric_draft
from moodle import paths
from tests.dashboard.helpers import COURSE, HDR, HW, call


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
    monkeypatch.setattr(new_rubric_draft, "skills_behind", lambda course_dir: behind)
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
