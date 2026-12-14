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


def test_a_thin_pen_on_squared_paper_is_kept_too(tmp_path):
    """LA2 0585 (2026-12-06): a thin pen left too few dark pixels for the old look, and the lines of the squared paper
    stay in the copy, so only the pixels that are in the source and not in the copy tell."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    for k in range(0, 842, 14):
        page.draw_line((0, k), (595, k), color=(0.75, 0.75, 0.75), width=0.6)
        page.draw_line((k, 0), (k, 842), color=(0.75, 0.75, 0.75), width=0.6)
    annot = page.add_ink_annot([[(80 + 2 * i, 120 + (25 if i % 3 else 0)) for i in range(120)],
                                [(90 + i, 300 + (i * 7) % 40) for i in range(200)]])
    annot.set_border(width=0.6)
    annot.set_colors(stroke=(0.1, 0.1, 0.1))
    annot.update()
    doc.xref_set_key(page.xref, "Annots", "[" + doc.xref_object(annot.xref, compressed=True) + "]")
    doc.save(tmp_path / "0003.pdf")
    doc.close()
    with pymupdf.open(tmp_path / "0003.pdf") as src:
        plain = pymupdf.open()
        plain.insert_pdf(src)
        if not grade._lost_writing(src[0], plain[0]):
            return   # a PyMuPDF that copies these annotations: nothing to guard
        assert grade._keep_what_is_written(plain, src, 0) == 1
        assert plain[0].get_images() and grade._ink(plain[0]) >= grade.COPY_LOOK_KEPT * grade._ink(src[0])


def test_a_page_of_plain_thin_strokes_that_the_copy_lost_goes_in_as_a_picture():
    # hw5 0643 (8.12): a tablet saved the writing as thin vector strokes, no annotations; the copy kept only the grid
    import pymupdf
    doc = pymupdf.open()
    page = doc.new_page()
    for k in range(60):   # thin handwriting-like strokes, 0.8 points wide
        page.draw_line((80 + (k % 10) * 40, 100 + (k // 10) * 60), (100 + (k % 10) * 40, 120 + (k // 10) * 60),
                       color=(0, 0, 0), width=0.8)
    assert "/Annots" not in doc.xref_object(page.xref) and grade._ink(page) > grade.COPY_LOOK_MIN
    lost = pymupdf.open()
    lost.new_page(width=page.rect.width, height=page.rect.height)   # what the copy kept: nothing
    assert grade._keep_what_is_written(lost, doc, 0) == 1
    assert grade._ink(lost[0]) > 0.15 * grade._ink(page)   # the writing is there (a JPEG of thin lines is lighter)
