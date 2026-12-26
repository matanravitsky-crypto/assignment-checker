"""rubric/pdf.py: the PDF build of a rubric.json, outside OneDrive, and the three ways it fails. make_pdf is faked."""
import copy
import subprocess
from pathlib import Path

import pytest

from rubric import pdf, skill, tex


@pytest.fixture
def has_tex(monkeypatch, tmp_path):
    monkeypatch.setattr(tex, "find", lambda: tmp_path / "xelatex")


@pytest.fixture
def fake_make(monkeypatch):
    """A make_pdf that writes Rubric.md and rubric.pdf next to the rubric.json it got, and records where."""
    seen = []

    def run_script(name, *args, env=None, timeout=600):
        assert skill.script(name).is_file()             # the real name, as run_script looks it up
        src = Path(args[0])
        seen.append({"name": name, "src": src, "folder": src.parent, "env": env, "timeout": timeout, "json": src.read_text(encoding="utf-8")})
        (src.parent / "Rubric.md").write_text("# מחוון\n", encoding="utf-8")
        (src.parent / "rubric.pdf").write_bytes(b"%PDF-fake")
        return subprocess.CompletedProcess([name, *args], 0, stdout="wrote\n", stderr="")
    monkeypatch.setattr(skill, "run_script", run_script)
    return seen


def test_render_runs_make_pdf_outside_onedrive_and_copies_two_files(has_tex, fake_make, tmp_path, rubric_json):
    md, pdf_ = pdf.render(rubric_json, tmp_path / "out")
    assert md.name == "Rubric.md" and pdf_.name == "Rubric.pdf" and md.parent == pdf_.parent == tmp_path / "out"
    assert md.read_text(encoding="utf-8") == "# מחוון\n" and pdf_.read_bytes() == b"%PDF-fake"
    run, = fake_make
    assert run["name"] == "make_pdf" and run["src"].name == "rubric.json" and run["timeout"] == 600
    assert "OneDrive" not in str(run["folder"]) and not run["folder"].exists()
    assert run["env"] == tex.env() or run["env"]["PATH"] == tex.env()["PATH"]
    import json
    assert json.loads(run["json"]) == rubric_json
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["Rubric.md", "Rubric.pdf"]


def test_render_without_xelatex_runs_nothing(monkeypatch, fake_make, tmp_path, rubric_json):
    monkeypatch.setattr(tex, "find", lambda: None)
    with pytest.raises(pdf.RenderFailed) as e:
        pdf.render(rubric_json, tmp_path / "out")
    assert e.value.kind == "missing" and "MiKTeX" in e.value.text
    assert fake_make == [] and not (tmp_path / "out").exists()


def test_a_validation_error_is_a_validate_failure_and_runs_nothing(has_tex, fake_make, tmp_path, rubric_json):
    bad = copy.deepcopy(rubric_json)
    bad["questions"][0]["n"] = "11"                     # a number only: the validator's own line
    assert pdf.problems(bad)
    with pytest.raises(pdf.RenderFailed) as e:
        pdf.render(bad, tmp_path / "out")
    assert e.value.kind == "validate" and pdf.problems(bad)[0] in e.value.text
    assert fake_make == [] and not (tmp_path / "out").exists()


def test_a_validation_error_comes_before_a_missing_tex(monkeypatch, fake_make, tmp_path, rubric_json):
    monkeypatch.setattr(tex, "find", lambda: None)
    with pytest.raises(pdf.RenderFailed) as e:
        pdf.render({"course": "x"}, tmp_path / "out")
    assert e.value.kind == "validate"


def test_a_tex_error_is_a_tex_failure_with_the_end_of_the_output(has_tex, monkeypatch, tmp_path, rubric_json):
    folders = []

    def run_script(name, *args, env=None, timeout=600):
        folders.append(Path(args[0]).parent)
        return subprocess.CompletedProcess([name], 1, stdout="validate ok\n" + "x\n" * 500 + "! Undefined control sequence.\n", stderr="")
    monkeypatch.setattr(skill, "run_script", run_script)
    with pytest.raises(pdf.RenderFailed) as e:
        pdf.render(rubric_json, tmp_path / "out")
    assert e.value.kind == "tex" and "Undefined control sequence" in e.value.text and len(e.value.text) < 3000
    assert not folders[0].exists() and not (tmp_path / "out").exists()


def test_a_build_that_never_ends_is_a_tex_failure(has_tex, monkeypatch, tmp_path, rubric_json):
    def run_script(name, *args, env=None, timeout=600):
        raise subprocess.TimeoutExpired(name, timeout)
    monkeypatch.setattr(skill, "run_script", run_script)
    with pytest.raises(pdf.RenderFailed) as e:
        pdf.render(rubric_json, tmp_path / "out")
    assert e.value.kind == "tex" and e.value.text


def test_problems_and_warnings_are_the_validators(rubric_json):
    v = skill.load("validate_rubric")
    assert pdf.problems(rubric_json) == v.problems(rubric_json) == []
    assert pdf.warnings(rubric_json) == v.warnings(rubric_json)
    assert isinstance(pdf.warnings(rubric_json), list)
