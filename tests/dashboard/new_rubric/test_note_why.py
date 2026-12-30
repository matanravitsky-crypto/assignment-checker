"""Why a note of the system is not good: POST note-why, the general wording of this computer's Claude, and the proposal."""
from __future__ import annotations

from urllib.parse import quote

import pytest

from dashboard import new_teach
from moodle import claude_code
from rubric import taught
from tests.dashboard.helpers import COURSE, HDR, call
from tests.dashboard.new_rubric.helpers import LABELS5, act

WHY = "הסטודנט נימק במילים, וזה מספיק"


def _proposals(server):
    return call(server, "GET", f"/api/new/rubric/learned?course={quote(COURSE)}", headers=HDR)[1]["proposals"]


def _why(server, **over):
    return act(server, "note-why", **{"why": WHY, "note": "חסר נימוק", "number": "0001", "q": LABELS5[0], **over})


def test_an_explanation_waits_as_a_proposal_even_with_no_claude(server, a_dir):
    st, got = _why(server)
    assert st == 200 and got["taught"]["why"] == WHY and "number" not in got["taught"]
    (p,) = _proposals(server)
    assert p["kind"] == "note" and p["text"] == WHY and p["note"] == "חסר נימוק" and p["label"] == LABELS5[0] and p["by"] == "מתן"
    assert _why(server, missed=True, why="אחר")[1]["taught"]["missed"] is True


@pytest.mark.parametrize("bad", [{"why": ""}, {"why": 5}, {"why": None}, {"number": "12ab"}, {"note": 7}, {"q": 1}])
def test_a_bad_explanation_is_a_content_400_and_writes_nothing(server, a_dir, bad):
    st, got = _why(server, **bad)
    assert st == 400 and got["kind"] == "content"
    assert not taught.folder(a_dir.parent).exists()


def test_claude_words_it_as_a_general_rule(a_dir, monkeypatch):
    seen = []
    monkeypatch.setattr(new_teach, "ask", lambda text, run=None: seen.append(text) or {"rule": "נימוק במילים הוא נימוק מלא."})
    item = taught.add(a_dir, "מתן", WHY, note="חסר נימוק", q=LABELS5[0], number="0001")
    assert new_teach.word(a_dir.parent, "מתן", item)
    assert taught.proposals(a_dir.parent)[0]["text"] == "נימוק במילים הוא נימוק מלא."
    (text,) = seen
    assert WHY in text and "חסר נימוק" in text and LABELS5[0] in text and "0001" not in text


@pytest.mark.parametrize("answer", [None, {}, {"rule": ""}, {"rule": 4}, {"rule": "x" * 501}, RuntimeError("אין Claude")])
def test_a_failed_wording_leaves_the_persons_words(a_dir, monkeypatch, answer):
    def ask(text, run=None):
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(new_teach, "ask", ask)
    item = taught.add(a_dir, "מתן", WHY)
    assert not new_teach.word(a_dir.parent, "מתן", item)
    assert taught.proposals(a_dir.parent)[0]["text"] == WHY


def test_the_wording_runs_only_where_claude_is(a_dir, monkeypatch):
    started = []
    monkeypatch.setattr(new_teach.threading, "Thread", lambda **k: started.append(k) or type("T", (), {"start": lambda self: None})())
    new_teach.teach(a_dir, "מתן", WHY)                                      # tests/conftest.py: no Claude Code on this computer
    assert started == []
    monkeypatch.setattr(claude_code, "find_claude", lambda: "claude")
    new_teach.teach(a_dir, "מתן", "עוד הסבר")
    assert len(started) == 1 and started[0]["args"][2]["why"] == "עוד הסבר"


def test_claude_gets_no_tools_and_an_empty_folder(monkeypatch):
    from tests.dashboard.test_new_understand import FakeRun
    monkeypatch.setattr(claude_code, "find_claude", lambda: "claude")
    run = FakeRun({"rule": "כלל"})
    assert new_teach.ask("x", run=run) == {"rule": "כלל"}
    (c,) = run.calls
    assert c["cmd"][c["cmd"].index("--tools") + 1] == "" and c["cwd_files"] == [] and c["input"] == "x"
