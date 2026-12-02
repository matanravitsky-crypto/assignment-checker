"""The pedagogical team's five gaps in the skeleton (2026-12-02), as grading options of every new skill
(grading/options.py): a mistake recorded by its rubric row's id, every mistake marked with a note, "the first time" in
a fixed order, and an anchor on every mark so the box does not sit on a similar expression next to the right one.
Manual review (the third gap) is tested in test_options.py."""
from __future__ import annotations

import json
from dataclasses import replace

from grading import locate, options
from grading import grade as grading
from tests.grading.test_options import answer, ctx

RUBRIC = """## חלק א
- **[G.6] סימון מתמטי (מונה לכל המטלה):** מינוס 1 בפעם הראשונה במטלה, אחר כך הערה בלבד.
- **[H.11] שורה או טענה שגויה לצד תשובה נכונה (X.1):** מינוס 1 בפעם הראשונה.

### שאלה 4
| מזהה | טעות | ניכוי | נוסח על העבודה |
|---|---|---|---|
| 4א.1 | רק דירוג של שתיהן ל-`I`, בלי ניסיון לכתוב סדרה (21/30) | 2 | חסר: סדרה מפורשת |
| 4א.3א | סדרה בכיוון ההפוך | 1 | שגוי: סדרה מ-B ל-A |
| 4ב.1 | "לא" בלי נימוק (0310) | 1 | חסר: נימוק |

| שלב | נק' |
|---|---|
| דירוג | 2 |
"""
NEW = {"row_ids": True, "note_every_mistake": True, "first_by_order": True, "anchors": True}


def with_rubric(opts: dict | None = None) -> grading.Context:
    return replace(ctx(opts), rubric_text=RUBRIC)


def mark(part: str, y: int = 100, **more) -> dict:
    return {"page": 1, "x0": 100, "y0": y, "x1": 300, "y1": y + 30, "text": "שגוי: det(A)=0", "part": part, "deduct": 1, **more}


# ---------- what Claude reads ----------
def test_the_new_rules_reach_only_an_assignment_that_asks():
    for name, said in (("row_ids", "כל טעות נרשמת לפי מזהה השורה שלה"), ("note_every_mistake", "כל טעות מסומנת (כלל קבוע"),
                       ("first_by_order", "הפעם הראשונה (כלל קבוע)"), ("anchors", "- anchor:")):
        s = grading.system_for(ctx({name: True}))
        assert said in s and "<<" not in s and said not in grading.SYSTEM
        assert all(other not in s for n, other in (("row_ids", "- row:"), ("anchors", "- anchor:")) if n != name)


def test_every_mistake_marked_replaces_the_sentences_that_forbid_a_free_note():
    s = grading.system_for(ctx({"note_every_mistake": True}))
    assert "לא כותבים הערה מדעתכם" not in s and "הערה או ניכוי שבאו מדעתכם ולא מהמחוון: מוחקים" not in s
    assert "ניכוי שבא מדעתכם ולא מהמחוון: מוחקים" in s  # a deduction still needs a row
    assert "לא על סגנון" in s and "גם כשלא יורדות עליה נקודות" in s


def test_a_new_skill_gets_all_of_them():
    assert all(options.STANDARD[name] is True for name in NEW)
    s = grading.system_for(ctx(options.STANDARD))
    assert "<<" not in s and "- row:" in s and "- anchor:" in s


def test_the_schema_asks_for_row_and_anchor_only_when_asked():
    item = grading.schema_for(ctx(NEW))["properties"]["annotations"]["items"]
    assert {"row", "anchor"} <= set(item["required"]) and item["properties"]["anchor"] == {"type": "string"}
    assert "row" not in grading.SCHEMA["properties"]["annotations"]["items"]["properties"]
    only_rows = grading.schema_for(ctx({"row_ids": True}))["properties"]["annotations"]["items"]
    assert "row" in only_rows["required"] and "anchor" not in only_rows["properties"]
    both = grading.schema_for(ctx({**NEW, "technical_note": True}))
    assert "technical_note" in both["required"] and "row" in both["properties"]["annotations"]["items"]["required"]


