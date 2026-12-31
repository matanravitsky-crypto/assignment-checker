"""A narrow photo in the middle of a very wide page stays readable in the marked PDF (LA7 0699, 2026-12-31)."""
import pymupdf

from grading import calculus, grade


def _page(doc: pymupdf.Document, width: float, height: float, box: tuple) -> None:
    page = doc.new_page(width=width, height=height)
    page.draw_rect(pymupdf.Rect(box), color=None, fill=(0.93, 0.93, 0.97))
    page.insert_text((box[0] + 5, box[1] + 40), "x+y", fontsize=9)


def _doc(width: float, height: float, box: tuple) -> pymupdf.Document:
    doc = pymupdf.open()
    doc.new_page()  # the summary page
    _page(doc, width, height, box)
    return doc


def _image(pdf: bytes, n: int) -> tuple[dict, pymupdf.Rect]:
    with pymupdf.open(stream=pdf, filetype="pdf") as out:
        (info,) = out[n].get_image_info()
        return info, out[n].rect


NARROW = (1691, 0, 1781, 560)


def test_a_narrow_photo_keeps_its_pixels_and_its_place():
    info, page = _image(grade._flatten(_doc(3472, 560, NARROW), 1700, 75), 1)
    assert (page.width, page.height) == (3472, 560)  # the marks' places are shares of the page
    box = pymupdf.Rect(info["bbox"])
    assert all(abs(a - b) <= 4 for a, b in zip(box, NARROW))
    assert info["width"] >= 150  # it was 44
    assert max(info["width"], info["height"]) <= 1030  # the other pages keep their share of the file


def test_a_mark_beside_the_photo_is_kept():
    doc = _doc(3472, 560, NARROW)
    doc[1].draw_circle((1820, 80), 15, color=(0, 0.5, 0.1), width=3)
    info, _ = _image(grade._flatten(doc, 1700, 75), 1)
    assert info["bbox"][2] >= 1836


def test_an_ordinary_page_is_drawn_as_before():
    info, page = _image(grade._flatten(_doc(595, 842, (20, 20, 575, 820)), 1700, 75), 1)
    assert pymupdf.Rect(info["bbox"]).width >= page.width - 2
    assert info["height"] == 1700


def test_a_blank_page_does_not_fail():
    doc = pymupdf.open()
    doc.new_page()
    doc.new_page()
    with pymupdf.open(stream=grade._flatten(doc, 1700, 75), filetype="pdf") as out:
        assert out.page_count == 2


def test_the_calculus_sheet_keeps_it_too():
    doc = pymupdf.open()
    _page(doc, 3472, 560, NARROW)
    info, _ = _image(calculus._lighter(doc.tobytes(), {}, 1), 0)  # room 1: down to the last step, 800 pixels
    assert max(info["width"], info["height"]) >= 470 and info["width"] >= 70  # it was 21
    assert abs(info["bbox"][0] - NARROW[0]) <= 4
