"""rubric/samples.py: five works graded by the DRAFT rubric before it is approved, exactly as grading would grade them after the
delivery, with nothing written to the shared folder (item 19, Plan B Task 12)."""
import copy
import csv
import json
import os
import threading
import time
from pathlib import Path

import pytest

from grading import grade
from grading.claude_jobs import Job
from moodle import claims, claude_code, grades, paths
from rubric import draft, pdf, samples, work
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


def test_the_samples_are_never_graded_by_a_rubric_older_than_the_table(assignment, built_draft, rubric_json, fake_render, fake_ask):
    newer = copy.deepcopy(rubric_json)
    newer["questions"][0]["sections"][0]["note"] = "הערה חדשה מההכרעה"
    draft.save_rubric(assignment, newer)
    draft.write_state(assignment, rendered_from=None)
    fake_render.fail = pdf.RenderFailed("tex", "TeX נפל")
    with pytest.raises(ValueError, match="TeX נפל"):
        run(assignment, fake_ask)
    assert fake_ask.requests == []
    fake_render.fail = None
    run(assignment, fake_ask)
    assert "הערה חדשה מההכרעה" in (built_draft / "Rubric.md").read_text(encoding="utf-8")
    assert fake_ask.requests and "הערה חדשה מההכרעה" in str(fake_ask.requests[0])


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


def test_the_samples_are_graded_by_section_as_the_works_will_be(assignment, rubric_json, fake_render, fake_ask):
    one = rubric_json["questions"][0]["sections"][0]
    rubric_json["questions"][0]["sections"] = [{**one, "letter": "א", "points": 20}, {**one, "letter": "ב", "points": 30}]
    sha = draft.save_rubric(assignment, rubric_json)
    fake_render(rubric_json, draft.draft_dir(assignment))
    draft.write_state(assignment, kind="built", step="samples", by="מתן", opened_at="2026-12-23T09:00:00", rendered_from=sha)
    ctx = samples._context(assignment)
    assert [(q.label, q.points) for q in ctx.questions] == [("קבוצות 11א", 20), ("קבוצות 11ב", 30), ("קבוצות 12", 50)] and not ctx.no_rubric


def test_samples_take_the_works_the_build_did_not_read_first(assignment, work_root):
    assert len(samples.pick(assignment)) == samples.N and samples.pick(assignment) == samples.pick(assignment)
    assert len(samples.pick(assignment, 2)) == 2
    pages = work.pages_dir(ID)
    pages.mkdir(parents=True)
    (pages / "manifest.json").write_text(json.dumps({"sample": ["0001", "0002"], "fresh": ["0003"], "pages": {}}), encoding="utf-8")
    assert samples.pick(assignment, 3) == ["0004", "0005", "0006"]
    got = samples.pick(assignment)                                       # only 3 were left out: 2 of the build's own fill up
    assert len(got) == samples.N and {"0004", "0005", "0006"} < set(got) and got == samples.pick(assignment)
    v = samples.view(assignment)
    assert v["next"] == got and v["seen"] == [n for n in got if n in ("0001", "0002", "0003")] and len(v["seen"]) == 2
    # after the approval the pages are deleted; the build's own mark (build.json) still says which works it read
    work.delete_pages(ID)
    (work.folder(ID) / "build.json").write_text(json.dumps({"opened_at": "x", "sample": ["0004"], "fresh": ["0005"]}), encoding="utf-8")
    assert samples.pick(assignment, 4) == ["0001", "0002", "0003", "0006"]


def test_a_rubric_built_from_every_work_still_has_samples(assignment, work_root):
    work.folder(ID).mkdir(parents=True)
    every = [f"{i:04d}" for i in range(1, 7)]
    (work.folder(ID) / "build.json").write_text(json.dumps({"opened_at": "x", "sample": every, "fresh": []}), encoding="utf-8")
    got = samples.pick(assignment)
    assert len(got) == samples.N and samples.view(assignment)["seen"] == got


