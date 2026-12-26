"""אפשרויות בדיקה של מטלה (grading/options.py, `grading_options` ב-Assignment details.json): הכרעות של הצוות הפדגוגי
שסותרות את ברירת המחדל של השלד (הגשה 4, 2026-12-01). מטלה בלי אפשרויות נבדקת בדיוק כמו קודם."""
from __future__ import annotations

import base64
import hashlib
from pathlib import Path
import json

import pymupdf
import pytest

from grading import claude_cli, options
from grading import grade as grading
from moodle import grades
from tests.grading.test_claude_cli import FakeRun, output, request

# הגשה 4 (מטריצות הפיכות): 17 סעיפים בשלוש שאלות, 100 נקודות (2: 8/9/10/10; 4: 9×4; 6: 3×9)
LABELS = ["2א", "2ב", "2ג", "2ד", "4א", "4ב", "4ג", "4ד", *[f"6{c}" for c in "אבגדהוזחט"]]
POINTS = [8, 9, 10, 10, 9, 9, 9, 9, *[3] * 9]
LA4 = {"repeat_notes": "full", "manual_review": "doubt", "doubt_points": 3, "technical_note": True,
       "long_page": "not_graded", "exam_word": False, "invert_dark": True}
# SYSTEM as it was on main before its sentences became options (3d7a409), and since 2026-12-05 with the sentence on
# math in notes: ^ and _ allowed, shown as A⁻¹, I₂ (grading/mathtext.py; was cb77f9a6...)
SYSTEM_SHA256 = "89b08881fdb3182c19b1ca21d138b4b1952cc9c8f9e492776f9a2fd1ac898df0"  # 9.12: the lecturer, a typed cover page or title is not typed


def ctx(opts: dict | None = None, policy: dict | None = None) -> grading.Context:
    return grading.Context("הגשה 4 - מטריצות הפיכות", "אלגברה לינארית", [grading.Question(l, p) for l, p in zip(LABELS, POINTS)],
                           policy=policy, options=options.read({options.KEY: opts} if opts is not None else {}))


def answer(points=None, low=None, high=None, marks=None, submitted=None, **top) -> str:
    points = list(points or POINTS)
    low, high = list(low or points), list(high or points)
    return json.dumps({
        "questions": [{"label": l, "points": p, "comment": "", "mistakes": [], "unsure": False, "page": 1, "x0": 100,
                       "y0": 100 + 40 * i, "x1": 400, "y1": 130 + 40 * i, "first": l, "points_low": lo, "points_high": hi,
                       "submitted": True if submitted is None else submitted[i]}
                      for i, (l, p, lo, hi) in enumerate(zip(LABELS, points, low, high))],
        "feedback": "עבודה טובה.", "annotations": marks or [], "typed": False,
        "needs_review": False, "review_reason": "", "review_kind": "", **top}, ensure_ascii=False)


# ---------- מטלה בלי אפשרויות: שום דבר לא זז ----------
def test_the_rules_without_options_are_what_they_always_were():
    assert hashlib.sha256(grading.SYSTEM.encode("utf-8")).hexdigest() == SYSTEM_SHA256
    assert grading.system_for(ctx()) == grading.SYSTEM == grading.system_for(None)
    assert grading.schema_for(ctx()) is grading.SCHEMA
    assert "<<" not in grading.SYSTEM and ">>" not in grading.SYSTEM
    assert options.is_default(options.read({})) and options.is_default(options.read({options.KEY: {}}))


def test_a_wrong_option_stops_the_grading(tmp_path):
    for bad in ({"repeat_notes": "ful"}, {"no_such": 1}, {"technical_note": "yes"}, {"doubt_points": 0}, {"doubt_points": True}):
        with pytest.raises(options.BadOptions):
            options.read({options.KEY: bad})
    with pytest.raises(options.BadOptions):
        options.read({options.KEY: ["full"]})
    (tmp_path / "Assignment details.json").write_text(json.dumps({
        "rubric": {"questions": [{"label": "1", "points": 100}]}, options.KEY: {"manual_review": "doubts"}}), encoding="utf-8")
    with pytest.raises(grading.GradingError, match="אפשרות בדיקה שגויה"):
        grading.load_context(tmp_path)


def test_load_context_reads_the_options(tmp_path):
    (tmp_path / "Assignment details.json").write_text(json.dumps({
        "rubric": {"questions": [{"label": "1", "points": 100}]}, options.KEY: LA4}), encoding="utf-8")
    c = grading.load_context(tmp_path)
    assert c.options["repeat_notes"] == "full" and c.options["doubt_points"] == 3.0 and c.options["long_page_ratio"] == 4.0
    req = grading.build_request(c, [], "claude-opus-5-5")
    assert req["system"][0]["text"] == grading.system_for(c) != grading.SYSTEM
    assert "technical_note" in req["output_config"]["format"]["schema"]["required"]


# ---------- מה ש-Claude קורא ----------
def test_full_notes_replace_the_pointer_rule():
    s = grading.system_for(ctx({"repeat_notes": "full"}))
    assert "<<" not in s
    assert "text הוא \"ראו הערה בסעיף X\"" not in s and "גובר על ההערה הקבועה" not in s
    assert "בכל סעיף ההערה המלאה במקומה" in s and "חומר המטלה קובע" in s
    # everything else is as it was
    assert "points_low = points_high = points" in s and "review_kind \"unreadable\"" in s


def test_doubt_rules_ask_for_ranges_and_send_nothing_unreadable():
    s = grading.system_for(ctx({"manual_review": "doubt", "doubt_points": 3}))
    assert "<<" not in s and "{doubt}" not in s
    assert "points_low = points_high = points. אין טווחים" not in s and "זה המקרה היחיד שבו מבקשים בדיקה ידנית" not in s
    assert "גדול מ-3 נקודות" in s and "אי-קריאות אינה ספק בניקוד" in s and "\"uncertain\"" in s
    assert "ראו הערה בסעיף X" in s  # the other option was not asked for


def test_technical_note_rules_and_schema():
    c = ctx({"technical_note": True})
    s = grading.system_for(c)
    assert "להבא סריקה ישרה בלבד" not in s and "technical_note" in s and "not_graded" in s
    assert "review_kind \"format\"" not in s  # nobody reads it without the manual-review option
    assert "review_kind \"format\"" in grading.system_for(ctx(LA4))
    schema = grading.schema_for(c)
    assert schema["properties"]["technical_note"] == {"type": "string"} and schema["properties"]["not_graded"] == {"type": "boolean"}
    assert {"technical_note", "not_graded"} <= set(schema["required"]) and "technical_note" not in grading.SCHEMA["properties"]


def test_claude_code_gets_the_schema_of_the_request():
    run = FakeRun(output())
    ask = claude_cli.cli_ask("claude", grading.SCHEMA, "high", run=run, error=grading.GradingError, not_logged_in=grading.NoApiKey)
    schema = grading.schema_for(ctx(LA4))
    ask({**request(), "output_config": {"format": {"type": "json_schema", "schema": schema}}})
    ask(request())
    sent = [json.loads(cmd[cmd.index("--json-schema") + 1]) for cmd, _ in run.calls]
    assert sent == [schema, grading.SCHEMA]


# ---------- הערה שחוזרת ----------
def test_repeated_notes_stay_whole():
    marks = [{"page": 1, "x0": 100, "y0": 100, "x1": 300, "y1": 130, "text": "שגוי: det(A)=0", "part": "4א", "deduct": 1},
             {"page": 1, "x0": 100, "y0": 200, "x1": 300, "y1": 230, "text": "שגוי: det(A)=0", "part": "4ב", "deduct": 1},
             {"page": 1, "x0": 100, "y0": 300, "x1": 300, "y1": 330, "text": "ראו הערה בסעיף 4א", "part": "4ג", "deduct": 1}]
    by_default = grading.parse_answer(answer(marks=marks), ctx(), 1)
    assert [m.text for m in by_default.marks] == ["שגוי: det(A)=0", "ראו הערה בסעיף 4א", "ראו הערה בסעיף 4א"]
    full = grading.parse_answer(answer(marks=marks), ctx({"repeat_notes": "full"}), 1)
    assert [m.text for m in full.marks] == ["שגוי: det(A)=0"] * 3