# ---------- a mistake recorded by its row ----------
def test_the_rubric_rows_with_an_id_are_read():
    ids = grading.rubric_ids(RUBRIC)
    assert list(ids) == ["G.6", "H.11", "4א.1", "4א.3א", "4ב.1"]
    assert ids["4א.1"] == "רק דירוג של שתיהן ל-I, בלי ניסיון לכתוב סדרה (21/30)"
    assert ids["H.11"] == "שורה או טענה שגויה לצד תשובה נכונה (X.1)"
    assert grading.rubric_ids("| טעות | רגיל |\n|---|---|\n| חסר נימוק | 2 |") == {}


def test_one_row_is_one_name_however_the_grader_wrote_it():
    ids = grading.rubric_ids(RUBRIC)
    want = "4א.1: רק דירוג של שתיהן ל-I, בלי ניסיון לכתוב סדרה (21/30)"
    for wrote in ("4א.1", "[4א.1]", "4א.1: רק דירוג, בלי סדרה", "4א.1 - לא כתב סדרה", "§4א.1.",
                  "רק דירוג של שתיהן ל-`I`, בלי ניסיון לכתוב סדרה (21/30)"):
        assert grading._mistakes([wrote], (), ids) == [want], wrote
    assert grading._mistakes(["4א.1", "[4א.1]"], (), ids) == [want]
    assert grading._mistakes(["H.11"], (), ids) == ["H.11: שורה או טענה שגויה לצד תשובה נכונה (X.1)"]
    # no such row: never guessed, and counted under one name, whatever the grader called it
    assert grading._mistakes(["7ג.9", "ניסוח חופשי", "4א.1"], (), ids) == [grading.NO_ROW, want]
    assert grading._mistakes(["ניסוח חופשי"], ()) == ["ניסוח חופשי"]  # a rubric with no ids: as before


def test_a_mark_carries_its_row_and_the_part_is_counted_under_it():
    marks = [mark("4א", row="שורה 4א.3א"), mark("4ב", 200, row="H.11"), mark("4ג", 300, row="אין"), mark("4ד", 400)]
    g = grading.parse_answer(answer(marks=marks), with_rubric(NEW), 1)
    assert [m.row for m in g.marks] == ["4א.3א", "H.11", "", ""]
    labels = [q.label for q in with_rubric().questions]
    assert g.mistakes[labels.index("4א")] == ["4א.3א: סדרה בכיוון ההפוך"]
    assert g.mistakes[labels.index("4ב")] == ["H.11: שורה או טענה שגויה לצד תשובה נכונה (X.1)"]
    assert g.mistakes[labels.index("4ג")] == []
    notes = grading.graded_notes(g, "m")
    assert notes["marks"][0]["row"] == "4א.3א" and "row" not in notes["marks"][3]


def test_an_assignment_that_did_not_ask_is_recorded_as_before():
    g = grading.parse_answer(answer(marks=[mark("4א", row="4א.1", anchor="x")]), with_rubric(), 1)
    assert g.marks[0].row == "" and g.marks[0].anchor == "" and g.mistakes[4] == []
    assert set(grading.graded_notes(g, "m")["marks"][0]) == {"page", "x0", "y0", "x1", "y1", "text", "part", "deduct"}


