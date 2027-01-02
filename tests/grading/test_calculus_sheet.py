"""An assignment with instructions of its own (grading/calculus_rules.py, calculus.py: Calculus 1, assignment 7), and that no
other assignment is touched by it."""
import json
import pathlib

import pymupdf
import pytest

from grading import calculus, calculus_rules, checklist, course_rules, grade, rtl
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
            "needs_review": False, "review_reason": "", "review_kind": "", "right_lines": [],
            "checklist": ["98ז.1|לא|הנגזרת נכונה", "98טו.1|כן|אין נימוק", "116.1|כן|x=1"]}


def test_the_sheet_is_asked_by_its_own_instructions(ctx):
    assert grade.system_for(ctx) == calculus_rules.SYSTEM + checklist.RULES
    assert {q.points for q in ctx.questions} == {1}
    assert course_rules.LEVELS not in ctx.instructions
    assert ctx.options["repeat_notes"] == "full" and ctx.options["manual_review"] == "doubt"
    schema = grade.schema_for(ctx)
    assert "answer" in schema["properties"]["questions"]["items"]["required"] and "printed" in schema["required"]
    assert next(iter(schema["properties"])) == "checklist" == schema["required"][0]   # written before the marks
    assert "printed" not in grade.SCHEMA["properties"]   # the shared schema is not changed by it


@pytest.mark.parametrize("moodle_id, mode", [("999", "none"), (SHEET, "grade")])
def test_any_other_assignment_and_a_course_with_grades_are_as_before(tmp_path, monkeypatch, moodle_id, mode):
    home = folder(tmp_path, moodle_id, mode)
    monkeypatch.setattr(course_rules, "settings_for", lambda d: json.loads((home / "Course settings.json").read_text(encoding="utf-8")))
    monkeypatch.setattr(calculus, "mark_pdf", lambda *a, **k: pytest.fail("calculus drawing for another assignment"))
    c = grade.load_context(home)
    assert c.sheet == "" and grade.system_for(c) != calculus_rules.SYSTEM
    assert not {"printed", "checklist"} & set(grade.schema_for(c)["properties"])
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
        # a quote around a Hebrew sentence that ends in math closes the sentence; around math alone it stays with it
        assert rtl.segments('"רציפות ב-x=1" ו"שוויון"') == [('"רציפות ב-', False), ("x=1", True), ('" ו"שוויון"', False)]
        assert rtl.segments('כתבו "x=1 כאן"')[:2] == [('כתבו "', False), ("x=1", True)]
        assert ('"0/0"', True) in rtl.segments('הצורה היא "0/0".')
    assert rtl.segments(text) == before


def test_a_work_that_was_not_graded_has_no_signs(ctx):
    raw = {**answer(), "printed": True}
    g = grade.parse_answer(json.dumps(raw), ctx, 1)
    assert g.not_graded == calculus.PRINTED and g.answers == [] and calculus.recommendation(g).startswith("המלצה: 0")
    calculus.ask_person(g, ctx)
    assert g.review


def test_only_a_work_nobody_could_read_goes_to_a_person_not_its_form(ctx):
    """One long page, one page, tiny writing: the rubric decides alone (100, not graded). A poor scan: a person looks."""
    from grading import options
    for why, asks in ((options.NOT_GRADED_LONG_PAGE, False), (options.NOT_GRADED_ONE_PAGE, False), (options.NOT_GRADED_TOO_SMALL, False),
                      (options.NOT_GRADED_QUALITY, True), (options.NOT_GRADED_ILLEGIBLE, True)):
        g = grade.parse_answer(json.dumps(answer()), ctx, 1)
        g.review, g.review_kind = "", ""
        grade.set_not_graded(g, ctx, why)
        calculus.ask_person(g, ctx)
        assert bool(g.review) is asks, why
        assert calculus.recommendation(g).startswith("המלצה: 100"), why


def test_boxes_in_pixels_come_back_in_thousandths():
    from grading.render import PageImage
    raw = {"questions": [], "annotations": [{"page": 1, "x0": 600, "y0": 1500, "x1": 1200, "y1": 1560}]}
    a = json.loads(calculus.in_thousandths(json.dumps(raw), [PageImage(1, b"", 1200, 1600, None)]))["annotations"][0]
    assert a["x1"] == 1000 and a["y0"] == pytest.approx(937.5)


