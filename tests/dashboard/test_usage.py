"""עלות הבדיקה לאתר: מסכמים את יומן השימוש של Claude Code, מספרים בלבד."""
from __future__ import annotations

import json
from pathlib import Path

from dashboard import actions, usage
from grading import claude_cli
from moodle import paths


def row(**kw):
    base = {"at": "2026-10-23T10:00:00", "model": "claude-opus-5-5", "input": 5, "output": 6000,
            "cache_read": 80000, "cache_write": 20000, "turns": 2, "cost_usd": 1.0}
    return json.dumps({**base, **kw})


def test_no_log_means_no_summary(tmp_path):
    assert usage.summary(tmp_path) is None


def test_sums_runs_cost_and_cache_share(tmp_path):
    (tmp_path / "Grading usage.jsonl").write_text(
        "\n".join([row(), row(cost_usd=0.5, cache_read=0, cache_write=0, input=100, model="claude-sonnet-5-5")]) + "\n", encoding="utf-8")
    s = usage.summary(tmp_path)
    assert s["runs"] == 2 and s["costUsd"] == 1.5 and s["avgUsd"] == 0.75
    assert s["cacheReadShare"] == round(80000 / (80000 + 20005 + 100), 2)
    assert s["models"] == {"claude-opus-5-5": {"runs": 1, "costUsd": 1.0}, "claude-sonnet-5-5": {"runs": 1, "costUsd": 0.5}}
    assert s["since"] == s["last"] == "2026-10-23T10:00:00"


def test_bad_lines_and_missing_numbers_do_not_break_it(tmp_path):
    (tmp_path / "Grading usage.jsonl").write_text(
        "not json\n\n[1, 2]\n" + row(cost_usd=None, cache_read=None, cache_write=None, input=None) + "\n", encoding="utf-8")
    s = usage.summary(tmp_path)
    assert s["runs"] == 1 and s["costUsd"] == 0 and s["cacheReadShare"] is None


def test_a_line_in_a_sync_copy_counts_once(tmp_path):
    line = row() + "\n"
    (tmp_path / "Grading usage.jsonl").write_text(line, encoding="utf-8")
    (tmp_path / "Grading usage-DESKTOP-ABC.jsonl").write_text(line + row(at="2026-10-23T11:00:00") + "\n", encoding="utf-8")
    s = usage.summary(tmp_path)
    assert s["runs"] == 2 and s["last"] == "2026-10-23T11:00:00"


def test_state_carries_the_usage_without_names(root):
    assert actions.state(root)["usage"] is None
    (root / "Grading usage.jsonl").write_text(row() + "\n", encoding="utf-8")
    st = actions.state(root)
    assert st["usage"]["runs"] == 1 and st["usage"]["costUsd"] == 1.0


def test_average_cost_per_purpose(tmp_path):
    (tmp_path / "Grading usage.jsonl").write_text("\n".join([
        row(purpose="grade", cost_usd=0.5), row(purpose="grade", cost_usd=1.0, at="2026-10-23T11:00:00"),
        row(purpose="rubric", cost_usd=4.0), row(cost_usd=9.0, at="2026-10-23T12:00:00", purpose=None)]) + "\n", encoding="utf-8")
    assert usage.average(tmp_path, "grade") == 0.75
    assert usage.average(tmp_path, "rubric") == 4.0
    assert usage.average(tmp_path, "samples") is None
    assert usage.average(tmp_path / "nothing", "grade") is None


def test_average_ignores_runs_without_a_cost(tmp_path):
    (tmp_path / "Grading usage.jsonl").write_text(
        "bad\n" + row(purpose="grade", cost_usd=None) + "\n" + row(purpose="grade", cost_usd=0.2, at="2026-10-24T10:00:00") + "\n",
        encoding="utf-8")
    assert usage.average(tmp_path, "grade") == 0.2


def test_average_of_one_model(tmp_path):
    (tmp_path / "Grading usage.jsonl").write_text("\n".join([
        row(purpose="grade", model="claude-opus-5-5", cost_usd=1.0), row(purpose="grade", model="claude-opus-5-5", cost_usd=0.9, at="2026-10-23T11:00:00"),
        row(purpose="grade", model="claude-sonnet-5-5", cost_usd=0.16, at="2026-10-23T12:00:00")]) + "\n", encoding="utf-8")
    assert usage.average(tmp_path, "grade", "claude-opus-5-5") == 0.95
    assert usage.average(tmp_path, "grade", "claude-sonnet-5-5") == 0.16
    assert usage.average(tmp_path, "grade", "claude-haiku-5-5") is None
    assert usage.average(tmp_path, "grade") == round((1.0 + 0.9 + 0.16) / 3, 4)      # no model: every model, as before


