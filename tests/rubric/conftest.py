"""Fixtures of the rubric part's tests: a made-up assignment, the work folder, a valid rubric.json. Nothing above grading."""
import json
import os
from pathlib import Path

import pymupdf
import pytest

PEDAGOGY = "פדגוגי"
LABELS = ("קבוצות 11", "קבוצות 12")


def _pdf(path: Path, pages: int = 1, text: str = "x") -> None:
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 72), f"{text} {i}")
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    doc.close()


@pytest.fixture
def assignment(tmp_path, monkeypatch):
    """`2026-2027/A/Linear Algebra/Assignment 0` with 6 one-page submissions, the sheet and the official solution."""
    data = tmp_path / "data"
    monkeypatch.setenv("ASSIGNMENT_DATA", str(data))
    a = data / "2026-2027" / "A" / "Linear Algebra" / "Assignment 0"
    (a / "1 - Submissions to grade").mkdir(parents=True)
    (a / "Assignment details.json").write_text(json.dumps({
        "id": "99000001", "questions": [{"sheet": "קבוצות", "numbers": [11, 12]}], "max_grade": 100,
        "rubric": {"questions": [{"label": LABELS[0], "points": 50}, {"label": LABELS[1], "points": 50}]}},
        ensure_ascii=False), encoding="utf-8")
    for n in range(1, 7):
        _pdf(a / "1 - Submissions to grade" / f"{n:04d}.pdf", 1, f"work {n}")
    _pdf(a / PEDAGOGY / "Exercise sheet 1.pdf", 2, "sheet")
    _pdf(a / PEDAGOGY / "Official solution.pdf", 2, "solution")
    return a


@pytest.fixture
def course_dir(assignment) -> Path:
    """The course folder of `assignment` (`2026-2027/A/Linear Algebra`): where the course settings and the learned-rule
    proposals live, and where a second assignment of the course can be made (`Assignment 1`)."""
    return assignment.parent


@pytest.fixture
def work_root() -> Path:
    """The local work folder of this test (tests/conftest.py points RUBRIC_WORK at a temp folder for every test)."""
    root = Path(os.environ["RUBRIC_WORK"])
    root.mkdir(parents=True, exist_ok=True)
    return root


def _section(label: str) -> dict:
    return {"letter": "א", "points": 50, "title": "חיתוך קבוצות", "answer": "$A \\cap B = \\{1\\}$",
            "steps": [{"desc": "מוצא את האיברים המשותפים", "points": 30}, {"desc": "כותב את התשובה בסימון נכון", "points": 20}],
            "errors": [{"desc": "מחסיר איבר משותף", "type": "חישוב", "regular": "5", "strict": "6"},
                       {"desc": "כותב איחוד במקום חיתוך", "type": "הבנה", "regular": "20", "strict": "21"}]}


@pytest.fixture
def rubric_json() -> dict:
    """A made-up rubric.json for the two labels of `assignment`, one section a question, 50 points each; strict = regular + 1."""
    return {"course": "אלגברה לינארית", "max_grade": 100,
            "questions": [{"n": label, "points": 50, "sections": [_section(label)]} for label in LABELS]}


@pytest.fixture
def tree_hash():
    """A function: the hash of every file under a folder (relative path and bytes). Equal before and after = nothing written."""
    import hashlib

    def run(folder: Path) -> str:
        h = hashlib.sha256()
        for p in sorted(Path(folder).rglob("*")):
            if p.is_file():
                h.update(p.relative_to(folder).as_posix().encode("utf-8") + b"\0" + p.read_bytes() + b"\0")
        return h.hexdigest()
    return run


def _md_for(points: dict, title: str = "מחוון הטיוטה") -> str:
    """A Rubric.md as render_md.py writes it: `rubric.json` in its first lines, then the points table (first cell = the label)."""
    rows = "\n".join(f"| {label} | {p} | א {p} |" for label, p in points.items())
    return (f"# {title}\n\n> הקובץ הזה נוצר מ-`rubric.json` על ידי הסקיל rubric-builder.\n\n## חלוקת הנקודות\n\n"
            f"| שאלה | נק' | סעיפים |\n|---|---|---|\n{rows}\n| **סה\"כ** | **{sum(points.values())}** | |\n")


