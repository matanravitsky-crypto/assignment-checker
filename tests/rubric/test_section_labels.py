"""Ruling L1: a rubric.json question maps to grading labels per section ("9" + "א" = "9א") or per question (the label ends with
`n`), in one function (deliver.question_labels) that rubric_points, the table checks and the screen's totals all use.
Ruling L1b: a label may also be the tail of `n` + letter or of `n` after a space ("8א" of "וקטורים 8"); L1c: what the table and
the labels disagree on warns."""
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


# ---------- Ruling L1b/L1c: labels without the sheet's name ("8א"), as in the published LA1-6 packages ----------
LA1 = ["8א", "8ב", "11א", "11ב", "11ג"]                 # made-up points, the shape of the real labels: "<number><letter>"
LA1_NOW = dict(zip(LA1, (7, 8, 7, 7, 7)))
N8, N11 = "וקטורים 8", "וקטורים 11"                      # `n` as the validator wants it: "<name> <number>"


def la1_rubric(points: dict | None = None) -> dict:
    """A valid rubric.json for LA1: question 8 (sections א, ב) and 11 (א, ב, ג); `points` changes a label's section."""
    p = {**LA1_NOW, **(points or {})}
    q = lambda n, k, letters: {"n": n, "points": sum(p[f"{k}{x}"] for x in letters),
                               "sections": [_section(x, p[f"{k}{x}"]) for x in letters]}
    r = {"course": "אלגברה לינארית", "questions": [q(N8, 8, "אב"), q(N11, 11, "אבג")]}
    r["max_grade"] = sum(x["points"] for x in r["questions"])
    return r


def with_question(r: dict, q: dict) -> dict:
    """`r` with one more question (and max_grade grown by it, so the validator still passes)."""
    r = copy.deepcopy(r)
    r["questions"].append(q)
    r["max_grade"] += q["points"]
    return r


