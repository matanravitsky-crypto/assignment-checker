"""The zoom pass (grading/locate.py): crops around each rough box, a tight box back, mapped to the page."""
from __future__ import annotations

import json

import pymupdf
import pytest

from grading import grade as grading, locate


@pytest.fixture(autouse=True)
def no_real_claude(monkeypatch):
    monkeypatch.setattr(grading, "claude_ask", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Claude מדומה בלבד")))


def scan() -> bytes:
    """A page with three "lines of handwriting" at 20%, 40% and 60% of its height."""
    doc = pymupdf.open()
    page = doc.new_page()  # 595 x 842
    for top in (168, 336, 505):
        for y in range(top, top + 25, 3):
            page.draw_line((100, y), (420, y), color=(0, 0, 0.3), width=1.2)
    return doc.tobytes()


def test_a_crop_is_a_close_up_around_the_rough_box_with_its_own_grid():
    mark = grading.Mark(1, 150, 390, 700, 650, "רחב מדי")  # rough: 3 lines
    (c,) = locate.crops(scan(), [mark])
    x0, y0, x1, y1 = c.area
    assert x0 < 150 and x1 > 700 and y0 < 390 and y1 > 650  # the rough box and some room around it
    pix = pymupdf.Pixmap(c.png)
    assert max(pix.width, pix.height) <= locate.SIDE
    # a close-up: the page part is shown larger than in the grading image (1568 px for the whole page)
    assert pix.height / ((y1 - y0) / 1000) > 1568 * 1.2


def test_a_small_box_still_gets_room_for_a_line_above_and_below():
    (c,) = locate.crops(scan(), [grading.Mark(1, 200, 400, 260, 410, "קטן")])
    assert c.area[3] - c.area[1] >= locate.MIN_H - 1 and c.area[2] - c.area[0] >= locate.MIN_W - 1


def test_small_writing_gets_a_closer_crop_than_big_writing():
    (small,) = locate.crops(scan(), [grading.Mark(1, 400, 400, 520, 415, "כתב קטן")])
    (big,) = locate.crops(scan(), [grading.Mark(1, 300, 380, 700, 440, "כתב גדול")])
    assert small.area[3] - small.area[1] < big.area[3] - big.area[1]


def test_the_tight_box_is_mapped_back_to_the_page_and_a_miss_keeps_the_rough_one():
    marks = [grading.Mark(1, 150, 390, 700, 650, "רחב"), grading.Mark(1, 150, 180, 700, 240, "לא נמצא")]
    items = locate.crops(scan(), marks)
    a = items[0].area
    w, h = items[0].size  # the answer is in the crop's pixels, as its grid is labelled
    answer = json.dumps({"boxes": [{"i": 1, "found": True, "x0": 0.1 * w, "y0": 0.4 * h, "x1": 0.5 * w, "y1": 0.5 * h},
                                   {"i": 2, "found": False, "x0": 0, "y0": 0, "x1": 0, "y1": 0}]})
    out, moved = locate.apply(answer, items, marks, grading.Mark)
    assert moved == 1 and out[1] is marks[1]
    m = out[0]
    assert m.text == "רחב" and m.page == 1
    assert abs(m.x0 - (a[0] + 0.1 * (a[2] - a[0]))) < 0.01 and abs(m.y1 - (a[1] + 0.5 * (a[3] - a[1]))) < 0.01
    assert locate.apply("not json", items, marks, grading.Mark) == (marks, 0)


def test_the_request_carries_every_crop_with_its_note_and_asks_for_the_schema():
    marks = [grading.Mark(1, 150, 390, 700, 650, "הערה אחת"), grading.Mark(1, 150, 180, 700, 240, "הערה שתיים")]
    req = locate.build_request(locate.crops(scan(), marks), marks, "claude-sonnet-5-5")
    texts = [b["text"] for b in req["messages"][0]["content"] if b["type"] == "text"]
    assert any("חיתוך 1" in t and "הערה אחת" in t for t in texts) and any("חיתוך 2" in t and "הערה שתיים" in t for t in texts)
    assert sum(b["type"] == "image" for b in req["messages"][0]["content"]) == 2
    assert req["output_config"]["format"]["schema"] == locate.SCHEMA and req["file_prefix"] == "crop"
    assert req["model"] == "claude-sonnet-5-5" and req["system"] == locate.SYSTEM


def test_grading_moves_the_boxes_and_a_failing_zoom_pass_changes_nothing():
    ctx = grading.Context("מטלה", "קורס", [grading.Question("שאלה 1", 10)])
    answer = json.dumps({"questions": [{"label": "שאלה 1", "points": 8, "comment": "טעות"}], "feedback": "",
                         "annotations": [{"page": 1, "x0": 150, "y0": 390, "x1": 700, "y1": 650, "text": "רחב"}],
                         "needs_review": False, "review_reason": ""})
    seen = []

    def zoom(req):
        seen.append(req)
        return json.dumps({"boxes": [{"i": 1, "found": True, "x0": 100, "y0": 400, "x1": 500, "y1": 500}]})

    g, _ = grading.grade_one(scan(), ctx, lambda req: answer, crop=False, locate_ask=zoom)
    assert len(seen) == 1 and g.marks[0].y1 - g.marks[0].y0 < 120  # was 260

    def broken(req):
        raise grading.GradingError("נפל")
    g, _ = grading.grade_one(scan(), ctx, lambda req: answer, crop=False, locate_ask=broken)
    assert g.marks and g.marks[0].y1 - g.marks[0].y0 > 200  # the rough box stays (snapped to ink as before)
    g, _ = grading.grade_one(scan(), ctx, lambda req: answer, crop=False)  # no zoom pass at all
    assert g.marks


def test_grading_with_a_given_ask_never_starts_the_zoom_pass(monkeypatch):
    # tests and the dashboard's fakes pass `ask`; only a real run (ask=None) builds the zoom pass
    called = []
    monkeypatch.setattr(locate, "relocate", lambda *a, **k: called.append(1) or a[1])
    ctx = grading.Context("מטלה", "קורס", [grading.Question("שאלה 1", 10)])
    answer = json.dumps({"questions": [{"label": "שאלה 1", "points": 8, "comment": "טעות"}], "feedback": "",
                         "annotations": [{"page": 1, "x0": 150, "y0": 390, "x1": 700, "y1": 650, "text": "x"}],
                         "needs_review": False, "review_reason": ""})
    grading.grade_one(scan(), ctx, lambda req: answer, crop=False)
    assert not called


def test_the_zoom_pass_can_be_turned_off(monkeypatch):
    from moodle import settings
    monkeypatch.setattr(settings, "get", lambda k, d=None: "off" if k == "LOCATE" else d)
    assert not locate.enabled()
    monkeypatch.setattr(settings, "get", lambda k, d=None: d)
    assert locate.enabled() and locate.model() == locate.DEFAULT_MODEL


def test_an_answer_in_pixels_under_1000_is_read_as_pixels():
    # hw5 0480 14א, 2026-12-08: a crop 1568x933 pixels, the answer 590-950 across (pixels). Read as thousandths it was
    # 59-95% of the crop, and the box moved right and grew by half, from "C₂←C₂-C₁" onto the matrix next to it
    mark = grading.Mark(4, 258, 612, 408, 658, "הערה: פעולה כותבים עם חץ אל השורה שמשתנה")
    crop = locate.Crop(i=1, mark=0, page=4, area=(33, 497, 633, 773), png=b"", size=(1568, 933))
    answer = json.dumps({"boxes": [{"i": 1, "found": True, "x0": 590, "y0": 424, "x1": 950, "y1": 493, "read": "C₂←C₂-C₁"}]})
    (m,), moved = locate.apply(answer, [crop], [mark], grading.Mark)
    assert moved == 1
    assert abs(m.x0 - 259) < 2 and abs(m.x1 - 397) < 2 and abs(m.y0 - 622) < 2 and abs(m.y1 - 643) < 2


def test_the_crop_grid_is_in_pixels_and_the_request_says_each_crops_size():
    marks = [grading.Mark(1, 150, 390, 700, 650, "הערה")]
    items = locate.crops(scan(), marks)
    w, h = items[0].size
    assert (w, h) == (pymupdf.Pixmap(items[0].png).width, pymupdf.Pixmap(items[0].png).height)
    req = locate.build_request(items, marks, "claude-sonnet-5-5")
    assert any(f"{w}x{h} פיקסלים" in b["text"] for b in req["messages"][0]["content"] if b["type"] == "text")
    assert "פיקסלים" in locate.SYSTEM and "מ-0 עד 1000" not in locate.SYSTEM


def test_a_start_put_with_a_box_the_zoom_moved_far_is_zoomed_too():
    # hw5 0691 7ג (8.12): the grader put the box and the part's start on 7ב's lines; the zoom moved the box down to
    # 7ג's header, and the score stayed inside 7ב. Now that start gets a close-up of its own
    places = [grading.Mark(3, 60, 300, 900, 370, "7ב"), grading.Mark(3, 60, 380, 900, 448, "7ג")]
    before = [grading.Mark(3, 705, 392, 895, 448, "הערה", part="7ג")]
    after = [grading.Mark(3, 711, 583, 916, 663, "הערה", part="7ג")]
    assert set(locate.dragged(before, after, places)) == {1}
    near = [grading.Mark(3, 705, 400, 895, 455, "הערה", part="7ג")]   # moved a little: the start stays
    assert not locate.dragged(before, near, places)
    deep = [grading.Mark(3, 705, 700, 895, 740, "הערה", part="7ג")]   # a box deep in the part, not with the start
    assert locate.dragged(deep, [grading.Mark(3, 705, 820, 895, 860, "הערה", part="7ג")], places) == {}


def test_a_dragged_start_goes_with_its_box_and_gets_no_close_up_of_its_own():
    places = [grading.Mark(3, 60, 300, 900, 370, "7ב"), grading.Mark(3, 60, 380, 900, 448, "7ג")]
    marks = [grading.Mark(3, 705, 392, 895, 448, "הערה", part="7ג")]
    moved = grading.Mark(3, 711, 583, 916, 663, "הערה", part="7ג")

    def fake_relocate(pdf, ms, ask, make, model_id=None):
        assert ms is marks, "the dragged start is not sent to a close-up"
        return [moved]

    import grading.locate as L
    old = L.relocate
    L.relocate = fake_relocate
    try:
        _, new = locate.relocate_all(b"", marks, places, ["", ""], None, grading.Mark)
    finally:
        L.relocate = old
    assert new[0].y0 == 300 and abs(new[1].y0 - (380 + 203)) < 1


# ---------- calculus: every mark quotes what is written at its place (31.12) ----------
def _quoted(part, y0, y1, anchor, page=1):
    m = grading.Mark(page, 100, y0, 400, y1, "חסר: כלל", part)
    m.anchor = anchor
    return m


def _finds(at):
    """A zoom that finds each quoted line at its true height, whichever crop it is looked for in."""
    def patched(pdf, marks, wide=False, only=None):
        return [locate.Crop(j + 1, k, marks[k].page, (0, 0, 1000, 1000), b"", (1000, 1000))
                for j, k in enumerate(k for k in range(len(marks)) if only is None or k in only)]

    def ask(req):
        boxes = []
        for t in [b["text"] for b in req["messages"][0]["content"] if b["type"] == "text"][1:]:
            i = int(t.split()[1])
            q = next((q for q in at if f"«{q}»" in t), None)
            boxes.append({"i": i, "found": q is not None, "x0": 100, "x1": 400, "read": q or "",
                          "y0": at[q] if q else 0, "y1": at[q] + 30 if q else 0})
        return json.dumps({"boxes": boxes})
    return patched, ask


def test_pages_whose_boxes_came_in_pixels_are_told_by_the_lines_that_were_found(monkeypatch):
    # 0560: 341 on an image of 1568 pixels, and the line is at 219. No number passed 1000, so nothing converted them
    at = {"f'(x)=1/(1+x)": 219, "f'(x)=2sin(x)cos(x)": 94}
    patched, ask = _finds(at)
    monkeypatch.setattr(locate, "crops", patched)
    marks = [_quoted("98ז", 137, 180, "f'(x)=2sin(x)cos(x)"), _quoted("98י", 341, 409, "f'(x)=1/(1+x)"), _quoted("98י", 380, 420, "")]
    places = [grading.Mark(1, 100, 145, 400, 190, "98ז"), grading.Mark(1, 100, 280, 400, 325, "98י")]
    out, starts, ends = locate.relocate_sheet(b"", marks, places, ["", ""], [grading.Mark(1, 100, 345, 400, 400, "98י")],
                                              ask, grading.Mark, {1: (1109, 1568)})
    assert [round(m.y0) for m in out[:2]] == [94, 219]
    assert round(out[2].y0) == round(380 / 1.568)           # nothing to find it by: at least in the right units
    assert [round(p.y0) for p in starts] == [round(145 / 1.568), round(280 / 1.568)] and round(ends[0].y0) == round(345 / 1.568)
    assert [m.part for m in out] == ["98ז", "98י", "98י"]


def test_a_page_in_thousandths_is_left_in_thousandths(monkeypatch):
    patched, ask = _finds({"f'(x)=1/(1+x)": 345})
    monkeypatch.setattr(locate, "crops", patched)
    out, starts, _ = locate.relocate_sheet(b"", [_quoted("98י", 341, 370, "f'(x)=1/(1+x)")], [grading.Mark(1, 100, 300, 400, 330, "98י")],
                                           [""], [], ask, grading.Mark, {1: (1109, 1568)})
    assert round(out[0].y0) == 345 and starts[0].y0 == 300


def test_a_box_found_by_its_quote_is_not_sent_back_by_a_wrong_start(monkeypatch):
    # 0295 98י: the close-up found f'(√x), and the rough start of 98י, further down, sent the box back onto another line
    patched, ask = _finds({"f'(x)=1/(1+x)": 266})
    monkeypatch.setattr(locate, "crops", patched)
    marks = [_quoted("98י", 300, 340, "f'(x)=1/(1+x)")]
    places = [grading.Mark(1, 100, 130, 400, 160, "98ז"), grading.Mark(1, 100, 290, 400, 320, "98י")]
    out, _, _ = locate.relocate_sheet(b"", marks, places, ["", ""], [], ask, grading.Mark, {1: (1000, 1000)})
    assert round(out[0].y0) == 266


def test_an_answer_ends_where_the_next_part_starts():
    ends = [grading.Mark(25, 420, 280, 860, 410, "135ג"), grading.Mark(27, 174, 307, 936, 464, "135ו")]
    starts = [grading.Mark(22, 100, 48, 500, 159, "135ג"), grading.Mark(25, 100, 300, 900, 400, "135ו")]
    assert [(a.y0, a.y1) for a in locate.clear_of_next(ends, starts)] == [(280, 300), (307, 464)]
    ends = [grading.Mark(4, 230, 390, 740, 500, "109"), grading.Mark(4, 470, 920, 900, 1000, "112ב")]
    starts = [grading.Mark(3, 730, 30, 990, 70, "109"), grading.Mark(4, 60, 355, 940, 445, "112ב")]
    assert [(a.y0, a.y1) for a in locate.clear_of_next(ends, starts, {0})] == [(390, 500), (920, 1000)]   # it was read there
    assert [(a.y0, a.y1) for a in locate.clear_of_next(ends, starts)] == [(325, 355), (920, 1000)]
    beside = [grading.Mark(4, 60, 355, 200, 445, "109"), grading.Mark(4, 600, 100, 900, 200, "112ב")]
    assert locate.clear_of_next([grading.Mark(4, 60, 700, 200, 750, "109")], beside)[0].y0 == 700   # another column
