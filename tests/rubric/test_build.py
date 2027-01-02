"""The build engine (rubric/build.py): rubric-builder's Steps 1-4 with headless roles, into a draft. Never the real
Claude Code (tests/rubric/fake_roles.py) and never the real xelatex (`fake_render`, or MiKTeX hidden by tests/conftest.py)."""
import copy
import csv
import hashlib
import json
import math
from pathlib import Path

import pymupdf
import pytest

from grading import claude_jobs, grade, sample
from grading.claude_jobs import Job, RoleFailed
from moodle import atomic, paths
from rubric import build, deliver, dilemmas, draft, edit, pdf, schemas, skill, team_words, work
from rubric import materials as rule
from tests.rubric.conftest import LABELS

PEDAGOGY = "פדגוגי"
MOODLE_ID = "99000001"            # the `assignment` fixture's
NAMES = ["Dana Levi", "Noa Cohen", "Avi Mizrahi", "Tamar Golan", "Yossi Katz", "Rina Bar", "Eli Shem", "Maya Tal"]
ID_NUMBER = "123456782"           # made up
EMAIL = "dana.levi@example.com"   # made up
COUNCIL = ("# הגשה 0 – מחוון (0–100)\nקורס אלגברה לינארית\n\n"
           "## §0 עמוד אחד לבודק\n| שאלה | נק' | סעיפים |\n|---|---|---|\n| קבוצות 11 | 50 | א 50 |\n| קבוצות 12 | 50 | א 50 |\n"
           "טבלת-נקודות\n\n## §1 עקרונות\nע1 עיקרון-אחד\n\n## §2 סדר הבדיקה\n1. צעד-בדיקה\n\n"
           "## §3 כללים גלובליים\n### 3.1 העתקה\n| מצב | נקודות | הערה |\nכלל-גלובלי\n\n"
           "## §4 טבלאות לפי סעיף\n#### קבוצות 11 א (50): $A$\nטבלת-סעיף\n\n## §5 לבודק אנושי\nבודק-אנושי\n")


# ---------- helpers ----------
def _inked(path: Path, pages: int) -> None:
    """A submission the sampler reads (the fixture's one-line pages are blank to it): a black block on every page."""
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page(width=595, height=842).draw_rect(pymupdf.Rect(60, 80 + 10 * i, 530, 700), color=(0, 0, 0),
                                                       fill=(0, 0, 0))
    doc.save(str(path))
    doc.close()


def _details(a: Path, **extra) -> None:
    p = a / paths.INFO
    d = json.loads(p.read_text(encoding="utf-8"))
    d.update(extra)
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def ready(assignment):
    """`assignment` with `n` works the sampler can read (1-3 pages each) and its points confirmed: ready to build."""
    def make(n: int = 6) -> Path:
        folder = assignment / paths.TO_GRADE
        for p in folder.glob("*.pdf"):
            p.unlink()
        for i in range(1, n + 1):
            _inked(folder / f"{i:04d}.pdf", 1 + i % 3)
        _details(assignment, points_confirmed={"by": "מתן", "at": "2026-12-20T10:00:00"}, due="2026-11-01T23:59",
                 course_title="אלגברה לינארית")
        return assignment
    return make


