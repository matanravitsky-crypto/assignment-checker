"""What the team writes about one assignment: POST guidance, what it refuses, who reads it, and the skill that is built again with it."""
from __future__ import annotations

import json

import pytest

from grading import grade
from moodle import paths
from rubric import team_words
from tests.dashboard.new_rubric.helpers import act, approve_it, finished, state

TEXT = "דרך נכונה מספיקה, ועל סימון לא מורידים."


def _of(server):
    return state(server)[1]["guidance"]


def _save(server, text=TEXT, level="", at=None):
    return act(server, "guidance", text=text, level=level, at=at)


def test_saved_words_reach_the_grading_and_the_builders(server, a_dir):
    assert _of(server) == {"text": "", "level": "", "by": None, "at": None, "max": 5000}
    before = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    st, got = _save(server, f"  {TEXT}\n", "lenient")
    assert st == 200 and got["skill"] == "" and got["guidance"]["text"] == TEXT and got["guidance"]["by"] == "מתן"
    assert _of(server) == got["guidance"]
    ctx = grade.load_context(a_dir)
    assert TEXT in ctx.instructions and "מקל" in ctx.instructions
    assert TEXT in team_words.of(a_dir)
    now = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    assert {k: v for k, v in now.items() if k != "guidance"} == before                # nothing else in the details changed


@pytest.mark.parametrize("bad", [{"text": None}, {"text": 5}, {"text": "x" * 5001}, {"level": "soft"}, {"level": None}])
def test_a_bad_request_writes_nothing(server, a_dir, bad):
    before = (a_dir / paths.INFO).read_bytes()
    st, got = act(server, "guidance", **{"text": TEXT, "level": "", "at": None, **bad})
    assert st == 400 and got["error"]
    assert (a_dir / paths.INFO).read_bytes() == before


def test_someone_elses_save_is_told_and_not_replaced(server, a_dir):
    first = _save(server)[1]["guidance"]
    st, got = _save(server, "משהו אחר", at=None)                                       # a page that read before the first save
    assert st == 409 and got["guidance"]["text"] == TEXT and got["guidance"]["at"] == first["at"]
    assert _of(server)["text"] == TEXT
    assert _save(server, "משהו אחר", at=first["at"])[0] == 200 and _of(server)["text"] == "משהו אחר"
    assert _save(server, "משהו אחר", at="old")[0] == 200                               # the same words: nothing to say no to


def test_not_while_the_assignment_is_graded(server, a_dir):
    (a_dir / "Grading part 1 in progress.txt").write_text("x", encoding="utf-8")
    st, got = _save(server)
    assert st == 409 and "בדיקה רצה" in got["error"] and _of(server)["text"] == ""


def test_a_published_skill_is_built_again_with_the_words(server, root, a_dir, hw_draft):
    name = approve_it(server)["result"]["skill"]["skill"]
    st, got = _save(server, level="strict")
    assert st == 200 and got["skill"] == "building"
    job = finished(server, "publish")
    assert job["error"] == "" and job["result"]["skill"] == name and job["result"]["version"] == 2
    assert state(server)[1]["skill"]["behind"] == {}
    package = next((a_dir.parent / paths.GRADING_SKILLS).glob(f"{name}/assignment"))
    assert TEXT in grade.load_context(package).instructions


def test_nothing_written_adds_nothing_to_the_builders(a_dir):
    assert team_words.of(a_dir) == "" and team_words.section(None) == ""
