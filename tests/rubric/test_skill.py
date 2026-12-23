import json

import pytest

from rubric import skill


def test_roles_are_read_from_the_skill_and_return_text():
    r = skill.roles()
    assert set(r) == {"prefix", "solutions", "solver", "student", "lecturer", "grader", "ta", "new-grader"}
    assert skill.RETURN_LINE in r["prefix"] and "Write exactly" not in r["prefix"]
    assert r["solver"].startswith("Per section, find 2")      # a role's own block, not the next one's
    assert r["new-grader"].startswith("You are a new grader")


def _skill_copy(tmp_path, monkeypatch, remove: str | None = None, replace_with: str = ""):
    """A copy of the skill's roles.md (the only file roles() reads), with `remove` taken out."""
    copy = tmp_path / "rubric-builder"
    (copy / "references").mkdir(parents=True)
    text = (skill.SKILL / "references" / "roles.md").read_text(encoding="utf-8")
    if remove is not None:
        assert remove in text, "the test's anchor is no longer in the skill"
        text = text.replace(remove, replace_with)
    (copy / "references" / "roles.md").write_text(text, encoding="utf-8")
    monkeypatch.setattr(skill, "SKILL", copy)
    return copy


def test_a_changed_roles_file_fails_loudly(tmp_path, monkeypatch):
    _skill_copy(tmp_path, monkeypatch, remove=skill.WRITE_LINE)
    with pytest.raises(skill.SkillChanged) as e:
        skill.roles()
    assert "Write exactly one file" in str(e.value)


def test_a_copy_without_changes_gives_the_same_roles(tmp_path, monkeypatch):
    before = skill.roles()
    _skill_copy(tmp_path, monkeypatch)
    assert skill.roles() == before


@pytest.mark.parametrize("anchor", [
    skill.WRITE_LINE, skill.INPUTS_LINE, skill.TOOLS_LINE, skill.SOLUTIONS_WRITE, "<N>", "<points per section>"])
def test_every_anchor_of_a_prompt_fails_when_the_skill_no_longer_has_it(anchor, tmp_path, monkeypatch):
    _skill_copy(tmp_path, monkeypatch, remove=anchor)
    with pytest.raises(skill.SkillChanged) as e:
        skill.role_prompt("solutions", lines=20, points="10")
    assert anchor in str(e.value)


def test_a_missing_role_is_named(tmp_path, monkeypatch):
    _skill_copy(tmp_path, monkeypatch, remove="## 3. lecturer.md", replace_with="## 3. something else")
    with pytest.raises(skill.SkillChanged) as e:
        skill.roles()
    assert "lecturer" in str(e.value)


def test_a_role_prompt_asks_for_text_and_fills_the_numbers():
    p = skill.role_prompt("ta", lines=60, points="10 per section")
    assert skill.RETURN_LINE in p and "Max 60 lines" in p and "10 per section" in p
    assert "Inputs: the files listed in the message." in p and "Use only Read, only on the files listed." in p
    for gone in ("<N>", "<points per section>", "<paths>", "<file>", "Use only Read and Glob", "Write exactly"):
        assert gone not in p
    assert "Split the official solution into steps" in p       # the role's own text follows the prefix


def test_the_solutions_role_returns_its_file_as_text():
    p = skill.role_prompt("solutions", lines=150, points="5")
    assert "Return as `text`:" in p and "Write <work>" not in p and "Solutions.md:" not in p
    assert "the full solution sheet in Hebrew" in p
    # the other roles are untouched by that replacement
    assert "Return as `text`:" not in skill.role_prompt("solver", lines=50, points="5")


def test_an_unknown_role_is_refused():
    with pytest.raises(ValueError):
        skill.role_prompt("prefix", lines=1, points="1")


def test_section_reads_one_heading_block():
    text = skill.section(skill.SKILL / "SKILL.md", "## Step 6")
    assert text.startswith("## Step 6")
    assert "Only the TA ends it" in text
    assert "## Step 7" not in text and "## Who is who" not in text      # stops at the next heading of its level


def test_section_ignores_headings_inside_code_and_stops_at_a_higher_one(tmp_path):
    f = tmp_path / "x.md"
    f.write_text("# top\n## A\ntext\n```\n## not a heading\n```\n### deeper\nmore\n## B\nother\n", encoding="utf-8")
    a = skill.section(f, "## A")
    assert "not a heading" in a and "deeper" in a and "more" in a and "other" not in a
    with pytest.raises(skill.SkillChanged):
        skill.section(f, "## Missing")


def test_scripts_are_found_and_loaded_from_the_skill(rubric_json):
    assert skill.script("validate_rubric").name == "validate_rubric.py"
    assert skill.load("validate_rubric").problems(rubric_json) == []
    bad = json.loads(json.dumps(rubric_json))
    bad["questions"][0]["sections"][0]["errors"][0]["strict"] = "5"        # strict must be regular + 1
    assert any("מחמיר" in p for p in skill.load("validate_rubric").problems(bad))
    with pytest.raises(skill.SkillChanged):
        skill.script("no_such_script")


def test_run_script_runs_a_skill_script_and_returns_its_exit_code(tmp_path, rubric_json):
    good = tmp_path / "rubric.json"
    good.write_text(json.dumps(rubric_json, ensure_ascii=False), encoding="utf-8")
    done = skill.run_script("validate_rubric", str(good))
    assert done.returncode == 0 and "OK" in done.stdout
    rubric_json["questions"][0]["points"] = 40
    good.write_text(json.dumps(rubric_json, ensure_ascii=False), encoding="utf-8")
    done = skill.run_script("validate_rubric", str(good))
    assert done.returncode == 1 and "לא תקין" in done.stdout