def test_a_note_that_says_not_right_stays_on_one_line():
    assert calculus.two_lines("שגוי: a. נכון: b. וגם זה לא נכון: c") == "שגוי: a.\nנכון: b. וגם זה לא נכון: c"


def test_the_checklist_is_closed_before_a_work_is_finished(ctx):
    """Every row of the rubric is looked at: a row that was skipped, and one that applies with no note, are asked about once
    more; what is still open goes to a person."""
    good, skipped, bare = answer(), answer(), answer()
    skipped["checklist"] = skipped["checklist"][1:]
    bare["checklist"][0] = "98ז.1|כן|אין כלל שרשרת"
    dump = lambda a: json.dumps(a, ensure_ascii=False)  # noqa: E731
    assert checklist.gaps(dump(good), ctx) == ([], [])
    assert checklist.gaps(dump(skipped), ctx) == (["98ז.1"], []) and checklist.gaps(dump(bare), ctx) == ([], ["98ז.1"])
    left_out = answer()
    left_out["questions"][0]["submitted"], left_out["checklist"] = False, left_out["checklist"][1:]
    assert checklist.gaps(dump(left_out), ctx) == ([], [])   # a section that was not handed in has no rows to check

    for first in (skipped, bare):   # the second request returns only what it adds
        asked = []
        said = iter([dump(first), dump({"checklist": ["98ז.1|לא|הנגזרת נכונה"], "annotations": [], "sections": []})])
        g, _ = grade.grade_one(work(), ctx, lambda r: (asked.append(r), next(said))[1], "m")
        assert len(asked) == 2 and "98ז.1" in asked[1]["messages"][0]["content"][-1]["text"] and not g.review
        assert set(asked[1]["output_config"]["format"]["schema"]["properties"]) == {"checklist", "annotations", "sections"}
    note = {**good["annotations"][0], **box(60), "part": "98ז", "row": "98ז.1", "text": "חסר: כלל השרשרת."}
    said = iter([dump(bare), dump({"checklist": [], "annotations": [note], "sections": [{"label": "98ז", "points": 0.5, "comment": "חסר כלל"}]})])
    g, _ = grade.grade_one(work(), ctx, lambda r: next(said), "m")
    assert g.points == [0.5, 0.5, 0] and any("כלל השרשרת" in m.text for m in g.marks) and not g.review
    g, _ = grade.grade_one(work(), ctx, lambda r: dump(skipped), "m")
    assert "98ז.1" in g.review
    asked = []
    grade.grade_one(work(), ctx, lambda r: (asked.append(r), dump(good))[1], "m")
    assert len(asked) == 1   # a closed list costs nothing more


def test_a_general_row_is_closed_in_every_section_it_names():
    from types import SimpleNamespace
    ctx = SimpleNamespace(rubric_text="| N.8 | סימון שגוי | הערה | נוסח | תיאור |")
    note = lambda part: {"row": "N.8", "part": part}
    data = {"questions": [{"label": q} for q in ("112ב", "116", "121")], "annotations": [note("121")],
            "checklist": ["N.8|כן|112ב f'(x) עולה; 121 [x₃,x₄]"]}
    assert checklist.gaps(json.dumps(data), ctx) == ([], ["N.8 ב-112ב"])
    data["annotations"].append(note("112ב"))
    assert checklist.gaps(json.dumps(data), ctx) == ([], [])
    for said in ("121 [x₃,x₄] (116 ב-K.5)", "121 [x₃,x₄]; ב-116 לא, K.5 כבר אומרת"):   # said by another row's note there
        assert checklist.gaps(json.dumps({**data, "checklist": ["N.8|כן|" + said]}), ctx) == ([], [])