def _write_details(a, points: dict) -> None:
    d = grade.read_details(a)
    d["max_grade"] = sum(points.values())
    d["rubric"] = {"questions": [{"label": lb, "points": p} for lb, p in points.items()]}
    (a / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def la1(assignment):
    """`assignment` whose details name the questions as LA1's do: "8א", "8ב", "11א"... (no sheet name)."""
    _write_details(assignment, LA1_NOW)
    return assignment


def test_la1_labels_are_the_tail_of_n_and_the_letter_and_get_their_sections_points():
    r = la1_rubric()
    assert pdf.problems(r) == []                                                    # n "וקטורים 8" is what the validator wants
    assert deliver.rubric_points(r, LA1) == LA1_NOW
    assert deliver.label_matches(r["questions"][0], LA1) == [{"label": "8א", "points": 7, "section": 0, "letter": "א"},
                                                             {"label": "8ב", "points": 8, "section": 1, "letter": "ב"}]
    assert deliver.question_labels(r["questions"][1], LA1) == {"11א": 7, "11ב": 7, "11ג": 7}
    assert deliver.rubric_points(r, ["וקטורים 8א", "8ב"]) == {"וקטורים 8א": 7}       # the full name first: today's result as it was
    assert deliver.rubric_points(r, ["ם 8א", "קטורים 8א", "8"]) == {"8": 15}           # a tail starts after a space, not mid-word


def test_a_question_level_label_that_is_the_tail_of_n_gets_the_sum_of_the_sections():
    r = la1_rubric()
    assert deliver.rubric_points(r, ["8", "11"]) == {"8": 15, "11": 21}
    assert deliver.label_matches(r["questions"][0], ["8"]) == [{"label": "8", "points": 15, "section": None, "letter": ""}]
    sixteen = {"n": "וקטורים 16", "points": 8, "sections": [_section("א", 4), _section("ב", 4)]}
    assert deliver.rubric_points(with_question(r, sixteen), LA1 + ["16"]) == {**LA1_NOW, "16": 8}   # LA1's own mix: sections and a "16"


def test_a_question_found_today_by_its_full_name_keeps_it():
    """Byte for byte: a label today's rule gives a question stays that question's, also when another one ends with it."""
    q8 = {"n": N8, "points": 15, "sections": [_section("א", 7), _section("ב", 8)]}
    assert deliver.question_labels(q8, [N8, "8א"]) == {N8: 15}                        # today: question level; "8א" is not added
    longer = {"n": "דף " + N8, "points": 20, "sections": [_section("א", 20)]}        # "וקטורים 8" is its tail
    assert deliver.rubric_points({"questions": [longer, q8]}, [N8]) == {N8: 15}       # the full-name match wins, not the first


def test_check_table_of_an_la1_assignment(la1):
    assert edit.check_table(la1, la1_rubric()) == ([], [])
    assert edit.coverage(la1, la1_rubric()) == []


def test_a_changed_la1_section_warns_on_its_own_label_and_the_official_key_blocks_it(la1):
    changed = la1_rubric({"8א": 6, "8ב": 9})                                         # the question's total stays 15
    assert edit.check_table(la1, changed) == ([], ["8א: 6 בטבלה, 7 בפרטי המטלה", "8ב: 9 בטבלה, 8 בפרטי המטלה"])
    (la1 / paths.OFFICIAL_KEY_TEXT).write_text("המכוון", encoding="utf-8")
    d = grade.read_details(la1)
    d["official_key_points"] = {"8א": 7}
    (la1 / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    blocking, warnings = edit.check_table(la1, changed)
    assert len(blocking) == 1 and blocking[0].startswith("8א: 6 בטבלה, 7 במכוון") and warnings == ["8ב: 9 בטבלה, 8 בפרטי המטלה"]


def test_a_section_with_no_label_in_the_details_only_warns(la1):
    r = la1_rubric()
    r["questions"][1]["sections"].append(_section("ד", 5))                           # 11ד: the details have no such label
    r["questions"][1]["points"] += 5
    r["max_grade"] += 5
    assert pdf.problems(r) == []
    line = f"סעיף ד של {N11} במחוון ואין לו שאלה בפרטי המטלה"
    assert edit.check_table(la1, r) == ([], [line])
    assert edit.coverage(la1, r) == [line]


def test_a_label_no_section_covers_only_warns(assignment):
    _write_details(assignment, {**LA1_NOW, "12א": 6})                                 # the details ask 12א; the table has no 12
    line = "12א בפרטי המטלה ואין לו סעיף במחוון"
    assert edit.check_table(assignment, la1_rubric()) == ([], [line])
    assert edit.coverage(assignment, la1_rubric()) == [line]


def test_two_questions_matching_one_label_block_and_rubric_points_takes_the_first(la1):
    other = {"n": "מטריצות 8", "points": 5, "sections": [_section("א", 5)]}           # "8א" is the tail of both
    r = with_question(la1_rubric(), other)
    blocking, _ = edit.check_table(la1, r)
    assert blocking == [f"8א מתאים ליותר משאלה אחת במחוון ({N8}, מטריצות 8)"]
    assert deliver.rubric_points(r, LA1)["8א"] == 7                                    # the first question's section, not 5
    assert edit.check_table(la1, la1_rubric({"8א": 6, "8ב": 9}))[0] == []              # one question per label: nothing blocks


def test_question_matches_takes_the_letter_from_the_section_not_from_the_label(la1):
    assert edit.question_matches(la1, la1_rubric()) == [[{"label": "8א", "letter": "א"}, {"label": "8ב", "letter": "ב"}],
                                                        [{"label": f"11{x}", "letter": x} for x in "אבג"]]
    _write_details(la1, {"8": 15, "11": 21})                                          # question-level labels: no letter
    assert edit.question_matches(la1, la1_rubric()) == [[{"label": "8", "letter": ""}], [{"label": "11", "letter": ""}]]


def test_delivering_an_la1_draft_with_changed_sections_asks_per_label_and_then_writes_them(la1, make_draft, md_for):
    grades.write_file(la1 / "Grades.csv", {f"{n:04d}": {"grade": "80", "feedback": "x"} for n in (1, 2, 3)})
    d = make_draft()
    moved_la1 = {**LA1_NOW, "8א": 6, "8ב": 9}
    (d / "rubric.json").write_text(json.dumps(la1_rubric(moved_la1), ensure_ascii=False, indent=2), encoding="utf-8")
    (d / "Rubric.md").write_text(md_for({N8: 15, N11: 21}), encoding="utf-8")       # the render's table is per question
    files = deliver.from_draft(d)
    check = deliver.precheck(la1, files)
    assert check.points_now == LA1_NOW and check.points_new == moved_la1 and check.graded == 3
    with pytest.raises(deliver.PointsChange) as e:
        deliver.deliver(la1, files, by="מתן")
    assert e.value.count == 3 and (e.value.now["8א"], e.value.new["8א"]) == (7, 6) and (e.value.now["8ב"], e.value.new["8ב"]) == (8, 9)
    assert "8א: 7 ← 6" in str(e.value) and "11א" not in str(e.value)
    out = deliver.deliver(la1, files, by="מתן", confirm_points=3)
    assert out["points"] == moved_la1
    assert {q["label"]: q["points"] for q in grade.read_details(la1)["rubric"]["questions"]} == moved_la1
