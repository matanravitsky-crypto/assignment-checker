"""A PDF that opens but can't be copied as it is (a broken object inside) is repaired and graded, not skipped.

LA1 0562 (2026-11-29): the iPhone's markup tool left a stamp whose appearance points to object 0 (/AP <</N 0 0 R>>).
PyMuPDF opened the file (26 pages), but insert_pdf failed with "source object number out of range", so the work
failed twice with "אין בהגשה קובץ שאפשר לבדוק" and went to the manual review queue."""
import pymupdf

from grading import grade


def _broken(tmp_path, text="answer 1"):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    stamp = page.add_text_annot((100, 100), "note")
    doc.xref_set_key(stamp.xref, "AP", "<</N 0 0 R>>")  # an appearance that points to no object
    f = tmp_path / "0562.pdf"
    f.write_bytes(doc.tobytes())
    return f


def test_the_broken_file_really_breaks_a_plain_copy(tmp_path):
    with pymupdf.open(_broken(tmp_path)) as src:
        out = pymupdf.open()
        try:
            out.insert_pdf(src)
        except RuntimeError:
            return
    raise AssertionError("the test file is meant to break insert_pdf, as 0562 did")


def test_a_pdf_with_a_broken_object_is_repaired_and_kept(tmp_path):
    data, skipped = grade.submission_pdf([_broken(tmp_path)])
    assert skipped == []
    with pymupdf.open(stream=data) as d:
        assert d.page_count == 1 and "answer 1" in d[0].get_text()


def test_a_file_that_is_not_a_pdf_at_all_is_still_skipped(tmp_path):
    f = tmp_path / "0001.pdf"
    f.write_bytes(b"this is not a pdf")
    data, skipped = grade.submission_pdf([f])
    assert skipped == ["0001.pdf"] and data == b""
