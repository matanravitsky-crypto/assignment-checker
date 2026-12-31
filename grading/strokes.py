"""A broken pen stroke in a student's PDF, left out before anything draws the page.

LA5 0531 (page 9) and 0394 (page 5), 2026-12-16: the tablet app saved one pen stroke with damaged numbers
("446.813.6906615292"), and the stroke runs to coordinates like 44,784,746,496 on a page 455 wide. MuPDF fills the
stroke and covers much of the page in black, so the grader read, and the student got back, a blackened page. (Viewers
differ: PDFium, Chrome's engine, draws 0531 all black and 0394 blank. In both files nothing was written under the black.)

`drop_broken(doc)` changes only the open document, never the student's file. It is called wherever a student's file is
opened to be drawn or measured (grade.submission_pdf, flat_submission, factory/ink_guard, factory/safety,
factory/checklist), so all of them see the same page. Only a filled outline of MIN_SEGMENTS pieces or more with a point
over FAR away is touched, and only its pieces that leave the page or jump across it: the rest of the stroke stays. Clip paths,
rectangles and unfilled lines are left as they are (a huge background or an endless ruled line is legitimate).
Not covered: a broken stroke inside a form XObject or an annotation.
"""
from __future__ import annotations

import math
import re

import pymupdf

from . import rescue

FAR = 14400.0      # PDF's own limit for a page's side (200 inches): no real pen stroke reaches this far
MIN_SEGMENTS = 8   # a simple filled shape (a background drawn as four lines) is not a pen stroke
EDGE = 0.1         # in a broken stroke, a piece this share of the page's long side outside the page is dropped
JUMP = 0.1         # and so is one that jumps this share away from where the pen was: damaged numbers can land on the page

# cheap look at the raw bytes: a number of 5 digits or more before the point, or one with two points in it
_SUSPECT = re.compile(rb"(?<![\d.])\d{5,}|\d\.\d*\.\d")
_TOKEN = re.compile(rb"\((?:\\.|[^\\()])*\)|<<|>>|<[0-9A-Fa-f\s]*>|[\[\]{}]|/[^\s\[\]<>()/{}%]*|[^\s\[\]<>()/{}%]+", re.S)
_NUMBER = re.compile(rb"[+-]?(?:\d+\.?\d*|\.\d+)\Z")
_INLINE_END = re.compile(rb"\sEI(?=\s|\Z)")
_OPERANDS = {b"m": 2, b"l": 2, b"c": 6, b"v": 4, b"y": 4, b"re": 4, b"h": 0}
_FILLS = {b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"}
_PAINTS = _FILLS | {b"S", b"s", b"n"}
_IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _times(m: tuple, n: tuple) -> tuple:
    a, b, c, d, e, f = m
    g, h, i, j, k, o = n
    return (a * g + b * i, a * h + b * j, c * g + d * i, c * h + d * j, e * g + f * i + k, e * h + f * j + o)


def _points(numbers: list[float], m: tuple) -> list[tuple[float, float]]:
    return [(m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]) for x, y in zip(numbers[::2], numbers[1::2])]


def _mend(path: list[tuple], ctm: tuple, box: tuple) -> list[tuple[int, int, bytes]]:
    """The edits (start, end, new bytes) that take the broken pieces out of one filled outline; [] when it is sound."""
    if len(path) < MIN_SEGMENTS:
        return []
    placed = [(op, start, end, numbers, [] if op == b"re" else _points(numbers, ctm)) for op, start, end, numbers in path]
    x0, y0, x1, y1 = box

    def inside(p: tuple[float, float]) -> bool:
        return x0 <= p[0] <= x1 and y0 <= p[1] <= y1

    every = [p for *_, points in placed for p in points]
    # far away altogether (LA5 0627: writing left off the page) covers nothing; broken = on the page and far from it
    if not any(abs(v) > FAR for p in every for v in p) or not any(inside(p) for p in every):
        return []
    reach = JUMP * max(x1 - x0, y1 - y0)
    edits, pen_down, pen = [], False, None
    for op, start, end, numbers, points in placed:
        if op == b"re":
            pen_down = True
        elif op == b"h":
            if not pen_down:
                edits.append((start, end, b""))
        elif not all(inside(p) for p in points) or (op != b"m" and pen_down and pen is not None
                                                     and any(math.dist(p, pen) > reach for p in points)):
            edits.append((start, end, b""))
            if op == b"m":
                pen_down, pen = False, None
        elif op != b"m" and not pen_down:  # the stroke's start was dropped: it starts here
            edits.append((start, end, b"%f %f m" % tuple(numbers[-2:])))
            pen_down, pen = True, points[-1]
        else:
            pen_down, pen = True, points[-1]
    return edits