def test_a_pointer_to_a_part_with_two_notes_stays():
    marks = [{"page": 1, "x0": 100, "y0": 100, "x1": 300, "y1": 130, "text": "שגוי: א", "part": "4א", "deduct": 1},
             {"page": 1, "x0": 100, "y0": 150, "x1": 300, "y1": 180, "text": "חסר: ב", "part": "4א", "deduct": 1},
             {"page": 1, "x0": 100, "y0": 300, "x1": 300, "y1": 330, "text": "ראו הערה בסעיף 4א", "part": "4ג", "deduct": 1}]
    g = grading.parse_answer(answer(marks=marks), ctx({"repeat_notes": "full"}), 1)
    assert g.marks[2].text == "ראו הערה בסעיף 4א"


# ---------- בדיקה ידנית לפי ספק ----------
def test_a_doubt_over_three_points_goes_to_a_person():
    c = ctx({"manual_review": "doubt"})
    points = [8, 7, 10, 10, 6, 9, 9, 9, *[3] * 9]
    low = [8, 5, 10, 10, 5, 9, 9, 9, *[3] * 9]
    high = [8, 9, 10, 10, 9, 9, 9, 9, *[3] * 9]   # 4 + 4 = 8 points of doubt
    g = grading.parse_answer(answer(points, low, high), c, 2)
    assert g.review_kind == "uncertain" and "8 נקודות" in g.review
    assert "2ב (עמוד 1, 5 עד 9)" in g.review and "4א (עמוד 1, 5 עד 9)" in g.review
    assert g.unsure == [False, True, False, False, True] + [False] * 12
    assert g.points == [float(p) for p in points]


def test_a_small_doubt_is_decided_and_not_sent():
    c = ctx({"manual_review": "doubt"})
    low = [8, 6, 10, 10, 9, 9, 9, 9, *[3] * 9]      # exactly 3 points of doubt: not more than 3
    g = grading.parse_answer(answer(low=low, needs_review=True, review_reason="ספק ב-2ב", review_kind="uncertain"), c, 1)
    assert g.review == "" and g.review_kind == "" and not any(g.unsure)
    c5 = ctx({"manual_review": "doubt", "doubt_points": 2})
    assert grading.parse_answer(answer(low=low), c5, 1).review_kind == "uncertain"


def test_what_the_grader_wrote_follows_the_parts():
    c = ctx({"manual_review": "doubt"})
    low = [0, 9, 10, 10, 9, 9, 9, 9, *[3] * 9]
    g = grading.parse_answer(answer(low=low, needs_review=True, review_kind="uncertain",
                                    review_reason="2א: לא ברור אם ההופכית חושבה או הועתקה"), c, 1)
    assert g.review.startswith("ספק בניקוד של 8 נקודות בסך הכול: 2א (עמוד 1, 0 עד 8).") and g.review.endswith("הועתקה")


def test_unreadable_is_not_a_reason_under_doubt_and_format_is():
    c = ctx({"manual_review": "doubt"})
    g = grading.parse_answer(answer(needs_review=True, review_reason="6ג לא קריא", review_kind="unreadable"), c, 1)
    assert g.review == "" and g.review_kind == ""
    g = grading.parse_answer(answer(needs_review=True, review_reason="איכות הגשה גבולית", review_kind="format"), c, 1)
    assert (g.review, g.review_kind) == ("איכות הגשה גבולית", "format")
    # by default: only "unreadable", as before
    g = grading.parse_answer(answer(needs_review=True, review_reason="איכות הגשה גבולית", review_kind="format"), ctx(), 1)
    assert g.review == ""
    g = grading.parse_answer(answer(low=[0] * 17), ctx(), 1)
    assert g.review == "" and not any(g.unsure)


def test_a_range_stays_inside_the_part():
    assert grading._range({"points_low": -4, "points_high": 99}, 5, 8) == (0.0, 8.0)
    assert grading._range({"points_low": 7, "points_high": 2}, 5, 8) == (5, 5)   # the points given are inside their range
    assert grading._range({}, 5, 8) == (5, 5) and grading._range({"points_low": True, "points_high": "x"}, 5, 8) == (5, 5)


# ---------- ההערה הטכנית ועבודה שלא נבדקת ----------
NOTE = "הערה טכנית: איכות הסריקה וצורת ההגשה אינן תקניות (יש להקפיד על סריקה ישרה, בהירה ונקייה)."


def test_the_technical_note_is_kept_apart_from_the_marks():
    g = grading.parse_answer(answer(technical_note=NOTE, not_graded=False), ctx(LA4), 1)
    assert g.technical_note == NOTE and g.not_graded == "" and g.grade == 100
    assert grading.graded_notes(g, "m")["technical_note"] == NOTE and "not_graded" not in grading.graded_notes(g, "m")
    # an assignment that did not ask for it ignores the field
    g = grading.parse_answer(answer(technical_note=NOTE, not_graded=True), ctx(), 1)
    assert g.technical_note == "" and g.not_graded == "" and "technical_note" not in grading.graded_notes(g, "m")


def test_a_work_not_graded_says_what_is_wrong_and_no_scan_note_when_the_scan_is_fine():
    # הגשה 2 (15.12): 0899 כתב לא קריא ו-0345 כתב זעיר קיבלו "איכות הסריקה" והערה על סריקה תקינה
    c = ctx(LA4)
    assert "not_graded_why" in grading.schema_for(c)["required"]
    for why, text in (("illegible", "אינו קריא"), ("too_small", "קטן מדי")):
        g = grading.parse_answer(answer(technical_note=NOTE, not_graded=True, not_graded_why=why), c, 1)
        assert text in g.not_graded and g.technical_note == "" and g.grade == 0
    g = grading.parse_answer(answer(technical_note=NOTE, not_graded=True, not_graded_why="scan"), c, 1)
    assert "סריקה" in g.not_graded
    assert g.technical_note == NOTE
    # an old answer without the field: the scan reason, as before
    g = grading.parse_answer(answer(technical_note=NOTE, not_graded=True), c, 1)
    assert "סריקה" in g.not_graded


def test_a_work_too_poor_to_grade_gets_zero_and_keeps_what_was_handed_in():
    marks = [{"page": 1, "x0": 100, "y0": 100, "x1": 300, "y1": 130, "text": "שגוי", "part": "2א", "deduct": 1}]
    submitted = [True] * 8 + [False] * 9          # question 6 not handed in
    c = ctx(LA4, policy={"basis": "submission", "per_question": "any"})
    g = grading.parse_answer(answer(marks=marks, submitted=submitted, technical_note=NOTE, not_graded=True), c, 1)
    assert g.not_graded == options.NOT_GRADED_QUALITY and g.grade == 0 and g.points == [0.0] * 17
    assert g.marks == [] and all(p.page == 0 for p in g.places) and g.feedback == ""
    assert g.submitted == submitted and g.technical_note == NOTE
    grading.course_grade(g, c)
    assert g.course == 67
    assert grading.graded_notes(g, "m")["not_graded"] == options.NOT_GRADED_QUALITY


def _pdf(tmp_path, name: str, sizes: list[tuple[float, float]]):
    doc = pymupdf.open()
    for w, h in sizes:
        page = doc.new_page(width=w, height=h)
        page.insert_text((40, 60), "x = 1")
    path = tmp_path / name
    doc.save(path)
    doc.close()
    return path


