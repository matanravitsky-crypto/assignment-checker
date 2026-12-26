"""The grading skill: the approval builds it, and the screen says when it is behind (item 20, new_rubric_skill.py)."""
from __future__ import annotations

import json
import threading
from datetime import datetime

import pytest

from dashboard import actions, new_jobs, new_rubric_skill
from moodle import paths
from rubric import deliver
from tests.dashboard.helpers import COURSE, HDR, HW, call
from tests.dashboard.new_rubric.helpers import _import_md, act, approve_it, finished, import_it, notes, state


def skill_of(server):
    return state(server)[1]["skill"]


def details_of(a_dir) -> dict:
    return json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))


def test_the_tests_never_reach_the_real_skills_folders(tmp_path):
    from tools import assignment_skill
    assert tmp_path in new_rubric_skill.SKILLS_DIR.parents and tmp_path in assignment_skill.DRAFTS.parents


def test_before_any_approval_nothing_is_published_and_a_first_publish_is_marked(server, a_dir, hw_draft):
    s = skill_of(server)
    assert s["names"] == [] and s["published"] is False and s["behind"] == {} and s["canPublish"] is False
    assert "error" not in s


def test_approve_publishes_the_skill(server, root, a_dir, hw_draft):
    assert "grading_options" not in details_of(a_dir)
    job = approve_it(server)
    assert job["error"] == "" and job["result"]["skill"].get("version") == 1, job["result"]
    name = job["result"]["skill"]["skill"]
    assert name.startswith("grade-linear-0-") and job["result"]["skill"]["installed"] == "installed"
    s = skill_of(server)
    assert s["names"] == [name] and s["published"] is True and s["behind"] == {} and s["canPublish"] is True
    assert (root / COURSE / "Grading skills" / name / "MANIFEST.json").is_file()              # the package is in the course folder
    assert (new_rubric_skill.SKILLS_DIR / name / "SKILL.md").is_file()                                # the skill is on this computer, in the temp folder
    assert "grading_options" in details_of(a_dir)                                              # a FIRST publish writes the standard options (P19)


def test_a_changed_rubric_makes_the_skill_behind_and_building_again_catches_it_up(server, a_dir, hw_draft):
    name = approve_it(server)["result"]["skill"]["skill"]
    options = details_of(a_dir)["grading_options"]
    md = a_dir / "פדגוגי" / "Rubric.md"
    md.write_text(md.read_text(encoding="utf-8") + "\nשורה חדשה\n", encoding="utf-8")
    s = skill_of(server)
    assert list(s["behind"]) == [name] and s["behind"][name] == ["פדגוגי/Rubric.md"]
    st, got = act(server, "publish")
    assert st == 202 and got["job"]["kind"] == "publish"
    job = finished(server, "publish")
    assert job["error"] == "" and job["result"]["version"] == 2 and job["result"]["skill"] == name
    assert job["result"]["installed"] == "updated"
    assert skill_of(server)["behind"] == {}
    assert details_of(a_dir)["grading_options"] == options                                      # an assignment with a skill keeps its rules


def test_a_windows_refusal_of_the_last_rename_is_tried_again_and_the_version_goes_on(server, a_dir, hw_draft, monkeypatch):
    from pathlib import Path
    name = approve_it(server)["result"]["skill"]["skill"]
    real, refused = Path.rename, []

    def rename(self, target):
        if self.name == name + ".tmp" and not refused:       # the indexer holds the new package once
            refused.append(self)
            raise PermissionError(5, "Access is denied")
        return real(self, target)
    monkeypatch.setattr(Path, "rename", rename)
    from tools import assignment_skill
    monkeypatch.setattr(assignment_skill, "RENAME_PAUSE_S", 0)
    assert act(server, "publish")[0] == 202
    job = finished(server, "publish")
    assert refused and job["error"] == "" and job["result"]["version"] == 2 and job["result"]["skill"] == name
    assert skill_of(server)["behind"] == {} and skill_of(server)["names"] == [name]


