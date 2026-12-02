"""A work written as ink annotations inside the page's /Annots array (a tablet app, LA3 0595) keeps its writing."""
import pymupdf

from grading import grade


def _inline_ink_pdf(path, pages=2):
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page(width=455, height=588)
        annot = page.add_ink_annot([[(60 + 3 * i, 80 + (40 if i % 2 else 0)) for i in range(110)],
                                    [(60, 300 + 2 * i) for i in range(90)]])
        annot.set_border(width=4)
        annot.set_colors(stroke=(0, 0, 0))
        annot.update()
        # the annotation's dictionary itself inside the array, not a reference to it: what the app wrote
        doc.xref_set_key(page.xref, "Annots", "[" + doc.xref_object(annot.xref, compressed=True) + "]")
    doc.save(path)
    doc.close()


def test_the_copy_alone_loses_the_writing(tmp_path):
    """The premise: if a newer PyMuPDF copies these annotations, the guard is simply never used."""
    _inline_ink_pdf(tmp_path / "0001.pdf")
    with pymupdf.open(tmp_path / "0001.pdf") as doc:
        assert grade._ink(doc[0]) > grade.COPY_LOOK_MIN
        plain = pymupdf.open()
        plain.insert_pdf(doc)
        if grade._ink(plain[0]) >= grade.COPY_LOOK_KEPT * grade._ink(doc[0]):
            return
        assert grade._keep_what_is_written(plain, doc, 0) == 2
        assert grade._ink(plain[0]) >= grade.COPY_LOOK_KEPT * grade._ink(doc[0])


def test_the_submission_pdf_shows_what_the_student_wrote(tmp_path):
    _inline_ink_pdf(tmp_path / "0001.pdf")
    data, skipped = grade.submission_pdf([tmp_path / "0001.pdf"])
    assert not skipped
    with pymupdf.open(tmp_path / "0001.pdf") as src, pymupdf.open("pdf", data) as out:
        assert out.page_count == src.page_count
        for a, b in zip(src, out):
            assert grade._ink(a) > grade.COPY_LOOK_MIN
            assert grade._ink(b) >= grade.COPY_LOOK_KEPT * grade._ink(a)
            assert abs(a.rect.width - b.rect.width) < 1 and abs(a.rect.height - b.rect.height) < 1


def test_an_ordinary_page_is_copied_as_it_is(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 100), "x = 3", fontsize=30)
    page.add_ink_annot([[(60 + 3 * i, 300) for i in range(100)]]).update()   # an ordinary annotation: the copy keeps it
    doc.save(tmp_path / "0002.pdf")
    with pymupdf.open(tmp_path / "0002.pdf") as src:
        out = pymupdf.open()
        grade._insert_repaired(out, src)
        assert out.page_count == 1 and not out[0].get_images() and "x = 3" in out[0].get_text()