def test_one_long_page_is_found_from_the_file_as_handed_in(tmp_path):
    long = _pdf(tmp_path, "long.pdf", [(600, 7850)])       # 0020: about 15,700 px tall at 1,200 wide
    pages = _pdf(tmp_path, "pages.pdf", [(595, 842)] * 3)
    mixed = _pdf(tmp_path, "mixed.pdf", [(600, 7850), (595, 842)])
    tall = _pdf(tmp_path, "tall.pdf", [(600, 1500)])        # a tall phone photo (2.5): cut as always, and graded
    assert grading.one_long_page([long], 4.0) and not grading.one_long_page([pages], 4.0)
    assert not grading.one_long_page([mixed], 4.0) and not grading.one_long_page([tall], 4.0)
    assert not grading.one_long_page([], 4.0) and not grading.one_long_page([tmp_path / "missing.pdf"], 4.0)
    assert round(grading.flattest_page([long]), 2) == 13.08


def test_a_long_page_is_read_but_not_graded(tmp_path):
    long = _pdf(tmp_path, "long.pdf", [(600, 7850)])
    pdf, _ = grading.submission_pdf([long])
    c = ctx(LA4, policy={"basis": "submission", "per_question": "any"})
    seen = []

    def ask(req):
        seen.append(req)
        pages = sum(b.get("type") == "image" for b in req["messages"][0]["content"])
        return answer(points=[8, 5, *POINTS[2:]], technical_note=NOTE, not_graded=False,
                      marks=[{"page": pages, "x0": 100, "y0": 100, "x1": 300, "y1": 130, "text": "שגוי", "part": "2ב", "deduct": 4}])

    g, out = grading.grade_one(pdf, c, ask, long_page=True)
    assert len(seen) == 1  # still read: what was handed in decides the course grade
    assert g.not_graded == options.NOT_GRADED_LONG_PAGE and g.grade == 0 and g.marks == [] and g.course == 100
    with pymupdf.open(stream=out, filetype="pdf") as doc:
        assert doc.page_count == 1 + sum(b.get("type") == "image" for b in seen[0]["messages"][0]["content"])
    # the same file under an assignment that did not decide so is graded as always
    g, _ = grading.grade_one(pdf, ctx(), ask, long_page=True)
    assert g.not_graded == "" and g.grade == 96 and len(g.marks) == 1



def test_a_long_page_split_is_graded_with_a_note_on_the_grade_page(tmp_path):
    """Nadav, 18.12 (hw6): a work handed in as one long page (a OneNote export) is cut into pages and graded, and the
    grade page asks for A4 pages next time, next to any technical note of Claude's."""
    long = _pdf(tmp_path, "long.pdf", [(600, 7850)])
    pdf, _ = grading.submission_pdf([long])
    split = {**LA4, "long_page": "split", "one_page": False}

    def ask(req):
        return answer(points=[8, 5, *POINTS[2:]], technical_note=NOTE, not_graded=False,
                      marks=[{"page": 1, "x0": 100, "y0": 100, "x1": 300, "y1": 130, "text": "שגוי", "part": "2ב", "deduct": 4}])

    g, _ = grading.grade_one(pdf, ctx(split), ask, long_page=True)
    assert g.not_graded == "" and g.grade == 96 and len(g.marks) == 1
    assert g.technical_note.startswith(options.LONG_PAGE_SPLIT_NOTE) and NOTE in g.technical_note
    g, _ = grading.grade_one(pdf, ctx(split), ask, long_page=False)  # pages as they should be: no note of ours
    assert options.LONG_PAGE_SPLIT_NOTE not in g.technical_note
    g, _ = grading.grade_one(pdf, ctx(), ask, long_page=True)  # an assignment without technical notes: as always
    assert g.technical_note == ""

def test_the_grade_page_is_drawn_with_the_note_and_without_the_exam():
    from grading import summary
    c = ctx(LA4, policy={"basis": "submission", "per_question": "any"})
    for kwargs in ({"technical_note": NOTE, "not_graded": False}, {"technical_note": NOTE, "not_graded": True}, {}):
        g = grading.parse_answer(answer(technical_note="", not_graded=False) if not kwargs else answer(**kwargs), c, 1)
        grading.course_grade(g, c)
        doc = pymupdf.open()
        doc.new_page()
        out = grading.mark_pdf(doc.tobytes(), g, c)
        with pymupdf.open(stream=out, filetype="pdf") as marked:
            assert marked.page_count == 2
    assert "מבחן" not in summary.course_text(g, c) and "לא נרשם במודל" in summary.course_text(g, c)
    assert "מבחן" in summary.course_text(g, ctx(policy={"basis": "submission", "per_question": "any"}))


def test_the_notice_takes_room_only_when_there_is_one():
    from grading import summary
    g = grading.parse_answer(answer(technical_note=NOTE, not_graded=False), ctx(LA4), 1)
    doc = pymupdf.open()
    page = doc.new_page(width=summary.W, height=summary.H)
    pen = summary._Pen(page, grading._archive())
    assert summary._notice(page, pen, 150.0, g) > 180
    g.technical_note = ""
    assert summary._notice(page, pen, 150.0, g) == 150.0


# ---------- כתב בהיר על רקע כהה ----------
def test_a_dark_page_is_sent_inverted_only_when_asked():
    from grading import render
    doc = pymupdf.open()
    page = doc.new_page(width=300, height=400)
    page.draw_rect(page.rect, color=None, fill=(0, 0, 0))
    page.insert_text((40, 80), "A^-1", fontsize=30, color=(1, 1, 1))
    light = doc.new_page(width=300, height=400)
    light.insert_text((40, 80), "A^-1", fontsize=30)
    data = doc.tobytes()

    def corner(img):
        return pymupdf.Pixmap(img.data).pixel(3, 3)[0]

    as_is = render.render_pdf(data)
    asked = render.render_pdf(data, invert_dark=True)
    assert corner(as_is[0]) < 30 and corner(asked[0]) > 225          # black background -> white
    assert corner(as_is[1]) > 225 and corner(asked[1]) > 225          # a light page is never touched


# ---------- ציון המודל לפי שאלות (per_question = "any"), הערכים של הצוות הפדגוגי להגשה 4 ----------
def test_moodle_grade_by_questions_of_assignment_4():
    def course(done: set[str], typed: bool = False) -> float:
        return grades.course_grade(LABELS, [l in done for l in LABELS], 100, zero=typed, per_question="any")
    assert course(set(LABELS)) == 100
    assert course({"2א", "4ג", "6ט"}) == 100          # one part in every question
    assert course({l for l in LABELS if not l.startswith("6")}) == 67   # question 6 missing
    assert course({"2א", "2ב", "2ג", "2ד"}) == 33     # only question 2
    assert course(set(LABELS), typed=True) == 0 and course(set()) == 0


# ---------- נקודות שירדו בלי סימון (sync_marks; הצוות הפדגוגי 1.12.2026, סעיף 3ג) ----------
SYNC = {"sync_marks": True}
TWO_OF_THREE = [{"page": 1, "x0": 100, "y0": 200, "x1": 300, "y1": 230, "text": "שגוי: det", "part": "2ד", "deduct": 1}]
ALL_THREE = TWO_OF_THREE + [{"page": 1, "x0": 100, "y0": 240, "x1": 300, "y1": 270, "text": "חסר: בדיקה", "part": "2ד", "deduct": 2}]
LOST_3_IN_2D = [8, 9, 10, 7, *POINTS[4:]]


def _images(n: int = 1):
    from grading.render import PageImage
    return [PageImage(i + 1, b"\x89PNG\r\n\x1a\n", 10, 10) for i in range(n)]