@pytest.mark.parametrize("line, open_", [
    ("98טו.8|לא|שני הכללים", True), ("98טו.8|לא|שרשרת: אין; מכפלה: x'·y+x·y'", True), ("98טו.8|לא|שרשרת: ; מכפלה: x'·y", True),
    ("98טו.8|לא|שרשרת: 10(5+2x)⁹·2; מכפלה: x'·y+x·y'", True), ("98טו.8|לא|שרשרת: f'(x)=10(5+2x)⁹·2; מכפלה: x'·y+x·y'", True),
    ("98טו.8|לא|שרשרת: e^u·(ln(sin x)·cos x)'; מכפלה: כלל המכפלה", False),
    ("98טו.8|לא|שרשרת: המילה מעל החץ; מכפלה: x'·y+x·y'", True), ("98טו.8|לא|שרשרת: המילה שרשרת מעל החץ; מכפלה: x'·y+x·y'", True),
    ("98טו.8|לא|שרשרת: שרשרת, לא תזכורת; מכפלה: x'·y+x·y'", False), ("98טו.8|לא|שרשרת: כלל השרשרת; מכפלה: x'·y+x·y'", False), ("98טו.8|כן|רק מכפלה", False),
    # as the students wrote both rules (31.12): the works that waited for a person with nothing missing in them
    ("98טו.8|לא|שרשרת: הרכבה; מכפלה: מכפלה", False), ("98טו.8|לא|שרשרת: נגזרת של מכפלה והרכבה; מכפלה: נגזרת של מכפלה והרכבה", False),
    ("98טו.8|לא|שרשרת: כלל המכפלה והשרשרת; מכפלה: כלל המכפלה", False), ("98טו.8|לא|שרשרת: כלל המכפלה + השרשרת; מכפלה: כלל המכפלה", False),
    ("98טו.8|לא|שרשרת: הרכבה של גזירות; מכפלה: כפל של גזירות", False), ("98טו.8|לא|שרשרת: לפי שרשרת + נגזרת מכפלה; מכפלה: נגזרת מכפלה", False),
    ("98טו.8|לא|שרשרת: \"והשרשרת\"; מכפלה: \"כלל המכפלה\"", False), ("98טו.8|לא|שרשרת: \"הרכבה\"; מכפלה: \"מכפלה\"", False),
    ("98טו.8|לא|שרשרת: והרכבה; מכפלה: נגזרת מכפלת פונקציות", False), ("98טו.8|לא|שרשרת: פונקציה מורכבת; מכפלה: גזירת מכפלה", False),
    ("98טו.8|לא|שרשרת: הרכבה; מכפלה: וכפל פונ'", False), ("98טו.8|לא|שרשרת: ושרשרת; מכפלה: חוקי כפל של נגזרת", False),
    ("98טו.8|לא|שרשרת: ובחוקי נגזרת שרשרת; מכפלה: בנגזרת כפל", False), ("98טו.8|לא|שרשרת: אין; מכפלה: אין", True),
    ("98טו.8|לא|שרשרת: כלל המכפלה, אין שרשרת; מכפלה: כלל המכפלה", True), ("98טו.8|לא|שרשרת: הרכבה, אבל לא נכתב שם; מכפלה: כלל המכפלה", True),
    ("98טו.8|לא|שרשרת: כלל השרשרת; מכפלה: כפל בנגזרת הפנימית", True)])
def test_two_rules_are_named_only_when_both_are_quoted(line, open_):
    from types import SimpleNamespace
    ctx = SimpleNamespace(rubric_text="| 98טו.7 | אף כלל | חסר | נוסח | ת |\n| 98טו.8 | רק אחד | חסר | נוסח | ת |")
    data = {"questions": [{"label": "98טו"}], "annotations": [{"row": "98טו.8", "part": "98טו"}], "checklist": ["98טו.7|לא|", line]}
    assert checklist.gaps(json.dumps(data), ctx) == (["98טו.8"] if open_ else [], [])
    data["checklist"][0] = "98טו.7|כן|אין כלל"
    data["annotations"].append({"row": "98טו.7", "part": "98טו"})
    assert checklist.gaps(json.dumps(data), ctx) == ([], [])


def photo_pages(*sizes):
    with pymupdf.open() as doc:
        for w, h in sizes:
            page = doc.new_page(width=w, height=h)
            page.insert_text((w * 0.1, h * 0.12), "f(x) = sin(x)", fontsize=w / 30)
        return doc.tobytes()


def test_every_page_is_as_wide_as_the_first(ctx):
    pdf = photo_pages((2030, 2821), (595, 842), (1874, 2914))   # a photo's page is as wide as its pixels (0045, 30.12)
    raw = {**answer(), "annotations": []}
    marked = calculus.mark_pdf(pdf, grade.parse_answer(json.dumps(raw), ctx, 3), ctx)
    with pymupdf.open(stream=marked, filetype="pdf") as doc:
        assert [round(p.rect.width) for p in doc] == [595] * 4
        assert round(doc[1].rect.height) == round(2821 * 595 / 2030)
        assert "sin(x)" in doc[1].get_text()


