"""An assignment with instructions of its own (grading/calculus_rules.py, calculus.py: Calculus 1, assignment 7), and that no
other assignment is touched by it."""
import json

import pymupdf
import pytest

from grading import calculus, calculus_rules, course_rules, grade, rtl
from moodle import course_settings, paths

SHEET = "3504546"
LABELS = ["98ז", "98טו", "116"]


def folder(tmp_path, moodle_id=SHEET, mode="none"):
    home = tmp_path / "Calculus 1" / "Assignment 7"
    home.mkdir(parents=True)
    s = course_settings.read(home.parent)
    s = {**s, "moodle": {**s["moodle"], "mode": mode}}
    (home / "Course settings.json").write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    d = {"id": moodle_id, "title": "דף הגשה 7", "course_title": "חדו״א 1", "max_grade": 100,
         "rubric": {"questions": [{"label": x, "criteria": "פתרון נכון", **({"points": 30} if mode != "none" else {})} for x in LABELS]}}
    (home / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    ped = home / paths.PEDAGOGY[1]
    ped.mkdir()
    (ped / "Rubric.md").write_text("# מחוון\n\n" + "\n".join(f"| {x}.1 | טעות | שגוי | הערה |" for x in LABELS) + "\n" + "כלל. " * 80, encoding="utf-8")
    return home


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    home = folder(tmp_path)
    monkeypatch.setattr(course_rules, "settings_for", lambda d: json.loads((home / "Course settings.json").read_text(encoding="utf-8")))
    c = grade.load_context(home)
    assert not c.no_rubric
    return c


def work():
    with pymupdf.open() as doc:
        page = doc.new_page(width=595, height=842)
        for i, y in enumerate((100, 350, 600)):
            page.insert_text((60, y), f"{98 + i}) f(x) = sin(x) cos(x) + 3", fontsize=16)
            page.insert_text((60, y + 40), "f'(x) = cos(2x) = 1", fontsize=16)
        return doc.tobytes()


def box(y, **more):
    return {"page": 1, "x0": 95, "y0": y - 20, "x1": 400, "y1": y + 5, **more}


def answer(points=(1, 0.5, 0)):
    ys = [int((y + 40) / 842 * 1000) for y in (100, 350, 600)]
    qs = [{"label": lab, "points": p, "comment": "נכון" if p == 1 else "חסר נימוק", "mistakes": [], "unsure": False, **box(y - 48),
           "first": "f(x)", "submitted": True, "points_low": p, "points_high": p, "answer": box(y, text="f'(x)")}
          for lab, p, y in zip(LABELS, points, ys)]
    marks = [box(ys[1], text="חסר: נימוק. נכון: x=8.5/2=4.25", part="98טו", deduct=0.5, row="98טו.1", anchor="f'(x)"),
             box(ys[2], text="שגוי: `x=1`. נכון: x=2.", part="116", deduct=1, row="116.1", anchor="f'(x)")]
    return {"questions": qs, "feedback": "עבודה טובה.", "annotations": marks, "typed": False, "printed": False,
            "needs_review": False, "review_reason": "", "review_kind": "", "right_lines": []}


def test_the_sheet_is_asked_by_its_own_instructions(ctx):
    assert grade.system_for(ctx) == calculus_rules.SYSTEM
    assert {q.points for q in ctx.questions} == {1}
    assert course_rules.LEVELS not in ctx.instructions
    assert ctx.options["repeat_notes"] == "full" and ctx.options["manual_review"] == "doubt"
    schema = grade.schema_for(ctx)
    assert "answer" in schema["properties"]["questions"]["items"]["required"] and "printed" in schema["required"]
    assert "printed" not in grade.SCHEMA["properties"]   # the shared schema is not changed by it


@pytest.mark.parametrize("moodle_id, mode", [("999", "none"), (SHEET, "grade")])
def test_any_other_assignment_and_a_course_with_grades_are_as_before(tmp_path, monkeypatch, moodle_id, mode):
    home = folder(tmp_path, moodle_id, mode)
    monkeypatch.setattr(course_rules, "settings_for", lambda d: json.loads((home / "Course settings.json").read_text(encoding="utf-8")))
    monkeypatch.setattr(calculus, "mark_pdf", lambda *a, **k: pytest.fail("calculus drawing for another assignment"))
    c = grade.load_context(home)
    assert c.sheet == "" and grade.system_for(c) != calculus_rules.SYSTEM
    assert "printed" not in grade.schema_for(c)["properties"]
    raw = answer((c.questions[0].points,) * 3)
    raw["annotations"] = []
    g = grade.parse_answer(json.dumps(raw), c, 1)
    assert g.answers == [] and "answers" not in grade.graded_notes(g, "m")
    grade.mark_pdf(work(), g, c)


def test_grading_a_work_draws_the_signs_and_no_points(ctx):
    g, marked = grade.grade_one(work(), ctx, lambda request: json.dumps(answer(), ensure_ascii=False), "m")
    with pymupdf.open(stream=marked, filetype="pdf") as doc:
        first, page = doc[0].get_text(), doc[1].get_text()
    assert "100" in first and "נקודות" not in first + page
    assert [grade.check_kind(p, q.points) for p, q in zip(g.points, ctx.questions)] == ["check", "half", "cross"]
    assert g.grade is None and [a.page for a in g.answers] == [1, 1, 1]
    saved = grade.graded_notes(g, "m")
    assert [a["text"] for a in saved["answers"]] == LABELS   # an edit in the site draws the signs at the same places


def test_a_decimal_over_a_number_is_one_fraction_and_the_rubrics_quotes_go():
    assert calculus.drawable("נכון: x=8.5/2=4.25") == "נכון: x=(8.5)/2=4.25"   # not 8.(5/2)
    assert calculus.drawable("`x=1`") == "x=1"
    for form in ("הצורה −∞/±∞.", 'הצורה "−∞/±∞".'):   # the minus is inside the quotes
        assert grade.plain(calculus.drawable(form)) == 'הצורה "-∞/±∞".'
    assert calculus.drawable("cos x/sin x") == "(cos x)/(sin x)"


def test_facts_follow_the_hebrew_only_while_the_sheet_is_drawn():
    text = "g רציפה ב-[−π,0], g(−π)<0 ו-g(0)>0"
    before = rtl.segments(text)
    with rtl.facts_apart():
        assert rtl.segments(text) == [("g", True), (" רציפה ב-", False), ("[−π,0]", True), (", ", False), ("g(−π)<0", True),
                                      (" ו-", False), ("g(0)>0", True)]
        assert rtl.segments("נימוק ש-f'(x)>0: sin x≤1")[1:] == [("f'(x)>0", True), (": ", False), ("sin x≤1", True)]
        assert ("{x: x>0, x<1}", True) in rtl.segments("בקבוצה {x: x>0, x<1} כאן")
        assert ("x₁, x₂, x₃", True) in rtl.segments("מי אלו x₁, x₂, x₃?")
    assert rtl.segments(text) == before


def test_a_work_that_was_not_graded_has_no_signs(ctx):
    raw = {**answer(), "printed": True}
    g = grade.parse_answer(json.dumps(raw), ctx, 1)
    assert g.not_graded == calculus.PRINTED and g.answers == [] and calculus.recommendation(g).startswith("המלצה: 0")
    calculus.ask_person(g, ctx)
    assert g.review


def test_boxes_in_pixels_come_back_in_thousandths():
    from grading.render import PageImage
    raw = {"questions": [], "annotations": [{"page": 1, "x0": 600, "y0": 1500, "x1": 1200, "y1": 1560}]}
    a = json.loads(calculus.in_thousandths(json.dumps(raw), [PageImage(1, b"", 1200, 1600, None)]))["annotations"][0]
    assert a["x1"] == 1000 and a["y0"] == pytest.approx(937.5)