def test_points_lost_with_no_mark_are_found():
    g = grading.parse_answer(answer(LOST_3_IN_2D, marks=TWO_OF_THREE), ctx(), 1)
    assert grading.unexplained(g, ctx()) == [("2ד", 3.0, 1.0)]
    assert grading.unexplained(grading.parse_answer(answer(LOST_3_IN_2D, marks=ALL_THREE), ctx(), 1), ctx()) == []
    # a part that was not found has nowhere to carry a mark
    missing = grading.parse_answer(answer(), ctx(), 1)
    missing.points[3], missing.submitted[3] = 0.0, False
    assert grading.unexplained(missing, ctx()) == []
    # a mark that deducts in a part with full points is a mismatch too
    extra = grading.parse_answer(answer(marks=TWO_OF_THREE), ctx(), 1)
    assert grading.unexplained(extra, ctx()) == [("2ד", 0.0, 1.0)]


def test_claude_is_asked_once_to_fix_and_the_fixed_answer_is_taken():
    c, asked = ctx(SYNC), []

    def ask(req):
        asked.append(req)
        return answer(LOST_3_IN_2D, marks=ALL_THREE)

    first = answer(LOST_3_IN_2D, marks=TWO_OF_THREE)
    fixed = grading.synced_answer(first, c, _images(), ask, "claude-opus-5-5")
    assert len(asked) == 1 and fixed != first
    said = asked[0]["messages"][0]["content"][-1]["text"]
    assert "2ד: ירדו 3 נקודות, סכום ה-deduct של הסימונים 1" in said and first in said
    g = grading.parse_answer(fixed, c, 1)
    grading.flag_unexplained(g, c)
    assert g.review == "" and len(g.marks) == 2


# ---------- a half-written answer: asked for once more ----------
def _asks(*answers):
    asked, left = [], list(answers)

    def ask(req):
        asked.append(req)
        return left.pop(0)
    return ask, asked


def test_a_filler_instead_of_a_feedback_is_asked_for_again_and_never_reaches_a_student():
    good = answer()
    for filler in ("x", "...", "Test.", "?"):
        ask, asked = _asks(answer(feedback=filler), good)
        g, _ = grading.grade_one(_written_pdf(), ctx(), ask, whole=True)
        assert g.feedback == "עבודה טובה." and len(asked) == 2
        assert "חזרה חלקית" in asked[1]["messages"][0]["content"][-1]["text"]
    ask, asked = _asks(answer(feedback="x"), answer(feedback="x"))
    with pytest.raises(grading.GradingError, match="חזרה חלקית גם"):
        grading.grade_one(_written_pdf(), ctx(), ask, whole=True)
    assert len(asked) == 2
    for whole in ("עבודה טובה.", "נכון.", ""):                             # short, or none at all: as before, one request
        ask, asked = _asks(answer(feedback=whole))
        assert grading.grade_one(_written_pdf(), ctx(), ask, whole=True)[0].feedback == whole and len(asked) == 1
    ask, asked = _asks(answer(feedback="x"))                                # not asked for (the current site, the skill): as it always was
    assert grading.grade_one(_written_pdf(), ctx(), ask)[0].feedback == "x" and len(asked) == 1


def test_mistakes_with_no_note_at_all_are_asked_for_again_only_where_every_mistake_gets_a_note():
    data = json.loads(answer())
    data["questions"][0]["mistakes"] = ["סימון הכלה"]
    bare = json.dumps(data, ensure_ascii=False)
    noted = json.dumps({**data, "annotations": [{"page": 1, "x0": 100, "y0": 200, "x1": 300, "y1": 240, "text": "הערה: ∈ ולא ⊆.",
                                                 "part": LABELS[0], "deduct": 0}]}, ensure_ascii=False)
    images, every = _images(), ctx({"note_every_mistake": True})
    ask, asked = _asks(noted)
    assert grading.whole_answer(bare, every, images, ask, "m") == noted and len(asked) == 1
    ask, asked = _asks(bare)
    assert grading.whole_answer(bare, every, images, ask, "m") == bare and len(asked) == 1    # it stays: the grade is whole
    ask, asked = _asks()
    assert grading.whole_answer(bare, ctx(), images, ask, "m") == bare and not asked          # an assignment without the option
    assert grading.whole_answer(noted, every, images, ask, "m") == noted and not asked


def test_a_work_that_is_still_not_explained_goes_to_a_person():
    c, asked = ctx(SYNC), []
    first = answer(LOST_3_IN_2D, marks=TWO_OF_THREE)

    def ask(req):
        asked.append(req)
        return first if len(asked) == 1 else answer(LOST_3_IN_2D, marks=TWO_OF_THREE)

    g, _ = grading.grade_one(_blank_pdf(), c, ask)
    assert len(asked) == 2
    assert g.review_kind == "other" and "2ד: ירדו 3, הסימונים מסבירים 1" in g.review


def test_no_second_request_when_the_marks_add_up_or_the_assignment_did_not_ask():
    asked = []

    def ask(req):
        asked.append(req)
        return answer(LOST_3_IN_2D, marks=TWO_OF_THREE)

    g, _ = grading.grade_one(_blank_pdf(), ctx(), ask)     # an assignment with the old rules: as always
    assert len(asked) == 1 and g.review == ""
    asked.clear()
    grading.synced_answer(answer(LOST_3_IN_2D, marks=ALL_THREE), ctx(SYNC), _images(), ask, "m")
    assert asked == []


def test_a_failed_second_request_keeps_the_first_grading():
    def ask(req):
        raise grading.GradingError("Claude החזיר שגיאה 500")

    first = answer(LOST_3_IN_2D, marks=TWO_OF_THREE)
    assert grading.synced_answer(first, ctx(SYNC), _images(), ask, "m") == first


# ---------- צעד שחסר ואין לו סימון: הקוד מסמן "חסר" בכותרת הסעיף (נועה, 12.12) ----------
def _with_comment(raw: str, label: str, comment: str, mistakes: list[str] | None = None) -> str:
    data = json.loads(raw)
    for q in data["questions"]:
        if q["label"] == label:
            q["comment"], q["mistakes"] = comment, mistakes or []
    return json.dumps(data, ensure_ascii=False)


def _written_pdf() -> bytes:
    """A page with a line of writing in every part's place (the parts start 40 thousandths apart, from 100)."""
    doc = pymupdf.open()
    page = doc.new_page()
    for i in range(len(LABELS)):
        y = (100 + 40 * i + 25) / 1000 * page.rect.height
        page.insert_text((80, y), f"line {i}: x = 2y + 3", fontsize=14)
    return doc.tobytes()


MISSING_9 = "הוכח רק הכיוון ⇒. חסרים הכיוון ההפוך והמקרה v=0."


def test_points_lost_for_a_missing_step_get_a_missing_mark_on_the_part_heading():
    raw = _with_comment(answer(LOST_3_IN_2D, marks=TWO_OF_THREE), "2ד", MISSING_9, ["2ד.1: det", "2ד.4: רק כיוון אחד"])
    g, _ = grading.grade_one(_written_pdf(), ctx(SYNC), lambda req: raw)
    assert g.review == "" and grading.unexplained(g, ctx(SYNC)) == []
    added = [m for m in g.marks if m.text.startswith("חסר")]
    assert len(added) == 1
    m = added[0]
    assert (m.part, m.deduct, m.page, m.text) == ("2ד", 2.0, 1, "חסרים הכיוון ההפוך והמקרה v=0.")
    assert 220 - 1 <= m.y0 and m.y1 <= 260  # on the part's heading, above the next part


