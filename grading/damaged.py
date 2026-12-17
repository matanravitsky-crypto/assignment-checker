"""A student's file whose bytes were damaged on the way: found before the work gets a grade.

2026-12-16: 23 of 1,685 real works had a stretch of bytes replaced inside a PDF (the size and structure stayed, so the
file opens). What it looks like depends on what was hit: a page covered in black (LA5 0531), a scan black from the
middle down (LA4 0312), or a page whose pen strokes are simply gone and reads as "not answered" (LA5 0624, 0700). The
last is the dangerous one: nothing on the page says that something is missing.

PDF compresses pages and pictures with zlib, which ends with a checksum of the data, so damage of any kind inside them
is found for certain, not guessed from how the page looks. `pages(files)` says which pages were hit. A work with one is
graded on what can be seen and waits in the manual review queue (grade_assignment): its grade is a suggestion. Not covered: a JPEG damaged inside (it has no checksum;
only one cut short is found), and a file that is whole but was scanned cropped or with a page missing.
"""
from __future__ import annotations

import zlib
from pathlib import Path

import pymupdf

_CHUNK = 1 << 20
SOMEWHERE = 0  # damage that can't be tied to one page
_JPEG = {".jpg", ".jpeg"}


def _flate_broken(raw: bytes) -> bool:
    """Does this zlib stream fail its own checksum, or end too early?"""
    z = zlib.decompressobj()
    try:
        for at in range(0, len(raw), _CHUNK):
            z.decompress(raw[at:at + _CHUNK])
            if z.eof:
                return False
    except zlib.error:
        return True
    return True


def _jpeg_broken(raw: bytes) -> bool:
    """A JPEG without its end mark was cut short."""
    return raw[:2] == b"\xff\xd8" and b"\xff\xd9" not in raw[-4096:]


def _stream_broken(doc: pymupdf.Document, xref: int) -> bool:
    kind, value = doc.xref_get_key(xref, "Filter")
    first = value.strip("[] ").split("/")[1].strip() if kind in ("name", "array") and "/" in value else ""
    if first not in ("FlateDecode", "Fl", "DCTDecode", "DCT"):
        return False
    raw = doc.xref_stream_raw(xref) or b""
    return _flate_broken(raw) if first.startswith("Fl") else _jpeg_broken(raw)


def _object_broken(doc: pymupdf.Document, xref: int) -> bool:
    """The rest of the file: a page's settings that can't be read (LA5 1011), a font, a form inside a form. A number
    that no object has is an ordinary gap, and a bare stream no page draws (Samsung Notes' private copy of the notes:
    LA0 0070, LA4 0337) is not seen by anyone."""
    try:
        text = doc.xref_object(xref)
        return ("/Subtype" in text or "/Length1" in text) and _stream_broken(doc, xref)
    except (RuntimeError, ValueError) as e:
        return "cannot find object" not in str(e)


def _page_streams(page: pymupdf.Page) -> set[int]:
    """Everything the page draws: its content, its pictures (and their masks) and its forms."""
    doc = page.parent
    found = set(page.get_contents())
    for image in page.get_images(full=True):
        found |= {image[0], image[1]}
    found |= {form[0] for form in page.get_xobjects()}
    for annot in page.annots() or []:
        kind, value = doc.xref_get_key(annot.xref, "AP/N")
        if kind == "xref":
            found.add(int(value.split()[0]))
    return {x for x in found if x > 0}


def streams(doc: pymupdf.Document, seen: dict[int, bool] | None = None) -> dict[int, list[int]]:
    """{page, from 0: the damaged streams it draws ([] when the page itself can't be read)}, only damaged pages."""
    hit: dict[int, list[int]] = {}
    known = {} if seen is None else seen
    for number in range(doc.page_count):
        try:
            drawn = _page_streams(doc[number])
        except (RuntimeError, ValueError, IndexError):
            hit[number] = []
            continue
        for xref in drawn:
            if xref not in known:
                try:
                    known[xref] = _stream_broken(doc, xref)
                except (RuntimeError, ValueError):
                    known[xref] = True
        if any(known[x] for x in drawn):
            hit[number] = sorted(x for x in drawn if known[x])
    return hit


def _file_pages(path: Path, mended: bool) -> list[int]:
    if path.suffix.lower() in _JPEG:
        return [1] if _jpeg_broken(path.read_bytes()) else []
    if path.suffix.lower() != ".pdf":
        return []
    known: dict[int, bool] = {}
    with pymupdf.open(path) as doc:
        hit = streams(doc, known)
        if not hit and any(_object_broken(doc, x) for x in range(1, doc.xref_length()) if x not in known):
            return [SOMEWHERE]
        if hit and mended:
            from . import rescue
            whole = rescue.mend(doc)
            return [n + 1 for n in hit if not whole.get(n)]
    return [n + 1 for n in hit]


def pages(files: list[Path], mended: bool = False) -> dict[str, list[int]]:
    """{file name: its damaged pages, from 1; [SOMEWHERE] when no page can be named}, only files with damage.
    mended: leave out the pages whose writing comes back whole (rescue.py). A file that can't be opened at all is left to grade.submission_pdf, which reports it."""
    out = {}
    for f in files:
        try:
            hit = _file_pages(Path(f), mended)
        except (RuntimeError, ValueError, OSError):
            continue
        if hit:
            out[Path(f).name] = hit
    return out


def message(found: dict[str, list[int]]) -> str:
    """What the person in the manual review queue reads."""
    def place(hit: list[int]) -> str:
        return "לא ידוע באיזה עמוד" if hit == [SOMEWHERE] else f"עמוד {', '.join(map(str, hit))}"
    where = "; ".join(place(hit) + (f" בקובץ {name}" if len(found) > 1 else "") for name, hit in found.items())
    return (f"הקובץ של הסטודנט פגום ({where}): המערכת שחזרה מה שאפשר, אבל ייתכן שחלק מהכתב עדיין חסר, מוסתר או מעוות, גם אם העמוד נראה ריק. "
            "הציון כאן הוא הצעה לפי מה שרואים. יש לבדוק את העמודים האלה ולוודא שלא ירדו נקודות על כתב שחסר בגלל הנזק.")
