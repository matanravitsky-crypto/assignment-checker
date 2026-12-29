"""A grading skill per rubric (tools/assignment_skill.py, the skill rubric-to-grader-factory): the skeleton (exercise-grader:
grading/skill/SKILL.md and the grading engine) with one assignment's frozen rubric dressed on it.
The rubric package in <course>/Grading skills/<name>/ grades exactly like the assignment folder and holds nothing of the
students; every computer assembles the skill from its own skeleton, so a newer skeleton reaches every rubric's skill,
while the rubric changes only when it is built again; a skill of the same name built by hand is never touched."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from dashboard import skills as team_skills
from grading import one_submission
from moodle import paths
from tools import assignment_skill as S
from tools import extract_skill
from tests.layout import LINEAR, LINEAR_ID

COURSE, HW = LINEAR_ID, "Assignment 1 - Vectors"
SKILL = "grade-linear-1-2026a"  # the course, the slot and the semester it is in (2026-2027, A)
LABELS = ["דף וקטורים 8", "דף וקטורים 11"]


@pytest.fixture
def data(tmp_path, monkeypatch) -> Path:
    monkeypatch.setattr(extract_skill, "_commit", lambda: "abc1234")
    root = tmp_path / "Exercise Checking System"
    a = root / COURSE / HW
    (a / paths.TO_GRADE).mkdir(parents=True)
    (a / paths.TO_GRADE / "0001.pdf").write_bytes(b"%PDF-1.4 a student's work")
    (a / paths.KEY).write_text("number,participant_id\n0001,123456\n", encoding="utf-8")
    (a / paths.INFO).write_text(json.dumps({
        "id": "3438638", "course": LINEAR, "name": HW, "title": "הגשה 1 - וקטורים",
        "questions": [{"sheet": "דף וקטורים", "numbers": [8, 11]}], "max_grade": 100,
        "rubric": {"questions": [{"label": l, "points": 50} for l in LABELS]}}, ensure_ascii=False), encoding="utf-8")
    ped = a / "פדגוגי"
    (ped / paths.RUBRIC_NOTES).mkdir(parents=True)
    (ped / "Rubric.md").write_text("# מחוון\n\nבשאלה 8 מקבלים גם וקטור מנורמל.\n", encoding="utf-8")
    (ped / "Solutions.md").write_text("# פתרונות\n", encoding="utf-8")
    (ped / "Rubric old.md").write_text("ישן: לא נשלח לבדיקה", encoding="utf-8")
    (ped / paths.RUBRIC_NOTES / paths.RUBRIC_LOG).write_text("- round 2: מאושר\n", encoding="utf-8")
    (a / paths.OFFICIAL_KEY).mkdir()
    (a / paths.OFFICIAL_KEY / "key.png").write_bytes(b"\x89PNG key")
    monkeypatch.setenv("ASSIGNMENT_DATA", str(root))
    return root


def assignment(data: Path) -> Path:
    return data / COURSE / HW


def test_the_package_holds_exactly_what_the_grading_reads(data, tmp_path):
    out = S.build("3438638", by="נועה", install_to=tmp_path / "skills")
    package = Path(out["package"])
    assert package == data / COURSE / paths.GRADING_SKILLS / SKILL
    assert out["installed"] == "installed" and out["approved"] is True and out["version"] == 1
    files = sorted(p.relative_to(package / S.SNAPSHOT).as_posix() for p in (package / S.SNAPSHOT).rglob("*") if p.is_file())
    assert files == [paths.INFO, f"{paths.OFFICIAL_KEY}/key.png", "פדגוגי/Rubric.md", "פדגוגי/Solutions.md"]
    here, there = one_submission.rubric(assignment(data)), one_submission.rubric(package / S.SNAPSHOT)
    assert there["context"] == here["context"] and there["questions"] == here["questions"]
    for folder in (package, tmp_path / "skills" / SKILL):
        every = [p.name for p in folder.rglob("*")]
        assert "0001.pdf" not in every and paths.KEY not in every  # nothing of the students


def test_the_skill_is_the_skeleton_with_the_rubric_dressed_on(data, tmp_path):
    S.build("3438638", by="נועה", triggers=["דף וקטורים"], install_to=tmp_path / "skills")
    skill = tmp_path / "skills" / SKILL
    md = (skill / "SKILL.md").read_text(encoding="utf-8")
    skeleton = S.skeleton_md()
    assert md.startswith(f"---\nname: {SKILL}\n")
    assert "תבדוק עבודה של הגשה 1 באלגברה לינארית" in md and "דף וקטורים" in md
    assert "| דף וקטורים 8 | 50 |" in md and "נועה" in md
    assert "rubric-slot" not in md and "Never ask for a rubric" in md
    # every line of the skeleton outside its rubric slots is in the skill, word for word
    outside = S._SLOT.sub("", skeleton.split("\n---\n", 1)[1])
    lines = [l for l in outside.splitlines() if l.strip() and not l.startswith("# ")]
    assert lines and all(l in md for l in lines)
    # the engine is the skeleton's own code, and it runs from the skill
    assert not extract_skill.stale(skill) and (skill / "scripts" / "grading" / "grade.py").is_file()
    assert (skill / S.SNAPSHOT / "פדגוגי" / "Rubric.md").is_file()
    assert not (skill / "scripts" / "install.ps1").exists()


def test_the_skeleton_has_exactly_the_slots_this_tool_fills():
    assert sorted(S.slots(S.skeleton_md())) == sorted(S.SLOTS)


def test_a_rubric_change_makes_the_package_stale_and_a_rebuild_is_the_next_version(data, tmp_path):
    package = Path(S.build("3438638", install_to=tmp_path / "skills")["package"])
    assert S.stale(package) == []
    (assignment(data) / "פדגוגי" / "Rubric.md").write_text("# מחוון\n\nשונה\n", encoding="utf-8")
    (assignment(data) / "פדגוגי" / "Manual review rules.md").write_text("חדש", encoding="utf-8")
    assert S.stale(package) == ["פדגוגי/Manual review rules.md", "פדגוגי/Rubric.md"]
    again = S.build("3438638", install_to=tmp_path / "skills")
    assert again["version"] == 2 and again["installed"] == "updated" and S.stale(package) == []


def test_no_skill_without_points_for_every_question(data, tmp_path):
    info = json.loads((assignment(data) / paths.INFO).read_text(encoding="utf-8"))
    info["rubric"] = None
    (assignment(data) / paths.INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    (assignment(data) / "פדגוגי" / "Rubric.md").write_text("# מחוון בלי טבלת ניקוד\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        S.build("3438638", install_to=tmp_path / "skills")
    assert not (data / COURSE / paths.GRADING_SKILLS).exists()


def test_the_packages_folder_never_shows_as_an_assignment(data, tmp_path):
    S.build("3438638", install_to=tmp_path / "skills")
    assert paths.assignment_dirs() == [assignment(data)]
    assert paths.find_assignment("3438638") == assignment(data)


def test_every_computer_assembles_new_and_changed_ones_only(data, tmp_path, monkeypatch):
    S.build("3438638", install_to=tmp_path / "builder")
    home = tmp_path / "teammate"
    assert [r["action"] for r in team_skills.assignment_skills(home)] == ["installed"]
    assert [r["action"] for r in team_skills.assignment_skills(home)] == ["up_to_date"]
    # a newer rubric (built again) reaches the teammate
    (assignment(data) / "פדגוגי" / "Rubric.md").write_text("# מחוון\n\nשונה\n", encoding="utf-8")
    S.build("3438638", install_to=tmp_path / "builder")
    assert [r["action"] for r in team_skills.assignment_skills(home)] == ["updated"]
    assert "שונה" in (home / SKILL / S.SNAPSHOT / "פדגוגי" / "Rubric.md").read_text(encoding="utf-8")
    # a newer skeleton (the steps of SKILL.md changed) reaches it too, with the rubric unchanged
    monkeypatch.setattr(S, "skeleton_md", lambda real=S.skeleton_md: real() + "\nשורה חדשה בשלד\n")
    assert [r["action"] for r in team_skills.assignment_skills(home)] == ["updated"]
    assert "שורה חדשה בשלד" in (home / SKILL / "SKILL.md").read_text(encoding="utf-8")


def test_a_hand_made_skill_of_the_same_name_is_never_touched(data, tmp_path):
    home = tmp_path / "skills"
    (home / SKILL).mkdir(parents=True)
    (home / SKILL / "SKILL.md").write_text("mine", encoding="utf-8")
    assert S.build("3438638", install_to=home)["installed"] == "kept"
    assert (home / SKILL / "SKILL.md").read_text(encoding="utf-8") == "mine"


def test_the_team_retire_never_removes_a_rubric_skill(data, tmp_path):
    home = tmp_path / "skills"
    S.build("3438638", install_to=home)
    extract_skill.retire(["exercise-grader"], home)
    assert (home / SKILL / "SKILL.md").is_file()


def test_a_draft_stays_on_this_computer_until_published(data, tmp_path):
    out = S.build("3438638", install_to=tmp_path / "skills", draft=True, drafts=tmp_path / "drafts")
    assert out["draft"] and Path(out["package"]) == tmp_path / "drafts" / SKILL
    assert (tmp_path / "skills" / SKILL / "SKILL.md").is_file()
    assert not (data / COURSE / paths.GRADING_SKILLS).exists() and S.all_packages() == []
    published = S.build("3438638", install_to=tmp_path / "skills")
    assert S.all_packages() == [Path(published["package"])]


def test_the_front_matter_is_valid_yaml(data, tmp_path):
    yaml = pytest.importorskip("yaml")
    S.build("3438638", install_to=tmp_path / "skills")
    md = (tmp_path / "skills" / SKILL / "SKILL.md").read_text(encoding="utf-8")
    front = yaml.safe_load(md.split("---\n")[1])
    assert front["name"] == SKILL and "Not for other assignments: each" in front["description"]


def test_a_brought_rubric_gets_the_assignments_solutions_not_its_rubric(data, tmp_path):
    (assignment(data) / "פדגוגי" / "Solution methods.md").write_text("# דרכים\n", encoding="utf-8")
    (assignment(data) / S.grade.SOLUTION).write_bytes(b"%PDF solution")
    src = tmp_path / "from-pdf"
    (src / "פדגוגי").mkdir(parents=True)
    (src / "פדגוגי" / "Rubric.md").write_text("# מחוון מה-PDF\n| שאלה | נק' |\n|---|---|\n| 8 | 50 |\n| 11 | 50 |\n", encoding="utf-8")
    (src / paths.INFO).write_text(json.dumps({"title": "הגשה 1", "rubric": {"questions": [{"label": l, "points": 50} for l in LABELS]}},
                                             ensure_ascii=False), encoding="utf-8")
    added = S.supplement(src, assignment(data))
    assert sorted(added) == [S.grade.SOLUTION, "פדגוגי/Solution methods.md", "פדגוגי/Solutions.md"]
    assert "מה-PDF" in (src / "פדגוגי" / "Rubric.md").read_text(encoding="utf-8")   # the brought rubric stays


# ---------- the standard grading options of every new skill (grading/options.py STANDARD, 2026-12-01) ----------
def test_a_new_skill_is_built_with_the_standard_options(data, tmp_path):
    from grading import grade, options
    out = S.build("3438638", install_to=tmp_path / "skills")
    assert out["standard_options_written"] is True and out["grading_options"] == options.STANDARD
    here = json.loads((assignment(data) / paths.INFO).read_text(encoding="utf-8"))
    there = json.loads((Path(out["package"]) / S.SNAPSHOT / paths.INFO).read_text(encoding="utf-8"))
    assert here[options.KEY] == there[options.KEY] == options.STANDARD
    # the system (the assignment folder) and the skill (the package) grade by the same rules, and not the old ones
    a, b = grade.load_context(assignment(data)), grade.load_context(Path(out["package"]) / S.SNAPSHOT)
    assert grade.system_for(a) == grade.system_for(b) != grade.SYSTEM
    assert "technical_note" in grade.schema_for(b)["required"]
    assert S.stale(Path(out["package"])) == []          # writing the options is part of the build, not a change after it
    again = S.build("3438638", install_to=tmp_path / "skills")
    assert again["standard_options_written"] is False and again["grading_options"] == options.STANDARD


def test_a_skill_built_before_the_standard_is_not_switched_by_a_rebuild(data, tmp_path, monkeypatch):
    from grading import grade, options
    monkeypatch.setattr(S, "standard_options", lambda folder: False)   # how build was before 2026-12-01
    S.build("3438638", install_to=tmp_path / "skills")
    monkeypatch.undo()
    monkeypatch.setenv("ASSIGNMENT_DATA", str(data))
    monkeypatch.setattr(extract_skill, "_commit", lambda: "abc1234")
    out = S.build("3438638", install_to=tmp_path / "skills")
    assert out["version"] == 2 and out["standard_options_written"] is False and out["grading_options"] is None
    assert options.KEY not in json.loads((assignment(data) / paths.INFO).read_text(encoding="utf-8"))
    assert grade.system_for(grade.load_context(assignment(data))) == grade.SYSTEM


def test_what_the_rubric_says_for_itself_wins_over_the_standard(data, tmp_path):
    from grading import options
    info = assignment(data) / paths.INFO
    d = json.loads(info.read_text(encoding="utf-8"))
    info.write_text(json.dumps({**d, options.KEY: {"doubt_points": 5, "exam_word": True}}, ensure_ascii=False), encoding="utf-8")
    out = S.build("3438638", install_to=tmp_path / "skills")
    assert out["grading_options"] == {**options.STANDARD, "doubt_points": 5, "exam_word": True}


def test_empty_options_keep_the_old_defaults_and_a_typo_stops_the_build(data, tmp_path):
    from grading import grade, options
    info = assignment(data) / paths.INFO
    d = json.loads(info.read_text(encoding="utf-8"))
    info.write_text(json.dumps({**d, options.KEY: {}}, ensure_ascii=False), encoding="utf-8")
    out = S.build("3438638", install_to=tmp_path / "skills", draft=True, drafts=tmp_path / "drafts")
    assert out["standard_options_written"] is False and out["grading_options"] == {}
    assert grade.system_for(grade.load_context(assignment(data))) == grade.SYSTEM
    info.write_text(json.dumps({**d, options.KEY: {"repeat_notes": "ful"}}, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SystemExit, match="repeat_notes"):
        S.build("3438638", name="grade-linear-1-b", install_to=tmp_path / "skills", draft=True, drafts=tmp_path / "drafts")


# ---------- the course's settings from the new interface (grading/course_rules.py, 2026-12-21) ----------
def test_build_freezes_the_settings_and_check_sees_a_change(data, tmp_path, monkeypatch, capsys):
    from grading import course_rules, grade
    from moodle import course_settings, shared_folder
    monkeypatch.setattr(shared_folder, "use_for_commands", lambda: None)   # `check` stays in this test's data folder
    course, skills = data / COURSE, tmp_path / "skills"
    # a course with no settings: no file, so a package is what it was before the settings existed
    package = Path(S.build("3438638", install_to=skills)["package"])
    assert not (package / S.SNAPSHOT / course_rules.FROZEN).exists()
    assert course_rules.FROZEN not in S._manifest(package)["files"] and S.stale(package) == []
    # the team saves settings: the package is behind, exactly as when its rubric changes
    course_settings.save(course, "נועה", {"level": "strict", "ignore": {"calc": True, "copy": False}})
    assert S.stale(package) == [course_rules.FROZEN]
    assert S.main(["check", "3438638"]) == 1
    assert f"the rubric changed since: {course_rules.FROZEN}" in capsys.readouterr().out
    (assignment(data) / "פדגוגי" / "Rubric.md").write_text("# מחוון\n\nשונה\n", encoding="utf-8")
    assert S.stale(package) == [course_rules.FROZEN, "פדגוגי/Rubric.md"]
    # built again: the copy carries the course's settings, so it grades like the assignment folder (build's own check)
    out = S.build("3438638", install_to=skills)
    assert out["version"] == 2 and out["course_settings"] is True and S.stale(package) == []
    frozen = package / S.SNAPSHOT / course_rules.FROZEN
    assert json.loads(frozen.read_text(encoding="utf-8")) == course_settings.read(course)
    assert frozen.read_bytes() == (json.dumps(course_settings.read(course), ensure_ascii=False, indent=1) + "\n").encode()
    here, there = grade.load_context(assignment(data)), grade.load_context(package / S.SNAPSHOT)
    assert course_rules.text(course_settings.read(course)) in there.instructions
    assert there.instructions == here.instructions
    assert one_submission.rubric(package / S.SNAPSHOT)["context"] == one_submission.rubric(assignment(data))["context"]
    # the skill on this computer has the same copy, and a teammate's computer takes it in as a new version
    assert (skills / SKILL / S.SNAPSHOT / course_rules.FROZEN).read_bytes() == frozen.read_bytes()
    # the package keeps grading by the settings it was built with; a new save makes it behind again
    course_settings.save(course, "נועה", {"level": "lenient"})
    assert S.stale(package) == [course_rules.FROZEN]
    assert grade.load_context(package / S.SNAPSHOT).instructions == there.instructions
    assert S.main(["list"]) == 0 and "behind the rubric" in capsys.readouterr().out


def test_the_package_freezes_the_settings_of_its_own_semester(data, tmp_path):
    """The same course in another semester is another folder (<year>/<semester>/<course>), with settings of its own:
    a package of 2026-2027 A freezes A's settings, and a save in Linear Algebra of another semester neither goes into
    it nor makes it behind (the ruling of 2026-12-22: course settings are per semester, not shared)."""
    from grading import course_rules
    from moodle import course_settings
    other = data / "2025-2026" / "B" / LINEAR
    (other / "Assignment 1").mkdir(parents=True)
    (other / "Assignment 1" / paths.INFO).write_text(json.dumps({"id": "3300001", "course": LINEAR}), encoding="utf-8")
    course_settings.save(other, "נועה", {"level": "strict", "free": {"text": "רק בסמסטר ב"}})
    package = Path(S.build("3438638", install_to=tmp_path / "skills")["package"])
    assert not (package / S.SNAPSHOT / course_rules.FROZEN).exists() and S.stale(package) == []
    course_settings.save(data / COURSE, "נועה", {"level": "lenient"})
    assert S.stale(package) == [course_rules.FROZEN]
    S.build("3438638", install_to=tmp_path / "skills")
    frozen = json.loads((package / S.SNAPSHOT / course_rules.FROZEN).read_text(encoding="utf-8"))
    assert frozen["level"] == "lenient" and frozen["free"]["text"] == "" and frozen == course_settings.read(data / COURSE)
    course_settings.save(other, "נועה", {"level": "normal", "free": {"text": "שוב רק בסמסטר ב"}})
    assert S.stale(package) == []


def test_a_brought_rubric_is_drafted_with_the_course_settings(data, tmp_path):
    from grading import course_rules, grade
    from moodle import course_settings
    course_settings.save(data / COURSE, "נועה", {"ignore": {"calc": True, "copy": False}})
    src = tmp_path / "from-pdf"
    (src / "פדגוגי").mkdir(parents=True)
    (src / "פדגוגי" / "Rubric.md").write_text("# מחוון מה-PDF\n", encoding="utf-8")
    (src / paths.INFO).write_text(json.dumps({"title": "הגשה 1", "rubric": {"questions": [{"label": l, "points": 50} for l in LABELS]}},
                                             ensure_ascii=False), encoding="utf-8")
    out = S.build("3438638", install_to=tmp_path / "skills", draft=True, drafts=tmp_path / "drafts", source=src)
    block = course_rules.text(course_settings.read(data / COURSE))
    assert block and block in grade.load_context(Path(out["package"]) / S.SNAPSHOT).instructions
    assert block in grade.load_context(src).instructions     # the brought folder is graded in the assignment's course
    # the course's settings are gone: the next draft has none, and neither has the brought folder
    for f in (data / COURSE / paths.COURSE_SETTINGS).iterdir():
        f.unlink()
    out = S.build("3438638", install_to=tmp_path / "skills", draft=True, drafts=tmp_path / "drafts", source=src)
    assert not (Path(out["package"]) / S.SNAPSHOT / course_rules.FROZEN).exists()
    assert course_rules.TITLE not in grade.load_context(src).instructions


def test_a_resave_of_the_same_settings_is_not_a_change(data, tmp_path):
    """Only what the settings say counts, not who saved them or when; the Moodle part counts too (it decides the
    course grade of a package's works)."""
    from grading import course_rules
    from moodle import atomic, course_settings
    course = data / COURSE
    course_settings.save(course, "נועה", {"level": "strict"})
    package = Path(S.build("3438638", install_to=tmp_path / "skills")["package"])
    same = {k: v for k, v in course_settings.read(course).items() if k not in ("at", "by")}
    atomic.write_json_atomic(course / paths.COURSE_SETTINGS / "מתן.json",
                             {**same, "at": "2099-01-01T10:00:00+02:00", "by": "מתן"}, indent=1)
    assert course_settings.read(course)["by"] == "מתן" and S.stale(package) == []
    atomic.write_json_atomic(course / paths.COURSE_SETTINGS / "מתן.json",
                             {**same, "moodle": {"mode": "fixed", "fixed": 100, "table": []},
                              "at": "2099-01-01T11:00:00+02:00", "by": "מתן"}, indent=1)
    assert S.stale(package) == [course_rules.FROZEN]


def test_a_brought_rubric_inside_the_data_folder_is_refused_before_anything_is_written(data, tmp_path):
    from grading import course_rules
    from moodle import course_settings
    course_settings.save(data / COURSE, "נועה", {"level": "strict"})
    inside = data / COURSE / "Brought rubric"
    (inside / "פדגוגי").mkdir(parents=True)
    (inside / "פדגוגי" / "Rubric.md").write_text("# מחוון\n", encoding="utf-8")
    (inside / paths.INFO).write_text(json.dumps({"title": "הגשה 1", "rubric": {"questions": [{"label": l, "points": 50}
                                                                                              for l in LABELS]}},
                                                ensure_ascii=False), encoding="utf-8")
    before = {p: p.read_bytes() for p in data.rglob("*") if p.is_file()}
    for source in (inside, assignment(data)):
        with pytest.raises(SystemExit, match="--from"):
            S.build("3438638", install_to=tmp_path / "skills", draft=True, drafts=tmp_path / "drafts", source=source)
        with pytest.raises(SystemExit, match="--from"):
            S.supplement(source, assignment(data))
    assert {p: p.read_bytes() for p in data.rglob("*") if p.is_file()} == before
    assert not (inside / course_rules.FROZEN).exists() and not (tmp_path / "drafts").exists()


def test_install_all_goes_on_past_a_broken_package(data, tmp_path):
    from grading import course_rules
    S.build("3438638", install_to=tmp_path / "builder")
    S.build("3438638", name="grade-linear-1-b", install_to=tmp_path / "builder")
    broken, good = S.all_packages(data)
    (broken / S.SNAPSHOT / course_rules.FROZEN).write_text("{half a file", encoding="utf-8")
    out = S.install_all(tmp_path / "teammate", data)
    assert [(r["skill"], r["action"]) for r in out] == [(broken.name, "error"), (good.name, "installed")]
    assert course_rules.FROZEN in out[0]["error"]
    assert (tmp_path / "teammate" / good.name / "SKILL.md").is_file()


def test_the_course_rules_do_not_ask_for_a_pointer_when_notes_are_whole():
    from grading import grade, options
    course = grade.universal_rules_text("")
    assert options._COURSE_POINTER in course, "universal-rules.json changed its sentence on repeated notes: update options._COURSE_POINTER"
    whole = options.course_rules(course, options.STANDARD)
    assert "ראו הערה בסעיף" not in whole and options._COURSE_FULL in whole
    assert options.course_rules(course, options.DEFAULTS) == course


def _refuse_rename_once(monkeypatch, refused: list):
    real = Path.rename

    def rename(self, target):
        if self.name.endswith(".tmp") and "Grading skills" in str(self) and not refused:
            refused.append(self)                              # Windows: an indexer holds the finished folder for a moment
            raise PermissionError(5, "Access is denied")
        return real(self, target)
    monkeypatch.setattr(Path, "rename", rename)
    monkeypatch.setattr(S, "RENAME_PAUSE_S", 0)


def test_build_tries_the_last_rename_again_only_when_asked(data, tmp_path, monkeypatch):
    package = Path(S.build("3438638", install_to=tmp_path / "skills")["package"])
    refused: list = []
    _refuse_rename_once(monkeypatch, refused)
    again = S.build("3438638", install_to=tmp_path / "skills", rename_tries=3)
    assert len(refused) == 1 and again["version"] == 2 and S._manifest(package)["version"] == 2   # repeated, version kept
    assert S.stale(package) == []
    refused.clear()
    with pytest.raises(PermissionError):                       # the default is one try: as it always was
        S.build("3438638", install_to=tmp_path / "skills")
    assert len(refused) == 1

# ---------- a whole skill (Calculus 1, 2026-12-29): copied as it is, only when the repo knows its exact files ----------
def _whole(data, tmp_path, monkeypatch):
    mine = tmp_path / "mine" / "grade-calculus-7"
    (mine / "scripts" / "__pycache__").mkdir(parents=True)
    (mine / "SKILL.md").write_text("half a ✓", encoding="utf-8")
    (mine / "scripts" / "run.py").write_text("print(1)", encoding="utf-8")
    (mine / "scripts" / "__pycache__" / "run.pyc").write_bytes(b"x")
    (mine / S.MANIFEST).write_text(json.dumps({"kind": S.KIND, "skill": mine.name, "version": 3, "source": "C:/me"}),
                                   encoding="utf-8")
    course = data / "2026-2027" / "A" / "Calculus 1"
    course.mkdir(parents=True, exist_ok=True)
    out = S.pack_whole(mine, course)
    known = tmp_path / "whole_skills.json"
    monkeypatch.setattr(S, "WHOLE_SKILLS", known)
    return Path(out["package"]), out["sha256"], known


def _of(out):
    return next(r for r in out if r["skill"] == "grade-calculus-7")


def test_a_whole_skill_is_installed_as_it_is(data, tmp_path, monkeypatch):
    package, sha, known = _whole(data, tmp_path, monkeypatch)
    known.write_text(json.dumps({"grade-calculus-7": sha}), encoding="utf-8")
    home = tmp_path / "teammate"
    assert _of(S.install_all(home, data))["action"] == "installed"
    assert (home / "grade-calculus-7" / "SKILL.md").read_text(encoding="utf-8") == "half a ✓"
    assert "C:/me" not in (home / "grade-calculus-7" / S.MANIFEST).read_text(encoding="utf-8")
    assert _of(S.install_all(home, data))["action"] == "up_to_date"
    (home / "grade-calculus-7" / "SKILL.md").write_text("old", encoding="utf-8")
    assert _of(S.install_all(home, data))["action"] == "updated"
    assert package not in S.all_packages(data)   # code older than this never assembles it from the skeleton


def test_a_whole_skill_the_repo_does_not_know_is_not_installed(data, tmp_path, monkeypatch):
    package, sha, known = _whole(data, tmp_path, monkeypatch)
    home = tmp_path / "teammate"
    assert _of(S.install_all(home, data))["action"] == "error"
    known.write_text(json.dumps({"grade-calculus-7": sha}), encoding="utf-8")
    (package / "skill" / "scripts" / "run.py").write_text("print(2)", encoding="utf-8")   # changed in the folder
    assert _of(S.install_all(home, data))["action"] == "error"
    assert not (home / "grade-calculus-7").exists()


def test_a_whole_skill_never_replaces_one_made_by_hand(data, tmp_path, monkeypatch):
    package, sha, known = _whole(data, tmp_path, monkeypatch)
    known.write_text(json.dumps({"grade-calculus-7": sha}), encoding="utf-8")
    hand = tmp_path / "teammate" / "grade-calculus-7"
    hand.mkdir(parents=True)
    (hand / "SKILL.md").write_text("by hand", encoding="utf-8")
    assert _of(S.install_all(tmp_path / "teammate", data))["action"] == "kept"
    assert (hand / "SKILL.md").read_text(encoding="utf-8") == "by hand"


def test_a_newer_whole_skill_of_the_computer_that_builds_it_is_kept(data, tmp_path, monkeypatch):
    package, sha, known = _whole(data, tmp_path, monkeypatch)
    known.write_text(json.dumps({"grade-calculus-7": sha}), encoding="utf-8")
    home = tmp_path / "teammate"
    S.install_all(home, data)
    m = home / "grade-calculus-7" / S.MANIFEST
    m.write_text(json.dumps({**json.loads(m.read_text(encoding="utf-8")), "version": 4}), encoding="utf-8")
    assert _of(S.install_all(home, data))["action"] == "kept"
