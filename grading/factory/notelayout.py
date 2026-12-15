"""Where the notes of a page go, so a page with many notes stays in order (the team, 6.12 and 7.12: "even with many
notes, written well and not in a mess"; hw5 request 2). A drop-in for the system's engine with `mathrender`; not
connected (work order 3 in `references/system-work-orders.md`).

`layout(page, items)` places every note of a page, top to bottom:
1. On free paper right next to its box: under it, over it, beside it, then sliding a little along its line. Free
   means no ink, no other box and no note already placed. Never over the student's writing.
2. If it fits nowhere near at the full size, the same at 85% and at 72% (the system's sizes).
3. Still nowhere: a small number by the box, and the note with the same number in a list on free paper at the foot
   of the page (or, if the page has none, on the grade page: `summary`). No long line across the page.
Lines from a note to its box are short (the note is never further than `NEAR` from it), and only when the note
does not touch its box.
`draw(page, items)` places and draws; it returns the notes that went to the grade page.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pymupdf

from . import mathrender

RED = (0.85, 0, 0)
SIZES = (1.0, 0.85, 0.72)  # the system's: full, 85%, 72%
NEAR = 60.0                # a note further than this from its box is not "by it" (about two lines of writing)
GAP = 2.0                  # between a note and its box, and between two notes
EDGE = 6.0                 # from the page's edge
INK_OK = 0.0015            # share of dark pixels a note may cover, with a 2 pt rim (dust, a dot of the grid)
SCALE = 1.0                # pixels per point for the free-paper map
DARK = 200


@dataclass
class Placed:
    index: int
    rect: pymupdf.Rect | None   # None: on the grade page
    size: float
    number: int = 0             # > 0: the note is in the page's numbered list
    line: tuple | None = None   # a short line from the note to the box


def strip_grid(ink: np.ndarray, share: float = 0.7) -> np.ndarray:
    """The squared paper is not writing: a row or a column of pixels dark over more than 70% of the page is a grid line
    (hw5 0118, 7.12: a dark blue grid counted as ink, and a note found no free paper next to its box). A line of
    handwriting never runs across 70% of the page as one row of pixels."""
    out = ink.copy()
    rows = ink.mean(axis=1) > share
    cols = ink.mean(axis=0) > share
    for k in (-1, 1):  # a grid line is often two pixels thick
        rows |= np.roll(rows, k) & (ink.mean(axis=1) > share / 2)
        cols |= np.roll(cols, k) & (ink.mean(axis=0) > share / 2)
    out[rows, :] = False
    out[:, cols] = False
    return out


def _ink_map(page: pymupdf.Page) -> np.ndarray:
    pix = page.get_pixmap(matrix=pymupdf.Matrix(SCALE, SCALE), colorspace=pymupdf.csGRAY, alpha=False, annots=True)
    a = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, :pix.width]
    return strip_grid(a < DARK)


class _Free:
    def __init__(self, page: pymupdf.Page):
        self.page = page
        self.ink = _ink_map(page)
        self.taken: list[pymupdf.Rect] = []

    def ink_share(self, r: pymupdf.Rect) -> float:
        x0, y0 = max(int(r.x0 * SCALE), 0), max(int(r.y0 * SCALE), 0)
        x1, y1 = min(int(r.x1 * SCALE) + 1, self.ink.shape[1]), min(int(r.y1 * SCALE) + 1, self.ink.shape[0])
        if x1 <= x0 or y1 <= y0:
            return 1.0
        return float(self.ink[y0:y1, x0:x1].mean())

    def ok(self, r: pymupdf.Rect) -> bool:
        inner = self.page.rect + (EDGE, EDGE, -EDGE, -EDGE)
        if not inner.contains(r):
            return False
        grown = r + (-GAP, -GAP, GAP, GAP)
        if any(grown.intersects(t) for t in self.taken):
            return False
        return self.ink_share(r + (-2, -2, 2, 2)) <= INK_OK  # a rim: a note never touches the writing


def _distance(a: pymupdf.Rect, b: pymupdf.Rect) -> float:
    dx = max(b.x0 - a.x1, a.x0 - b.x1, 0)
    dy = max(b.y0 - a.y1, a.y0 - b.y1, 0)
    return (dx * dx + dy * dy) ** 0.5


def _candidates(box: pymupdf.Rect, w: float, h: float):
    """Nearest first: under, over, beside the box (right-aligned first: Hebrew), then sliding along its line."""
    yield pymupdf.Rect(box.x1 - w, box.y1 + GAP, box.x1, box.y1 + GAP + h)
    yield pymupdf.Rect(box.x0, box.y1 + GAP, box.x0 + w, box.y1 + GAP + h)
    yield pymupdf.Rect(box.x1 - w, box.y0 - GAP - h, box.x1, box.y0 - GAP)
    yield pymupdf.Rect(box.x0, box.y0 - GAP - h, box.x0 + w, box.y0 - GAP)
    yield pymupdf.Rect(box.x0 - GAP - w, box.y0, box.x0 - GAP, box.y0 + h)
    yield pymupdf.Rect(box.x1 + GAP, box.y0, box.x1 + GAP + w, box.y0 + h)
    for dy in range(0, int(NEAR) + 1, 4):
        for sign in (1, -1):
            y = (box.y1 + GAP + dy) if sign > 0 else (box.y0 - GAP - h - dy)
            for dx in range(0, int(NEAR + w) + 1, 8):
                for x0 in (box.x1 - w - dx, box.x0 + dx - w / 2):
                    yield pymupdf.Rect(x0, y, x0 + w, y + h)


def layout(page: pymupdf.Page, items: list[dict], size: float = 9.0) -> list[Placed]:
    """items: [{"box": Rect in points, "note": text}] for one page. Boxes are taken first (a note never covers one)."""
    free = _Free(page)
    boxes = [pymupdf.Rect(it["box"]) for it in items]
    free.taken.extend(b + (-1, -1, 1, 1) for b in boxes)
    order = sorted(range(len(items)), key=lambda i: (round(boxes[i].y0 / 8), -boxes[i].x1))
    out: list[Placed] = []
    waiting: list[int] = []
    for i in order:
        box, note = boxes[i], items[i]["note"]
        done = False
        for k in SIZES:
            w, h = mathrender.measure_note(note, size * k)
            w, h = w + 3, h + 1
            for c in _candidates(box, w, h):
                if _distance(c, box) > NEAR:
                    continue
                if free.ok(c):
                    free.taken.append(c)
                    line = None
                    if _distance(c, box) > GAP + 3:
                        line = _short_line(c, box)
                    out.append(Placed(i, c, size * k, line=line))
                    done = True
                    break
            if done:
                break
        if not done:
            waiting.append(i)
    # the rest: numbered, in a list on free paper at the foot of the page, or on the grade page
    for n, i in enumerate(waiting, 1):
        note = items[i]["note"]
        k = SIZES[-1]
        w, h = mathrender.measure_note(f"{n}. " + note, size * k)
        w, h = w + 3, h + 1
        spot = None
        y = page.rect.y1 - EDGE - h
        while y > page.rect.height * 0.5 and spot is None:
            for x1 in np.arange(page.rect.x1 - EDGE, page.rect.x0 + EDGE + w, -12):
                c = pymupdf.Rect(x1 - w, y, x1, y + h)
                if free.ok(c):
                    spot = c
                    break
            y -= 4
        if spot is not None:
            free.taken.append(spot)
        out.append(Placed(i, spot, size * k, number=n))
    return sorted(out, key=lambda p: p.index)


def _short_line(note: pymupdf.Rect, box: pymupdf.Rect) -> tuple:
    nx = min(max((box.x0 + box.x1) / 2, note.x0), note.x1)
    ny = note.y0 if note.y0 > box.y1 else note.y1 if note.y1 < box.y0 else (note.y0 + note.y1) / 2
    bx = min(max(nx, box.x0), box.x1)
    by = box.y1 if note.y0 > box.y1 else box.y0 if note.y1 < box.y0 else ny
    return (nx, ny), (bx, by)


def _badge(page: pymupdf.Page, box: pymupdf.Rect, n: int) -> None:
    c = pymupdf.Point(box.x1 + 4, box.y0 - 4)
    page.draw_circle(c, 4.2, color=RED, fill=(1, 1, 1), width=0.7)
    page.insert_text(c + (-2.1 if n < 10 else -3.8, 2.3), str(n), fontsize=6.5, color=RED)


def draw(page: pymupdf.Page, items: list[dict], size: float = 9.0, color=RED) -> list[dict]:
    """Place and draw every note of the page (the boxes are drawn by the caller). Returns the items that go to the
    grade page, each with its number."""
    to_summary = []
    for p in layout(page, items, size):
        it = items[p.index]
        note = (f"{p.number}. " if p.number else "") + it["note"]
        if p.number:
            _badge(page, pymupdf.Rect(it["box"]), p.number)
        if p.rect is None:
            to_summary.append({**it, "number": p.number})
            continue
        page.draw_rect(p.rect, color=None, fill=(1, 1, 1), fill_opacity=0.85)
        if mathrender.draw_note(page, note, p.rect, size=p.size, color=color) is None:
            to_summary.append({**it, "number": p.number})
            continue
        if p.line:
            page.draw_line(*p.line, color=color, width=0.5)
    return to_summary
