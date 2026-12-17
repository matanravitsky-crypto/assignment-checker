"""A page whose compressed bytes were damaged gets its writing back (grading/rescue.py, 2026-12-17)."""
import math
import random
import zlib

import pymupdf
import pytest

from grading import damaged, inflate, rescue, strokes


@pytest.fixture(autouse=True)
def own_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("ASSIGNMENT_WORK", str(tmp_path / "work"))


def pen_page(lines=260) -> bytes:
    """Writing as a tablet app saves it: many short outlines."""
    r, out = random.Random(4), []
    for n in range(lines):
        x, y = 40 + (n % 20) * 25, 800 - (n // 20) * 55
        pts = [(x + 9 * math.cos(k / 5) + r.random(), y + 14 * math.sin(k / 5) + r.random()) for k in range(40)]
        out.append("%.4f %.4f m" % pts[0])
        out += ["%.4f %.4f %.4f %.4f %.4f %.4f c" % (*a, *b, *c) for a, b, c in zip(pts[1::3], pts[2::3], pts[3::3])]
        out.append("h f")
    return "\n".join(out).encode()


def pdf(tmp_path, compressed: bytes, picture=None):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    if picture:
        page.insert_image(page.rect, pixmap=picture)
        xref = page.get_images()[0][0]
    else:
        page.insert_text((1, 1), ".")
        xref = page.get_contents()[0]
    doc.update_stream(xref, compressed, compress=False)
    doc.xref_set_key(xref, "Filter", "/FlateDecode")
    doc.save(tmp_path / "0001.pdf")
    return tmp_path / "0001.pdf"


def hit(data: bytes, at: int, n: int) -> bytes:
    r = random.Random(7)
    return data[:at] + bytes(r.randrange(256) for _ in range(n)) + data[at + n:]


def test_the_tokens_say_what_zlib_says():
    data = pen_page(30)
    out = bytearray()
    for t in inflate.tokens(zlib.compress(data)):
        if len(t) == 2:
            out.append(t[1])
        else:
            for _ in range(t[1]):
                out.append(out[-t[2]])
    assert bytes(out) == data


@pytest.mark.parametrize("part", [3, 2])
def test_everything_after_the_damage_comes_back_in_its_place(part):
    data = pen_page()
    packed = zlib.compress(data)
    at = len(packed) // part
    text, end = rescue._text(hit(packed, at, 220), rescue.time.monotonic() + 60)
    assert end and len(text) == len(data)
    assert text.count(0) < 0.05 * len(data)
    after = len(data) // part + 3000
    assert all(a in (0, b) for a, b in zip(text[after:], data[after:]))  # what is not known says so: nothing is invented


def test_the_students_file_is_never_changed(tmp_path):
    packed = zlib.compress(pen_page())
    f = pdf(tmp_path, hit(packed, len(packed) // 3, 220))
    before = f.read_bytes()
    with pymupdf.open(f) as doc:
        raw = doc.xref_stream_raw(doc[0].get_contents()[0])
        assert list(rescue.mend(doc)) == [0]
        assert doc.xref_stream_raw(doc[0].get_contents()[0]) != raw
        assert damaged.streams(doc) == {}
    assert f.read_bytes() == before


def test_a_picture_is_resumed_below_the_damage_and_the_page_is_whole(tmp_path):
    r = random.Random(2)
    w, h = 400, 1600
    data = b"".join(bytes(255 - (r.randrange(40) if x % 3 else 0) for x in range(w)) for _ in range(h))
    z = zlib.compressobj(6)
    packed = z.compress(data) + z.flush()
    broken = None
    for at in range(len(packed) // 3, len(packed) * 2 // 3, 211):  # a place where zlib itself gives up
        try:
            zlib.decompress(hit(packed, at, 900))
        except zlib.error as e:
            if "check" not in str(e):
                broken = hit(packed, at, 900)
                break
    assert broken
    f = pdf(tmp_path, broken, pymupdf.Pixmap(pymupdf.csGRAY, w, h, data, False))
    with pymupdf.open(f) as doc:
        xref = doc[0].get_images()[0][0]
        rescue.mend(doc)
        assert doc.xref_stream(xref)[-100 * w:] == data[-100 * w:]


def test_a_sound_file_is_not_touched(tmp_path):
    f = pdf(tmp_path, zlib.compress(pen_page(40)))
    with pymupdf.open(f) as doc:
        raw = doc.xref_stream_raw(doc[0].get_contents()[0])
        assert rescue.mend(doc) == {} and strokes.drop_broken(doc) == []
        assert doc.xref_stream_raw(doc[0].get_contents()[0]) == raw


def test_only_a_page_that_came_back_whole_needs_no_person(tmp_path, monkeypatch):
    packed = zlib.compress(pen_page(40))
    f = pdf(tmp_path, hit(packed, len(packed) // 2, 200))
    for whole, left in ((True, {}), (False, {"0001.pdf": [1]})):
        monkeypatch.setattr(rescue, "mend", lambda doc, whole=whole: {0: whole})
        assert damaged.pages([f], mended=True) == left
    assert damaged.pages([f]) == {"0001.pdf": [1]}


def test_unknown_digits_are_left_out_not_invented():
    text, kept, lost = rescue._commands(b"q 10.5 20.5 m 11.5 21.5 l \0\0.5 22.5 l 99\0.5 22.5 l 12.5 2\0.1 l f Q")
    assert b"99" not in text and lost == 1
    assert text.endswith(b"f\nQ\nn") and text.count(b" l") + text.count(b" m") == kept