@pytest.fixture
def make_draft(tmp_path, rubric_json):
    """A factory of draft folders (the draft's own file names): `make_draft((45, 55))` has a rubric.json with those question
    points and a Rubric.md whose table says the same; `table=` makes the Rubric.md say something else."""
    import copy
    import json as _json

    def make(points=(50, 50), table=None, name="draft") -> Path:
        d = tmp_path / name
        r = copy.deepcopy(rubric_json)
        for q, p in zip(r["questions"], points):
            q["points"] = p
            q["sections"][0]["points"] = p
        (d / "Agents").mkdir(parents=True, exist_ok=True)
        (d / "rubric.json").write_text(_json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        (d / "Rubric.md").write_text(_md_for(dict(zip(LABELS, table or points))), encoding="utf-8")
        _pdf(d / "Rubric.pdf", 1, "rubric")
        (d / "Solutions.md").write_text("# פתרונות הטיוטה\n", encoding="utf-8")
        (d / "Solution methods.md").write_text("# דרכי פתרון של הטיוטה\n", encoding="utf-8")
        (d / "findings.md").write_text("# ממצאים\n", encoding="utf-8")
        (d / "Rubric PDF changelog.md").write_text("סבב 1: נבנה\n", encoding="utf-8")
        (d / "Agents" / "solver.md").write_text("דוח הפותר\n", encoding="utf-8")
        return d
    return make


@pytest.fixture
def draft_files(make_draft) -> Path:
    """A draft folder whose points are the assignment's (50 and 50)."""
    return make_draft()


@pytest.fixture
def draft_files_45_55(make_draft, assignment) -> Path:
    """A draft that moves the points to 45 and 55, and three works already graded on the old points."""
    from moodle import grades
    grades.write_file(assignment / "Grades.csv", {f"{n:04d}": {"grade": "80", "feedback": "x"} for n in (1, 2, 3)})
    return make_draft((45, 55))


@pytest.fixture
def md_for():
    """A function: the text of a Rubric.md that says `rubric.json` in its head and has a points table for the given labels."""
    return _md_for


@pytest.fixture
def fake_render(monkeypatch):
    """`pdf.render` that does what make_pdf does, with no TeX: Rubric.md from the skill's own render_md.py and a one-page
    placeholder Rubric.pdf in `out`. `fake_render.calls` lists the rubrics it was given; `fake_render.fail = RenderFailed(...)`
    makes the next renders fail and write nothing (as the real one does)."""
    from rubric import pdf, skill

    class Fake:
        calls: list = []
        fail = None

        def __call__(self, r, out):
            self.calls.append(json.loads(json.dumps(r)))
            if self.fail is not None:
                raise self.fail
            out = Path(out)
            out.mkdir(parents=True, exist_ok=True)
            (out / "Rubric.md").write_text(skill.load("render_md").render(r), encoding="utf-8")
            _pdf(out / "Rubric.pdf", 1, "rubric")
            return out / "Rubric.md", out / "Rubric.pdf"
    fake = Fake()
    fake.calls = []
    monkeypatch.setattr(pdf, "render", fake)
    return fake


@pytest.fixture
def fake_roles(rubric_json):
    """A fake `claude_jobs.run_role` (tests/rubric/fake_roles.py): answers by role and schema, the chair with `rubric_json`,
    and records every call. Never runs Claude Code."""
    from tests.rubric.fake_roles import FakeRoles
    return FakeRoles(rubric_json)


@pytest.fixture
def fake_ask():
    """A fake grading Claude (tests/fakes.py FakeGrader, the `ask` of grading/grade.py) for the two questions of `assignment`:
    answers like tests/new_ui/fake_folder.fake_answer and records every request. Never runs Claude Code."""
    from tests.fakes import FakeGrader
    return FakeGrader(LABELS)


@pytest.fixture
def built_draft(assignment, rubric_json, fake_render) -> Path:
    """A draft of `rubric_json` (kind "built", step "approve"), rendered from it: rubric.json, Rubric.md, Rubric.pdf and a
    changelog in `Working notes/Draft/`. Returns the draft's folder."""
    from rubric import draft
    sha = draft.save_rubric(assignment, rubric_json)
    fake_render(rubric_json, draft.draft_dir(assignment))
    (draft.draft_dir(assignment) / "Rubric PDF changelog.md").write_text("- סבב 1: נבנה\n", encoding="utf-8")
    draft.write_state(assignment, kind="built", step="approve", by="מתן", opened_at="2026-12-23T09:00:00", rendered_from=sha)
    return draft.draft_dir(assignment)