def test_sample_results_stay_on_this_computer(assignment, built_draft, fake_ask, work_root, tree_hash):   # files only under work.ROOT
    data = Path(os.environ["ASSIGNMENT_DATA"])
    before, there = tree_hash(data), _files(work_root)
    got, _ = run(assignment, fake_ask)
    assert tree_hash(data) == before                                     # the data folder (the shared one) is unchanged
    new = _files(work_root) - there
    assert new and all(samples.folder(ID) in p.parents for p in new), new
    assert {p.name for p in new if p.suffix == ".pdf"} == {f"{n}.pdf" for n in got["numbers"]}   # the marked PDFs, local only
    assert samples.folder(ID) == work.folder(ID) / "samples"


def test_a_sample_run_that_touched_its_works_keeps_the_results_and_says_so(assignment, built_draft, fake_ask, monkeypatch):
    """Ruling T12-touched: a grading write for a SAMPLED number during the run (a bug in grade_offline, or a real grading of that
    work meanwhile) raises SamplesTouched, and the results are kept and marked `touched`."""
    real = grade.grade_offline

    def writes(a_dir, n, ctx, **kw):                                     # a bug that wrote a grade row while grading a sample
        got = real(a_dir, n, ctx, **kw)
        grades.update_own(a_dir, n, {"grade": "90", "feedback": "x", "graded_by": "בודקת", "graded_at": "2026-12-25T10:00:00"},
                          who="בודקת")
        return got
    monkeypatch.setattr(grade, "grade_offline", writes)
    with pytest.raises(samples.SamplesTouched):
        got, _ = run(assignment, fake_ask)
    v = samples.view(assignment)
    assert v["touched"] is True and v["count"] == samples.N and "error" not in v       # kept, and the screen is told
    assert [r["number"] for r in samples.results(assignment)] == v["numbers"]


def test_a_claim_of_a_sampled_work_during_the_run_touches_it(assignment, built_draft, fake_ask, monkeypatch):
    real = grade.grade_offline

    def takes(a_dir, n, ctx, **kw):
        got = real(a_dir, n, ctx, **kw)
        claims.take(a_dir, ["0002"], who="בודקת")                        # someone took a sampled work meanwhile
        return got
    monkeypatch.setattr(grade, "grade_offline", takes)
    with pytest.raises(samples.SamplesTouched):
        run(assignment, fake_ask, numbers=["0001", "0002"])
    assert samples.view(assignment)["touched"] is True and samples.view(assignment)["count"] == 2


def test_the_teams_work_on_other_works_meanwhile_does_not_touch_the_samples(assignment, built_draft, fake_ask, monkeypatch):
    """Ruling T12-touched: other works graded, approved and taken during the run, and Grades for Moodle.csv rebuilt, are normal
    team work: no SamplesTouched, the results stand."""
    real = grade.grade_offline
    calls = []

    def team(a_dir, n, ctx, **kw):
        got = real(a_dir, n, ctx, **kw)
        calls.append(n)
        other = "0005"
        grades.update_own(a_dir, other, {"grade": str(80 + len(calls)), "feedback": "x", "graded_by": "בודקת",
                                         "graded_at": f"2026-12-25T10:0{len(calls)}:00"}, who="בודקת")
        (a_dir / "Grades for Moodle.csv").write_text(f"number,grade\n{other},{80 + len(calls)}\n", encoding="utf-8")
        (a_dir / paths.NOTES).mkdir(exist_ok=True)
        (a_dir / paths.NOTES / f"{other}.json").write_text(json.dumps({"call": len(calls)}), encoding="utf-8")
        (a_dir / paths.MARKED).mkdir(exist_ok=True)
        (a_dir / paths.MARKED / f"{other}.pdf").write_bytes(b"%PDF-1.4 " + bytes(len(calls)))
        claims.take(a_dir, ["0006"], who="בודקת")
        return got
    monkeypatch.setattr(grade, "grade_offline", team)
    got, job = run(assignment, fake_ask, numbers=["0001", "0002"])
    v = samples.view(assignment)
    assert sorted(calls) == ["0001", "0002"] and job.phase == "done" and v["touched"] is False and "error" not in v
    assert [r["number"] for r in samples.results(assignment)] == ["0001", "0002"]