def test_the_missing_mark_rests_on_the_rubric_row_no_other_mark_of_the_part_has():
    raw = _with_comment(answer(LOST_3_IN_2D, marks=TWO_OF_THREE), "2ד", MISSING_9, ["2ד.1: det", "2ד.4: רק כיוון אחד"])
    g = grading.parse_answer(raw, ctx(SYNC), 1)
    g.marks[0].row = "2ד.1"
    grading.mark_missing(g, ctx(SYNC), 1)
    assert [(m.row, m.deduct) for m in g.marks] == [("2ד.1", 1.0), ("2ד.4", 2.0)]


def test_a_part_that_could_not_be_seen_or_a_wrong_step_still_goes_to_a_person():
    for comment in ("סוף החישוב והתשובה לא נראים בקובץ. חסרה התשובה.",   # unread: a person reads it (0383)
                    "שגוי: det חושב לפי שורה 2 עם סימן הפוך.",              # a wrong step needs the grader's own box
                    ""):
        raw = _with_comment(answer(LOST_3_IN_2D, marks=TWO_OF_THREE), "2ד", comment)
        g, _ = grading.grade_one(_written_pdf(), ctx(SYNC), lambda req: raw)
        assert "2ד: ירדו 3, הסימונים מסבירים 1" in g.review, comment
        assert not any(m.text.startswith("חסר") for m in g.marks), comment


def test_an_assignment_without_sync_marks_gets_no_missing_mark():
    raw = _with_comment(answer(LOST_3_IN_2D, marks=TWO_OF_THREE), "2ד", MISSING_9)
    g, _ = grading.grade_one(_written_pdf(), ctx(), lambda req: raw)
    assert [m.text for m in g.marks] == ["שגוי: det"]


def test_the_missing_note_is_the_sentence_that_says_what_is_missing():
    assert grading._missing_text("הכיוון ⇒ מלא. בכיוון ⇐ טופל רק u=0; חסר המקרה הכללי, למשל a≠0.") == "חסר המקרה הכללי, למשל a≠0."
    assert grading._missing_text("הוכח רק הכיוון ⇒") == "חסר: הוכח רק הכיוון ⇒."
    # the sentence says it already (0513), or ends at a ";" (0941)
    assert grading._missing_text("אין הוכחה: הכיוון ⇒ נטען, והכיוון ההפוך חסר.") == "אין הוכחה: הכיוון ⇒ נטען, והכיוון ההפוך חסר."
    assert grading._missing_text("התנאי t≠±2 נכון. חסרה ההופכית; יש למצוא אותה.") == "חסרה ההופכית."
# ---------- תקריבים של עמוד צפוף: "לא נראה בקובץ" מפעיל אותם, והעמוד נקרא בחלקים (נועה, 12.12, hw5 0383) ----------
def _tiny_page_pdf() -> bytes:
    """A small tablet page (455 x 588 points, as 0383) full of lines in a tiny hand, each ending on the left edge."""
    doc = pymupdf.open()
    page = doc.new_page(width=455, height=588)
    for i in range(40):
        page.insert_text((8, 20 + 14 * i), f"det(A) = (2-a)(3-a) = 0  =>  a = {i}", fontsize=5)
    return doc.tobytes()


def test_not_seen_in_the_file_counts_as_unclear():
    for said in ("סוף חישוב det והתשובה לא נראים בקובץ.", "ההופכית לא נראית בקובץ.", "השורה חתוכה בצד."):
        assert grading.UNCLEAR.search(said), said
    assert not grading.UNCLEAR.search("נכון: הוכחו שני הכיוונים.")


def test_a_dense_page_is_sent_in_overlapping_tiles_that_magnify_it():
    from grading.render import render_pdf
    pdf = _tiny_page_pdf()
    images = render_pdf(pdf, grid=True)
    shots = grading.closeups(pdf, images, [("14א", 1, 100.0), ("15א", 1, 600.0)])
    tiles = [b for b in shots if b["type"] == "image"]
    texts = [b["text"] for b in shots if b["type"] == "text"]
    assert 2 <= len(tiles) <= grading.ZOOM_TILES and len(texts) == len(tiles)
    assert any("שמאל" in t for t in texts) and any("ימין" in t for t in texts)
    assert all("14א, 15א" in t for t in texts)
    scale_page = images[0].width / 455
    for b in tiles:
        side = pymupdf.Pixmap(base64.b64decode(b["source"]["data"]))
        assert side.width * side.height <= grading.ZOOM_PIXELS * 1.02
        # every tile shows the page bigger than the page image did: a line end in a tiny hand can be read
        assert side.width / (455 * 0.55) > 1.5 * scale_page


def test_the_tiles_of_one_work_are_capped():
    from grading.render import render_pdf
    doc = pymupdf.open()
    for _ in range(8):
        doc.new_page(width=455, height=588).insert_text((10, 30), "x", fontsize=5)
    pdf = doc.tobytes()
    images = render_pdf(pdf, grid=True)
    shots = grading.closeups(pdf, images, [(f"{n}א", n, 0.0) for n in range(1, 9)])
    assert len([b for b in shots if b["type"] == "image"]) == grading.ZOOM_TILES


def test_a_work_it_could_not_see_is_asked_again_with_the_tiles():
    from grading.render import render_pdf
    pdf = _tiny_page_pdf()
    data = json.loads(answer(LOST_3_IN_2D))
    data["questions"][3]["comment"] = "סוף חישוב det והתשובה לא נראים בקובץ."
    first = json.dumps(data, ensure_ascii=False)
    asked = []

    def ask(req):
        asked.append(req)
        return answer()

    got = grading.zoomed_answer(first, pdf, ctx(), render_pdf(pdf, grid=True), ask, "claude-opus-5-5")
    assert got == answer() and len(asked) == 1
    content = asked[0]["messages"][0]["content"]
    assert sum(b["type"] == "image" for b in content) > 1 and "2ד" in content[-1]["text"]


def test_a_missing_note_the_drawing_could_not_place_goes_on_the_heading_with_its_own_words():
    # the grader put its "חסר" box where the missing step should have been, an empty spot (hw5 0554, 12.12)
    blank_spot = [{"page": 1, "x0": 300, "y0": 930, "x1": 600, "y1": 960, "text": "חסר: הכיוון ההפוך", "part": "2ד",
                   "deduct": 3}]
    raw = answer(LOST_3_IN_2D, marks=blank_spot)
    doc = pymupdf.open()
    page = doc.new_page()
    for i in range(5):  # writing only at the top: nothing near the empty spot to tie the box to
        page.insert_text((80, (100 + 40 * i + 25) / 1000 * page.rect.height), f"line {i}: x = 2y + 3", fontsize=14)
    g, _ = grading.grade_one(doc.tobytes(), ctx(SYNC), lambda req: raw)
    assert g.review == "" and grading.unexplained(g, ctx(SYNC)) == []
    got = [m for m in g.marks if m.part == "2ד"]
    assert [(m.text, m.deduct) for m in got] == [("חסר: הכיוון ההפוך", 3.0)]
    assert got[0].y0 < 300  # on the part's heading, not the empty spot


def test_the_zoom_may_fix_a_part_it_now_sees_written():
    assert "שהוא כתוב: בודקים אותו מחדש" in options.ZOOM_ASK


def _blank_pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((60, 100), "A^-1 = ...", fontsize=20)
    return doc.tobytes()


# ---------- עמוד הציון: "-3" שנגע ב-"0/3", והחלק התחתון שהוקטן עד שלא נקרא ----------
def _cell_text(width: float, it: dict) -> str:
    from grading import summary
    doc = pymupdf.open()
    page = doc.new_page(width=summary.W, height=summary.H)
    summary._cell(page, summary._Pen(page, grading._archive()), pymupdf.Rect(100, 100, 100 + width, 122), it)
    return " ".join(page.get_text().replace("\xad", "-").split())   # the minus comes back as a soft hyphen