# ---------- the anchor and the zoom pass ----------
def test_the_anchor_reaches_the_zoom_pass_with_its_rule():
    g = grading.parse_answer(answer(marks=[mark("4א", anchor="המטריצה  השלישית בסעיף, שורה 2: 0 1 -3 | 5"), mark("4ב", 200, anchor="")]),
                             with_rubric(NEW), 1)
    assert g.marks[0].anchor == "המטריצה השלישית בסעיף, שורה 2: 0 1 -3 | 5"
    crops = [locate.Crop(1, 0, 1, (0, 0, 1000, 1000), b""), locate.Crop(2, 1, 1, (0, 0, 1000, 1000), b"")]
    texts = [c["text"] for c in locate.build_request(crops, g.marks, "m")["messages"][0]["content"] if c["type"] == "text"]
    assert locate.ANCHOR_INTRO in texts[0]
    assert texts[1].endswith("במקום כתוב: «המטריצה השלישית בסעיף, שורה 2: 0 1 -3 | 5»") and "במקום כתוב" not in texts[2]
    plain = locate.build_request(crops[1:], g.marks, "m")["messages"][0]["content"][0]["text"]
    assert locate.ANCHOR_INTRO not in plain  # a submission with no anchors is asked exactly as before


def test_the_similar_matrix_next_to_the_right_one_is_not_taken():
    m = grading.Mark(1, 0, 0, 10, 10, "שגוי: טעות חשבון בשורה 2", anchor="המטריצה השלישית בסעיף, שורה 2: 0 1 -3 | 5")
    assert locate.anchor_quote(m.anchor) == "0 1 -3 | 5"
    assert locate.fits(m, "(0 1 -3 | 5)", locate.WRONG_LINE)
    assert not locate.fits(m, "R2-2R1→R2", locate.WRONG_LINE)
    assert locate.fits(grading.Mark(1, 0, 0, 10, 10, "חסר: מסקנה"), "כל דבר", locate.WRONG_LINE)  # nothing to tell by
    assert locate.anchor_quote("x") == "" and locate.anchor_quote("כן") == "כן"


def _page_pdf() -> bytes:
    import pymupdf
    doc = pymupdf.open()
    doc.new_page()
    return doc.tobytes()


def test_a_box_the_close_up_moved_onto_other_writing_goes_back():
    """LA3 0552 13ב: the note on "x=0" was moved 300 points down, onto the last word of the next part."""
    m = grading.Mark(1, 300, 300, 400, 330, "הערה: x=0 אינו פתרון", "13ב", 0, anchor="X=0")
    plain = grading.Mark(1, 300, 500, 400, 530, "חסר: מסקנה", "13ג", 1)
    asked = []

    def ask(req):
        asked.append(req)
        if len(asked) == 1:  # the close-up: both "found", the first one on other writing
            return json.dumps({"boxes": [{"i": 1, "found": True, "x0": 400, "y0": 900, "x1": 500, "y1": 950, "read": "ולכן"},
                                         {"i": 2, "found": True, "x0": 400, "y0": 500, "x1": 600, "y1": 540, "read": "ולכן"}]})
        return json.dumps({"boxes": [{"i": 1, "found": False, "x0": 0, "y0": 0, "x1": 0, "y1": 0, "read": ""}]})

    out = locate.relocate(_page_pdf(), [m, plain], ask, grading.Mark, "m")
    assert (out[0].x0, out[0].y0, out[0].x1, out[0].y1) == (300, 300, 400, 330)   # back where the grader put it
    assert (out[1].x0, out[1].y0) != (300, 500)                                    # no anchor: placed as before
    assert len(asked) == 2 and "חיתוך 1" in asked[1]["messages"][0]["content"][1]["text"]  # and a tall view was tried


def test_the_zoom_pass_keeps_what_the_mark_carries():
    m = grading.Mark(1, 100, 100, 300, 130, "שגוי: 5", "4א", 1, row="4א.1", anchor="שורה 2: 0 1 5")
    crop = locate.Crop(1, 0, 1, (0, 0, 1000, 1000), b"", (1000, 1000))
    out, moved = locate.apply(json.dumps({"boxes": [{"i": 1, "found": True, "x0": 200, "y0": 400, "x1": 300, "y1": 430, "read": "0 1 5"}]}),
                              [crop], [m], grading.Mark)
    assert moved == 1 and (out[0].y0, out[0].row, out[0].anchor, out[0].deduct) == (400, "4א.1", "שורה 2: 0 1 5", 1)