def test_a_failed_publish_keeps_the_approval(server, a_dir, hw_draft, monkeypatch):
    from tools import assignment_skill

    def refuse(*a, **k):
        raise SystemExit("x")
    monkeypatch.setattr(assignment_skill, "build", refuse)
    job = approve_it(server)
    assert job["error"] == "" and job["result"]["skill"] == {"error": "x"}                      # the approval stands, the error is the result's
    assert "מאושר" in (notes(a_dir) / paths.RUBRIC_LOG).read_text(encoding="utf-8")
    now = state(server)[1]
    assert now["file"]["approved"] is True and now["draft"] is None
    assert now["skill"]["names"] == [] and now["skill"]["published"] is False and now["skill"]["canPublish"] is True
    st, got = act(server, "publish")                                                            # "לבנות שוב" says the same, as its own job
    assert st == 202
    again = finished(server, "publish")
    assert again["error"] == "x" and again["result"] is None


def test_an_assignment_without_a_moodle_id_cannot_publish(server, a_dir, hw_draft):
    approve_it(server)
    info = details_of(a_dir)
    del info["id"]
    (a_dir / paths.INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    assert skill_of(server)["canPublish"] is False
    before = new_jobs.get(new_jobs.key_of(a_dir))
    st, got = act(server, "publish")
    assert st == 400 and "מזהה" in got["error"]
    assert new_jobs.get(new_jobs.key_of(a_dir)) is before                                       # no job started


def test_an_assignment_with_no_delivered_rubric_cannot_publish(server, a_dir):
    assert skill_of(server)["canPublish"] is False
    st, got = act(server, "publish")
    assert st == 400 and "מחוון" in got["error"] and new_jobs.get(new_jobs.key_of(a_dir)) is None


def test_publishing_waits_for_a_job_and_for_another_computer(server, a_dir, hw_draft):
    approve_it(server)
    (notes(a_dir) / paths.RUBRIC_LOCK).write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    st, got = act(server, "publish")
    assert st == 409 and "נועה (OTHER-PC-9)" in got["error"]
    (notes(a_dir) / paths.RUBRIC_LOCK).unlink()
    job = new_jobs.start("build", new_jobs.key_of(a_dir), lambda j: threading.Event().wait(5))
    assert act(server, "publish")[0] == 409
    job.stop.set()


def test_an_imported_rubric_is_published_though_it_has_no_rubric_json(server, importable, fake_claude):
    text = _import_md(points=(20, 20, 20, 20, 20))
    import_it(server, text)
    finished(server, "import")
    job = approve_it(server, confirmPoints=0)
    assert job["error"] == "" and "skill" in job["result"]["skill"] and "error" not in job["result"]["skill"], job["result"]
    assert not (notes(importable) / paths.RUBRIC_JSON).exists()
    s = skill_of(server)
    assert s["published"] is True and s["behind"] == {} and state(server)[1]["imported"] is True


def test_the_course_settings_save_lists_the_skills_that_are_behind(server, a_dir, hw_draft):
    st, got = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {"level": "normal"}}, HDR)
    assert st == 200 and got["skillsBehind"] == []                                              # no skill yet: nothing behind
    name = approve_it(server)["result"]["skill"]["skill"]
    st, got = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {"level": "normal"}}, HDR)
    assert got["skillsBehind"] == []                                                            # saved the same: no change
    st, got = call(server, "POST", "/api/new/course-settings", {"course": COURSE, "settings": {"level": "strict"}}, HDR)
    assert st == 200 and got["level"] == "strict"
    assert got["skillsBehind"] == [{"assignment": HW, "skill": name, "changes": ["Course settings.json"]}]
    assert list(skill_of(server)["behind"]) == [name]


def test_the_publish_job_holds_the_run_lock_while_it_builds(server, a_dir, hw_draft, monkeypatch):
    from tools import assignment_skill
    approve_it(server)
    seen = []
    real = assignment_skill.build

    def build(*a, **k):
        seen.append((notes(a_dir) / paths.RUBRIC_LOCK).exists())
        return real(*a, **k)
    monkeypatch.setattr(assignment_skill, "build", build)
    assert act(server, "publish")[0] == 202
    assert finished(server, "publish")["error"] == "" and seen == [True]
    assert not (notes(a_dir) / paths.RUBRIC_LOCK).exists()                 # released when it ends


