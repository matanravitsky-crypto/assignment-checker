"""The factory's regression cases: every remark names its layer, and a case can check points, notes, marks or review."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".claude/skills/rubric-to-grader-factory/scripts/regress.py"
spec = importlib.util.spec_from_file_location("regress", SCRIPT)
regress = importlib.util.module_from_spec(spec)
spec.loader.exec_module(regress)

GOT = {"review": "", "questions": [{"label": "קבוצות 11א", "points": 1.0, "comment": "חסרה מסקנה A=B"},
                                   {"label": "קבוצות 11ג", "points": 8.0, "comment": "נכון"}],
       "marks": [{"part": "קבוצות 11א", "text": "חסר: ההכלה B⊆A והמסקנה A=B", "deduct": 2.0}]}


def test_layers_file_names_the_six_layers():
    assert regress.layer_ids() == ["rubric", "material", "course", "rules", "engine", "procedure"]


@pytest.mark.parametrize("case,ok", [
    ({"kind": "points", "section": "11א", "points": 1}, True),
    ({"kind": "points", "section": "11א", "points": 3}, False),
    ({"kind": "note_has", "section": "11א", "text": "A=B"}, True),
    ({"kind": "note_not", "section": "11א", "text": "A=B"}, False),
    ({"kind": "has_mark", "section": "11א"}, True),
    ({"kind": "has_mark", "section": "11ג"}, False),
    ({"kind": "no_review"}, True),
    ({"kind": "points", "section": "99"}, False),
])
def test_judge(case, ok):
    assert regress.judge(case, GOT)[0] is ok


def test_review_fails_no_review():
    assert regress.judge({"kind": "no_review"}, {**GOT, "review": "ספק"})[0] is False


def test_add_needs_a_known_layer_and_a_section(tmp_path, monkeypatch):
    monkeypatch.setattr(regress, "DRAFTS", tmp_path)
    with pytest.raises(ValueError):
        regress.add("s", "skeleton", "0001", "x", "points", "11א", 1)
    with pytest.raises(ValueError):
        regress.add("s", "rules", "0001", "x", "note_has", "", "A")
    regress.add("s", "rules", "0001", "x", "note_has", "11א", "A=B")
    regress.add("s", "rubric", "0001", "y", "points", "11א", 1)
    assert [c["layer"] for c in regress.cases("s")] == ["rules", "rubric"]


def test_old_cases_read_as_points_with_unknown_layer(tmp_path, monkeypatch):
    monkeypatch.setattr(regress, "DRAFTS", tmp_path)
    (tmp_path / "s-regressions.jsonl").write_text(json.dumps({"work": "1", "section": "8ב", "points": 2, "why": "w"})
                                                  + "\n", encoding="utf-8")
    assert regress.cases("s")[0]["kind"] == "points" and regress.cases("s")[0]["layer"] == "?"


def test_a_round_by_name_or_path_and_a_wrong_name_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    rnd = tmp_path / ".skill-bench" / "3438638" / "pilot-r5"
    (rnd / "runs").mkdir(parents=True)
    assert regress.round_dir("pilot-r5") == rnd and regress.round_dir(rnd) == rnd
    with pytest.raises(SystemExit):
        regress.round_dir("pilot-r9")


def test_the_bench_runs_the_skill_with_the_operator_a_teammate_gets():
    import sys
    sys.path.insert(0, str(ROOT))
    from tools import assignment_skill
    bench = (ROOT / ".claude/skills/rubric-to-grader-factory/scripts/bench.py").read_text(encoding="utf-8")
    assert f'OPERATOR_MODEL = "{assignment_skill.OPERATOR_MODEL}"' in bench
    assert 'r.add_argument("--model", default=OPERATOR_MODEL)' in bench
