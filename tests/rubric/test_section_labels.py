"""Ruling L1: a rubric.json question maps to grading labels per section ("9" + "א" = "9א") or per question (the label ends with
`n`), in one function (deliver.question_labels) that rubric_points, the table checks and the screen's totals all use."""
import copy
import json

import pytest

from grading import grade
from moodle import grades, paths
from rubric import deliver, edit, pdf

BARE = ["9א", "9ב", "9ג", "10א", "10ב"]                 # the labels as the controller found them in a real package
NAME = "וקטורים "                                          # the validator wants "<name> 9" in `n`, so the screens' tests use it
LABELS = [NAME + lb for lb in BARE]
NOW = {NAME + lb: p for lb, p in zip(BARE, (6, 7, 7, 10, 10))}


def _section(letter: str, points: int) -> dict:
    return {"letter": letter, "points": points, "title": "סעיף", "answer": "$x = 1$",
            "steps": [{"desc": "שלב ראשון", "points": points - 2}, {"desc": "שלב שני", "points": 2}],
            "errors": [{"desc": "טעות חישוב", "type": "חישוב", "regular": "1", "strict": "2"}]}


def rubric_of(points: dict | None = None, name: str = NAME) -> dict:
    p = points or NOW
    q = lambda k, letters: {"n": f"{name}{k}", "points": sum(p[f"{NAME}{k}{x}"] for x in letters),
                            "sections": [_section(x, p[f"{NAME}{k}{x}"]) for x in letters]}
    return {"course": "אלגברה לינארית", "max_grade": 40, "questions": [q(9, "אבג"), q(10, "אב")]}


def moved(**changes) -> dict:
    return {**NOW, **{NAME + k: v for k, v in changes.items()}}


@pytest.fixture
def sections(assignment):
    """`assignment` whose details name the questions per section, as the real Linear Algebra assignments do."""
    d = grade.read_details(assignment)
    d["max_grade"] = 40
    d["rubric"] = {"questions": [{"label": lb, "points": NOW[lb]} for lb in LABELS]}
    (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return assignment


def test_section_labels_get_the_points_of_their_section():
    assert deliver.rubric_points(rubric_of(), LABELS) == NOW
    bare = rubric_of(name="")                                                                  # n "9" and "10", labels "9א"...
    assert deliver.rubric_points(bare, BARE) == dict(zip(BARE, (6, 7, 7, 10, 10)))
    assert deliver.rubric_points(bare, ["9א", "10ב", "11א"]) == {"9א": 6, "10ב": 10}            # only labels that exist


def test_a_section_with_count_and_several_letters_gives_each_letter_its_share():
    r = rubric_of(name="")
    r["questions"][0]["sections"] = [{**_section("א, ב", 5), "count": 2}, _section("ג", 7)]
    assert deliver.rubric_points(r, BARE[:3]) == {"9א": 5, "9ב": 5, "9ג": 7}
    r["questions"][0]["sections"] = [{**_section("א", 5), "count": 2}]
    assert deliver.rubric_points(r, ["9א"]) == {"9א": 10}                                       # one letter: points × count


def test_a_question_level_label_keeps_todays_rule_and_result():
    r = {"questions": [{"n": "קבוצות 11", "points": 50, "sections": [_section("א", 30), _section("ב", 20)]}],
         "american": [{"n": "16", "points": 4}]}
    labels = ["דף קבוצות 11", "קבוצות 12", "16"]
    assert deliver.rubric_points(r, labels) == {"דף קבוצות 11": 50, "16": 4}


def test_check_table_of_a_section_level_assignment(sections):
    assert edit.check_table(sections, rubric_of()) == ([], [])
    changed = rubric_of(moved(**{"9א": 7, "9ג": 6}))
    blocking, warnings = edit.check_table(sections, changed)
    assert blocking == [] and warnings == [f"{NAME}9א: 7 בטבלה, 6 בפרטי המטלה", f"{NAME}9ג: 6 בטבלה, 7 בפרטי המטלה"]
    assert pdf.problems(changed) == []


def test_the_official_key_blocks_a_changed_section(sections):
    (sections / paths.OFFICIAL_KEY_TEXT).write_text("המכוון", encoding="utf-8")
    d = grade.read_details(sections)
    d["official_key_points"] = {NAME + "9א": 6}
    (sections / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    blocking, warnings = edit.check_table(sections, rubric_of(moved(**{"9א": 7, "9ג": 6})))
    assert len(blocking) == 1 and blocking[0].startswith(f"{NAME}9א: 7 בטבלה, 6 במכוון") and warnings == [f"{NAME}9ג: 6 בטבלה, 7 בפרטי המטלה"]


def test_a_question_whose_n_and_letters_match_nothing_blocks(sections):
    r = rubric_of()
    r["questions"][1]["n"] = NAME + "11"
    blocking, _ = edit.check_table(sections, r)
    assert len(blocking) == 1 and "11" in blocking[0]
    r = rubric_of()
    r["questions"][1]["sections"] = [_section("ד", 10), _section("ה", 10)]         # right question, letters the assignment lacks
    assert len(edit.check_table(sections, r)[0]) == 1


def test_question_matches_tells_the_screen_which_label_each_section_sets(sections):
    got = edit.question_matches(sections, rubric_of())
    assert got == [[{"label": f"{NAME}9{x}", "letter": x} for x in "אבג"], [{"label": f"{NAME}10{x}", "letter": x} for x in "אב"]]


def test_delivering_changed_section_points_asks_with_the_labels_and_then_writes_them(sections, make_draft, md_for):
    grades.write_file(sections / "Grades.csv", {f"{n:04d}": {"grade": "80", "feedback": "x"} for n in (1, 2, 3)})
    d = make_draft()
    new = rubric_of(moved(**{"9ב": 8, "9ג": 6}))
    (d / "rubric.json").write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf-8")
    (d / "Rubric.md").write_text(md_for({NAME + "9": 20, NAME + "10": 20}), encoding="utf-8")   # the table the staged check reads, by question
    files = deliver.from_draft(d)
    check = deliver.precheck(sections, files)
    assert check.points_now == NOW and check.points_new == moved(**{"9ב": 8, "9ג": 6}) and check.graded == 3
    with pytest.raises(deliver.PointsChange) as e:
        deliver.deliver(sections, files, by="מתן")
    assert e.value.count == 3 and e.value.new[NAME + "9ב"] == 8 and e.value.now[NAME + "9ב"] == 7
    out = deliver.deliver(sections, files, by="מתן", confirm_points=3)
    assert out["points"] == moved(**{"9ב": 8, "9ג": 6})
    written = {q["label"]: q["points"] for q in grade.read_details(sections)["rubric"]["questions"]}
    assert written == moved(**{"9ב": 8, "9ג": 6})
