"""The grader factory's checks in the system (grading/factory, 7.12): ink guard, one page, note style, release
checklist. Each is on only for an assignment whose grading_options say so; without them a work is graded as before."""
from __future__ import annotations

import pymupdf
import pytest

from grading import grade as grading
from grading import options
from tests.grading.test_options import LA4, NOTE, POINTS, _pdf, answer, ctx

ON = {**LA4, "ink_guard": True, "release_check": True, "one_page": True, "note_style": True}


def _inline_annot_pdf(tmp_path):
    """A page whose writing is only in an ink annotation, which the grader does not see unless the page is drawn flat."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    annot = page.add_ink_annot([[(100 + i, 100 + (i % 40)) for i in range(0, 400, 2)]])
    annot.set_border(width=4)
    annot.set_colors(stroke=(0, 0, 0))
    annot.update()
    path = tmp_path / "inline.pdf"
    doc.save(path)
    doc.close()
    return path


def _ink(pdf: bytes) -> int:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        pix = doc[0].get_pixmap(dpi=50, annots=False, colorspace=pymupdf.csGRAY)
        return sum(1 for v in pix.samples if v < 128)


def test_options_are_off_unless_the_assignment_turns_them_on():
    d = options.read({})
    assert not any(d[k] for k in ("ink_guard", "release_check", "one_page", "note_style"))
    s = options.read({options.KEY: options.STANDARD})
    assert all(s[k] for k in ("ink_guard", "release_check", "one_page", "note_style")) and s["doubt_points"] == 3


def test_the_guard_keeps_ink_that_lives_in_an_annotation(tmp_path):
    f = _inline_annot_pdf(tmp_path)
    plain, _ = grading.submission_pdf([f])
    guarded, skipped = grading.submission_pdf([f], guard=True)
    assert skipped == []
    assert _ink(guarded) > 0 and _ink(guarded) > _ink(plain)


def test_the_guard_leaves_a_clean_page_as_it_was(tmp_path):
    f = _pdf(tmp_path, "pages.pdf", [(595, 842)] * 3)
    guarded, _ = grading.submission_pdf([f], guard=True)
    with pymupdf.open(stream=guarded, filetype="pdf") as doc:
        assert doc.page_count == 3 and "x = 1" in doc[0].get_text()  # copied, not drawn flat


def test_page_count():
    assert grading.page_count([]) == 0


def test_page_count_of_files(tmp_path):
    assert grading.page_count([_pdf(tmp_path, "a.pdf", [(595, 842)] * 2), _pdf(tmp_path, "b.pdf", [(595, 842)])]) == 3


def _ask(req):
    return answer(points=[8, 5, *POINTS[2:]], technical_note=NOTE, not_graded=False,
                  marks=[{"page": 1, "x0": 100, "y0": 100, "x1": 300, "y1": 130, "text": "שגוי — חשוב לציין שזה לא נכון!",
                          "part": "2ב", "deduct": 4}])


def test_a_whole_work_on_one_page_is_not_graded(tmp_path):
    pdf, _ = grading.submission_pdf([_pdf(tmp_path, "one.pdf", [(595, 842)])])
    policy = {"basis": "submission", "per_question": "any"}
    g, _ = grading.grade_one(pdf, ctx(ON, policy=policy), _ask, one_page=True)
    assert g.not_graded == options.NOT_GRADED_ONE_PAGE and g.grade == 0
    g, _ = grading.grade_one(pdf, ctx(LA4, policy=policy), _ask, one_page=True)  # not decided: graded as always
    assert g.not_graded == "" and g.grade == 96


def test_notes_are_written_as_a_person_writes(tmp_path):
    pdf, _ = grading.submission_pdf([_pdf(tmp_path, "p.pdf", [(595, 842)] * 2)])
    policy = {"basis": "submission", "per_question": "any"}
    g, _ = grading.grade_one(pdf, ctx(ON, policy=policy), _ask)
    text = g.marks[0].text
    assert "—" not in text and "חשוב לציין" not in text and "!" not in text
    g, _ = grading.grade_one(pdf, ctx(LA4, policy=policy), _ask)
    # an assignment without the option: the note as Claude wrote it, but never a long dash (the final gate, 9.12)
    assert "—" not in g.marks[0].text and "חשוב לציין" in g.marks[0].text


def _tiny(req):
    return answer(points=[8, 5, *POINTS[2:]], technical_note=NOTE, not_graded=False,
                  marks=[{"page": 1, "x0": 500, "y0": 500, "x1": 510, "y1": 510, "text": "שגוי: x = 2", "part": "2ב",
                          "deduct": 4}])


def test_the_checklist_fixes_and_never_holds_a_work_back(tmp_path):
    f = _pdf(tmp_path, "p.pdf", [(595, 842)] * 2)
    pdf, _ = grading.submission_pdf([f])
    c = ctx(ON, policy={"basis": "submission", "per_question": "any"})
    g, out = grading.grade_one(pdf, c, _tiny)
    review = g.review
    g, out2 = grading.release_check([f], pdf, out, g, c)
    m = g.marks[0]
    assert (m.x1 - m.x0) * 595 / 1000 >= 17.9 and (m.y1 - m.y0) * 842 / 1000 >= 17.9  # the tiny box was grown
    assert g.review == review                    # not sent to a person
    # since 2026-12-08 the drawing itself never draws a box under TINY_SIDE (hw5 0777), so nothing may be left to fix;
    # whatever the check did, nothing is left that it could not put right
    assert not any(r.startswith("נשאר") for r in g.release)
    assert grading.graded_notes(g, "m").get("release_check", []) == g.release


def test_a_clean_work_leaves_no_release_note(tmp_path):
    g = grading.Graded([1.0], [""], 100, "", [])
    assert "release_check" not in grading.graded_notes(g, "m")


def test_lost_ink_is_repaired_by_a_flat_copy_not_by_a_person(tmp_path, monkeypatch):
    f = _inline_annot_pdf(tmp_path)                   # the writing lives only in an annotation
    flat = grading.flat_submission([f])
    assert _ink(flat) > 0                             # every page drawn flat: the ink is in the page itself
    blank = pymupdf.open()
    blank.new_page(width=595, height=842)
    plain = blank.tobytes()                           # what reached the drawing lost the writing (LA3 0595)
    c = ctx(ON, policy={"basis": "submission", "per_question": "any"})
    g, out = grading.grade_one(plain, c, lambda req: answer(technical_note=NOTE, not_graded=False))
    seen = []

    def findings(files, marked, g_, ctx_, reference=None):  # the first check finds the ink lost; after the repair, nothing
        seen.append(marked)
        return ({"ink_lost"} if len(seen) == 1 else set()), {}
    monkeypatch.setattr(grading, "_release_findings", findings)
    g, out2 = grading.release_check([f], plain, out, g, c)
    assert len(seen) == 2 and out2 != out
    assert "דיו" not in g.review and g.review_kind != "other"       # no person
    assert any("עותק שטוח" in r for r in g.release)
    with pymupdf.open(stream=out2, filetype="pdf") as doc:          # the ink is in what goes out
        assert any(sum(1 for v in p.get_pixmap(dpi=50, annots=False, colorspace=pymupdf.csGRAY).samples if v < 100) > 50
                   for p in doc)


def test_only_ink_lost_twice_goes_to_a_person(tmp_path, monkeypatch):
    f = _pdf(tmp_path, "p.pdf", [(595, 842)])
    pdf, _ = grading.submission_pdf([f])
    c = ctx(ON, policy={"basis": "submission", "per_question": "any"})
    g, out = grading.grade_one(pdf, c, lambda req: answer(technical_note=NOTE, not_graded=False))
    monkeypatch.setattr(grading, "_release_findings", lambda *a: ({"ink_lost"}, {}))
    g, _ = grading.release_check([f], pdf, out, g, c)
    assert g.review_kind == "other" and "דיו" in g.review


def test_marks_grow_with_a_big_photo_page():
    # hw5 0900 (8.12): a phone photo kept at its pixel size, 3,500 points wide, got the marks of a letter page
    assert grading.page_scale(pymupdf.Rect(0, 0, 612, 792)) == 1
    assert grading.page_scale(pymupdf.Rect(0, 0, 792, 612)) == pytest.approx(792 / 612)  # landscape letter as before
    assert grading.page_scale(pymupdf.Rect(0, 0, 2450, 3430)) == pytest.approx(4, rel=0.01)
    assert grading.page_scale(pymupdf.Rect(0, 0, 3500, 2470)) < 3500 / 612               # a sideways photo: not more


def test_a_note_is_never_drawn_tiny():
    doc = pymupdf.open()
    page = doc.new_page()
    note = grading._html("חסר: חישוב המכפלה A·B והשוואה ל-I", 12)
    used = []
    # a place far too low for the text: it grows to the text at no less than NOTE_FLOOR of the size
    assert grading._write(page, pymupdf.Rect(300, 300, 420, 306), note, None, used=used)
    assert used and used[-1].height > 6
    sizes = [s["size"] for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"]]
    assert sizes and min(sizes) >= 12 * grading.NOTE_FLOOR - 0.01
    # a place where even that cannot fit: not drawn (the note goes to the summary page)
    assert grading._write(page, pymupdf.Rect(0, 0, 30, 6), grading._html("x " * 400, 12), None) is False


def test_the_checklist_reads_a_tiny_note(tmp_path):
    from grading.factory import checklist
    doc = pymupdf.open()
    page = doc.new_page(width=2400, height=3400)
    page.insert_text((100, 100), "note text", fontsize=12, color=(0.85, 0, 0))   # letter size on a 4x page
    f = tmp_path / "g.pdf"
    doc.save(f)
    assert [x["kind"] for x in checklist.note_sizes(f, 1)] == ["note_tiny"]


def test_the_final_checklist_holds_a_work_drawn_without_zoom_long_pages_and_chatbot_notes():
    """The user, 9.12: eight final questions on every graded work (the eighth: no work goes back without its ink). Boxes drawn without the zoom pass, a work not
    graded that still got points, a work of long pages that was graded and a note that reads like a chatbot fail."""
    from grading.factory import checklist
    page = {"ratio": 1.4}
    kinds = lambda pages, work: [f["kind"] for f in checklist.final_findings(pages, work)]
    ok = {"grade": 90, "zoom": "3 of 20 boxes placed again", "marks": [{"part": "6א", "text": "שגוי: det(A)=4"}],
          "questions": [{"label": "6א", "comment": ""}]}
    assert kinds([page, page], ok) == []
    assert kinds([page, page], {**ok, "zoom": "off"}) == ["zoom_off"]
    assert kinds([page, page], {**ok, "not_graded": "כל העבודה בעמוד אחד"}) == ["not_graded_with_points"]
    assert kinds([page, page], {**ok, "not_graded": "כל העבודה בעמוד אחד", "grade": 0}) == []
    assert kinds([{"ratio": 5}, {"ratio": 6}], ok) == ["long_page_graded"]
    chat = {**ok, "marks": [{"part": "6א", "text": "שגוי: ניתן לראות שהדטרמיננטה היא 4"}]}
    assert kinds([page, page], chat) == ["ai_phrase"]
    assert kinds([page, page], {**ok, "feedback": "נכון: עבודה יפה"}) == ["ai_phrase"]
    # what the drawing fixes by itself (a long dash, a stock opening) never reaches the student, so it is not held
    assert kinds([page, page], {**ok, "feedback": "שגוי: חשוב לציין — x=4"}) == []
    assert len(checklist.FINAL) == 8 and checklist.FINAL[0][2] == ("ink",)   # the user, 9.12: no work goes back without its ink


# ---------- the ink measurement (2026-12-11) ----------
# hw5: 9 works whose ink was all there went to a person as "ink lost even after a flat copy". The check counted every
# pixel under 200 as ink, and the marked side left red out while the student's side did not: a tablet's squared paper
# drawn as vectors (dark grid lines that are lighter in the marked picture), a blank squared page, a student's red pen
# or a colored cover page all read as lost ink. Now both sides count only pen-dark ink, red left out on both, and
# after the flat redraw the marked PDF is measured against that flat copy.

from grading.factory import safety  # noqa: E402


def _page(doc, grid: float | None = None, pen=(0, 0, 0), writing: bool = True):
    page = doc.new_page(width=595, height=842)
    if grid is not None:  # squared paper drawn as vectors, gray `grid` (0 black, 1 white)
        for x in range(0, 595, 14):
            page.draw_line((x, 0), (x, 842), color=(grid,) * 3, width=1.2)
        for y in range(0, 842, 14):
            page.draw_line((0, y), (595, y), color=(grid,) * 3, width=1.2)
    if writing:
        for row in range(8):
            page.insert_text((60, 120 + 40 * row), "det(A) = 3*5 - 2*4 = 7  " * 2, fontsize=16, color=pen)
    return page


def _student(tmp_path, build) -> list[dict]:
    folder = tmp_path / "student"
    folder.mkdir()
    doc = pymupdf.open()
    build(doc)
    doc.save(folder / "00.pdf")
    return safety.student_pages(folder)


def _marked(tmp_path, build) -> "object":
    doc = pymupdf.open()
    doc.new_page(width=595, height=842).insert_text((100, 100), "לפי המחוון")  # the grade page
    build(doc)
    path = tmp_path / "marked.pdf"
    doc.save(path)
    return path


WORK = {"grade": 80, "questions": [{"label": "1", "points": 8, "of": 10}]}


def test_squared_paper_is_not_read_as_lost_ink(tmp_path):
    # the student's grid is dark as vectors; in the marked picture it came out lighter: the writing is all there
    pages = _student(tmp_path, lambda d: _page(d, grid=0.6))
    assert pages[0]["ink"] > 3 * pages[0]["pen"]                    # the old measure was mostly grid
    found = safety.ink_findings(pages, _marked(tmp_path, lambda d: _page(d, grid=0.85)), WORK)
    assert "ink_lost" not in [f["kind"] for f in found]


def test_a_blank_squared_page_is_not_read_as_lost_ink(tmp_path):
    # hw5 0099 p12: no writing at all, only the grid, which the old measure counted as 9,770 pixels of ink
    pages = _student(tmp_path, lambda d: (_page(d, grid=0.6, writing=False), _page(d)))
    marked = _marked(tmp_path, lambda d: (_page(d, grid=0.85, writing=False), _page(d)))
    assert "ink_lost" not in [f["kind"] for f in safety.ink_findings(pages, marked, WORK)]


def test_red_pen_is_left_out_on_both_sides(tmp_path):
    pages = _student(tmp_path, lambda d: _page(d, pen=(0.9, 0.1, 0.1)))   # the student wrote in red
    assert pages[0]["ink"] >= safety.WRITTEN
    found = safety.ink_findings(pages, _marked(tmp_path, lambda d: _page(d, pen=(0.9, 0.1, 0.1))), WORK)
    assert "ink_lost" not in [f["kind"] for f in found]


def test_ink_that_really_went_missing_still_blocks(tmp_path):
    pages = _student(tmp_path, lambda d: _page(d, grid=0.6))
    found = safety.ink_findings(pages, _marked(tmp_path, lambda d: _page(d, grid=0.85, writing=False)), WORK)
    assert "ink_lost" in [f["kind"] for f in found] and safety.blocked(found)


def test_after_the_flat_redraw_the_work_is_measured_against_the_flat_copy(tmp_path, monkeypatch):
    from grading.factory import ink_guard
    f = _inline_annot_pdf(tmp_path)
    pdf, _ = grading.submission_pdf([f])
    c = ctx(ON, policy={"basis": "submission", "per_question": "any"})
    g, out = grading.grade_one(pdf, c, lambda req: answer(technical_note=NOTE, not_graded=False))
    seen = []
    real = ink_guard.final_check

    def final_check(original, graded_pdf, work):
        seen.append(original.name)
        return {"blocked": True, "findings": [safety.finding(3, "ink_lost", "x")]} if len(seen) == 1 else \
            real(original, graded_pdf, work)
    monkeypatch.setattr(ink_guard, "final_check", final_check)
    g, out2 = grading.release_check([f], pdf, out, g, c)
    assert seen[0] == "orig" and set(seen[1:]) == {"reference"}     # after the redraw: only the flat copy
    assert any("עותק שטוח" in r for r in g.release)
    assert "דיו" not in g.review                                     # measured against the flat copy: nothing lost


def _pale_pdf(tmp_path, name: str = "work.pdf"):
    """Squared paper right at the edge of what counts as ink, and one line of writing: hw7 0392, 0854, 0143 (31.12)."""
    doc = pymupdf.open()
    _page(doc, grid=0.6, writing=False).insert_text((60, 120), "det(A) = 3*5 - 2*4 = 7", fontsize=16)
    doc[0].insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(5, 5, 20, 20), "uri": "https://example.com"})   # any annotation: drawn flat
    doc.save(tmp_path / name)
    return tmp_path / name


def _flat_with(monkeypatch, change):
    """The flat page as `change` leaves it: the squares come out lighter, and whatever else the test takes away."""
    from grading.factory import ink_guard

    def flat(out, page, dpi):
        new = out.new_page(width=page.rect.width, height=page.rect.height)
        change(new)
    monkeypatch.setattr(ink_guard, "_flat_page", flat)
    return ink_guard


def _paler(page, words: str = "det(A) = 3*5 - 2*4 = 7"):
    for x in range(0, 595, 14):
        page.draw_line((x, 0), (x, 842), color=(0.7,) * 3, width=1.2)
    for y in range(0, 842, 14):
        page.draw_line((0, y), (595, y), color=(0.7,) * 3, width=1.2)
    page.insert_text((60, 120), words, fontsize=16)


def test_squares_that_came_out_lighter_do_not_stop_a_work(tmp_path, monkeypatch):
    f = _pale_pdf(tmp_path)
    line = _flat_with(monkeypatch, _paler).normalize([f], tmp_path / "out.pdf")[0]
    assert line["ink_kept"] < 0.9 * line["ink_seen"]      # by the count alone this work was stopped


def test_a_word_gone_on_squared_paper_still_stops_the_work(tmp_path, monkeypatch):
    guard = _flat_with(monkeypatch, lambda page: _paler(page, "det(A) = 3*5"))
    with pytest.raises(guard.InkLost):
        guard.normalize([_pale_pdf(tmp_path)], tmp_path / "out.pdf")


def test_a_page_that_came_out_without_its_writing_still_stops_the_work(tmp_path, monkeypatch):
    guard = _flat_with(monkeypatch, lambda page: _paler(page, ""))
    with pytest.raises(guard.InkLost):
        guard.normalize([_pale_pdf(tmp_path)], tmp_path / "out.pdf")


def test_a_dark_page_that_came_out_white_still_stops_the_work(tmp_path, monkeypatch):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.draw_rect(page.rect, color=None, fill=(0.1, 0.1, 0.1))
    page.insert_text((60, 120), "det(A) = 7", fontsize=16, color=(1, 1, 1))
    page.add_text_annot((580, 830), "x")
    doc.save(tmp_path / "dark.pdf")
    guard = _flat_with(monkeypatch, lambda page: None)
    with pytest.raises(guard.InkLost):
        guard.normalize([tmp_path / "dark.pdf"], tmp_path / "out.pdf")