def test_the_points_lost_never_run_into_the_points_given():
    from grading import summary
    zero = {"kind": "zero", "sec": "א", "p": 0.0, "full": 3.0}
    assert "-3" in _cell_text(70, zero) and "0" in _cell_text(70, zero)
    narrow = _cell_text(34, zero)            # no room for both: the points alone, never "-30/3"
    assert "-3" not in narrow and "0" in narrow and "/3" in narrow
    doc = pymupdf.open()
    page = doc.new_page(width=summary.W, height=summary.H)
    pen = summary._Pen(page, grading._archive())
    summary._cell(page, pen, pymupdf.Rect(100, 100, 156, 122), zero)   # the narrowest cell of the map (9 parts in a row)
    spans = sorted((s["bbox"][0], s["bbox"][2], s["text"].replace("\xad", "-")) for b in page.get_text("dict")["blocks"]
                   for l in b.get("lines", []) for s in l["spans"] if s["text"].strip())
    lost = next(s for s in spans if s[2].strip().startswith("-"))
    after = min(s[0] for s in spans if s[0] > lost[0] and not s[2].strip().startswith("-"))
    assert after - lost[1] >= summary.CELL_GAP - 1


def test_the_lower_part_of_the_grade_page_stays_readable_under_the_note():
    labels = [f"{q}{s}" for q in (9, 10, 13, 14, 16, 19, 21) for s in "אבג"] + ["21ד"]   # 22 parts in 7 questions, as LA3
    c = grading.Context("הגשה 3", "אלגברה לינארית", [grading.Question(l, 5) for l in labels],
                        policy={"basis": "submission", "per_question": "any"}, options=options.read({options.KEY: LA4}))
    n = len(labels)
    g = grading.Graded([5.0 if i % 3 else 4.0 for i in range(n)], ["ההכרעה נכונה, אבל חסרה דוגמה מפורשת של מערכת"] * n, 90,
                       "הדירוגים נעשו בצורה נכונה.\nמה לתקן:\n" + "\n".join(f"- {l}: חסרה דוגמה מפורשת." for l in labels[:6]),
                       [], places=[grading.Mark(0, 0, 0, 0, 0, l) for l in labels], submitted=[True] * n,
                       mistakes=[[] for _ in labels])
    g.technical_note = NOTE * 2
    grading.course_grade(g, c)
    doc = pymupdf.open()
    doc.new_page()
    with pymupdf.open(stream=grading.mark_pdf(doc.tobytes(), g, c), filetype="pdf") as marked:
        sizes = [s["size"] for b in marked[0].get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"]]
    assert min(sizes) >= 5.0   # before: the table under the map was drawn at 4.3 points


# ---------- ההערות על העבודה מיושרות לימין (הערת המרצה, 1.12.2026, סעיף 3ב) ----------
def test_every_line_of_a_note_on_the_work_ends_at_the_same_right_edge():
    doc = pymupdf.open()
    page = doc.new_page()
    rect = pymupdf.Rect(150, 200, 420, 300)
    assert grading._write(page, rect, grading._html("שגוי: H1 = x-y+3z=1 בשורה הראשונה של הסעיף\nנכון: H1: x-y+3z=1", 12), None,
                          backdrop=False, bar=False)
    rows: dict[int, float] = {}
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if s["text"].strip():
                    key = round(s["origin"][1])
                    rows[key] = max(rows.get(key, 0.0), s["bbox"][2])
    assert len(rows) >= 2 and max(rows.values()) - min(rows.values()) < 1.5
    assert abs(max(rows.values()) - (rect.x1 - grading.NOTE_EDGE)) < 1.5


# ---------- כללי ההערות של המרצה (sound_notes; חמש עבודות של הגשה 4, 1.12.2026) ----------
def test_the_lecturers_note_rules_reach_only_an_assignment_that_asks():
    s = grading.system_for(ctx({"sound_notes": True}))
    for phrase in ("כיוון הגרירה", "תשובה נכונה ומנומקת לא מקבלת הערה", "R2-R1→R2", "משפט במילים", "באמת שגויה מתמטית"):
        assert phrase in s
    assert "<<" not in s and "כיוון הגרירה" not in grading.SYSTEM
    assert "כיוון הגרירה" in grading.system_for(ctx(dict(options.STANDARD)))
    assert "כיוון הגרירה" not in grading.system_for(ctx({"repeat_notes": "full"}))


def test_the_judges_brief_on_notes_is_in_the_skill():
    skill = Path(grading.__file__).resolve().parents[1] / ".claude" / "skills" / "rubric-to-grader-factory"
    brief = (skill / "references" / "brief-notes.md").read_text(encoding="utf-8")
    assert "Is it mathematically true?" in brief and "R2-R1→R2" in brief
    assert "references/brief-notes.md" in (skill / "SKILL.md").read_text(encoding="utf-8")


# ---------- יישור לימין, נמדד על הדיו עצמו, בכל מערכת הפעלה (ההערות שהמרצה צילם) ----------
LECTURER_NOTES = ["שגוי: הפיכה ⇒ רק x=0\nנכון: רק x=0 ⇒ הפיכה",
                  "שגוי: אינסוף פתרונות ⇒ A לא הפיכה\nנכון: A לא הפיכה ⇒ אינסוף פתרונות",
                  "שגוי: הפיכה ⇒ קנונית I3\nנכון: אין שורת אפסים בקנונית ⇒ הפיכה",
                  "הערה: ההסבר המלא: פתרון יחיד ⇒ אין משתנים חופשיים ⇒ A הפיכה."]


def _ink_right_edges(text: str, size: float, bold: bool, width: float) -> list[float]:
    import numpy as np
    doc = pymupdf.open()
    page = doc.new_page()
    rect = pymupdf.Rect(330 - width, 100, 330, 260)
    if not grading._write(page, rect, grading._html(text, size, bold=bold), None, backdrop=False, bar=False):
        return []
    pix = page.get_pixmap(matrix=pymupdf.Matrix(4, 4), colorspace=pymupdf.csGRAY)
    ink = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)[:, :pix.width] < 200
    rows = np.flatnonzero(ink.any(1))
    lines, start, prev = [], rows[0], rows[0]
    for r in rows[1:]:
        if r - prev > 3:
            lines.append((start, prev))
            start = r
        prev = r
    lines.append((start, prev))
    return [float(np.flatnonzero(ink[a:b + 1].any(0))[-1]) / 4 for a, b in lines]


@pytest.mark.parametrize("text", LECTURER_NOTES)
def test_the_lines_of_a_note_start_at_the_same_right_edge_on_the_page_itself(text):
    if grading._FONT is None:
        pytest.skip("no Hebrew font on this computer")
    for bold in (False, True):
        for size in (9.6, 12.0, 14.3):
            for width in (120, 180, 260):
                edges = _ink_right_edges(text, size, bold, width)
                assert len(edges) >= 2 or width == 260
                # two columns at most: the labels ("שגוי:", "נכון:") at the right edge, and under them, indented, the
                # lines that continue a label's text. Inside a column the ink differs by the letters' shape only
                first = [e for e in edges if max(edges) - e <= 2.0]
                under = [e for e in edges if max(edges) - e > 2.0]
                assert first and (not under or max(under) - min(under) <= 2.0), (bold, size, width, edges)
                assert 330 - grading.NOTE_EDGE - max(edges) <= 2.5      # and the block sits by the bar on its right


# ---------- חץ בין מילים בעברית מצביע לכיוון הקריאה (המרצה, 1.12.2026: "חץ הפוך") ----------
def _pieces(text: str) -> list[tuple[str, bool]]:
    from grading import rtl
    return [(p.text, p.ltr) for word in rtl.layout(text, 999).lines[0] for p in word]


