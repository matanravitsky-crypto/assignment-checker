"""The whole rubric flow of the new interface, from the build to the calibration, with a fake Claude (Plan B Task 17).

One made-up assignment of 60 works with Linear Algebra's real label shape (sections "8א", "8ב", "9א" under the questions
"וקטורים 8" and "וקטורים 9"), on temp folders only: the data folder, the rubric work folder (tests/conftest.py), the skills
folder and the skill drafts folder (never `~/.claude/skills` or `~/.grading-skill-drafts`), a fake render (no TeX), the fake
roles of tests/rubric/fake_roles.py and the fake grader of tests/fakes.py. Nothing here runs Claude Code, Chrome or Moodle.
The pieces are each tested alone; this proves that what one writes is what the next one reads. Every name is made up."""
import json
from pathlib import Path

import pymupdf
import pytest

from grading import grade
from grading.claude_jobs import Job
from moodle import paths
from rubric import build, calibration, dilemmas, draft, edit, learned, pdf, remarks, rounds, samples, skill, stale, work
from tests.fakes import FakeGrader
from tests.rubric.fake_roles import FakeRoles

BY = "מתן"
MOODLE_ID = "99100001"
LABELS = ["וקטורים 8א", "וקטורים 8ב", "וקטורים 9א"]   # as the real Linear Algebra packages name them: sheet, the question's number, the section's letter
QUESTIONS = ["וקטורים 8", "וקטורים 9"]       # `n` of the rubric's questions: a label is `n` + the section's letter
POINTS = dict.fromkeys(LABELS, 20)
WORKS = 60
NEW_ROW = "חיתוך ריק בלי נימוק"             # what the fake calibration asks to add to the first question's section א


def _section(letter: str, points: int) -> dict:
    return {"letter": letter, "points": points, "title": "סעיף", "answer": "$x = 1$",
            "steps": [{"desc": "שלב ראשון", "points": points - 2}, {"desc": "שלב שני", "points": 2}],
            "errors": [{"desc": "טעות חישוב", "type": "חישוב", "regular": "1", "strict": "2"}]}


def _rubric() -> dict:
    return {"course": "אלגברה לינארית", "max_grade": 60,
            "questions": [{"n": QUESTIONS[0], "points": 40, "sections": [_section("א", 20), _section("ב", 20)]},
                          {"n": QUESTIONS[1], "points": 20, "sections": [_section("א", 20)]}]}


def _inked(path: Path, pages: int) -> None:
    """A submission the sampler reads (a page with only a line of text is blank to it): a black block on every page."""
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page(width=595, height=842).draw_rect(pymupdf.Rect(60, 80 + 10 * i, 530, 700), color=(0, 0, 0), fill=(0, 0, 0))
    doc.save(str(path))
    doc.close()


def _text_pdf(path: Path, pages: int, text: str) -> None:
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 72), f"{text} {i}")
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    doc.close()


class Render:
    """`pdf.render` with no TeX: Rubric.md from the skill's own render_md.py and a one-page placeholder Rubric.pdf."""

    def __init__(self):
        self.calls = 0

    def __call__(self, r, out):
        self.calls += 1
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "Rubric.md").write_text(skill.load("render_md").render(r), encoding="utf-8")
        _text_pdf(out / "Rubric.pdf", 1, "rubric")
        return out / "Rubric.md", out / "Rubric.pdf"


@pytest.fixture
def flow(tmp_path, monkeypatch):
    """The made-up assignment and every fake the flow needs, all in temp folders."""
    from dashboard import new_rubric
    from tools import assignment_skill, extract_skill
    data = tmp_path / "data"
    monkeypatch.setenv("ASSIGNMENT_DATA", str(data))
    monkeypatch.setenv("GRADER_NAME", BY)
    monkeypatch.setattr(extract_skill, "_commit", lambda: "test")        # the skeleton's manifest asks git: no process starts
    monkeypatch.setattr(new_rubric, "SKILLS_DIR", tmp_path / "installed skills")
    monkeypatch.setattr(assignment_skill, "DRAFTS", tmp_path / "skill drafts")
    render = Render()
    monkeypatch.setattr(pdf, "render", render)
    course = data / "2026-2027" / "A" / "Linear Algebra"
    a = course / "Assignment 1"
    (a / paths.TO_GRADE).mkdir(parents=True)
    for n in range(1, WORKS + 1):
        _inked(a / paths.TO_GRADE / f"{n:04d}.pdf", 1 + n % 3)
    (a / paths.INFO).write_text(json.dumps({
        "id": MOODLE_ID, "course": "Linear Algebra", "name": "Assignment 1", "hebrew_title": "וקטורים", "due": "2026-11-01T23:59",
        "course_title": "אלגברה לינארית", "max_grade": 60, "questions": [{"sheet": "וקטורים", "numbers": ["8א", "8ב", "9א"]}],
        "rubric": {"questions": [{"label": lb, "points": p} for lb, p in POINTS.items()]},
        "points_confirmed": {"by": BY, "at": "2026-12-20T10:00:00"}}, ensure_ascii=False), encoding="utf-8")
    _text_pdf(a / "פדגוגי" / "Exercise sheet 1.pdf", 2, "sheet")
    _text_pdf(a / "פדגוגי" / "Official solution.pdf", 2, "solution")
    return {"a": a, "course": course, "data": data, "render": render, "skills": new_rubric.SKILLS_DIR,
            "roles": FakeRoles(_rubric()), "ask": FakeGrader(LABELS, points=20), "new_rubric": new_rubric}