def test_a_draft_saved_while_the_samples_read_it_makes_them_older(assignment, built_draft, fake_ask, rubric_json, monkeypatch):
    """m3: the draft is hashed BEFORE the context reads it, so a save in between marks the results as of an older draft."""
    real = samples._context

    def read_then_saved(a_dir):
        ctx = real(a_dir)
        r = copy.deepcopy(rubric_json)
        r["questions"][0]["sections"][0]["errors"][0]["desc"] = "מחסיר איבר"
        draft.save_rubric(a_dir, r)                                      # someone saved the table right after it was read
        return ctx
    monkeypatch.setattr(samples, "_context", read_then_saved)
    run(assignment, fake_ask, numbers=["0001"])
    assert samples.view(assignment)["older"] is True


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


def test_every_round_takes_works_that_were_not_in_one_yet(assignment, built_draft, fake_ask):
    """5 works, remarks, another 5 (Matan, 2027-01-02): 6 works here, so the rounds are of 2."""
    first = samples.pick(assignment, 2)
    run(assignment, fake_ask, numbers=first)
    second = samples.pick(assignment, 2)
    assert samples.shown(assignment) == first and not set(first) & set(second)
    run(assignment, fake_ask, numbers=second)
    third = samples.pick(assignment, 2)
    assert samples.shown(assignment) == [*first, *second] and not set(third) & {*first, *second}
    assert [r["number"] for r in samples.results(assignment)] == second                     # the screen shows the last round only
    run(assignment, fake_ask, numbers=third)
    v = samples.view(assignment)
    assert v["over"] == 6 and samples.pick(assignment, 2) == first                          # every work was in a round: the oldest again
    assert set(v["again"]) == set(v["next"]) and len(v["next"]) == 5
    # another draft starts over
    draft.write_state(assignment, opened_at="2026-12-28T09:00:00")
    assert samples.shown(assignment) == [] and samples.view(assignment)["over"] == 0 and samples.pick(assignment, 2) == first


def test_no_round_of_works_on_a_build_that_stopped(assignment, built_draft, fake_ask):
    draft.write_state(assignment, step="building")
    with pytest.raises(ValueError, match="הבנייה"):
        run(assignment, fake_ask)
    assert fake_ask.requests == []


def test_a_work_that_failed_does_not_stop_the_others(assignment, built_draft, fake_ask):
    calls = []

    def ask(req):
        calls.append(1)
        if len(calls) == 2:
            raise grade.GradingError("Claude לא החזיר תשובה.")
        return fake_ask(req)
    got, _ = run(assignment, ask, numbers=["0001", "0002", "0003"], parallel=1)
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


def test_the_first_sample_is_alone_and_the_rest_run_together(assignment, built_draft, fake_ask):
    """The first call writes the assignment's material to Claude's cache; a call that leaves with it would write it again.
    What ended before the quota is kept."""
    together, calls = threading.Barrier(samples.N - 1, timeout=20), []

    def ask(req):
        calls.append(1)
        me = len(calls)
        if me == 1:
            time.sleep(0.3)
            assert len(calls) == 1                                       # nobody started while the first one runs
        else:
            together.wait()                                              # passes only when all the rest are being graded at once
        if me == 3:
            raise grade.GradingError("You've hit your usage limit")
        return fake_ask(req)
    job = Job("samples", "k")
    with pytest.raises(grade.ClaudeLimit, match="אחרי 4 עבודות"):
        samples.run_samples(assignment, job, by="מתן", ask=ask, model="m")
    got = [r["number"] for r in samples.results(assignment)]
    assert job.limit is True and len(got) == 4 and got == sorted(got) == samples._run_of(assignment)["done"]


def test_a_quota_that_ended_already_costs_one_call(assignment, built_draft):
    calls = []

    def ask(req):
        calls.append(1)
        raise grade.GradingError("You've hit your usage limit")
    with pytest.raises(grade.ClaudeLimit):
        samples.run_samples(assignment, Job("samples", "k"), by="מתן", ask=ask, model="m")
    assert len(calls) == 1


def test_a_stop_ends_the_run_after_the_work_that_runs(assignment, built_draft, fake_ask):
    job = Job("samples", "k")

    def ask(req):
        job.stop.set()                                                   # "עצירה" while the first work is graded
        return fake_ask(req)
    got = samples.run_samples(assignment, job, by="מתן", ask=ask, model="m", parallel=1)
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