def _top_hash(folder: Path) -> str:
    """The files right at the top of a folder (what grading reads), by name and bytes."""
    h = hashlib.sha256()
    for p in sorted(folder.iterdir()):
        if p.is_file():
            h.update(p.name.encode("utf-8") + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def _names(folder: Path) -> set[str]:
    return {p.name for p in folder.iterdir()}


def _manifest() -> dict:
    return json.loads((work.pages_dir(MOODLE_ID) / "manifest.json").read_text(encoding="utf-8"))


def _group_pages(c) -> set[str]:
    k = int(c.role.split("-")[1])
    m = _manifest()
    return {name for n in build.groups(m)[k - 1] for name in m["pages"][n]}


def _write_key(a: Path, numbers: list[str]) -> None:
    """The key table with made-up names, one per number (grade.student_names reads them from `original_folder`)."""
    with (a / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["number", "anon_file", "participant_id", "original_folder", "original_file"])
        w.writeheader()
        for i, n in enumerate(numbers):
            pid = 5000 + i
            w.writerow({"number": n, "anon_file": f"{n}.pdf", "participant_id": pid,
                        "original_folder": f"{NAMES[i]}_{pid}_assignsubmission_file", "original_file": "hw.pdf"})


def _bad(rubric_json: dict) -> dict:
    bad = copy.deepcopy(rubric_json)
    bad["questions"][0]["sections"][0]["errors"][0]["strict"] = "5"        # מחמיר = רגיל
    return bad


@pytest.fixture
def sampled(monkeypatch):
    """Counts the calls of grading.sample.build (the real one runs)."""
    calls = []
    real = sample.build

    def spy(*args, **kwargs):
        calls.append(kwargs.get("n"))
        return real(*args, **kwargs)
    monkeypatch.setattr(sample, "build", spy)
    return calls


# ---------- the pieces ----------
def test_groups_are_balanced_by_pages():
    pages = {f"{i:04d}": [f"{i:04d}_p{j:02d}.jpg" for j in range(1, 1 + (i * 7) % 9 + 1)] for i in range(1, 26)}
    unread = {"0026": [], "0027": []}                                    # "no readable page": no grader gets them
    m = {"sample": sorted([*pages, *unread]), "fresh": [], "pages": {**pages, **unread}}
    got = build.groups(m)
    assert len(got) == 3 == math.ceil(25 / build.GROUP)
    assert all(1 <= len(g) <= build.GROUP for g in got)
    assert sorted(n for g in got for n in g) == sorted(pages)             # every readable work once, the unread ones out
    sums = [sum(len(pages[n]) for n in g) for g in got]
    assert max(sums) - min(sums) <= max(len(v) for v in pages.values())
    assert all(g == sorted(g) for g in got)
    assert build.groups({"sample": ["0001"], "fresh": [], "pages": {"0001": []}}) == []
    assert [len(g) for g in build.groups(m, size=5)] == [5] * 5


def test_pages_are_grey_jpegs_of_the_width(tmp_path):
    src = tmp_path / "sheet.pdf"
    _inked(src, 2)
    got = build.pages(src, tmp_path / "out")
    assert [p.name for p in got] == ["page-01.jpg", "page-02.jpg"]
    for p in got:
        pix = pymupdf.Pixmap(str(p))
        assert pix.n == 1 and pix.width == build.PAGE_WIDTH            # greyscale, PAGE_WIDTH wide
    assert [p.name for p in build.pages(src, tmp_path / "out", width=500, start=3)] == ["page-03.jpg", "page-04.jpg"]
    assert pymupdf.Pixmap(str(tmp_path / "out" / "page-03.jpg")).width == 500


def test_the_council_parts_are_the_headings_asked_for():
    got = build.council_parts(COUNCIL, (0, 3, 4))
    assert got.startswith("# הגשה 0 – מחוון") and "טבלת-נקודות" in got and "כלל-גלובלי" in got and "טבלת-סעיף" in got
    assert "עיקרון-אחד" not in got and "צעד-בדיקה" not in got and "בודק-אנושי" not in got
    assert build.council_parts(COUNCIL, (0, 1, 2, 3)).rstrip().endswith("כלל-גלובלי")
    assert build.council_parts("# מחוון\n## עמוד אחד\nטקסט\n", (0,)) is None             # no § headings: no parts
    assert build.council_parts(COUNCIL, (0, 9)) is None


def test_the_new_graders_count_is_an_anchor_in_step_4(monkeypatch, ready, fake_roles):
    build.check_step4()                                                 # the skill as it is: 4 works
    a = ready(6)
    real = skill.section

    def three(path, heading):
        text = real(path, heading)
        return text.replace("4 of the `fresh` submissions", "3 of the `fresh` submissions") if heading == "## Step 4" else text
    monkeypatch.setattr(skill, "section", three)
    with pytest.raises(skill.SkillChanged, match="Step 4"):
        build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert fake_roles.calls == [] and draft.read_state(a) is None


def test_the_heading_says_the_course_the_assignment_and_the_semester_in_hebrew(ready, fake_roles, fake_render):
    a = ready(6)
    info = a / "Assignment details.json"
    d = json.loads(info.read_text(encoding="utf-8"))
    d.pop("course_title", None)                                        # an assignment opened from the site has none: the course has it
    info.write_text(json.dumps({**d, "course": "Linear Algebra", "title": "הגשה 0 - קבוצות"}, ensure_ascii=False), encoding="utf-8")
    (a.parent / paths.COURSE_INFO).write_text(json.dumps({"title": "אלגברה לינארית להנדסה"}, ensure_ascii=False), encoding="utf-8")
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    r = json.loads((draft.draft_dir(a) / "rubric.json").read_text(encoding="utf-8"))
    assert r["course"] == "אלגברה לינארית להנדסה"                      # not "Linear Algebra", which the PDF turned round
    assert r["term"] == 'הגשה 0 - קבוצות · סמסטר א׳ תשפ"ז'


def test_the_schemas_take_what_the_format_and_the_validator_know():
    error = schemas.RUBRIC["properties"]["questions"]["items"]["properties"]["sections"]["items"]["properties"]["errors"]
    assert set(error["items"]["properties"]["type"]["enum"]) == set(skill.load("validate_rubric").TYPES)
    assert {"course", "code", "term", "date", "lecturer", "ta", "general_rules", "questions", "american"} <= \
        set(schemas.RUBRIC["properties"])
    section = schemas.RUBRIC["properties"]["questions"]["items"]["properties"]["sections"]["items"]["properties"]
    assert {"letter", "points", "count", "title", "answer", "solution", "note", "steps", "errors", "alt_methods"} <= set(section)
    assert set(schemas.MERGE["properties"]) == {"rubric", "findings", "methods", "questions"} and schemas.MERGE["properties"]["rubric"] is schemas.RUBRIC
    assert set(schemas.NEW_GRADER["properties"]) == {"guesses", "fixes"}
    assert set(schemas.NEW_GRADER["properties"]["guesses"]["items"]["properties"]) == {"number", "q", "letter", "text", "options"}
    assert schemas.TEXT["required"] == ["text"]


# ---------- materials ----------
def _without(a: Path, *what: str) -> Path:
    """The assignment without some of its materials: "solution", "sheet", "questions" (none in the details, so no points either)."""
    if "solution" in what:
        (a / PEDAGOGY / "Official solution.pdf").unlink()
    if "sheet" in what:
        (a / PEDAGOGY / "Exercise sheet 1.pdf").unlink()
    if "questions" in what:
        d = json.loads((a / paths.INFO).read_text(encoding="utf-8"))
        for key in ("questions", "rubric", "points_confirmed"):
            d.pop(key, None)
        (a / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return a


@pytest.mark.parametrize("solutions", [None, " \n\n"])           # an empty Solutions.md is no solution
def test_without_an_official_solution_role_0_solves_alone(ready, fake_roles, fake_render, solutions):
    a = _without(ready(6), "solution")
    if solutions is not None:
        (a / PEDAGOGY / "Solutions.md").write_text(solutions, encoding="utf-8")
    assert rule.materials(a)["solution"] is None and build.missing(build.materials(a)) == []
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    first = fake_roles.calls[0]
    assert first.role == "solutions" and first.input_names == ["sheet"] and build.SOLVE_ALONE in first.prompt
    assert build.NO_SHEET not in first.prompt and draft.read_state(a)["step"] == "samples"


def test_without_a_sheet_the_questions_come_from_the_works(ready, fake_roles, fake_render):
    a = _without(ready(6), "solution", "sheet")
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    first = fake_roles.calls[0]
    assert first.role == "solutions" and build.NO_SHEET in first.prompt and build.SOLVE_ALONE not in first.prompt
    assert set(first.input_names) == {p for n in _manifest()["sample"] for p in _manifest()["pages"][n]}
    assert all("sheet" not in c.input_names for c in fake_roles.calls) and "merge" in fake_roles.roles()


def test_an_assignment_with_no_questions_and_no_points_takes_them_from_the_table(ready, fake_roles, fake_render):
    a = _without(ready(6), "solution", "sheet", "questions")
    assert deliver.assignment_labels(a) == []
    out = build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    by = {c.role: c for c in fake_roles.calls}
    assert all("No points are written for this assignment" in by[r].prompt for r in ("solutions", "grader-1", "solver", "ta", "merge"))
    assert "100 in the whole assignment" in by["merge"].prompt and "the points, fixed" not in by["merge"].prompt
    assert "take all of them from Solutions.md" in by["merge"].prompt and "Solutions.md" in by["merge"].input_names
    r = draft.read_rubric(a)
    assert r["max_grade"] == 100 and build.PROPOSED in out["report"] and len(out["report"]) <= 10
    labels = [f"{label}א" for label in LABELS]
    assert edit.table_points(a, r) == {x: 0 for x in labels} and edit.check_table(a, r)[0] == []
    assert [i["section"]["letter"] for i in dilemmas.read(a)] == ["א"] * 3                     # its questions still find their place
    assert [(x["label"], x["points"]) for x in deliver.new_rows(a, r, None)] == [(x, 50) for x in labels]


def test_an_approval_writes_the_tables_questions_into_details_that_had_none(ready, fake_roles, fake_render):
    a = _without(ready(6), "solution", "questions")
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    edit.approve(a, by="מתן", confirm_points=True)
    assert deliver.assignment_labels(a) == [f"{label}א" for label in LABELS]
    assert edit.question_points(a) == {f"{label}א": 50 for label in LABELS}


def test_points_that_are_known_stay_and_only_the_others_are_proposed(ready, fake_roles, fake_render):
    a = ready(6)
    d = json.loads((a / paths.INFO).read_text(encoding="utf-8"))
    for q in d["rubric"]["questions"]:
        if q["label"] == LABELS[1]:
            q.pop("points")
    (a / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    prompt = next(c for c in fake_roles.calls if c.role == "merge").prompt
    assert f"never change them: {LABELS[0]}: 50\n" in prompt and f"No points are written for {LABELS[1]}," in prompt


def test_fewer_than_five_works_or_none(ready, fake_roles, fake_render):
    a = ready(3)
    assert build.works_for(a, 3) == 3 and build.works_for(a, 40) == build.WORKS == 5
    build.run(a, 3, Job("build", "k"), by="מתן", role=fake_roles)
    assert draft.read_state(a)["y"] == 3 and len(_manifest()["sample"]) == 3
    draft.discard(a)
    fake_roles.calls.clear()
    for p in (a / paths.TO_GRADE).glob("*.pdf"):
        p.unlink()
    out = build.run(a, 0, Job("build", "k"), by="מתן", role=fake_roles)
    roles = fake_roles.roles()
    assert sorted(roles) == ["grader-?", "lecturer", "merge", "solutions", "solver", "student", "ta"]      # no new grader: no work to give it
    assert "no submission was read" in next(c for c in fake_roles.calls if c.role == "merge").prompt
    assert draft.read_state(a)["step"] == "approve" and "בלי עבודות" in out["report"][0]
    assert "- נבנה בלי עבודות (מתן)" in (draft.draft_dir(a) / paths.RUBRIC_LOG).read_text(encoding="utf-8")


def test_nothing_at_all_to_build_from(ready, fake_roles):
    a = _without(ready(1), "solution", "sheet")
    (a / paths.TO_GRADE / "0001.pdf").unlink()
    assert build.missing(build.materials(a)) == [build.NOTHING]
    with pytest.raises(build.BuildFailed, match="אין ממה לבנות"):
        build.run(a, 0, Job("build", "k"), by="מתן", role=fake_roles)
    assert fake_roles.calls == [] and draft.read_state(a) is None      # no "building" draft to continue


def test_materials_are_the_one_rule_with_the_paths(assignment):
    m = build.materials(assignment)
    assert m["ready"] == rule.materials(assignment)
    assert m["sheet"] == [assignment / PEDAGOGY / "Exercise sheet 1.pdf"]
    assert m["solution"] == assignment / PEDAGOGY / "Official solution.pdf"
    assert m["council"] is None and m["methods"] is None and m["findings"] is None
    assert not m["ready"]["pointsConfirmed"] and build.missing(m) == []   # the fixture's points are not confirmed: advice, never a refusal
    (assignment / PEDAGOGY / "Rubric.md").write_text("# מחוון של מועצה\n", encoding="utf-8")
    (assignment / PEDAGOGY / "Solutions.md").write_text("# פתרונות\n", encoding="utf-8")
    m = build.materials(assignment)
    assert m["council"] == assignment / PEDAGOGY / "Rubric.md" and m["solutions_md"] == assignment / PEDAGOGY / "Solutions.md"


# ---------- a build ----------
def test_a_build_with_a_fake_claude(ready, fake_roles, fake_render):
    a = ready(6)
    before = _top_hash(a / PEDAGOGY)
    job = Job("build", "k")
    out = build.run(a, 5, job, by="מתן", role=fake_roles)
    d = draft.draft_dir(a)
    assert {"rubric.json", "Rubric.md", "Rubric.pdf", "Solutions.md", "findings.md", "Solution methods.md",
            paths.RUBRIC_LOG} <= _names(d)
    assert {"solver.md", "student.md", "lecturer.md", "ta.md", "grader-1.md", "new-grader.md"} == _names(d / "Agents")
    assert not list((a / PEDAGOGY).rglob("*.jpg"))                     # pages never in OneDrive
    assert _top_hash(a / PEDAGOGY) == before                           # grading still reads the old material
    assert not (draft.notes_dir(a) / paths.RUBRIC_LOCK).exists()       # the run's lock is gone
    state = draft.read_state(a)
    assert state["step"] == "samples" and dilemmas.read(a)
    assert state["kind"] == "built" and state["y"] == 5 and state["by"] == "מתן" and state["at"]
    assert state["rendered_from"] == draft.rubric_sha(a) and edit.rendered(a)
    assert out == {"report": state["report"]} and 3 <= len(state["report"]) <= 10
    assert draft.read_rubric(a)["questions"][0]["n"] == LABELS[0]
    assert draft.read_rubric(a)["date"] == "01/11/2026"
    assert "- נבנה מ-5 עבודות (מתן)" in (d / paths.RUBRIC_LOG).read_text(encoding="utf-8")
    roles = fake_roles.roles()
    # role 0 first and alone (no Solutions.md in פדגוגי), on the sheet and the solution pages
    assert roles[0] == "solutions" and fake_roles.calls[0].input_names == ["sheet", "solution"]
    assert sorted(roles[1:6]) == ["grader-1", "lecturer", "solver", "student", "ta"] and roles[6:] == ["merge", "new-grader"]
    graders = [c for c in fake_roles.calls if c.role.startswith("grader")]
    assert all(c.model == build.SONNET and c.effort == "medium" and c.tools == "Read" for c in graders)
    assert all(set(c.input_names) <= {"Solutions.md", *_group_pages(c)} for c in graders)
    assert set().union(*(_group_pages(c) for c in graders)) == {p for n in _manifest()["sample"] for p in _manifest()["pages"][n]}
    by = {c.role: c for c in fake_roles.calls}
    assert by["solver"].model == grade.default_model() and by["merge"].model == grade.default_model()
    assert set(by["solver"].input_names) == {"sheet", "Solutions.md"}       # no Solution methods.md in פדגוגי
    assert set(by["student"].input_names) == {"sheet", "Solutions.md"}
    assert set(by["lecturer"].input_names) == {"sheet", "Solutions.md"}     # no council Rubric.md
    assert set(by["ta"].input_names) == {"Solutions.md"}
    assert set(by["merge"].input_names) == {"solver.md", "student.md", "lecturer.md", "ta.md", "grader-1.md"}
    ng = by["new-grader"]
    fresh = _manifest()["fresh"]
    assert ng.model == build.SONNET and ng.input_names[0] == "rubric.json"
    assert set(ng.input_names[1:]) == {p for n in fresh for p in _manifest()["pages"][n]}
    assert all("system.txt" not in c.input_names for c in fake_roles.calls)
    assert "קבוצות 11: 50, קבוצות 12: 50" in by["solver"].prompt                       # the points line
    # the new grader's two guesses on one section are one section's dilemmas, each seen twice; its fix is one more
    items = dilemmas.read(a)
    guesses = [i for i in items if i.get("work")]
    assert [i["section"] for i in guesses] == [{"q": LABELS[0], "letter": "א"}] * 2 and {i["seen"] for i in guesses} == {2}
    assert {i["source"] for i in items} == {"new-grader"} and len(items) == 3
    [fix] = [i for i in items if i not in guesses]
    assert fix["section"] == {"q": LABELS[1], "letter": "א"} and len(fix["options"]) == 2 and "work" not in fix
    assert all(len(i["options"]) == 2 and i["work"] in fresh for i in guesses) and "`options`" in ng.prompt      # each comes with decisions to choose from
    # the local work folder has what the skill's own run would have
    w = work.folder(MOODLE_ID)
    assert pymupdf.Pixmap(str(w / "inputs" / "sheet" / "page-01.jpg")).n == 1
    assert (w / "agents" / "errors-summary.md").is_file() and (w / "rubric.json").is_file()


def test_what_the_team_wrote_about_the_assignment_reaches_every_role(ready, fake_roles, fake_render):
    words = "דרך נכונה מספיקה, ועל סימון לא מורידים."
    a = ready(6)
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert not [c.role for c in fake_roles.calls if team_words.HEAD in c.prompt]
    fake_roles.calls.clear()
    draft.discard(a)
    _details(a, guidance={"text": words, "level": "", "by": "מתן", "at": "2026-12-30T23:00:00"})
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    # every role but the one that only writes down the official solution
    assert {c.role for c in fake_roles.calls if words in c.prompt} == {c.role for c in fake_roles.calls} - {"solutions"}
    assert all(c.prompt.count(words) == 1 for c in fake_roles.calls if c.role != "solutions")


def test_without_xelatex_the_draft_is_saved_not_rendered(ready, fake_roles):
    a = ready(6)
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)        # MiKTeX is hidden: pdf.render says "missing"
    d = draft.draft_dir(a)
    state = draft.read_state(a)
    assert (d / "rubric.json").is_file() and not (d / "Rubric.pdf").exists() and not (d / "Rubric.md").exists()
    assert state["rendered_from"] is None and not edit.rendered(a)
    assert any("PDF" in line for line in state["report"])
    assert fake_roles.roles().count("merge") == 1                       # a missing TeX is not the chair's fault


def test_a_build_resumes_after_the_quota_ran_out(ready, fake_roles, fake_render, sampled):
    a = ready(14)                                                       # Y = 12: two graders, two fresh works
    fake_roles.fail["grader-2"] = RoleFailed("נגמרה המכסה של Claude", limit=True)
    job = Job("build", "k")
    claude_jobs.start(job, lambda j: build.run(a, 12, j, by="מתן", role=fake_roles)).join(10)
    assert job.limit and job.error and not job.running
    assert draft.read_state(a)["step"] == "building" and len(sampled) == 1
    first = fake_roles.roles()
    assert "grader-2" in first and "merge" not in first
    done = set(first) - {"grader-2"}
    agents = work.folder(MOODLE_ID) / "agents"
    assert all((agents / f"{r}.md").is_file() for r in done - {"solutions"})
    del fake_roles.fail["grader-2"]
    fake_roles.calls.clear()
    job = Job("build", "k")
    claude_jobs.start(job, lambda j: build.run(a, 12, j, by="מתן", role=fake_roles)).join(10)
    assert job.error == "" and job.result["report"]
    second = fake_roles.roles()
    assert "grader-2" in second
    assert not done & set(second)                                       # what finished is never asked again
    assert set(first) | set(second) == {"solutions", "solver", "student", "lecturer", "ta", "grader-1", "grader-2",
                                        "merge", "new-grader"}
    assert len(sampled) == 1                                            # the sample is reused, not drawn again
    assert draft.read_state(a)["step"] == "samples" and draft.read_state(a)["y"] == 12


def test_a_fix_on_a_section_with_a_guess_is_not_asked_again(ready, fake_roles, fake_render):
    fake_roles.guesses = [{"number": "0001", "q": LABELS[0], "letter": "א", "text": "בלי נימוק: כמה מורידים?", "options": ["מורידים 2", " ", "מורידים 2"]}]
    fake_roles.fixes = [{"q": LABELS[0], "letter": "א", "text": "להוסיף שורה: בלי נימוק", "options": []},
                        {"q": LABELS[1], "letter": "ת", "text": "להבהיר את שאלה 12", "options": ["כך", "אחרת", "שלישית", "רביעית"]},
                        "תיקון מתשובה ישנה"]
    a = ready(8)
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    one, two, three = dilemmas.read(a)
    assert one["text"] == "בלי נימוק: כמה מורידים?" and one["options"] == []         # one decision, twice, is not a choice
    assert (two["q"], two["section"], two["options"]) == (LABELS[1], None, ["כך", "אחרת", "שלישית"])      # no such section
    assert (three["q"], three["text"], three["options"]) == ("", "תיקון מתשובה ישנה", [])
    report = (work.folder(MOODLE_ID) / "agents" / "new-grader.md").read_text(encoding="utf-8")
    assert f"- {LABELS[0]} א: להוסיף שורה: בלי נימוק" in report                      # what is not asked again is still in the report


def test_what_the_chair_leaves_open_reaches_the_person(ready, fake_roles, fake_render, monkeypatch):
    # until 2026-12-25 the open questions stayed in findings.md, which nobody who works from the site opens
    fake_roles.questions = [
        {"q": LABELS[0], "letter": "א", "text": "טעות חישוב: המחוון מוריד 1. להשאיר?", "options": ["טעות חישוב: מורידים 1", "טעות חישוב: הערה בלבד"]},
        {"q": "", "letter": "", "text": "אי-קוליניאריות: אותו מחיר בכל השאלות?", "options": ["כן, בכל אחת"]},
        "שאלה בלי תשובות מוכנות", {"q": LABELS[1], "letter": "א", "text": "  "}, 7]
    fake_roles.guesses, fake_roles.fixes = [], []
    a = ready(8)
    out = build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    one, two, three = dilemmas.read(a)
    assert {i["source"] for i in (one, two, three)} == {"chair"} and draft.read_state(a)["step"] == "samples" and out["report"]
    assert one["section"] == {"q": LABELS[0], "letter": "א"} and len(one["options"]) == 2 and one["seen"] == 0 and "work" not in one
    assert any("הוועדה השאירה 3 שאלות פתוחות" in l for l in out["report"])
    assert (two["q"], two["section"], two["options"]) == ("", None, []) and three["text"] == "שאלה בלי תשובות מוכנות"
    prompt = next(c for c in fake_roles.calls if c.role == "merge").prompt
    assert "Return four fields" in prompt and "- questions:" in prompt and prompt.count("`options`") == 1
    # the same questions of a resumed build are not asked twice, and never more than CHAIR_MAX of them
    run = build._Run(a_dir=a, w=work.folder(MOODLE_ID), moodle_id=MOODLE_ID, y=5, by="", job=Job("build", "k"), role=fake_roles, lock=None, m={}, details={})
    run._chair_questions(fake_roles.rubric)
    assert len(dilemmas.read(a)) == 3
    run._take({"rubric": fake_roles.rubric, "questions": [{"text": f"שאלה {i}"} for i in range(20)]})
    assert len(json.loads((run.agents / build.CHAIR_QUESTIONS).read_text(encoding="utf-8"))) == build.CHAIR_MAX


def test_a_question_with_no_sections_does_not_send_the_chair_back(ready, fake_roles, fake_render):
    whole = copy.deepcopy(fake_roles.rubric)                              # as a real chair answered on 2026-12-25
    whole["questions"][1]["sections"][0]["letter"] = ""
    fake_roles.merges = [whole]
    a = ready(8)
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert fake_roles.roles().count("merge") == 1
    assert draft.read_rubric(a)["questions"][1]["sections"][0]["letter"] == "א"


def test_a_resume_with_another_y_is_refused(ready, fake_roles, fake_render, sampled):
    a = ready(8)
    job = Job("build", "k")
    fake_roles.hook = lambda c: job.stop.set() if c.role == "solutions" else None
    with pytest.raises(build.BuildFailed, match="נעצרה"):
        build.run(a, 5, job, by="מתן", role=fake_roles)
    with pytest.raises(ValueError, match="5"):
        build.run(a, 6, Job("build", "k"), by="מתן", role=fake_roles)
    assert len(sampled) == 1 and len(_manifest()["sample"]) == 5
    work.delete_pages(MOODLE_ID)                                        # no sample left to compare with: State.json says 5
    with pytest.raises(ValueError, match="5"):
        build.run(a, 6, Job("build", "k"), by="מתן", role=fake_roles)
    assert len(sampled) == 1 and fake_roles.roles() == ["solutions"]


def _stopped_at_grader_1(a, fake_roles, monkeypatch) -> None:
    """A build of 5 of `a`'s works stopped right after grader-1, one role at a time: solutions and grader-1 are done."""
    monkeypatch.setattr(build, "PARALLEL", 1)
    job = Job("build", "k")
    fake_roles.hook = lambda c: job.stop.set() if c.role == "grader-1" else None
    with pytest.raises(build.BuildFailed, match="נעצרה"):
        build.run(a, 5, job, by="מתן", role=fake_roles)
    assert fake_roles.roles() == ["solutions", "grader-1"]
    fake_roles.calls.clear()
    fake_roles.hook = None


def test_a_swept_sample_drawn_again_the_same_keeps_the_reports(ready, fake_roles, fake_render, sampled, monkeypatch):
    a = ready(6)
    _stopped_at_grader_1(a, fake_roles, monkeypatch)
    first = _manifest()["sample"]
    work.delete_pages(MOODLE_ID)                                        # work.sweep after 14 idle days: pages and manifest
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert len(sampled) == 2 and _manifest()["sample"] == first        # the same works came out again
    assert "grader-1" not in fake_roles.roles() and "solutions" not in fake_roles.roles()
    assert draft.read_state(a)["step"] == "samples"


def test_a_resume_that_draws_other_works_reads_them_again(ready, fake_roles, fake_render, sampled, monkeypatch):
    a = ready(6)
    _stopped_at_grader_1(a, fake_roles, monkeypatch)
    first = _manifest()["sample"]
    work.delete_pages(MOODLE_ID)
    folder = a / paths.TO_GRADE                                         # a night pull: one work gone, a new one came
    (folder / f"{first[0]}.pdf").unlink()
    _inked(folder / "0007.pdf", 2)
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert len(sampled) == 2 and _manifest()["sample"] != first
    roles = fake_roles.roles()
    assert {"grader-1", "solver", "student", "lecturer", "ta", "merge"} <= set(roles)   # reports of other works: gone
    assert "solutions" not in roles                                     # Solutions.md does not depend on the sample
    m = json.loads((work.folder(MOODLE_ID) / "build.json").read_text(encoding="utf-8"))
    assert m["sample"] == _manifest()["sample"] and m["fresh"] == _manifest()["fresh"]


def test_a_work_folder_of_another_build_is_not_reused(ready, fake_roles, fake_render, sampled, monkeypatch):
    a = ready(6)
    _stopped_at_grader_1(a, fake_roles, monkeypatch)
    mark = work.folder(MOODLE_ID) / "build.json"                        # as another computer's older build left it
    mark.write_text(json.dumps({**json.loads(mark.read_text(encoding="utf-8")), "opened_at": "2026-01-01T09:00:00"}),
                    encoding="utf-8")
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert fake_roles.roles()[:2] == ["solutions", "grader-1"] and len(sampled) == 2   # everything read again
    assert json.loads(mark.read_text(encoding="utf-8"))["opened_at"] == draft.read_state(a)["opened_at"]


def _council(a, text: str) -> None:
    (a / PEDAGOGY / "Rubric.md").write_text(text, encoding="utf-8")
    (a / PEDAGOGY / "Solutions.md").write_text("# פתרונות\n- קבוצות 11 א: $A \\cap B$\n", encoding="utf-8")
    (a / PEDAGOGY / "Solution methods.md").write_text("# דרכים\n- לפי ההגדרה\n", encoding="utf-8")
    draft.notes_dir(a).mkdir(parents=True, exist_ok=True)
    (draft.notes_dir(a) / "findings.md").write_text("# ממצאים קודמים\n", encoding="utf-8")


def _given(call, name: str) -> str:
    return next(p for p in call.inputs if p.name == name).read_text(encoding="utf-8")


def test_the_lecturer_and_the_ta_get_their_parts_of_the_council_rubric(ready, fake_roles, fake_render):
    a = ready(6)
    _council(a, COUNCIL)
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    by = {c.role: c for c in fake_roles.calls}
    assert "solutions" not in by                                        # Solutions.md came from פדגוגי
    assert set(by["solver"].input_names) == {"sheet", "Solutions.md", "Solution methods.md"}
    assert set(by["student"].input_names) == {"sheet", "Solutions.md"}
    assert set(by["lecturer"].input_names) == {"sheet", "Solutions.md", "Rubric.md"}
    assert set(by["ta"].input_names) == {"Solutions.md", "Solution methods.md", "Rubric.md", "findings.md"}
    assert set(by["merge"].input_names) == {"solver.md", "student.md", "lecturer.md", "ta.md", "grader-1.md", "Rubric.md"}
    assert all("Rubric.md" not in by[r].input_names for r in ("solver", "student", "grader-1", "new-grader"))
    lecturer = _given(by["lecturer"], "Rubric.md")
    assert all(x in lecturer for x in ("טבלת-נקודות", "עיקרון-אחד", "צעד-בדיקה", "כלל-גלובלי"))
    assert "טבלת-סעיף" not in lecturer and "בודק-אנושי" not in lecturer                 # §0–§3
    ta = _given(by["ta"], "Rubric.md")
    assert all(x in ta for x in ("טבלת-נקודות", "כלל-גלובלי", "טבלת-סעיף"))
    assert "עיקרון-אחד" not in ta and "צעד-בדיקה" not in ta and "בודק-אנושי" not in ta  # §0, §3, §4
    assert _given(by["merge"], "Rubric.md") == ta
    assert build.COUNCIL_WHOLE not in draft.read_state(a)["report"]


def test_a_council_rubric_without_its_headings_goes_whole_and_the_report_says_so(ready, fake_roles, fake_render):
    a = ready(6)
    whole = "# מחוון של מועצה\n## עמוד אחד לבודק\n| קבוצות 11 | 50 |\n| קבוצות 12 | 50 |\n## טבלאות\nטבלת-סעיף\n"
    _council(a, whole)
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    by = {c.role: c for c in fake_roles.calls}
    assert _given(by["lecturer"], "Rubric.md") == whole == _given(by["ta"], "Rubric.md")
    assert build.COUNCIL_WHOLE in draft.read_state(a)["report"] and len(draft.read_state(a)["report"]) <= 10


def test_the_merge_is_retried_with_the_validators_line(ready, fake_roles, fake_render, rubric_json):
    a = ready(6)
    bad = _bad(rubric_json)
    line = next(p for p in pdf.problems(bad) if "מחמיר שווה לרגיל" in p)
    fake_roles.merges = [bad]
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    merges = [c for c in fake_roles.calls if c.role == "merge"]
    assert len(merges) == 2 and line not in merges[0].prompt and line in merges[1].prompt
    assert draft.read_rubric(a)["questions"][0]["sections"][0]["errors"][0]["strict"] == "6"   # the fixed one was kept


def test_three_bad_merges_stop_the_build_with_the_validators_line(ready, fake_roles, fake_render, rubric_json):
    a = ready(6)
    bad = _bad(rubric_json)
    line = next(p for p in pdf.problems(bad) if "מחמיר שווה לרגיל" in p)
    fake_roles.rubric = bad
    with pytest.raises(build.BuildFailed) as e:
        build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert line in str(e.value)
    assert fake_roles.roles().count("merge") == 1 + build.MERGE_RETRIES == 3
    assert "new-grader" not in fake_roles.roles() and fake_render.calls == []    # nothing is rendered from a bad rubric
    assert draft.read_state(a)["step"] == "building" and draft.read_rubric(a) is None


def test_a_tex_error_goes_back_to_the_chair(ready, fake_roles, fake_render):
    a = ready(6)
    fake_render.fail = pdf.RenderFailed("tex", "! Undefined control sequence \\foo")
    merges = []

    def hook(c):
        if c.role == "merge":
            merges.append(c)
            if len(merges) == 2:
                fake_render.fail = None
    fake_roles.hook = hook
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert len(merges) == 2 and "Undefined control sequence" in merges[1].prompt
    assert edit.rendered(a)


def test_a_question_that_matches_no_label_goes_back_to_the_chair(ready, fake_roles, fake_render, rubric_json):
    a = ready(6)
    wrong = copy.deepcopy(rubric_json)
    wrong["questions"][1]["n"] = "קבוצות 13"
    fake_roles.merges = [wrong]
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    merges = [c for c in fake_roles.calls if c.role == "merge"]
    assert len(merges) == 2 and "קבוצות 13" in merges[1].prompt
    assert [q["n"] for q in draft.read_rubric(a)["questions"]] == list(LABELS)


def test_a_name_from_a_page_never_reaches_the_draft(ready, fake_roles, fake_render, rubric_json):
    a = ready(8)                                                        # Y = 5 and 3 fresh: all 8 are read
    _write_key(a, [f"{i:04d}" for i in range(1, 9)])
    assert grade.student_names(a)["0001"][0] == "Dana Levi"
    leak = f"0001 (Dana Levi, ת\"ז {ID_NUMBER}, {EMAIL})"
    fake_roles.texts["grader-1"] = f"# grader-1\n- {leak}: מחסיר איבר משותף\n"
    fake_roles.texts["solutions"] = f"# פתרון\nכתב Levi Dana בראש הדף\n"
    named = copy.deepcopy(rubric_json)
    named["questions"][0]["sections"][0]["note"] = f"כמו אצל Dana Levi ({EMAIL})"
    fake_roles.merges = [named]
    fake_roles.findings = f"# ממצאים\n- {leak}\n"
    fake_roles.methods = f"# דרכי פתרון\n- כמו Dana Levi\n"
    fake_roles.guesses = [{"number": "0001", "q": LABELS[0], "letter": "א", "text": f"Dana Levi כתבה {ID_NUMBER}"}]
    fake_roles.fixes = [{"q": "", "letter": "", "text": f"לשאול את {EMAIL}", "options": [f"כמו {EMAIL}", "Dana Levi"]}]
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    d = draft.draft_dir(a)
    grader = (d / "Agents" / "grader-1.md").read_text(encoding="utf-8")
    assert "0001" in grader and "מחסיר איבר משותף" in grader            # the report is there, without the person
    written = [p for p in [*d.rglob("*"), draft.notes_dir(a) / paths.DILEMMAS, *work.folder(MOODLE_ID).rglob("*")]
               if p.is_file() and p.suffix in (".md", ".json")]
    assert len(written) > 10
    for p in written:
        text = p.read_text(encoding="utf-8-sig")
        for secret in ("Dana", "Levi", ID_NUMBER, EMAIL):
            assert secret not in text, f"{secret} in {p}"


def test_no_new_grader_when_no_fresh_works(ready, fake_roles, fake_render):
    a = ready(6)
    build.run(a, 6, Job("build", "k"), by="מתן", role=fake_roles)        # Y = every work: none is left unseen
    assert _manifest()["fresh"] == []
    assert "new-grader" not in fake_roles.roles() and fake_roles.roles()[-1] == "merge"
    state = draft.read_state(a)
    assert any("הבודק החדש לא רץ" in line for line in state["report"])
    assert state["step"] == "samples" and dilemmas.read(a) == []       # no dilemma: on to the 5 sample works, never past them
    assert not (draft.draft_dir(a) / "Agents" / "new-grader.md").exists()


def test_stop_between_roles(ready, fake_roles, fake_render, monkeypatch):
    monkeypatch.setattr(build, "PARALLEL", 1)                           # one role at a time: "between" is exact
    a = ready(6)
    job = Job("build", "k")
    fake_roles.hook = lambda c: job.stop.set() if c.role == "grader-1" else None
    with pytest.raises(build.BuildFailed, match="נעצרה"):
        build.run(a, 5, job, by="מתן", role=fake_roles)
    assert fake_roles.roles() == ["solutions", "grader-1"]              # no role after the stop
    agents = work.folder(MOODLE_ID) / "agents"
    assert "0002" in (agents / "grader-1.md").read_text(encoding="utf-8")   # the role that was running is kept
    assert draft.read_state(a)["step"] == "building" and not (draft.notes_dir(a) / paths.RUBRIC_LOCK).exists()
    fake_roles.calls.clear()
    fake_roles.hook = None
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert "grader-1" not in fake_roles.roles() and "solutions" not in fake_roles.roles()
    assert draft.read_state(a)["step"] == "samples"


def test_a_stop_before_the_start_runs_no_role(ready, fake_roles, fake_render):
    a = ready(6)
    job = Job("build", "k")
    job.stop.set()
    with pytest.raises(build.BuildFailed, match="נעצרה"):
        build.run(a, 5, job, by="מתן", role=fake_roles)
    assert fake_roles.calls == []


def test_a_draft_that_is_not_a_build_is_never_built_over(assignment, built_draft, fake_roles, tree_hash):
    _details(assignment, points_confirmed={"by": "מתן", "at": "2026-12-20T10:00:00"})
    before = tree_hash(draft.draft_dir(assignment))
    with pytest.raises(build.BuildFailed, match="טיוטה"):
        build.run(assignment, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert tree_hash(draft.draft_dir(assignment)) == before and fake_roles.calls == []


def test_a_fresh_build_starts_from_an_empty_work_folder(ready, fake_roles, fake_render):
    a = ready(6)
    agents = work.folder(MOODLE_ID) / "agents"
    agents.mkdir(parents=True)
    (agents / "solver.md").write_text("דוח ישן של ריצה אחרת", encoding="utf-8")   # left by an earlier run
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert "solver" in fake_roles.roles()
    assert "ישן" not in (draft.draft_dir(a) / "Agents" / "solver.md").read_text(encoding="utf-8")


def test_another_holder_stops_the_build_before_anything(ready, fake_roles):
    a = ready(6)
    draft.notes_dir(a).mkdir(parents=True, exist_ok=True)
    (draft.notes_dir(a) / paths.RUBRIC_LOCK).write_text("dana (OTHER-PC) pid=1", encoding="utf-8")
    with pytest.raises(draft.Busy):
        build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    assert fake_roles.calls == [] and draft.read_state(a) is None


@pytest.mark.parametrize("y", [0, -1, 7, True, "5"])
def test_y_is_a_count_of_the_works_there(ready, fake_roles, y):
    a = ready(6)
    with pytest.raises(ValueError):
        build.run(a, y, Job("build", "k"), by="מתן", role=fake_roles)
    assert fake_roles.calls == []


# ---------- the report ----------
def test_the_report_is_at_most_ten_hebrew_lines(ready, fake_roles, fake_render):
    a = ready(6)
    fake_roles.findings = ("# ממצאים\n| טעות | כמה |\n|---|---|\n| מחסיר איבר משותף | 3/5 |\n- איחוד במקום חיתוך: 2 מתוך 5\n"
                           "- ⚠ הממוצע לא תואם את Rubric.md בקבוצות 12\n")
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    lines = build.report(work.folder(MOODLE_ID), draft.read_rubric(a))
    assert lines == draft.read_state(a)["report"] and len(lines) <= 10
    text = "\n".join(lines)
    assert "100 נקודות" in text and "5 עבודות" in text
    assert "כותב איחוד במקום חיתוך" in text                              # the heaviest deduction (20)
    assert "3/5" in text and "הבודק החדש" in text
    assert "⚠" not in text                                               # no council's Rubric.md: nothing to differ from
    atomic.write_atomic(work.folder(MOODLE_ID) / "inputs" / build.COUNCIL, "# מחוון\n")
    assert any("⚠" in l for l in build.report(work.folder(MOODLE_ID), draft.read_rubric(a)))


def test_the_report_says_the_question_and_the_most_common_mistakes_first():
    findings = ["# ממצאים", "## סיכום", "- 9 עבודות נקראו", "## שאלה 8 (15)", "- (ב) שכח את הסימן: **2/9**", "| (א) בלי נימוק | **5/9** |",
                "|---|---|", "- ⚠ 7/9 לא תואם", "- בלי מספר", "## שאלה 11", "- (ג) טעות חישוב: 3 מתוך 9", "- היחס $4/2$, ב-12/11/2026"]
    assert build._most_common(findings, 9) == ["שאלה 8 (א) בלי נימוק — 5/9", "שאלה 11 (ג) טעות חישוב: 3 מתוך 9", "שאלה 8 (ב) שכח את הסימן: 2/9",
                                            "9 עבודות נקראו", "שאלה 11 היחס $4/2$, ב-12/11/2026"]
    assert build._most_common([], 9) == [] and build._most_common(["- 0/0 כלום"], 0) == ["0/0 כלום"]


def test_a_built_draft_records_the_hashes_of_its_rendered_files(ready, fake_roles, fake_render):
    # Ruling F2-render-hash: another computer approves only the Rubric.md / Rubric.pdf this build wrote
    a = ready(6)
    build.run(a, 5, Job("build", "k"), by="מתן", role=fake_roles)
    d, state = draft.draft_dir(a), draft.read_state(a)
    assert state["rendered_md"] == hashlib.sha256((d / "Rubric.md").read_bytes()).hexdigest()
    assert state["rendered_pdf"] == hashlib.sha256((d / "Rubric.pdf").read_bytes()).hexdigest()
    (d / "Rubric.md").write_text((d / "Rubric.md").read_text(encoding="utf-8") + "\nשורה ישנה\n", encoding="utf-8")
    assert edit.rendered(a) is False and edit.syncing(a) is True
