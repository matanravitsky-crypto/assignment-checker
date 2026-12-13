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


def _grid_page(tmp_path, pen: bool = True):
    """Squared paper drawn as pale vector lines, with the writing in an ink annotation (a tablet app's export)."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    for x in range(20, 595, 14):
        page.draw_line((x, 0), (x, 842), color=(0.72, 0.72, 0.72), width=0.6)
    for y in range(20, 842, 14):
        page.draw_line((0, y), (595, y), color=(0.72, 0.72, 0.72), width=0.6)
    if pen:
        for row in range(6):
            annot = page.add_ink_annot([[(60 + i, 100 + 60 * row + (i % 30)) for i in range(0, 460, 2)]])
            annot.set_border(width=1.2)
            annot.set_colors(stroke=(0, 0, 0))
            annot.update()
    path = tmp_path / "grid.pdf"
    doc.save(path)
    doc.close()
    return path


def test_a_paler_grid_in_the_flat_copy_is_not_lost_ink(tmp_path, monkeypatch):
    from grading.factory import ink_guard, safety
    path = _grid_page(tmp_path)
    real = safety.page_ink
    # the first look as it came out on LA5 0042: the flat copy shows 76% of the dark pixels, all of the loss in the grid
    monkeypatch.setattr(safety, "page_ink", lambda page, annots=True, drop_red=False:
                        real(page, annots, drop_red) if annots else int(real(page, True, drop_red) * 0.76))
    report = ink_guard.normalize([path], tmp_path / "out.pdf")
    assert report[0]["done"] == "flattened"
    with pymupdf.open(tmp_path / "out.pdf") as out:
        assert ink_guard._pen(out[0], annots=False) > 0


def test_a_page_whose_pen_is_gone_still_goes_to_a_person(tmp_path, monkeypatch):
    from grading.factory import ink_guard
    path = _grid_page(tmp_path)
    monkeypatch.setattr(ink_guard, "_flat_page", lambda out, page, dpi: out.new_page(width=595, height=842))
    with pytest.raises(ink_guard.InkLost):
        ink_guard.normalize([path], tmp_path / "out.pdf")


def _written(tmp_path, name, grid=(0.72, 0.72, 0.72), pen=(0, 0, 0), lines=6, width=0.6):
    """A squared page with `lines` rows of writing drawn in the page itself, saved in a folder of its own."""
    folder = tmp_path / name
    folder.mkdir()
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    for x in range(20, 595, 14):
        page.draw_line((x, 0), (x, 842), color=grid, width=width)
    for y in range(20, 842, 14):
        page.draw_line((0, y), (595, y), color=grid, width=width)
    for row in range(lines):
        page.draw_polyline([(60 + i, 100 + 60 * row + (i % 30)) for i in range(0, 460, 2)], color=pen, width=1.2)
    doc.save(folder / "0001.pdf")
    doc.close()
    return folder


def _lost(tmp_path, original, marked):
    from grading.factory import safety
    pages = safety.student_pages(original)
    found = safety.ink_findings(pages, marked / "0001.pdf", {"grade": 50, "questions": []})
    return [f for f in found if f["kind"] == "ink_lost"]


def test_a_paler_grid_in_the_marked_file_is_not_lost_ink(tmp_path):
    # LA5, 12.12: the grid is most of the page's dark pixels, and the marked JPEG shows it paler
    original = _written(tmp_path, "orig")
    marked = _written(tmp_path, "marked", grid=(0.82, 0.82, 0.82))
    assert _lost(tmp_path, original, marked) == []


def test_red_writing_kept_in_the_marked_file_is_not_lost_ink(tmp_path):
    original = _written(tmp_path, "orig", pen=(0.92, 0.2, 0.2))
    marked = _written(tmp_path, "marked", grid=(0.82, 0.82, 0.82), pen=(0.92, 0.2, 0.2))
    assert _lost(tmp_path, original, marked) == []


def test_an_empty_squared_page_is_not_lost_ink(tmp_path):
    original = _written(tmp_path, "orig", grid=(0.6, 0.6, 0.6), lines=0, width=2)  # lines that count as ink, no pen
    marked = _written(tmp_path, "marked", grid=(0.82, 0.82, 0.82), lines=0, width=2)
    assert _lost(tmp_path, original, marked) == []


@pytest.mark.parametrize("pen", [(0, 0, 0), (0.92, 0.2, 0.2)])
def test_writing_that_is_gone_from_the_marked_file_is_lost_ink(tmp_path, pen):
    original = _written(tmp_path, "orig", pen=pen)
    marked = _written(tmp_path, "marked", grid=(0.82, 0.82, 0.82), lines=0)  # the grid is there, the writing is not
    assert len(_lost(tmp_path, original, marked)) == 1


def test_a_page_that_came_out_blank_is_lost_ink(tmp_path):
    original = _written(tmp_path, "orig", grid=(0.3, 0.3, 0.3), lines=0)  # dark enough lines to count as written
    marked = _written(tmp_path, "marked", grid=(1, 1, 1), lines=0)
    assert len(_lost(tmp_path, original, marked)) == 1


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

    def findings(files, marked, g_, ctx_):  # the first check finds the ink lost; the one after the repair, nothing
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
