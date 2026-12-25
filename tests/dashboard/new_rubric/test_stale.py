"""The works graded with an older rubric, and the price of grading them again (item 21)."""
from __future__ import annotations

import json
from urllib.parse import quote

from moodle import paths
from tests.dashboard.helpers import COURSE, HDR, HW, call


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