def test_a_publish_waits_while_a_grading_part_runs_or_grading_runs_here(server, a_dir, hw_draft, monkeypatch):
    from dashboard import actions
    approve_it(server)
    before = new_jobs.get(new_jobs.key_of(a_dir))
    part = a_dir / "Grading part 1 in progress.txt"
    part.write_text("נועה (OTHER-PC-9) 2026-12-23 09:00", encoding="utf-8")
    st, got = act(server, "publish")
    assert st == 409 and "בדיקה רצה על המטלה" in got["error"] and new_jobs.get(new_jobs.key_of(a_dir)) is before
    part.unlink()
    monkeypatch.setattr(actions, "grade_status", lambda: {"running": True, "course": COURSE, "assignment": HW})
    st, got = act(server, "publish")
    assert st == 409 and "רצה עכשיו במחשב הזה" in got["error"] and new_jobs.get(new_jobs.key_of(a_dir)) is before
    monkeypatch.setattr(actions, "grade_status", lambda: {"running": False})
    assert act(server, "publish")[0] == 202
    assert finished(server, "publish")["error"] == ""


def test_a_delivered_rubric_nobody_approved_cannot_publish(server, root, a_dir, draft_for_hw):
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="אורי")
    s = skill_of(server)
    assert s["canPublish"] is False and s["names"] == [] and s["approved"] is False
    before = new_jobs.get(new_jobs.key_of(a_dir))
    st, got = act(server, "publish")
    assert st == 400 and "אושר" in got["error"] and new_jobs.get(new_jobs.key_of(a_dir)) is before
    assert finished(server, "approve") if act(server, "approve")[0] == 202 else False
    assert skill_of(server)["canPublish"] is True and skill_of(server)["published"] is True      # approving publishes


def test_publish_gives_a_failure_of_the_build_as_a_400_in_hebrew_and_no_other_exception_type(server, a_dir, hw_draft, monkeypatch):
    from tools import assignment_skill
    approve_it(server)

    def denied(*a, **k):
        raise PermissionError(5, "Access is denied")
    monkeypatch.setattr(assignment_skill, "build", denied)
    assert act(server, "publish")[0] == 202
    job = finished(server, "publish")
    assert job["error"].startswith("בניית הסקיל נכשלה") and job["result"] is None
    with pytest.raises(ValueError):
        new_rubric_skill.publish(a_dir, "מתן")


def test_the_skill_state_is_not_recomputed_while_nothing_changed(server, a_dir, hw_draft, monkeypatch):
    from tools import assignment_skill
    approve_it(server)
    calls = []
    real = assignment_skill.stale
    monkeypatch.setattr(assignment_skill, "stale", lambda p: calls.append(p) or real(p))
    new_rubric_skill._skill_memo.clear()
    first = skill_of(server)
    for _ in range(3):
        assert skill_of(server) == first
    assert len(calls) == 1 and first["behind"] == {}                          # one scan for four polls
    md = a_dir / "פדגוגי" / "Rubric.md"
    md.write_text(md.read_text(encoding="utf-8") + "\nעוד\n", encoding="utf-8")
    assert list(skill_of(server)["behind"]) == first["names"] and len(calls) == 2     # a changed file is seen at once
    assert skill_of(server) and len(calls) == 2


def test_a_package_with_a_broken_manifest_does_not_break_the_state(server, root, a_dir, hw_draft):
    name = approve_it(server)["result"]["skill"]["skill"]
    manifest = root / COURSE / "Grading skills" / name / "MANIFEST.json"
    info = json.loads(manifest.read_text(encoding="utf-8"))
    del info["files"]
    manifest.write_text(json.dumps(info), encoding="utf-8")
    st, got = state(server)
    assert st == 200 and got["skill"]["error"] and got["skill"]["behind"] == {} and got["file"]["approved"] is True