def test_what_the_student_wrote_as_an_annotation_and_a_turned_page_stay_when_the_size_changes():
    with pymupdf.open(stream=photo_pages((2000, 2800), (2800, 2000)), filetype="pdf") as doc:
        annot = doc[0].add_ink_annot([[(300, 1500), (1500, 1700), (700, 2100)]])
        annot.set_border(width=30)
        annot.update()
        doc[1].set_rotation(90)
        pdf = doc.tobytes()
    with pymupdf.open(stream=pdf, filetype="pdf") as old, pymupdf.open(stream=calculus._even_pages(pdf), filetype="pdf") as new:
        assert [round(p.rect.width) for p in new] == [595, 595]
        assert all(calculus._same_look(a, b) for a, b in zip(old, new))
        assert not calculus._same_look(old[0], old[1])


def crowded(ctx, page_text):
    """Three notes whose boxes stand close together, on a page with page_text under them."""
    with pymupdf.open() as doc:
        page = doc.new_page(width=595, height=842)
        for i in range(3):
            page.insert_text((60, 100 + 24 * i), "f(x) = sin(x) cos(x) + 3 = 4", fontsize=16)
        for y in range(180, 830, 14) if page_text else ():
            page.insert_text((8, y), "x = 1 + 2 + 3 + 4 + 5 + 6 + 7 + 8 + 9 " * 3, fontsize=13)
        for y in range(20, 90, 14) if page_text else ():
            page.insert_text((8, y), "x = 1 + 2 + 3 + 4 + 5 + 6 + 7 + 8 + 9 " * 3, fontsize=13)
        for y in range(90, 180, 14) if page_text else ():
            page.insert_text((300, y), "x = 1 + 2 + 3 + 4 + 5 + 6 + 7 + 8 + 9 " * 2, fontsize=13)
        pdf = doc.tobytes()
    raw = answer()
    raw["annotations"] = [{"page": 1, "x0": 95, "x1": 400, "y0": (86 + 24 * i) / 842 * 1000, "y1": (104 + 24 * i) / 842 * 1000,
                           "text": f"חסר: נימוק מספר {i + 1} של הפתרון.", "part": "98טו", "deduct": 0, "row": "98טו.1",
                           "anchor": "f(x)"} for i in range(3)]
    raw["questions"] = [{**q, "answer": {**q["answer"], "page": 0}} for q in raw["questions"]]
    g = grade.parse_answer(json.dumps(raw), ctx, 1)
    return g, calculus.mark_pdf(pdf, g, ctx)


def test_notes_of_boxes_close_together_stay_on_the_page_with_numbers(ctx):
    g, marked = crowded(ctx, page_text=False)
    assert g.margins == {} and [m.link for m in g.marks] == ["number"] * 3
    notes = [pymupdf.Rect(m.note) for m in g.marks]
    assert not any(a.intersects(b) for i, a in enumerate(notes) for b in notes[i + 1:])
    with pymupdf.open(stream=marked, filetype="pdf") as doc:
        assert round(doc[1].rect.width) == 595


def test_notes_with_no_clean_paper_near_their_boxes_go_to_a_margin(ctx):
    g, _ = crowded(ctx, page_text=True)
    assert list(g.margins) == [1] and [m.link for m in g.marks] == ["number"] * 3


def test_a_box_is_not_drawn_through_the_lines_above_and_below_it():
    with pymupdf.open() as doc:
        page = doc.new_page(width=595, height=842)
        for i in range(5):
            page.insert_text((60, 100 + 26 * i), "f(x) = sin(x) cos(x) + 3 = 4 + 5 + 6 + 7", fontsize=16)
        ink = grade.Ink(page)

        def through(r):   # the ink under the box's top and bottom edges
            return sum(ink.count(r.x0 / 595 * 1000, y / 842 * 1000 - 1, r.x1 / 595 * 1000, y / 842 * 1000 + 1) for y in (r.y0, r.y1))
        cut = pymupdf.Rect(55, 121, 400, 170)   # the third line (y 152), with a part of its neighbours
        tidy = calculus._off_the_writing(cut, ink, page.rect)
        assert through(cut) > 20 and through(tidy) <= 3
        assert tidy.y0 < 142 and tidy.y1 > 152   # the line itself is still inside
        clean = pymupdf.Rect(50, 60, 500, 230)
        assert calculus._off_the_writing(clean, ink, page.rect) == clean