def test_an_arrow_between_hebrew_words_points_the_way_the_sentence_is_read():
    from grading import rtl
    left = {"⇐", "⟸"}        # the long arrow when this computer's fonts have it
    got = _pieces("שגוי: הפיכה ⇒ רק x=0")
    assert [t for t, _ in got][:2] == ["שגוי:", "הפיכה"] and got[2][0] in left and got[-1] == ("x=0", True)
    # an arrow after an expression leads to the Hebrew after it: it is the sentence's, not the expression's
    got = _pieces("נכון: רק x=0 ⇒ הפיכה")
    assert ("x=0", True) in got and got[3][0] in left and got[-1] == ("הפיכה", False)
    assert sum(t in left for t, _ in _pieces("פתרון יחיד ⇒ אין משתנים חופשיים ⇒ A הפיכה.")) == 2
    assert all(t not in ("⇒", "⟹") for t, _ in _pieces("אינסוף פתרונות ⇒ A לא הפיכה"))
    # an arrow written to the left already points back when read: mirrored the same way
    assert any(t in ("⇒", "⟹") for t, _ in _pieces("הפיכה ⇐ רק הפתרון הטריוויאלי"))
    assert rtl.ARROWS


def test_an_arrow_inside_an_expression_stays_as_written():
    assert ("R2-R1→R2", True) in _pieces("יש לכתוב R2-R1→R2, עם חץ")
    assert ("x=0 ⇒ y=1", True) in _pieces("אם x=0 ⇒ y=1 אז סיימנו")
    both = _pieces("A הפיכה ⇔ אין שורת אפסים")
    assert any(t in ("⇔", "⟺") for t, _ in both)   # an equivalence reads the same both ways


# ---------- הערה שנראית כמו כתב של מתרגל מסודר: תווית מודגשת, טור אחד לטקסט, קבוצה שלמה ----------
def test_a_set_written_with_dots_is_seen_whole():
    from grading import rtl
    for text, whole in (("חסר: { … | t,s∈ℝ}", "{ … | t,s∈ℝ}"), ("הערה: יש לכתוב { … | t∈ℂ}", "{ … | t∈ℂ}"),
                        ("חסר: {(2-3t, t, 4) | t∈ℂ}", "{(2-3t, t, 4) | t∈ℂ}"), ("התשובה A={ … | t∈ℝ} חסרה", "A={ … | t∈ℝ}")):
        pieces = [(p.text, p.ltr) for word in rtl.layout(text, 999).lines[0] for p in word]
        assert (whole, True) in pieces, pieces
    # 814 notes of LA3 were drawn "{| t∈ℝ … }": the opening brace stayed in the Hebrew and the dots moved


def test_the_label_is_bold_and_the_text_stands_in_one_column():
    from grading import rtl
    lay = rtl.layout("שגוי: הפיכה ⇒ קנונית I3\nנכון: אין שורת אפסים בקנונית ⇒ הפיכה", 12, labels=True)
    labels = [line[0][0] for line in lay.lines if line[0][0].text in rtl.LABELS]
    assert [p.text for p in labels] == ["שגוי:", "נכון:"] and all(p.bold for p in labels)
    assert labels[0].w == labels[1].w                      # one width, so the text after both starts at one place
    assert max(lay.widths) <= 12 + 1e-6 and not any(lay.indents)
    # the same number of lines as without the labels' look: a note never grows taller for it
    plain = rtl.layout("שגוי: הפיכה ⇒ קנונית I3\nנכון: אין שורת אפסים בקנונית ⇒ הפיכה", 12)
    assert len(plain.lines) == len(lay.lines)
    # without labels (the grade page, anything that is not a note on the work) nothing changes
    assert not any(p.bold for line in plain.lines for word in line for p in word)
    # a label alone is not a label of anything
    assert not any(p.bold for line in rtl.layout("הערה:", 12, labels=True).lines for word in line for p in word)


