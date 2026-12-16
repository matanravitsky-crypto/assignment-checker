"""A pen stroke saved with damaged numbers must not cover the page in black (LA5 0531 and 0394, 2026-12-16)."""
from __future__ import annotations

import pymupdf
import pytest

import grading.grade as G
from grading import strokes
from grading.factory import ink_guard, safety

PIECES = b"".join(b"%d %d %d %d %d %d c\n" % (100 + i, 700, 101 + i, 701, 102 + i, 700) for i in range(12))
SOUND = b"q 0 g 100 700 m\n" + PIECES + b"112 690 l 100 690 l h f Q\n"
# the same stroke, with three pieces whose numbers ran together
BROKEN = (b"q 0 g 100 600 m\n" + PIECES.replace(b"700", b"600").replace(b"701", b"601")
          + b"446 5894882816 44784746496 300 44784746496 100 c\n446.813.6906615292 12 l\n55898710016 -55898710016 l\n"
          + b"5 5 l 40 3 l\n"                          # damaged numbers that happen to land on the page
          + b"112 590 l 100 590 l h f Q\n")


def _pdf(tmp_path, content: bytes, name: str = "0001.pdf"):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "det(A) = 7")
    xref = page.get_contents()[0]
    doc.update_stream(xref, doc.xref_stream(xref) + b"\n" + content)
    path = tmp_path / name
    doc.save(path)
    doc.close()
    return path


def _dark(page) -> float:
    pix = page.get_pixmap(colorspace=pymupdf.csGRAY, alpha=False)
    return sum(b < 60 for b in pix.samples) / len(pix.samples)


@pytest.mark.parametrize("guard", [False, True])
def test_the_page_is_not_covered_and_the_writing_stays(tmp_path, guard):
    f = _pdf(tmp_path, SOUND + BROKEN)
    before = f.read_bytes()
    with pymupdf.open(f) as doc:
        assert _dark(doc[0]) > 0.1                 # the fault itself: MuPDF fills the page
    data, skipped = G.submission_pdf([f], guard=guard)
    assert skipped == []
    with pymupdf.open("pdf", data) as out:
        assert _dark(out[0]) < 0.002
        pix = out[0].get_pixmap(colorspace=pymupdf.csGRAY, alpha=False)
        assert pix.pixel(106, 842 - 695)[0] < 60   # the sound stroke
        assert pix.pixel(106, 842 - 595)[0] < 60   # what was sound in the broken one
    assert f.read_bytes() == before


def test_every_place_that_reads_the_students_file_sees_the_same_page(tmp_path):
    folder = tmp_path / "work"
    folder.mkdir()
    f = _pdf(folder, SOUND + BROKEN)
    clean = tmp_path / "clean"
    clean.mkdir()
    _pdf(clean, SOUND)
    assert safety.student_pages(folder)[0]["ink"] < 5 * safety.student_pages(clean)[0]["ink"]
    with pymupdf.open("pdf", G.flat_submission([f])) as flat:
        assert _dark(flat[0]) < 0.01
    report = ink_guard.normalize([f], tmp_path / "out.pdf")
    assert report[0]["ink_kept"] < 5 * safety.student_pages(clean)[0]["ink"]


@pytest.mark.parametrize("content", [
    SOUND,
    b"q 0.2 g -100000 -100000 m 100000 -100000 l 100000 100000 l -100000 100000 l h f Q\n",        # a dark background
    b"q 0.2 g -100000 -100000 200000 200000 re f Q\n",
    b"q 0 g " + SOUND[4:].replace(b" 700", b" 36700").replace(b" 701", b" 36701").replace(b" 690", b" 36690"),  # off the page
    b"q -100000 400 m 100000 400 l S Q\n",                                                          # an endless line
    b"q 0.001 0 0 0.001 0 0 cm 0 g 100000 700000 m " + b"110000 700000 l 110000 690000 l " * 6 + b"h f Q\n",  # its own scale
    b"q " + b"-100000 -100000 m " + b"100000 -100000 l 100000 100000 l " * 6 + b"h W n 0 g 50 50 20 20 re f Q\n",  # a clip
])
def test_a_sound_page_is_not_touched(tmp_path, content):
    with pymupdf.open(_pdf(tmp_path, content)) as doc:
        before = doc[0].read_contents()
        assert strokes.drop_broken(doc) == []
        assert doc[0].read_contents() == before


def test_a_stroke_whose_start_is_broken_starts_at_its_first_sound_piece():
    body = b"q 0 g 99999999 5 m " + b"10 10 l 20 10 l 20 20 l " * 3 + b"h f Q"
    new = strokes.mended(body, (0, 0, 600, 800))
    assert b"99999999" not in new and new.split()[3:6] == [b"10.000000", b"10.000000", b"m"]