def test_building_a_rubric_is_not_counted_as_grading(tmp_path):
    grade = {"at": "2026-12-25T10:00:00", "model": "m", "purpose": "grade", "cost_usd": 0.5, "input": 1, "cache_read": 1, "cache_write": 0}
    build = [{**grade, "purpose": p, "cost_usd": 1.5, "at": f"2026-12-25T1{i}:00:00"} for i, p in enumerate(("rubric", "rubric-round"), 1)]
    log = tmp_path / "Grading usage.jsonl"
    log.write_text("\n".join(json.dumps(r) for r in build) + "\n", encoding="utf-8")
    only = usage.summary(tmp_path)
    assert (only["runs"], only["costUsd"], only["avgUsd"], only["rubric"]) == (0, 0, 0, {"runs": 2, "costUsd": 3.0})
    log.write_text("\n".join(json.dumps(r) for r in [grade, *build]) + "\n", encoding="utf-8")
    both = usage.summary(tmp_path)
    assert (both["runs"], both["costUsd"], both["avgUsd"], both["rubric"]) == (1, 0.5, 0.5, {"runs": 2, "costUsd": 3.0})
    log.write_text(json.dumps(grade) + "\n", encoding="utf-8")
    assert "rubric" not in usage.summary(tmp_path)              # a folder with no rubric run: exactly what the site got until now


def reads(monkeypatch):
    """The names of the log files that are read from here on."""
    seen, real = [], Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: (seen.append(self.name) if self.name.startswith("Grading usage") else None, real(self, *a, **k))[1])
    return seen


def test_a_log_that_did_not_change_is_not_read_again(tmp_path, monkeypatch):
    """1,314 sync copies (2 GB) were read whole for every load of the site, 15 seconds each time (2026-12-31)."""
    for i in range(3):
        (tmp_path / f"Grading usage-PC-{i}.jsonl").write_text(row(at=f"2026-12-31T10:0{i}:00") + "\n", encoding="utf-8")
    seen = reads(monkeypatch)
    assert usage.summary(tmp_path)["runs"] == 3 and len(seen) == 3
    assert usage.summary(tmp_path)["runs"] == 3 and usage.average(tmp_path, "grade") is None and len(seen) == 3
    with (tmp_path / "Grading usage-PC-1.jsonl").open("a", encoding="utf-8") as f:
        f.write(row(at="2026-12-31T11:00:00") + "\n")
    assert usage.summary(tmp_path)["runs"] == 4 and seen[3:] == ["Grading usage-PC-1.jsonl"]
    # also after a restart: what was read is kept on this computer, and only what changed since is read
    monkeypatch.setattr(usage, "_read", {})
    assert usage.summary(tmp_path)["runs"] == 4 and seen[4:] == ["Grading usage-PC-1.jsonl"]
    assert not [f for f in tmp_path.iterdir() if f.is_file() and not f.name.startswith("Grading usage")]      # nothing new in the shared folder


def test_a_log_that_is_gone_takes_its_runs_with_it(tmp_path):
    a, b = tmp_path / "Grading usage-A.jsonl", tmp_path / "Grading usage-B.jsonl"
    a.write_text(row() + "\n", encoding="utf-8")
    b.write_text(row() + "\n" + row(at="2026-12-31T11:00:00") + "\n", encoding="utf-8")
    assert usage.summary(tmp_path)["runs"] == 2
    a.unlink()
    assert usage.summary(tmp_path)["runs"] == 2      # its line is in the other one too
    b.unlink()
    assert usage.summary(tmp_path) is None


def test_a_broken_kept_file_is_read_again(tmp_path, monkeypatch):
    (tmp_path / "Grading usage.jsonl").write_text(row() + "\n", encoding="utf-8")
    assert usage.summary(tmp_path)["runs"] == 1
    for bad in ("", "[]", '{"files": 3, "lines": null}'):
        usage._kept_file(tmp_path).write_text(bad, encoding="utf-8")
        monkeypatch.setattr(usage, "_read", {})
        assert usage.summary(tmp_path)["runs"] == 1


def test_each_computer_writes_its_own_log(tmp_path, monkeypatch):
    """One file for every computer was the only one of the shared folder that two wrote: OneDrive kept a copy each time."""
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path))
    run = json.dumps({"usage": {"input_tokens": 1}, "num_turns": 2, "total_cost_usd": 0.5, "duration_ms": 1000})
    for pc in ("NoaLaptop", "המחשב של מתן/1"):
        monkeypatch.setattr(paths.socket, "gethostname", lambda pc=pc: pc)
        claude_cli.log_usage(run, "m")
        claude_cli.log_usage(run.replace("0.5", "0.7"), "m")
    names = sorted(f.name for f in tmp_path.glob("Grading usage*"))
    assert len(names) == 2 and "Grading usage by NoaLaptop.jsonl" in names and all(n.isascii() for n in names)
    assert {round(r["cost_usd"], 1) for r in usage.rows(tmp_path)} == {0.5, 0.7}
