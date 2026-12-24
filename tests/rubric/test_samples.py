"""rubric/samples.py: five works graded by the DRAFT rubric before it is approved, exactly as grading would grade them after the
delivery, with nothing written to the shared folder (item 19, Plan B Task 12)."""
import copy
import csv
import json
import os
from pathlib import Path

import pytest

from grading import grade
from grading.claude_jobs import Job
from moodle import claude_code, grades, paths
from rubric import draft, samples, work
from tests.fakes import FakeGrader

ID = "99000001"
LABELS = ("קבוצות 11", "קבוצות 12")


@pytest.fixture(autouse=True)
def no_real_claude(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("בבדיקות משתמשים רק ב-Claude מדומה")
    monkeypatch.setattr(grade, "claude_ask", refuse)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(claude_code, "auth_status", lambda *a, **k: {"logged_in": False, "message": "fake"})


def run(a, ask, **kw):
    job = Job("samples", "k")
    return samples.run_samples(a, job, by="מתן", ask=ask, model="m", **kw), job


def _files(folder: Path) -> set[Path]:
    return {p for p in folder.rglob("*") if p.is_file()} if folder.is_dir() else set()


def test_the_samples_are_graded_by_the_draft(assignment, built_draft, fake_ask):   # fake_ask sees the draft's Rubric.md text in system
    old = draft.pedagogy_dir(assignment) / "Rubric.md"                 # the rubric delivered before: grading reads it today
    old.write_text("# מחוון ישן שנמסר\n\n| קבוצות 11 | 50 |\n| קבוצות 12 | 50 |\n", encoding="utf-8")
    (built_draft / "findings.md").write_text("# ממצאים של הוועדה\n", encoding="utf-8")
    got, job = run(assignment, fake_ask)
    assert len(fake_ask.requests) == samples.N == len(got["numbers"]) and job.phase == "done"
    drafted = (built_draft / "Rubric.md").read_text(encoding="utf-8")
    assert "מחסיר איבר משותף" in drafted                                  # a line of the draft's error table
    for i in range(len(fake_ask.requests)):
        system = fake_ask.system(i)
        assert "--- Rubric.md ---" in system and "מחסיר איבר משותף" in system
        assert "מחוון ישן שנמסר" not in system                           # the draft's Rubric.md replaces the delivered one
        assert "ממצאים של הוועדה" not in system and "סבב 1: נבנה" not in system   # what delivery keeps in Working notes stays out
    rows = samples.results(assignment)
    assert [r["number"] for r in rows] == got["numbers"]
    for r in rows:
        assert set(r) >= {"number", "grade", "points", "comments", "marks", "unsure"} and len(r["points"]) == 2
        assert r["grade"] == grade.compute_grade(r["points"], grade.load_context(assignment))
        assert [q["label"] for q in r["questions"]] == list(LABELS)


def test_the_samples_take_the_drafts_points(assignment, rubric_json, fake_render, fake_ask):
    r = copy.deepcopy(rubric_json)
    for q, p in zip(r["questions"], (45, 55)):
        q["points"] = q["sections"][0]["points"] = p
        q["sections"][0]["steps"][0]["points"] = p - 20
    sha = draft.save_rubric(assignment, r)
    fake_render(r, draft.draft_dir(assignment))
    draft.write_state(assignment, kind="built", step="samples", by="מתן", opened_at="2026-12-23T09:00:00", rendered_from=sha)
    run(assignment, fake_ask)
    rows = samples.results(assignment)
    assert len(rows) == samples.N
    for row in rows:
        assert [q["points"] for q in row["questions"]] == [45, 55]       # what grading will give each question after delivery
        assert row["points"][0] <= 45


def test_samples_avoid_the_works_the_build_read(assignment, work_root):     # pick() ∩ manifest["sample"] == set()
    assert len(samples.pick(assignment)) == samples.N and samples.pick(assignment) == samples.pick(assignment)
    assert len(samples.pick(assignment, 2)) == 2
    pages = work.pages_dir(ID)
    pages.mkdir(parents=True)
    (pages / "manifest.json").write_text(json.dumps({"sample": ["0001", "0002"], "fresh": ["0003"], "pages": {}}), encoding="utf-8")
    got = samples.pick(assignment)
    assert set(got) & {"0001", "0002", "0003"} == set() and got == ["0004", "0005", "0006"]
    # after the approval the pages are deleted; the build's own mark (build.json) still says which works it read
    work.delete_pages(ID)
    (work.folder(ID) / "build.json").write_text(json.dumps({"opened_at": "x", "sample": ["0004"], "fresh": ["0005"]}), encoding="utf-8")
    got = samples.pick(assignment)
    assert set(got) & {"0004", "0005"} == set() and len(got) == 4


def test_sample_results_stay_on_this_computer(assignment, built_draft, fake_ask, work_root, tree_hash):   # files only under work.ROOT
    data = Path(os.environ["ASSIGNMENT_DATA"])
    before, there = tree_hash(data), _files(work_root)
    got, _ = run(assignment, fake_ask)
    assert tree_hash(data) == before                                     # the data folder (the shared one) is unchanged
    new = _files(work_root) - there
    assert new and all(samples.folder(ID) in p.parents for p in new), new
    assert {p.name for p in new if p.suffix == ".pdf"} == {f"{n}.pdf" for n in got["numbers"]}   # the marked PDFs, local only
    assert samples.folder(ID) == work.folder(ID) / "samples"


def test_a_sample_run_that_touched_the_folder_fails(assignment, built_draft, fake_ask, monkeypatch):
    real = grade.grade_offline

    def writes(a_dir, n, ctx, **kw):                                     # a bug that wrote a grade row while grading a sample
        got = real(a_dir, n, ctx, **kw)
        grades.update_own(a_dir, n, {"grade": "90", "feedback": "x", "graded_by": "בודקת", "graded_at": "2026-12-25T10:00:00"},
                          who="בודקת")
        return got
    monkeypatch.setattr(grade, "grade_offline", writes)
    with pytest.raises(samples.SamplesTouched):
        run(assignment, fake_ask)
    assert samples.results(assignment) == []                             # nothing of that run is shown
    assert "error" in samples.view(assignment) and samples.view(assignment)["count"] == 0


def test_a_samples_file_has_no_name_of_a_student(assignment, built_draft, work_root):
    rows = [{"number": f"{n:04d}", "anon_file": f"{n:04d}.pdf", "participant_id": str(770000 + n),
             "original_folder": f"Dana Levi_{770000 + n}_assignsubmission_file", "original_file": "hw.pdf"} for n in range(1, 7)]
    with (assignment / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    talk = FakeGrader(LABELS, say="Dana Levi")                           # every page shows its student's (made-up) name
    run(assignment, talk)
    texts = [p.read_text(encoding="utf-8") for p in _files(samples.folder(ID)) if p.suffix == ".json"]
    assert len(texts) == samples.N + 1 and samples.folder(ID).parent == work.folder(ID)      # five works and the run
    assert not any("Dana" in t or "Levi" in t or "77000" in t for t in texts)
    assert all(r["comments"][0] for r in samples.results(assignment))


def test_samples_need_a_draft(assignment, fake_ask):
    with pytest.raises(ValueError):
        run(assignment, fake_ask)
    assert fake_ask.requests == [] and not samples.folder(ID).exists()


def test_samples_of_the_numbers_asked(assignment, built_draft, fake_ask):
    got, _ = run(assignment, fake_ask, numbers=["0003", "1"])
    assert got["numbers"] == ["0003", "0001"] and [r["number"] for r in samples.results(assignment)] == ["0003", "0001"]
    with pytest.raises(ValueError):
        run(assignment, fake_ask, numbers=["0099"])
    assert [r["number"] for r in samples.results(assignment)] == ["0003", "0001"]   # a refused run leaves the last results


def test_a_new_run_replaces_the_last_one(assignment, built_draft, fake_ask):
    run(assignment, fake_ask, numbers=["0001", "0002"])
    run(assignment, fake_ask, numbers=["0004"])
    assert [r["number"] for r in samples.results(assignment)] == ["0004"]
    assert sorted(p.name for p in _files(samples.folder(ID))) == ["0004.json", "0004.pdf", samples.RUN]


def test_a_work_that_failed_does_not_stop_the_others(assignment, built_draft, fake_ask):
    calls = []

    def ask(req):
        calls.append(1)
        if len(calls) == 2:
            raise grade.GradingError("Claude לא החזיר תשובה.")
        return fake_ask(req)
    got, _ = run(assignment, ask, numbers=["0001", "0002", "0003"])
    v = samples.view(assignment)
    assert [r["number"] for r in samples.results(assignment)] == ["0001", "0003"]
    assert v["failed"] == {"0002": "Claude לא החזיר תשובה."} and v["count"] == 2 and got["failed"] == v["failed"]


def test_the_quota_stops_the_run(assignment, built_draft, fake_ask):
    def ask(req):
        raise grade.GradingError("You've hit your usage limit")
    job = Job("samples", "k")
    with pytest.raises(grade.ClaudeLimit):
        samples.run_samples(assignment, job, by="מתן", ask=ask, model="m")
    assert job.limit is True and samples.results(assignment) == []


def test_a_stop_ends_the_run_after_the_work_that_runs(assignment, built_draft, fake_ask):
    job = Job("samples", "k")

    def ask(req):
        job.stop.set()                                                   # "עצירה" while the first work is graded
        return fake_ask(req)
    got = samples.run_samples(assignment, job, by="מתן", ask=ask, model="m")
    assert len(got["numbers"]) == samples.N and [r["number"] for r in samples.results(assignment)] == got["numbers"][:1]
    assert got["stopped"] is True and samples.view(assignment)["stopped"] is True


def test_the_view_of_the_samples(assignment, built_draft, fake_ask, rubric_json):
    v = samples.view(assignment)
    assert v["count"] == 0 and v["next"] == samples.pick(assignment) and v["results"] == [] and v["older"] is False
    got, _ = run(assignment, fake_ask)
    v = samples.view(assignment)
    assert v["count"] == samples.N and v["numbers"] == got["numbers"] and v["by"] == "מתן" and v["at"] and v["older"] is False
    assert [r["number"] for r in v["results"]] == got["numbers"]
    r = copy.deepcopy(rubric_json)
    r["questions"][0]["sections"][0]["errors"][0]["desc"] = "מחסיר איבר"         # the draft changed since the run
    draft.save_rubric(assignment, r)
    assert samples.view(assignment)["older"] is True