def no_jpg_in(folder: Path) -> None:
    """Student pages stay on this computer (ruling 9): nothing the site writes into the shared folder is a page image."""
    assert [p for p in folder.rglob("*") if p.suffix.lower() in (".jpg", ".jpeg")] == []


def usage_purposes(data: Path) -> set[str]:
    path = data / paths.USAGE_LOG
    if not path.is_file():
        return set()
    return {json.loads(line).get("purpose") for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def graded(a: Path) -> dict:
    return grade.read_grades(a)


def test_a_rubric_from_build_to_calibration_with_a_fake_claude(flow):
    a, data, roles, ask, new_rubric = flow["a"], flow["data"], flow["roles"], flow["ask"], flow["new_rubric"]
    assert calibration.MIN_GRADED == 50 and len(grade.submission_numbers(a)) == WORKS

    # ---- 1. the build: fake roles write the draft, the new grader's guesses become dilemmas ----
    out = build.run(a, 10, Job("build", "k"), by=BY, role=roles)
    assert out["report"] and {"solutions", "merge", "new-grader"} <= set(roles.roles())
    assert any(r.startswith("grader-") for r in roles.roles()) and "solver" in roles.roles()
    state = draft.read_state(a)
    assert state["kind"] == "built" and state["step"] == "dilemmas"
    table = draft.read_rubric(a)
    assert [q["n"] for q in table["questions"]] == QUESTIONS
    assert (draft.draft_dir(a) / "Rubric.md").is_file() and (draft.draft_dir(a) / "Rubric.pdf").is_file()
    assert not (draft.pedagogy_dir(a) / "Rubric.md").exists()                     # nothing is delivered before approve
    no_jpg_in(data)
    calls_after_build = len(roles.calls)
    assert calls_after_build >= 4

    # ---- 2. decide one dilemma in its section (a note patch), the other for the whole course (a proposal) ----
    items = dilemmas.read(a)
    assert len(items) == 3 and all(i["source"] == "new-grader" and not i.get("decision") for i in items)
    whole = next(i for i in items if not i.get("section"))
    section, other = [i for i in items if i.get("section")][:2]
    first = dilemmas.decide(a, section["id"], "מורידים 2 נקודות", "section", BY)
    assert first["decision"]["scope"] == "section" and first["applied"].startswith("הערה בסעיף")
    assert "מורידים 2 נקודות" in json.dumps(draft.read_rubric(a), ensure_ascii=False)         # a note patch on the section
    dilemmas.decide(a, other["id"], "לקבל", "course", BY)
    dilemmas.decide(a, whole["id"], "לבדוק שוב ידנית", "assignment", BY)
    assert all(i.get("decision") for i in dilemmas.read(a))
    assert "לבדוק שוב ידנית" in (draft.draft_dir(a) / paths.GRADING_NOTES_MD).read_text(encoding="utf-8")   # a line in הערות לבדיקה.md
    [proposal] = learned.proposals(flow["course"])
    assert proposal["kind"] == "dilemma" and proposal["id"].endswith(other["id"])
    no_jpg_in(data)

    # ---- 3. five sample works graded by the draft, nothing written to the assignment folder ----
    before = {p for p in a.rglob("*") if p.is_file() and "Working notes" not in p.parts}
    got = samples.run_samples(a, Job("samples", "k"), by=BY, ask=ask, model="m")
    assert len(got["numbers"]) == samples.N == len(ask.requests) and not got["failed"]
    assert {p for p in a.rglob("*") if p.is_file() and "Working notes" not in p.parts} == before
    assert grade.read_grades(a) == {} and not list((a / "Grading notes").glob("*.json"))      # no grade row, no notes: R12
    assert len(samples.results(a)) == samples.N
    no_jpg_in(data)

    # ---- 4. approve: delivery to פדגוגי/, the draft goes, the grading skill is published into the temp skills folder ----
    done = edit.approve(a, BY, publish=new_rubric.publish)
    assert {"Rubric.md", "Rubric.pdf"} <= set(done["delivered"]), done["delivered"]
    assert done["skill"].get("version") == 1 and "error" not in done["skill"], done["skill"]
    assert (flow["skills"] / done["skill"]["skill"] / "SKILL.md").is_file()
    assert (draft.pedagogy_dir(a) / "Rubric.md").is_file() and (draft.pedagogy_dir(a) / "Rubric.pdf").is_file()
    assert draft.read_state(a) is None and draft.approved_after_delivery(a)
    assert (draft.notes_dir(a) / "rubric.json").is_file() and not draft.draft_dir(a).exists()
    assert not work.folder(MOODLE_ID).exists() or not list(work.pages_dir(MOODLE_ID).glob("*.jpg"))   # R9: the pages go with the approval
    no_jpg_in(data)

    # ---- 5. grading by the delivered rubric: every note carries the fingerprint, nothing is stale ----
    fp = grade.context_fingerprint(a)
    rep = grade.grade_assignment(a, ask=ask, model="m", parallel=4, who=BY)
    assert len(rep.graded) == WORKS and rep.failed == {}, rep.summary()
    assert len(graded(a)) == WORKS and len(ask.requests) >= WORKS
    assert {grade.read_notes(a, n)["rubric_fp"] for n in graded(a)} == {fp}
    now = stale.stale_works(a)
    assert now["older"] == [] and now["unknown"] == [] and now["fingerprint"] == fp and now["approved"] == 0
    no_jpg_in(data)

    # ---- 6. a remark, a round, one patch accepted, approve again ----
    remark = remarks.add(a, "נועה", "להוסיף שורה על סימון", q=QUESTIONS[0], letter="א")
    assert [r["id"] for r in remarks.open_remarks(a)] == [remark["id"]]
    rnd = rounds.run_round(a, [remark["id"]], Job("round", "k"), by=BY, role=roles)
    assert rnd["n"] == 1 and len(rnd["patches"]) == 2 and rnd["accepted"] == [] and remarks.open_remarks(a) == []
    assert draft.read_state(a) is not None and "round" in roles.roles()
    taken = rounds.accept(a, 1, [0], BY)
    assert taken["round"]["accepted"] == [0] and len(taken["lines"]) == 1
    assert "שורה חדשה 0" in json.dumps(draft.read_rubric(a), ensure_ascii=False)
    assert "שורה חדשה 1" not in json.dumps(draft.read_rubric(a), ensure_ascii=False)            # only the one that was ticked
    edit.approve(a, BY, publish=new_rubric.publish)
    assert draft.read_state(a) is None and "שורה חדשה 0" in (draft.pedagogy_dir(a) / "Rubric.md").read_text(encoding="utf-8")
    no_jpg_in(data)

    # ---- 7. the delivered rubric changed: every unapproved work is "older" (never regraded by itself) ----
    after = stale.stale_works(a)
    assert after["fingerprint"] != fp and after["unknown"] == []
    assert after["older"] == sorted(graded(a)) and len(after["older"]) == WORKS
    assert sorted(after["mine"]) == after["older"] and after["free"] == [] and after["others"] == {}
    assert len(ask.requests) >= WORKS
    # the regrade is a person's yes: this test is that person, for the works the screen's button would send
    asked = len(ask.requests)
    rep = grade.grade_assignment(a, after["mine"], ask=ask, model="m", parallel=4, who=BY)
    assert len(rep.graded) == WORKS and len(ask.requests) > asked
    assert stale.stale_works(a)["older"] == []
    no_jpg_in(data)

    # ---- 8. calibration: only on the approved rubric, after 50 works of the current fingerprint ----
    assert calibration.eligible(a) == {"graded": WORKS, "needed": 0, "ok": True}
    ran = calibration.run_calibration(a, Job("calibration", "k"), by=BY, role=roles)
    assert "calibration" in roles.roles() and ran["works"] == WORKS and len(ran["dilemmas"]) == 1
    assert draft.read_state(a)["step"] == "dilemmas" and calibration.open_count(a) == 1
    item = next(i for i in dilemmas.read(a) if i["id"] == ran["dilemmas"][0])
    assert item["source"] == "calibration" and item["patch"]["desc"] == NEW_ROW and NEW_ROW in item["text"]
    assert NEW_ROW not in json.dumps(draft.read_rubric(a), ensure_ascii=False)                 # nothing changes before a person's yes

    # ---- 9. the calibration dilemma decided: the row is in the draft ----
    decided = dilemmas.decide(a, item["id"], item["options"][0], "section", BY)
    assert decided["decision"]["scope"] == "section" and decided["applied"].startswith("תיקון בסעיף")
    rows = [e["desc"] for e in draft.read_rubric(a)["questions"][0]["sections"][0]["errors"]]
    assert NEW_ROW in rows
    assert calibration.open_count(a) == 0
    line = f"- כיול מ-{WORKS} דוחות: +1 שורות, 0 ניסוחים"
    assert calibration.close_decided(a) == [line] and calibration.close_decided(a) == []          # logged once, in the draft's changelog
    assert line in (draft.draft_dir(a) / paths.RUBRIC_LOG).read_text(encoding="utf-8")
    assert edit.rendered(a)                                                                     # the patch rendered the draft again
    assert NEW_ROW in (draft.draft_dir(a) / "Rubric.md").read_text(encoding="utf-8")
    assert NEW_ROW not in (draft.pedagogy_dir(a) / "Rubric.md").read_text(encoding="utf-8")   # still not delivered: grading never sees a draft
    no_jpg_in(data)

    # ---- throughout: the fake Claude was what answered; Claude Code never ran ----
    assert len(roles.calls) > calls_after_build and len(ask.requests) >= 2 * WORKS
    assert usage_purposes(data) <= {"rubric", "grade"}
    assert flow["render"].calls >= 4