def test_a_photo_made_smaller_is_not_ink_lost(tmp_path):
    """0045, 30.12: the pages of a photographed work are drawn as wide as A4, and the guard counted fewer dark pixels."""
    from grading.factory import safety
    lines = lambda n: [(200, 300 + 90 * i, "f(x) = sin(x) cos(x) + 3 = 0") for i in range(n)]
    def pdf(rows, name):
        with pymupdf.open() as doc:
            page = doc.new_page(width=2030, height=2821)
            for x, y, t in rows:
                page.insert_text((x, y), t, fontsize=70)
            pix = page.get_pixmap()
        with pymupdf.open() as doc:
            doc.new_page(width=2030, height=2821).insert_image(pymupdf.Rect(0, 0, 2030, 2821), pixmap=pix)
            (tmp_path / name).mkdir(); (tmp_path / name / "00.pdf").write_bytes(doc.tobytes())
        return tmp_path / name
    whole, half = pdf(lines(24), "whole"), pdf(lines(6), "half")
    work = {"questions": [], "grade": None}
    for sent, lost in ((whole, False), (half, True)):
        small = tmp_path / f"{sent.name}.pdf"
        small.write_bytes(calculus._even_pages((sent / "00.pdf").read_bytes()))
        with pymupdf.open(small) as doc:
            assert round(doc[0].rect.width) == 595
        assert bool(safety.ink_findings(safety.student_pages(whole), small, work)) is lost


def test_lhopital_is_one_note_and_not_two():
    from types import SimpleNamespace
    ctx = SimpleNamespace(rubric_text="| 135ג.6 | צורה | חסר | נ | ת |\n| 135ג.7 | גזירות | חסר | נ | ת |")
    data = {"questions": [{"label": "135ג"}], "checklist": ["135ג.6|כן|רק 0/0", "135ג.7|כן|אין גזירות"],
            "annotations": [{"row": "135ג.6", "part": "135ג", "text": "חסר: למה הצורה \"0/0\", ותנאי לופיטל."}]}
    assert checklist.gaps(json.dumps(data), ctx) == ([], [])
    data["annotations"][0]["text"] = "חסר: למה הצורה \"0/0\"."
    assert checklist.gaps(json.dumps(data), ctx) == ([], ["135ג.7"])
    data["annotations"][0]["row"] = "135ג.6, 135ג.7"   # one note with both rows
    assert checklist.gaps(json.dumps(data), ctx) == ([], [])


def test_what_is_read_over_is_quoted():
    from types import SimpleNamespace
    ctx = SimpleNamespace(rubric_text="| K.6 | העתקה | טעות | נ | ת |\n| N.8 | סימון | הערה | נ | ת |")
    lines = {"K.6": "לא|", "N.8": "לא|", "בדיקה.1": "לא|תקין: 109 ברציפות: 3·1³, לפני הגזירה: 3x³/(x−2)²", "בדיקה.2": "לא|תקין: 112ב לפני המילה: f עולה",
             "בדיקה.3": "לא|תקין: 112ב", "בדיקה.4": "לא|"}
    def open_rows(notes=(), **changed):
        data = {"questions": [{"label": q} for q in ("109", "112ב", "116")], "annotations": [{"row": r, "part": q} for r, q in notes],
                "checklist": [f"{k}|{v}" for k, v in {**lines, **{k.replace("_", "."): v for k, v in changed.items()}}.items()]}
        return checklist.gaps(json.dumps(data), ctx)
    assert open_rows() == ([], [])
    assert open_rows(בדיקה_1="לא|הכול תקין") == (["בדיקה.1"], [])   # 109 was not quoted
    assert open_rows(בדיקה_1="לא|תקין: 109 3x³/(x−2)²") == (["בדיקה.1"], [])   # only the question's own line was
    assert open_rows(בדיקה_2="לא|112ב לפני המילה: f'(x) יורדת, f'(x) עולה") == (["בדיקה.2"], [])   # quoted, and not seen
    assert open_rows(בדיקה_2="כן|112ב לפני המילה: f'(x) עולה; תקין: 116 S עולה") == ([], ["בדיקה.2 ב-112ב"])
    assert open_rows([("N.8", "112ב")], בדיקה_2="כן|112ב לפני המילה: f'(x) עולה; תקין: 116 S עולה") == ([], [])


