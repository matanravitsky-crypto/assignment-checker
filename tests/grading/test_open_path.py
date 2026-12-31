"""A page whose damaged writing stops in the middle of a stroke: our marks must not draw that stroke (LA7 0350)."""
import pymupdf
import pytest

from grading import grade, strokes

WHOLE = b"0 0 0 rg 100 700 m 140 700 l 140 660 l h f\n"
OPEN = WHOLE + b"300 400 m 500 400 l 500 100 l 300 100 l 77.5"


def _submission(tmp_path, content: bytes, form: bool = False):
    """form: the writing is in a form the page draws, as in 0350."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "x")
    if form:
        x = doc.get_new_xref()
        doc.update_object(x, "<</Type/XObject/Subtype/Form/BBox[0 0 595 842]>>")
        doc.update_stream(x, content, new=True)
        doc.xref_set_key(page.xref, "Resources", f"<</XObject<</F1 {x} 0 R>>>>")
        content = b"q /F1 Do Q\n"
    doc.update_stream(page.get_contents()[0], content)
    f = tmp_path / "0001.pdf"
    doc.save(f)
    return f


def _red(pdf: bytes, box: tuple) -> bool:
    """A mark drawn at the top left: is there any red in `box`?"""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        doc[0].draw_rect(pymupdf.Rect(20, 20, 60, 60), color=(1, 0, 0), fill=(1, 0, 0))
        with pymupdf.open(stream=doc.tobytes(), filetype="pdf") as saved:
            pix = saved[0].get_pixmap(clip=pymupdf.Rect(box), alpha=False)
    return any(pix.samples[i] > 150 and pix.samples[i + 1] < 120 for i in range(0, len(pix.samples), 3))


@pytest.mark.parametrize("form", [False, True])
@pytest.mark.parametrize("guard", [False, True])
def test_a_mark_does_not_draw_the_open_stroke(tmp_path, guard, form):
    f = _submission(tmp_path, OPEN, form)
    assert _red(f.read_bytes(), (290, 430, 510, 750))  # the file as it is: the mark draws the stroke
    pdf, skipped = grade.submission_pdf([f], guard=guard)
    assert not skipped
    assert not _red(pdf, (290, 430, 510, 750))
    assert _red(pdf, (20, 20, 60, 60))  # the mark itself is there


def test_the_page_looks_the_same(tmp_path):
    f = _submission(tmp_path, OPEN)
    pdf, _ = grade.submission_pdf([f])
    with pymupdf.open(f) as before, pymupdf.open(stream=pdf, filetype="pdf") as after:
        assert before[0].get_pixmap().samples == after[0].get_pixmap().samples


def test_a_sound_page_is_not_touched(tmp_path):
    with pymupdf.open(_submission(tmp_path, WHOLE)) as doc:
        assert strokes.end_open_paths(doc) == []
    with pymupdf.open(_submission(tmp_path, WHOLE, form=True)) as doc:
        assert strokes.end_open_paths(doc) == []
    with pymupdf.open(_submission(tmp_path, OPEN)) as doc:
        assert strokes.end_open_paths(doc) == [0]
        assert strokes.end_open_paths(doc) == []
