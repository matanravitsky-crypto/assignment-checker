"""The one rule of "the materials are ready for a rubric": the start screen shows it and the build engine (Task 8) refuses by it."""
import json

from moodle import paths
from rubric import deliver, materials
from tests.rubric.conftest import LABELS, _pdf

PEDAGOGY = "פדגוגי"


def details(a, **extra):
    p = a / paths.INFO
    d = json.loads(p.read_text(encoding="utf-8"))
    d.update(extra)
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def test_a_complete_assignment_has_everything_but_the_confirmation(assignment):
    m = materials.materials(assignment)
    assert m["sheet"] == ["Exercise sheet 1.pdf"] and m["solution"] == "Official solution.pdf" and m["key"] is False
    assert m["points"] is True and m["pointsBy"] == {LABELS[0]: 50, LABELS[1]: 50}
    assert m["pointsConfirmed"] is None          # nobody confirmed them, and nothing else holds them
    assert m["submissions"] == 6


def test_the_confirmation_of_the_details_is_given_as_it_is(assignment):
    details(assignment, points_confirmed={"by": "מתן", "at": "2026-12-01T10:00:00"})
    assert materials.materials(assignment)["pointsConfirmed"] == {"by": "מתן", "at": "2026-12-01T10:00:00"}


def test_the_official_key_holds_the_points_and_counts_as_confirmed(assignment):
    (assignment / paths.OFFICIAL_KEY_TEXT).write_text("מכוון: כל שאלה 50", encoding="utf-8")
    details(assignment, official_key_points={LABELS[0]: 40, LABELS[1]: 60})
    m = materials.materials(assignment)
    assert m["key"] is True and m["pointsBy"] == {LABELS[0]: 40, LABELS[1]: 60} and m["pointsConfirmed"] is True


def test_a_delivered_rendered_rubric_counts_as_confirmed_and_a_council_one_does_not(assignment, md_for):
    ped = assignment / PEDAGOGY
    (ped / "Rubric.md").write_text("# מחוון של מועצה\n\n| שאלה | נק' |\n", encoding="utf-8")
    assert materials.materials(assignment)["pointsConfirmed"] is None
    (ped / "Rubric.md").write_text(md_for({LABELS[0]: 50, LABELS[1]: 50}), encoding="utf-8")
    assert materials.materials(assignment)["pointsConfirmed"] is True
    # it is the same test that the delivery uses for "rendered from rubric.json"
    assert deliver._rendered_from_json(ped / "Rubric.md") is True


def test_the_solution_is_the_pdf_in_the_assignment_or_the_pedagogy_folder_or_the_markdown(assignment):
    ped = assignment / PEDAGOGY
    (ped / "Official solution.pdf").unlink()
    assert materials.materials(assignment)["solution"] is None
    _pdf(assignment / "Official solution.pdf")                       # grading.SOLUTION
    assert materials.materials(assignment)["solution"] == "Official solution.pdf"
    (assignment / "Official solution.pdf").unlink()
    _pdf(ped / "Official solution - 2.pdf")
    assert materials.materials(assignment)["solution"] == "Official solution - 2.pdf"
    (ped / "Official solution - 2.pdf").unlink()
    (ped / "Solutions.md").write_text("# פתרונות\n", encoding="utf-8")
    assert materials.materials(assignment)["solution"] == "Solutions.md"


def test_the_sheets_are_the_files_dashboard_writes(assignment):
    ped = assignment / PEDAGOGY
    _pdf(ped / "Exercise sheet 2 - Sets.pdf")
    (ped / "Exercise sheet 3.txt").write_text("not a pdf", encoding="utf-8")
    assert materials.materials(assignment)["sheet"] == ["Exercise sheet 1.pdf", "Exercise sheet 2 - Sets.pdf"]


def test_points_are_not_ready_when_one_question_has_none_or_the_rubric_says_so(assignment):
    details(assignment, rubric={"questions": [{"label": LABELS[0], "points": 50}, {"label": LABELS[1], "points": 0}]})
    m = materials.materials(assignment)
    assert m["points"] is False and m["pointsBy"][LABELS[1]] == 0


def test_an_empty_assignment_has_nothing(tmp_path):
    a = tmp_path / "Assignment 1"
    a.mkdir()
    (a / paths.INFO).write_text(json.dumps({"id": "99000002"}), encoding="utf-8")
    assert materials.materials(a) == {"sheet": [], "solution": None, "key": False, "points": False, "pointsBy": {},
                                      "pointsConfirmed": None, "submissions": 0}