def test_the_skill_state_does_not_scan_while_a_job_of_the_assignment_runs(server, a_dir, hw_draft, monkeypatch):
    from tools import assignment_skill
    approve_it(server)
    first = skill_of(server)
    calls = []
    real = assignment_skill.stale
    monkeypatch.setattr(assignment_skill, "stale", lambda p: calls.append(p) or real(p))
    md = a_dir / "פדגוגי" / "Rubric.md"
    md.write_text(md.read_text(encoding="utf-8") + "\nעוד\n", encoding="utf-8")        # the inputs changed, but a build replaces them now
    gate = threading.Event()
    job = new_jobs.start("build", new_jobs.key_of(a_dir), lambda j: gate.wait(10))
    try:
        for _ in range(3):
            assert skill_of(server)["behind"] == first["behind"] and calls == []      # the last scan, no hashing under a running job
    finally:
        gate.set()
        job.stop.set()
    for _ in range(300):
        if not new_jobs.get(new_jobs.key_of(a_dir)).running:
            break
        threading.Event().wait(0.02)
    assert list(skill_of(server)["behind"]) == first["names"] and len(calls) == 1      # and it looks again when the job is over


def _skill_packages(root) -> list[str]:
    folder = root / COURSE / "Grading skills"
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


def test_approving_as_is_while_a_grading_part_runs_keeps_the_approval_and_builds_no_skill(server, root, a_dir, draft_for_hw):
    # Ruling F1-publish-guard: a delivered rubric with NO draft (the chat's), approved as it is, while grading runs
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="אורי")
    part = a_dir / "Grading part 1 in progress.txt"
    part.write_text("נועה (OTHER-PC-9) 2026-12-23 09:00", encoding="utf-8")
    assert state(server)[1]["draft"] is None
    st, got = act(server, "approve")
    assert st == 202, got
    job = finished(server)
    assert job["error"] == "" and job["result"]["delivered"] == []
    why = job["result"]["skill"]["error"]
    assert "בדיקה רצה על המטלה" in why and "לבנות שוב" in why, why                    # the screen shows it with "לבנות שוב"
    assert "grading_options" not in details_of(a_dir)                                         # the details are not touched mid-run
    assert _skill_packages(root) == [] and not any(new_rubric_skill.SKILLS_DIR.glob("*"))           # no package was built
    assert state(server)[1]["file"]["approved"] is True                                        # the approval stands
    st, got = act(server, "publish")                                                           # the publish route: 409 as before
    assert st == 409 and "בדיקה רצה על המטלה" in got["error"]
    part.unlink()
    assert act(server, "publish")[0] == 202                                                    # after the run: "לבנות שוב" builds it
    assert finished(server, "publish")["error"] == "" and "grading_options" in details_of(a_dir) and _skill_packages(root)


def test_approving_as_is_while_grading_runs_on_this_computer_builds_no_skill(server, root, a_dir, draft_for_hw, monkeypatch):
    from dashboard import actions
    deliver.deliver(a_dir, deliver.from_draft(draft_for_hw), by="אורי")
    monkeypatch.setattr(actions, "grade_status", lambda: {"running": True, "course": COURSE, "assignment": HW})
    assert act(server, "approve")[0] == 202
    job = finished(server)
    assert job["error"] == "" and "רצה עכשיו במחשב הזה" in job["result"]["skill"]["error"]
    assert "grading_options" not in details_of(a_dir) and _skill_packages(root) == []
    monkeypatch.setattr(actions, "grade_status", lambda: {"running": True, "course": COURSE, "assignment": "Assignment 9"})
    assert act(server, "publish")[0] == 202                                                    # grading of another assignment: no reason to wait
    assert finished(server, "publish")["error"] == "" and "grading_options" in details_of(a_dir)


def test_publish_itself_refuses_while_grading_runs_for_any_caller(server, root, a_dir, hw_draft):
    approve_it(server)
    options = details_of(a_dir)["grading_options"]
    packages = _skill_packages(root)
    md = a_dir / "פדגוגי" / "Rubric.md"
    md.write_text(md.read_text(encoding="utf-8") + "\nשורה חדשה\n", encoding="utf-8")
    (a_dir / "Grading part 2 in progress.txt").write_text("נועה (OTHER-PC-9) 2026-12-23 09:00", encoding="utf-8")
    with pytest.raises(ValueError, match="בדיקה רצה על המטלה"):
        new_rubric_skill.publish(a_dir, "מתן")
    assert details_of(a_dir)["grading_options"] == options and _skill_packages(root) == packages
    assert json.loads((root / COURSE / "Grading skills" / packages[0] / "MANIFEST.json").read_text(encoding="utf-8"))["version"] == 1
