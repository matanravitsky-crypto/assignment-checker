"""A student's file whose bytes were damaged never gets an automatic grade (2026-12-16: 1% of the real works)."""
from __future__ import annotations

import os

import pymupdf
import pytest

from grading import damaged


def _pdf(path, pages: int = 3):
    doc = pymupdf.open()
    for n in range(pages):
        page = doc.new_page(width=595, height=842)
        for row in range(30):
            page.insert_text((60, 60 + 24 * row), f"page {n} row {row}: det(A) = {n * row} and {row * 37 % 91}")
        pix = pymupdf.Pixmap(pymupdf.csRGB, 60, 60, os.urandom(60 * 60 * 3), False)
        page.insert_image(pymupdf.Rect(400, 600, 500, 700), pixmap=pix)
    doc.save(path, deflate=True)
    doc.close()
    return path


def _hurt(path, page: int, what: str):
    """Other bytes in the middle of one stream of the page; the file's size and structure stay."""
    with pymupdf.open(path) as doc:
        xref = doc[page - 1].get_contents()[0] if what == "content" else doc[page - 1].get_images()[0][0]
        raw = doc.xref_stream_raw(xref)
    data = path.read_bytes()
    at = data.index(raw) + len(raw) // 2
    path.write_bytes(data[:at] + bytes(b ^ 0x5A for b in data[at:at + 20]) + data[at + 20:])
    return path


def test_a_whole_file_passes(tmp_path):
    assert damaged.pages([_pdf(tmp_path / "0001.pdf")]) == {}


@pytest.mark.parametrize("what", ["content", "image"])
def test_the_damaged_page_is_named(tmp_path, what):
    f = _hurt(_pdf(tmp_path / "0001.pdf"), 2, what)
    assert damaged.pages([f]) == {"0001.pdf": [2]}
    assert "עמוד 2" in damaged.message(damaged.pages([f]))


def test_a_photo_cut_short(tmp_path):
    pix = pymupdf.Pixmap(pymupdf.csRGB, 80, 80, os.urandom(80 * 80 * 3), False)
    whole, cut = tmp_path / "a.jpg", tmp_path / "b.jpg"
    whole.write_bytes(pix.tobytes("jpeg"))
    cut.write_bytes(pix.tobytes("jpeg")[:-900])
    assert damaged.pages([whole, cut]) == {"b.jpg": [1]}


def test_a_file_that_is_not_a_pdf_is_left_to_the_grading(tmp_path):
    f = tmp_path / "0001.pdf"
    f.write_bytes(b"not a pdf")
    assert damaged.pages([f]) == {}
