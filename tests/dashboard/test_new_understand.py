"""POST /api/new/course-settings/understand (dashboard/new_understand.py): this computer's Claude reads the course's free
text and says, line by line, what each line is: a rule for grading, a setting of the page, or unclear. Nothing is saved
by asking, and Claude sees only the text and the list of the settings it may name. Every Claude here is a fake `run`."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from dashboard import new_understand as nu
from moodle import claude_code, course_settings, paths
from tests.dashboard.helpers import COURSE, HDR, HW, call

PATH = "/api/new/course-settings/understand"
TEXT = "בהגשה 3 לא להוריד על סדר השורות.\nלא לתת ציון, רק הערות.\nמה עושים עם מי שהגיש דף לא נכון?"


class FakeRun:
    """Stands for subprocess.run of the claude CLI: keeps what it was given, answers with `answer` (or stdout as is)."""

    def __init__(self, answer=None, stdout=None, returncode=0, raises=None):
        self.answer, self.stdout, self.returncode, self.raises = answer, stdout, returncode, raises
        self.calls: list[dict] = []

    def __call__(self, cmd, **kw):
        cwd = Path(kw["cwd"])
        self.calls.append({"cmd": cmd, **kw, "cwd_files": sorted(p.name for p in cwd.iterdir())})
        if self.raises:
            raise self.raises
        out = self.stdout if self.stdout is not None else json.dumps({"type": "result", "structured_output": self.answer})
        return subprocess.CompletedProcess(cmd, self.returncode, out, "")


def item(line, kind, **extra):
    return {"line": line, "kind": kind, **extra}


ONE_OF_EACH = {"items": [
    item("בהגשה 3 לא להוריד על סדר השורות.", "rule"),
    item("לא לתת ציון, רק הערות.", "setting", key="moodle.mode", value="none"),
    item("להחמיר בבדיקה.", "setting", key="level", value="strict"),
    item("טעויות חישוב לא מורידות.", "setting", key="ignore.calc", value="true"),
    item("מה עושים עם מי שהגיש דף לא נכון?", "question", note="לא ברור אם הכוונה לכל המטלות או רק להגשה 3"),
]}


@pytest.fixture
def installed(monkeypatch):
    monkeypatch.setattr(claude_code, "find_claude", lambda: "claude")


# ---------- the module ----------
def test_one_of_each_kind_comes_back_checked_with_its_labels(installed):
    run = FakeRun(ONE_OF_EACH)
    got = nu.understand(TEXT, run=run)
    assert got == [
        {"line": "בהגשה 3 לא להוריד על סדר השורות.", "kind": "rule"},
        {"line": "לא לתת ציון, רק הערות.", "kind": "setting",
         "setting": {"key": "moodle.mode", "value": "none", "label": "מה הסטודנטים מקבלים", "valueLabel": "רק הערות, בלי ציון"}},
        {"line": "להחמיר בבדיקה.", "kind": "setting",
         "setting": {"key": "level", "value": "strict", "label": "רמת הבדיקה", "valueLabel": "מחמירה"}},
        {"line": "טעויות חישוב לא מורידות.", "kind": "setting",
         "setting": {"key": "ignore.calc", "value": True, "label": "להתעלם מטעויות חישוב", "valueLabel": "כן"}},
        {"line": "מה עושים עם מי שהגיש דף לא נכון?", "kind": "question", "note": "לא ברור אם הכוונה לכל המטלות או רק להגשה 3"},
    ]


def test_claude_runs_with_no_tools_in_an_empty_folder_and_gets_only_the_prompt(installed):
    run = FakeRun({"items": []})
    nu.understand(TEXT, run=run)
    (c,) = run.calls
    cmd = c["cmd"]
    assert cmd[0] == "claude" and "-p" in cmd
    assert cmd[cmd.index("--tools") + 1] == ""
    for flag in ("--strict-mcp-config", "--no-session-persistence", "--no-chrome"):
        assert flag in cmd, flag
    assert cmd[cmd.index("--setting-sources") + 1] == "project"
    assert json.loads(cmd[cmd.index("--json-schema") + 1]) == nu.SCHEMA
    assert 0 < float(cmd[cmd.index("--max-budget-usd") + 1]) <= 1
    assert cmd[cmd.index("--model") + 1] == nu.MODEL and "sonnet" in nu.MODEL
    assert c["cwd_files"] == [] and not Path(c["cwd"]).exists()  # an empty temp folder, gone afterwards
    assert c["input"] == nu.prompt(TEXT) and c["timeout"] == nu.TIMEOUT_S


def test_the_call_is_the_reports_one_locked_down_call_with_its_own_numbers(monkeypatch):
    """The flags that lock Claude down live in one place (report.ask_claude): this part gives only its schema, model,
    budget, time and folder name."""
    import report
    seen = []
    monkeypatch.setattr(report, "ask_claude", lambda text, **kw: seen.append((text, kw)) or {"items": []})
    run = FakeRun({"items": []})
    assert nu.ask("הטקסט", run=run) == {"items": []}
    ((text, kw),) = seen
    assert text == "הטקסט" and kw == {"run": run, "schema": nu.SCHEMA, "model": nu.MODEL, "budget_usd": nu.BUDGET_USD,
                                      "timeout_s": nu.TIMEOUT_S, "prefix": "understand-"}


def test_the_prompt_holds_the_text_and_the_allowed_values_only():
    p = nu.prompt(TEXT)
    assert TEXT in p and p.startswith(nu.PROMPT_FILE.read_text(encoding="utf-8").strip()[:40])
    for key, (label, values) in nu.KNOWN.items():
        assert key in p and label in p, key
        for value, name in values.items():
            assert json.dumps(value, ensure_ascii=False) in p and name in p, (key, value)
    assert "none" in p and "רק הערות, בלי ציון" in p


@pytest.mark.parametrize("bad", [
    item("שורה", "setting", key="moodle.fixed", value="100"),          # a key the page has, but not one Claude may set
    item("שורה", "setting", key="rubric.points", value="5"),           # never the points or the rubric
    item("שורה", "setting", key="points", value="3"),
    item("שורה", "setting", key="level", value="harsh"),               # a value the setting does not have
    item("שורה", "setting", key="ignore.copy", value="maybe"),
    item("שורה", "setting", key="moodle.mode", value="all"),
    item("שורה", "setting", key="level"),                              # malformed: no value
    item("שורה", "setting"),                                           # no key
    item("שורה", "setting", key=["level"], value="strict"),
    item("שורה", "maybe"),                                             # a kind that is not one of the three
    item("שורה", None),
])
def test_anything_that_is_not_a_known_setting_comes_back_unclear(installed, bad):
    (got,) = nu.understand("שורה", run=FakeRun({"items": [bad]}))
    assert got["kind"] == "question" and got["line"] == "שורה" and got["note"], got
    assert "setting" not in got


def test_lines_without_text_and_items_that_are_not_objects_are_left_out(installed):
    got = nu.understand("x", run=FakeRun({"items": ["x", None, 5, item("  ", "rule"), item("כלל", "rule")]}))
    assert got == [{"line": "כלל", "kind": "rule"}]


def test_a_long_answer_is_cut(installed):
    got = nu.understand("x", run=FakeRun({"items": [item(f"כלל {i}", "rule") for i in range(nu.MAX_ITEMS + 20)]}))
    assert len(got) == nu.MAX_ITEMS


@pytest.mark.parametrize("answer", [None, {"items": "x"}, {"nope": []}, []])
def test_an_answer_that_cannot_be_read_is_an_error(installed, answer):
    stdout = json.dumps({"type": "result", "structured_output": answer, "result": ""})
    with pytest.raises(RuntimeError, match="תשובה לא צפויה"):
        nu.understand("x", run=FakeRun(stdout=stdout))


def test_claude_missing_not_signed_in_or_failing_says_why():
    with pytest.raises(RuntimeError) as e:
        nu.understand("x", run=FakeRun({"items": []}))   # tests/conftest.py: no Claude Code on this computer
    assert str(e.value) == claude_code.NOT_INSTALLED


def test_not_signed_in_timeout_and_crash(installed):
    out = json.dumps({"type": "result", "is_error": True, "result": "Not logged in · Please run /login"})
    with pytest.raises(RuntimeError) as e:
        nu.understand("x", run=FakeRun(stdout=out))
    assert str(e.value) == claude_code.NOT_LOGGED_IN
    with pytest.raises(RuntimeError, match="לא סיים"):
        nu.understand("x", run=FakeRun(raises=subprocess.TimeoutExpired("claude", nu.TIMEOUT_S)))
    with pytest.raises(RuntimeError, match="קוד יציאה 3"):
        nu.understand("x", run=FakeRun(stdout="", returncode=3))


# ---------- the route ----------
def tree(root: Path) -> dict:
    return {str(p.relative_to(root)): (p.stat().st_size, p.stat().st_mtime_ns) for p in root.rglob("*")}


def test_the_route_answers_the_items_and_writes_nothing(root, server, monkeypatch):
    course_settings.save(root / COURSE, "דנה", {"learned": [{"text": "כלל שנשמר", "at": "2026-12-21T10:00:00+02:00", "by": "דנה"}]})
    seen = []
    monkeypatch.setattr(nu, "ask", lambda text, run=None: seen.append(text) or ONE_OF_EACH)
    before = tree(root)
    st, got = call(server, "POST", PATH, {"course": COURSE, "text": TEXT}, HDR)
    assert st == 200 and [x["kind"] for x in got["items"]] == ["rule", "setting", "setting", "setting", "question"]
    assert got["items"][1]["setting"]["value"] == "none"
    assert tree(root) == before                       # nothing saved by asking
    (sent,) = seen
    assert TEXT in sent and "כלל שנשמר" not in sent and HW not in sent and "Linear Algebra" not in sent


def test_the_text_is_1_to_5000_characters_after_strip(server, monkeypatch):
    monkeypatch.setattr(nu, "ask", lambda text, run=None: {"items": []})
    for text in ("", "  \n\t ", "א" * 5001, " " + "א" * 5001 + " ", None, 5, ["x"]):
        st, got = call(server, "POST", PATH, {"course": COURSE, "text": text}, HDR)
        assert st == 400 and got["error"], text
    for text in ("א", "  " + "א" * 5000 + "\n", "😀" * 5000):
        st, got = call(server, "POST", PATH, {"course": COURSE, "text": text}, HDR)
        assert st == 200 and got == {"items": []}, len(text)


def test_the_route_refuses_an_assignment_and_an_unknown_course(server, monkeypatch):
    monkeypatch.setattr(nu, "ask", lambda text, run=None: pytest.fail("Claude was asked"))
    st, got = call(server, "POST", PATH, {"course": COURSE, "assignment": HW, "text": "x"}, HDR)
    assert st == 400 and got["error"]
    st, got = call(server, "POST", PATH, {"course": "2026-2027/A/Nope", "text": "x"}, HDR)
    assert st == 404 and got["error"]


def test_claude_not_ready_is_4xx_with_its_hebrew_message(root, server):
    before = tree(root)
    st, got = call(server, "POST", PATH, {"course": COURSE, "text": TEXT}, HDR)   # no Claude Code in tests
    assert st == 422 and got == {"error": claude_code.NOT_INSTALLED}
    assert tree(root) == before
