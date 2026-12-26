"""run_role and the background Job (grading/claude_jobs.py), without running claude."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from grading import claude_cli, claude_jobs
from moodle import claude_code


class FakeRole:
    """Stands in for run_bounded: records the command, the kwargs and the files of the run folder while it runs."""

    def __init__(self, stdout=None, returncode=0, raises=None):
        self.stdout = json.dumps({"type": "result", "is_error": False, "structured_output": {"text": "x"}}) \
            if stdout is None else stdout
        self.returncode, self.raises = returncode, raises
        self.cmd = self.kwargs = None
        self.files: list[str] = []
        self.calls = 0

    def __call__(self, cmd, **kwargs):
        self.calls += 1
        self.cmd, self.kwargs = cmd, kwargs
        folder = Path(kwargs["cwd"])
        self.files = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
        if self.raises:
            raise self.raises
        return subprocess.CompletedProcess(cmd, self.returncode, stdout=self.stdout, stderr="")


@pytest.fixture(autouse=True)
def claude_present(monkeypatch):
    monkeypatch.setattr(claude_code, "find_claude", lambda: "claude")
    monkeypatch.setattr(claude_cli, "log_usage", lambda *a, **k: None)


@pytest.fixture
def inputs(tmp_path):
    a = tmp_path / "a.md"
    a.write_text("hello", encoding="utf-8")
    sheet = tmp_path / "sheet"
    sheet.mkdir()
    (sheet / "page-01.jpg").write_bytes(b"jpg")
    return a, sheet


def test_run_role_copies_only_its_inputs_and_returns_the_answer(inputs):
    fake = FakeRole()
    answer = claude_jobs.run_role("prompt", list(inputs), {"type": "object"}, model="m", run=fake)
    assert answer == {"text": "x"}
    assert fake.files == ["a.md", "sheet/page-01.jpg", "system.txt"]
    cwd = fake.kwargs["cwd"]
    assert not Path(cwd).exists()                       # removed afterwards
    assert "OneDrive" not in str(cwd)
    assert Path(cwd).name.startswith("rubric-")
    assert fake.kwargs["capture_output"] and fake.kwargs["timeout"] == claude_jobs.ROLE_TIMEOUT_S
    assert fake.kwargs["encoding"] == "utf-8"
    assert "a.md" in fake.kwargs["input"] and "sheet/page-01.jpg" in fake.kwargs["input"]


def test_system_text_is_the_prompt_with_unix_newlines(inputs):
    seen = {}

    def fake(cmd, **kwargs):
        seen["system"] = (Path(kwargs["cwd"]) / "system.txt").read_bytes()
        return FakeRole()(cmd, **kwargs)

    claude_jobs.run_role("שורה\nשורה2", list(inputs), {}, model="m", run=fake)
    assert seen["system"] == "שורה\nשורה2".encode("utf-8") and b"\r" not in seen["system"]


def test_folder_is_removed_when_the_run_fails(inputs):
    fake = FakeRole(raises=subprocess.TimeoutExpired("claude", 1))
    with pytest.raises(claude_jobs.RoleFailed):
        claude_jobs.run_role("p", list(inputs), {}, model="m", run=fake)
    assert not Path(fake.kwargs["cwd"]).exists()


def test_two_inputs_with_one_name_are_refused(tmp_path):
    one = tmp_path / "x" / "a.md"
    two = tmp_path / "y" / "a.md"
    for f in (one, two):
        f.parent.mkdir()
        f.write_text("t", encoding="utf-8")
    fake = FakeRole()
    with pytest.raises(ValueError):
        claude_jobs.run_role("p", [one, two], {}, model="m", run=fake)
    assert fake.calls == 0


def test_run_role_limits_tools_and_budget(inputs):
    fake = FakeRole()
    claude_jobs.run_role("p", list(inputs), {"type": "object"}, model="mm", effort="high", budget=2.0, tools="Read", run=fake)
    cmd = fake.cmd
    assert cmd[cmd.index("--tools") + 1] == "Read" and "--allowedTools" not in cmd
    assert cmd[cmd.index("--max-budget-usd") + 1] == "2.0"
    assert {"--no-chrome", "--strict-mcp-config", "--no-session-persistence"} <= set(cmd)
    assert cmd[cmd.index("--model") + 1] == "mm" and cmd[cmd.index("--effort") + 1] == "high"
    assert json.loads(cmd[cmd.index("--json-schema") + 1]) == {"type": "object"}
    assert cmd[cmd.index("--add-dir") + 1] == str(fake.kwargs["cwd"])


def test_default_budget_and_no_effort(inputs):
    fake = FakeRole()
    claude_jobs.run_role("p", list(inputs), {}, model="m", run=fake)
    assert fake.cmd[fake.cmd.index("--max-budget-usd") + 1] == str(claude_jobs.ROLE_BUDGET_USD)
    assert "--effort" not in fake.cmd


def test_run_role_with_no_tools(tmp_path):
    fake = FakeRole()
    claude_jobs.run_role("p", [], {}, model="m", tools="", run=fake)
    cmd = fake.cmd
    assert cmd[cmd.index("--tools") + 1] == ""
    assert fake.files == ["system.txt"]
    assert "Read" not in fake.kwargs["input"]            # nothing to read: only a short instruction


def test_run_role_logs_usage_as_rubric(inputs, monkeypatch):
    logged = []
    monkeypatch.setattr(claude_cli, "log_usage", lambda stdout, model, purpose="grade": logged.append((stdout, model, purpose)))
    fake = FakeRole()
    claude_jobs.run_role("p", list(inputs), {}, model="mm", run=fake)
    assert logged == [(fake.stdout, "mm", "rubric")]
    logged.clear()
    claude_jobs.run_role("p", list(inputs), {}, model="mm", purpose="calibration", run=fake)
    assert logged[0][2] == "calibration"


def test_not_logged_in_limit_and_timeout_are_role_failures(inputs):
    login = json.dumps({"type": "result", "is_error": True, "result": "Please run /login"})
    with pytest.raises(claude_jobs.RoleFailed) as e:
        claude_jobs.run_role("p", list(inputs), {}, model="m", run=FakeRole(login))
    assert str(e.value) == claude_code.NOT_LOGGED_IN and e.value.limit is False

    limit = json.dumps({"type": "result", "is_error": True, "result": "You hit your session limit"})
    with pytest.raises(claude_jobs.RoleFailed) as e:
        claude_jobs.run_role("p", list(inputs), {}, model="m", run=FakeRole(limit))
    assert e.value.limit is True

    timeout = subprocess.TimeoutExpired("claude", 60)
    with pytest.raises(claude_jobs.RoleFailed) as e:
        claude_jobs.run_role("p", list(inputs), {}, model="m", timeout=60, run=FakeRole(raises=timeout))
    assert str(e.value) == claude_code.failure_message(timeout, 60) and e.value.limit is False


def test_no_claude_installed(inputs, monkeypatch):
    monkeypatch.setattr(claude_code, "find_claude", lambda: None)
    fake = FakeRole()
    with pytest.raises(claude_jobs.RoleFailed) as e:
        claude_jobs.run_role("p", list(inputs), {}, model="m", run=fake)
    assert str(e.value) == "Claude Code לא מותקן במחשב הזה" and fake.calls == 0


def test_a_job_runs_in_the_background():
    job = claude_jobs.Job("build", "k")
    assert not job.running
    claude_jobs.start(job, lambda j: {"a": 1}).join(5)
    assert job.result == {"a": 1} and not job.running and job.finished_at and job.started_at

    def boom(j):
        raise ValueError("x")

    bad = claude_jobs.Job("build", "k")
    claude_jobs.start(bad, boom).join(5)
    assert bad.error == "x" and bad.limit is False and not bad.running and bad.finished_at

    def quota(j):
        raise claude_jobs.RoleFailed("session limit", limit=True)

    lim = claude_jobs.Job("build", "k")
    claude_jobs.start(lim, quota).join(5)
    assert lim.limit is True and lim.error == "session limit" and not lim.running


def test_job_steps_show_in_the_view():
    job = claude_jobs.Job("build", "k")

    def work(j):
        j.step("reading", 1, 3, "קורא")
        assert j.running and j.view()["phase"] == "reading"
        return None

    claude_jobs.start(job, work).join(5)
    view = job.view()
    assert (view["phase"], view["current"], view["total"], view["message"]) == ("reading", 1, 3, "קורא")
    assert view["result"] is None and view["running"] is False


def test_job_view_has_only_its_fields():
    assert set(claude_jobs.Job("a", "b").view()) == {"kind", "phase", "current", "total", "message", "running",
                                                     "error", "limit", "result", "startedAt", "finishedAt"}