@pytest.mark.parametrize("spans, sent", [
    ([(0.5, 1), (0, 0), (1, 1)], False), ([(0, 0.5), (0.5, 1), (1, 1)], False),   # one half step, two: the grader decides
    ([(0, 0.5), (0.5, 1), (0.5, 1)], True), ([(0, 1), (0, 0), (1, 1)], True), ([(0, 0), (1, 1), (1, 1)], False)])
def test_a_doubt_of_half_a_sign_goes_to_a_person_only_when_there_are_three(ctx, spans, sent):
    """The team, 31.12: ✓ or ✗ always goes to a person; ✓ or half, half or ✗, only above 1 in the whole work."""
    data = answer()
    for q, (lo, hi) in zip(data["questions"], spans):
        q.update(points=lo, points_low=lo, points_high=hi, unsure=hi > lo)
    g = grade.parse_answer(json.dumps(data, ensure_ascii=False), ctx, 1)
    assert (g.review_kind == "uncertain") is sent
    assert "ניקוד" not in g.review and "נקודות" not in g.review
    if spans[0] == (0, 1):
        assert g.review.startswith("ספק בסימון: ") and "✗ או ✓" in g.review


def test_a_section_that_was_not_handed_in_has_its_note_on_the_summary_page():
    """31.12: K.1 is written on the first page, so there is no mark for it and nothing for a person to look for."""
    from types import SimpleNamespace
    ctx = SimpleNamespace(rubric_text="| K.1 | אין שום עבודה על הסעיף | חסר | נוסח | ת |\n| K.2 | לא קריא | חסר | נוסח | ת |")
    data = {"questions": [{"label": "98ז"}, {"label": "116", "submitted": False}], "annotations": [],
            "checklist": ["K.1|כן|116 לא הוגש", "K.2|לא|"]}
    assert checklist.gaps(json.dumps(data), ctx) == ([], [])
    data["questions"][1]["submitted"] = True   # the list says a section is missing and the answer says it is there
    assert checklist.gaps(json.dumps(data), ctx) == ([], ["K.1"])


def test_a_written_page_with_no_mark_is_looked_at_when_a_section_was_not_found():
    from types import SimpleNamespace as S
    with pymupdf.open() as doc:
        for text in ("written", "", "written"):
            page = doc.new_page()
            for y in range(80, 700, 30):
                page.insert_text((60, y), text * 6, fontsize=18)
        pdf = doc.tobytes()
    g = S(submitted=[True, False], places=[S(page=1), S(page=0)], marks=[], right_lines=[], answers=[])
    assert checklist.unmarked_pages(g, pdf) == [3]   # the empty page is not a reason
    g.marks = [S(page=3)]
    assert checklist.unmarked_pages(g, pdf) == []
    g.marks, g.submitted = [], [True, True]
    assert checklist.unmarked_pages(g, pdf) == []


def test_a_rule_named_in_other_words_is_taken_after_the_second_look():
    """98טו.8 / 98כ.8: words of the page for both rules are enough; nothing, a computation or "a reminder" are not."""
    for line, ok in (("98טו.8|לא|שרשרת: גזירה פנימית; מכפלה: כופלים נגזרות", True), ("98טו.8|לא|שרשרת: אין; מכפלה: כלל המכפלה", False),
                     ("98טו.8|לא|שרשרת: 10(5+2x)⁹·2; מכפלה: כלל המכפלה", False), ("98כ.8|לא|שרשרת: תזכורת; מכפלה: כלל המכפלה", False),
                     ("98כ.8|לא|", False)):
        assert checklist._named(line) is ok, line


def test_the_rules_tell_a_deleted_factor_from_a_product_that_was_not_written():
    """Motke, 1.1.2027: each limit computed alone and only the product missing is a ✓ with a note; a deleted factor stays ✗."""
    text = pathlib.Path(calculus_rules.__file__).read_text(encoding="utf-8")
    assert "135ו.13" in text and "135ג.10" in text and "היא תמיד 0, גם כשהתוצאה נכונה" not in text