def mended(content: bytes, box: tuple[float, float, float, float]) -> bytes | None:
    """A page's content (as MuPDF writes it, `Page.clean_contents`) without the broken pieces of its filled strokes.
    box: (x0, y0, x1, y1) in the page's own units; a piece of a broken stroke that leaves it is dropped. None when
    nothing is broken."""
    edits: list[tuple[int, int, bytes]] = []
    ctm, saved = _IDENTITY, []
    numbers: list[tuple[float, int]] = []
    path: list[tuple] = []
    clip = False
    at = 0
    while (token := _TOKEN.search(content, at)) is not None:
        word, at = token.group(), token.end()
        if _NUMBER.match(word):
            numbers.append((float(word), token.start()))
            continue
        need = _OPERANDS.get(word)
        if need is not None and len(numbers) >= need:
            used = numbers[len(numbers) - need:]
            path.append((word, used[0][1] if used else token.start(), token.end(), [v for v, _ in used]))
        elif word in (b"W", b"W*"):
            clip = True
        elif word in _PAINTS:
            if word in _FILLS and not clip:
                edits += _mend(path, ctm, box)
            path, clip = [], False
        elif word == b"q":
            saved.append(ctm)
        elif word == b"Q":
            ctm = saved.pop() if saved else ctm
        elif word == b"cm" and len(numbers) >= 6:
            ctm = _times(tuple(v for v, _ in numbers[-6:]), ctm)
        elif word == b"ID":  # an inline picture: its bytes are not operators
            end = _INLINE_END.search(content, at)
            at = end.end() if end else len(content)
        numbers = []
    if not edits:
        return None
    out, last = [], 0
    for start, end, new in edits:
        out += [content[last:start], new]
        last = end
    return b"".join([*out, content[last:]])


def _mend_page(doc: pymupdf.Document, number: int) -> bool:
    page = doc[number]
    page.clean_contents()  # the numbers as MuPDF itself reads them, in one stream
    media = page.mediabox
    edge = EDGE * max(media.width, media.height)
    new = mended(page.read_contents(), (media.x0 - edge, media.y0 - edge, media.x1 + edge, media.y1 + edge))
    if new is None:
        return False
    doc.update_stream(page.get_contents()[0], new)
    return True


def drop_broken(doc: pymupdf.Document) -> list[int]:
    """Takes the broken pen strokes out of an open PDF, in memory. Returns the pages it changed (from 0); a page with
    nothing broken is not touched at all. Never raises: a page it can't mend stays as it is."""
    if not doc.is_pdf:
        return []
    rescue.mend(doc)  # first: the page's drawing commands may themselves be damaged (damaged.py)
    changed: list[int] = []
    trial = None
    try:
        for number in range(doc.page_count):
            try:
                if not _SUSPECT.search(doc[number].read_contents()):
                    continue
                trial = trial or pymupdf.open("pdf", doc.tobytes())  # rewriting a sound page is tried on a copy
                if _mend_page(trial, number) and _mend_page(doc, number):
                    changed.append(number)
            except (RuntimeError, ValueError, IndexError):
                continue
    finally:
        if trial is not None:
            trial.close()
    return changed


_TAIL = 4096       # the page's last commands are enough to see whether its last path was drawn
_BUILDS = {b"m", b"l", b"c", b"v", b"y", b"re", b"h", b"W", b"W*"}


def _left_open(content: bytes) -> bool:
    """Does the page end with a path that no command draws or drops? Its operators only: numbers are skipped."""
    left = False
    for token in _TOKEN.finditer(content[-_TAIL:]):
        word = token.group()
        if word in _BUILDS:
            left = True
        elif word in _PAINTS:
            left = False
    return left


def _ends_open(doc: pymupdf.Document, page: pymupdf.Page) -> bool:
    """The page's own commands, or a form it draws (0350: the tablet app keeps the whole page in one): a path left
    open inside a form goes on into the page. A form that can't be read counts as open: ending no path does nothing."""
    if _left_open(page.read_contents()):
        return True
    for form in page.get_xobjects():
        try:
            if _left_open(doc.xref_stream(form[0]) or b""):
                return True
        except (RuntimeError, ValueError):
            return True
    return False


def end_open_paths(doc: pymupdf.Document) -> list[int]:
    """Ends a path that a page leaves open, in memory. Returns the pages it changed (from 0).

    LA7 0350 (2026-12-31): the damaged writing of page 7 stops in the middle of a stroke. Nothing shows as the student
    sent it, but the page's next command is our first mark, and it drew the whole broken stroke too: red lines and
    patches over the page the student gets back. "n" ends a path without drawing it, and does nothing where none is
    open. Called on the document the marks are drawn on (grade.submission_pdf). Never raises."""
    changed: list[int] = []
    if not doc.is_pdf:
        return changed
    for page in doc:
        try:
            streams = page.get_contents()
            if not streams or not _ends_open(doc, page):
                continue
            end = doc.get_new_xref()
            doc.update_object(end, "<<>>")
            doc.update_stream(end, b"\nn\n", new=True)
            doc.xref_set_key(page.xref, "Contents", "[" + " ".join(f"{x} 0 R" for x in [*streams, end]) + "]")
            changed.append(page.number)
        except (RuntimeError, ValueError):
            continue
    return changed