def test_the_bar_on_the_right_stays_inside_the_notes_place():
    doc = pymupdf.open()
    page = doc.new_page()
    rect = pymupdf.Rect(150, 200, 420, 260)
    assert grading._write(page, rect, grading._html("חסר: מי המשתנים החופשיים ומי התלויים.", 12), None, backdrop=False)
    drawn = [d["rect"] for d in page.get_drawings()]
    assert len(drawn) == 1 and abs(drawn[0].x1 - rect.x1) < 0.1 and drawn[0].width <= grading.NOTE_BAR + 0.1
    xs = [s["bbox"][2] for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"] if s["text"].strip()]
    assert max(xs) <= drawn[0].x0 + 0.5 and min(s for s in xs) > rect.x0


# ---------- הכרעות 3.12.2026 (grade-linear-4 v47) ----------
def test_the_standard_doubt_is_three_points_and_typed_is_only_a_solution_not_written():
    # doubt 5 (3.12) became 3, final (the team, 7.12)
    assert options.STANDARD["doubt_points"] == 3 and options.STANDARD["typed_rule"] == "not_written"
    assert options.DEFAULTS["typed_rule"] == "typed_answer"  # assignments 0, 1, 3 stay as they were
    s = grading.system_for(ctx({"typed_rule": "not_written"}))
    assert "צילום ודאי של פתרון שהסטודנט לא כתב" in s and "הקליד בעצמו" in s
    assert "ולו בסעיף אחד" not in s and "מתעלמים" in s and "רובה צילומים" in s  # המרצה, 14.12
    assert "typed: true כשתשובה של הסטודנט" not in s
    assert "typed: true כשתשובה של הסטודנט" in grading.system_for(ctx())
    with pytest.raises(options.BadOptions):
        options.read({options.KEY: {"typed_rule": "typed"}})


def test_a_solution_the_student_did_not_write_is_not_graded():
    policy = {"basis": "submission", "per_question": "share"}
    c = ctx({**LA4, "typed_rule": "not_written"}, policy=policy)
    marks = [{"page": 1, "x0": 100, "y0": 100, "x1": 300, "y1": 140, "text": "שגוי: x", "part": "2א", "deduct": 2}]
    g = grading.parse_answer(answer(marks=marks, typed=True, technical_note="", not_graded=False), c, 1)
    assert g.not_graded == options.NOT_GRADED_TYPED and g.grade == 0 and g.marks == [] and set(g.points) == {0.0}
    grading.course_grade(g, c)
    assert g.course == 0 and g.course_why == "הפתרון אינו בכתב ידו של הסטודנט"
    # a work that is not typed is graded as usual
    g = grading.parse_answer(answer(marks=marks, technical_note="", not_graded=False), c, 1)
    assert not g.not_graded and g.grade == 100 and len(g.marks) == 1
    # under the old rule a typed work is graded, and only the course grade is 0
    c_old = ctx(LA4, policy=policy)
    g = grading.parse_answer(answer(typed=True, technical_note="", not_graded=False), c_old, 1)
    assert not g.not_graded and g.grade == 100
    grading.course_grade(g, c_old)
    assert g.course == 0 and g.course_why == "העבודה מוקלדת, וההגשה צריכה להיות בכתב יד"


def test_a_photo_of_the_whole_solution_gets_one_note_on_the_grade_page():
    # the lecturer, 14.12.2026: a work with photos is graded by its handwriting; pasted whole pages: the note on the grade page
    policy = {"basis": "submission", "per_question": "share"}
    c = ctx({**LA4, "typed_rule": "not_written"}, policy=policy)
    assert "pasted" in grading.schema_for(c)["required"]
    assert "pasted" not in grading.schema_for(ctx(LA4))["properties"]
    g = grading.parse_answer(answer(typed=False, pasted=True, technical_note="", not_graded=False), c, 1)
    assert g.pasted_note == options.PASTED_NOTE and not g.not_graded and g.grade == 100
    g = grading.parse_answer(answer(typed=False, pasted=False, technical_note="", not_graded=False), c, 1)
    assert g.pasted_note == ""
    g = grading.parse_answer(answer(typed=True, pasted=True, technical_note="", not_graded=False), c, 1)
    assert g.not_graded == options.NOT_GRADED_TYPED and g.pasted_note == ""  # not graded: the reason says it all


def test_a_doubt_with_no_reason_shows_each_parts_comment():
    c = ctx({"manual_review": "doubt"})
    low = [0, 9, 10, 10, 9, 9, 9, 9, *[3] * 9]
    data = json.loads(answer(low=low))
    data["questions"][0]["comment"] = "לא ברור אם ההופכית חושבה"
    g = grading.parse_answer(json.dumps(data, ensure_ascii=False), c, 1)
    assert g.review.endswith("2א: לא ברור אם ההופכית חושבה") and g.review_kind == "uncertain"
    g = grading.parse_answer(answer(low=low), c, 1)
    assert g.review.endswith("(הבודק לא כתב מה הספק.)")


# ---------- the final quality gate (the user, 9.12) ----------
def test_a_single_page_twice_as_tall_as_a4_is_one_long_page(tmp_path):
    single = _pdf(tmp_path, "single.pdf", [(600, 1800)])      # 3.0: more than 2 x 1.414
    photo = _pdf(tmp_path, "photo.pdf", [(600, 1500)])       # 2.5: a tall phone photo, graded as always
    two = _pdf(tmp_path, "two.pdf", [(600, 1800)] * 2)        # two such pages: a page per question, not one long page
    assert grading.one_long_page([single], 4.0)
    assert not grading.one_long_page([photo], 4.0) and not grading.one_long_page([two], 4.0)
    assert options.NOT_GRADED_LONG_PAGE == "העבודה הוגשה כדף אחד ארוך בניגוד להנחיות ההגשה, ולכן הציון הוא 0."


def test_a_part_the_grader_could_not_read_is_read_again_on_a_close_up(tmp_path):
    pdf, _ = grading.submission_pdf([_pdf(tmp_path, "w.pdf", [(595, 842)] * 2)])
    c = ctx(LA4)
    seen = []

    def ask(req):
        seen.append(req)
        if len(seen) == 1:  # the first answer could not read 2ב
            a = json.loads(answer(points=[8, 0, *POINTS[2:]]))
            a["questions"][1].update(comment="הכתב מטושטש ולא קריא", page=2, y0=300)
            return json.dumps(a, ensure_ascii=False)
        return answer(points=[8, 9, *POINTS[2:]])

    g, _ = grading.grade_one(pdf, c, ask)
    assert len(seen) == 2 and g.points[1] == 9
    extra = seen[1]["messages"][0]["content"]
    assert any(b.get("type") == "text" and "תקריב של עמוד 2, סעיפים 2ב:" in b["text"] for b in extra)
    assert "2ב" in extra[-1]["text"] and "זום" in extra[-1]["text"]
    seen.clear()
    grading.grade_one(pdf, c, lambda req: seen.append(req) or answer())  # nothing unclear: one request only
    assert len(seen) == 1


def test_a_long_dash_never_reaches_the_page():
    from grading.factory import notetext
    assert notetext.no_long_dash("עבודה טובה — כמעט הכול נכון") == "עבודה טובה, כמעט הכול נכון"
    assert notetext.no_long_dash("נכון – אבל חסר נימוק") == "נכון, אבל חסר נימוק"
    assert notetext.no_long_dash("סעיפים 8ב–8ה, שאלות 3–5") == "סעיפים 8ב-8ה, שאלות 3-5"
    g = grading.parse_answer(answer(feedback="נכון — כמעט הכול", marks=[
        {"page": 1, "x0": 100, "y0": 100, "x1": 300, "y1": 130, "text": "שגוי: x — נכון: y", "part": "2א", "deduct": 0}]), ctx(), 1)
    grading.clean_text(g, ctx())  # an assignment without note_style gets it too
    assert "—" not in g.feedback and all("—" not in m.text for m in g.marks)


def test_what_the_checklist_could_not_put_right_blocks_the_work(monkeypatch):
    # the final quality gate (9.12): until then a line left after the fixes was written down and the work went out
    g = grading.parse_answer(answer(), ctx(LA4), 1)
    left = {"boxes": [{"kind": "box_off_page", "what": "מלבן מחוץ לעמוד 2", "severity": 2, "section": "2א"}]}
    monkeypatch.setattr(grading, "_release_findings", lambda *a: (set(), left))
    monkeypatch.setattr(grading, "_release_fixes", lambda *a: [])
    g, _ = grading.release_check([], b"", b"", g, ctx(LA4))
    assert g.blocked == ["boxes: מלבן מחוץ לעמוד 2"]
    monkeypatch.setattr(grading, "_release_findings", lambda *a: (set(), {}))
    g, _ = grading.release_check([], b"", b"", grading.parse_answer(answer(), ctx(LA4), 1), ctx(LA4))
    assert g.blocked == []


def test_a_note_with_no_clean_place_goes_to_the_grade_page_and_never_to_a_person():
    g = grading.parse_answer(answer(marks=[
        {"page": 1, "x0": 100, "y0": 100, "x1": 300, "y1": 130, "text": "שגוי: det A=4", "part": "2א", "deduct": 1},
        {"page": 1, "x0": 100, "y0": 400, "x1": 300, "y1": 430, "text": "הערה: אחרת", "part": "2ב", "deduct": 0}]), ctx(LA4), 1)
    failed = {"notes_place": [{"kind": "note_place_over_writing", "what": "עמ' 1: הערה על כתב היד (9% כתב מתחתיה)",
                               "severity": 2, "section": "2א"}]}
    assert grading._last_resort(g, failed) == 1
    assert g.lost == ["עמוד 1: שגוי: det A=4"] and g.marks[0].text == "" and g.marks[0].deduct == 1
    assert g.marks[1].text == "הערה: אחרת"


def test_the_same_note_with_no_deduction_is_written_once_per_work():
    g = grading.parse_answer(answer(marks=[
        {"page": 2, "x0": 100, "y0": 100, "x1": 300, "y1": 130, "text": "הערה: הסבר מיותר, דוגמה מספיקה", "part": "2ב", "deduct": 0},
        {"page": 1, "x0": 100, "y0": 400, "x1": 300, "y1": 430, "text": "הערה: הסבר מיותר, דוגמה מספיקה.", "part": "2א", "deduct": 0},
        {"page": 2, "x0": 100, "y0": 500, "x1": 300, "y1": 530, "text": "הערה: הסבר מיותר, דוגמה מספיקה", "part": "2ב", "deduct": 1}]), ctx(LA4), 2)
    grading.once_per_work(g, ctx(LA4))
    assert [(m.part, m.deduct) for m in g.marks] == [("2א", 0), ("2ב", 1)]


def test_a_fraction_ends_at_an_arrow():
    from grading import rtl
    assert [m.group(0) for m in rtl._FRACTION.finditer("R₂/3→R₂")] == ["R₂/3"]


def test_a_number_over_a_number_before_a_letter_is_a_coefficient():
    from grading import rtl
    out = rtl._with_matrices("u₁=1/3w₁+2/3w₂")
    fracs = [rtl._MAT[c] for c in out if c in rtl._MAT]
    assert [(f.num, f.den) for f in fracs] == [("1", "3"), ("2", "3")]
    assert "w₁" in out and "w₂" in out
    # a letter over a group, and a bare number over a number, are as before
    assert [(rtl._MAT[c].num, rtl._MAT[c].den) for c in rtl._with_matrices("α/(α-1)") if c in rtl._MAT] == [("α", "α-1")]
    assert [(rtl._MAT[c].num, rtl._MAT[c].den) for c in rtl._with_matrices("x=1/3") if c in rtl._MAT] == [("1", "3")]
