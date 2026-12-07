"""A box on the very writing: the grader's rough box tightened to the student's ink around it, locally, at no cost.

A drop-in for the system's engine (work order 2 in `references/system-work-orders.md`), between the zoom pass and
the drawing; not connected. It works on the page as the student sees it, which after `ink_guard.normalize` is the
same page the grader read (no /Rotate, no CropBox), so the box is in the page's own points with nothing to convert.

    tighten(page, box) -> (box, how)

1. Look at the box and a margin around it (`MARGIN` of the box's size, at least `MIN_MARGIN` points).
2. Find the ink there (dark pixels, the grader's red marks left out) and join it into blobs: strokes closer than
   `JOIN` points are one blob, so a number or a short expression stays whole.
3. Keep the blobs with at least `SHARE` of their ink inside the rough box (one it only grazes, like the top
   of the next line, is left out); none with half inside: keep the rough box; the new box is around them, plus `PAD`.
4. Refuse to move when it would be a guess: no ink at all (`"blank"`: report it, the gate counts it), or the new box
   is far larger than the rough one (`"kept"`: the writing around is too dense to tell; the rough box stays).

The result never leaves the page, never shrinks below the writing it covers, and keeps the rough box when unsure.
"""
from __future__ import annotations

import numpy as np
import pymupdf

SCALE = 2.0         # 144 dpi: a 0.9 pt pen stroke is about 2 pixels wide
DARK = 200          # the same cut as safety.py (calibrated on a real tablet work, 2026-12-07)
MARGIN = 1.0        # look this far around the rough box, as a share of its size (an expression the box
#                    only half covers must be seen whole; MAX_GROWTH stops it swallowing the page)
MIN_MARGIN = 6.0    # points
JOIN = 6.0          # strokes closer than this sideways (points) are one blob: the gaps inside a handwritten word
JOIN_V = 2.0        # and up and down: two lines of writing 2 pt apart stay two (the real page: lines touch at 6)
PAD = 2.0           # points around the writing
SHARE = 0.5         # a blob counts when at least half its ink is inside the rough box (the real page: the
#                    next line's "1" and "=" had 32-36% inside)
MAX_GROWTH = 2.5    # a new box more than 2.5x the rough box's area is a guess: keep the rough one


def _ink(page: pymupdf.Page, clip: pymupdf.Rect) -> np.ndarray:
    pix = page.get_pixmap(matrix=pymupdf.Matrix(SCALE, SCALE), clip=clip, alpha=False, colorspace=pymupdf.csRGB)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3).astype(np.int16)
    dark = a.mean(axis=2) < DARK
    red = (a[:, :, 0] - np.maximum(a[:, :, 1], a[:, :, 2])) > 60
    return dark & ~red


def _dilate(mask: np.ndarray, rx: int, ry: int) -> np.ndarray:
    """Grow the ink by rx pixels sideways and ry up and down: letters of a line join, lines do not."""
    out = mask.copy()
    for dy in range(-ry, ry + 1):
        for dx in range(-rx, rx + 1):
            shifted = np.zeros_like(mask)
            ys = slice(max(dy, 0), mask.shape[0] + min(dy, 0))
            xs = slice(max(dx, 0), mask.shape[1] + min(dx, 0))
            yd = slice(max(-dy, 0), mask.shape[0] + min(-dy, 0))
            xd = slice(max(-dx, 0), mask.shape[1] + min(-dx, 0))
            shifted[ys, xs] = mask[yd, xd]
            out |= shifted
    return out


def _labels(mask: np.ndarray) -> tuple[np.ndarray, int]:
    """Connected blobs (4-neighbour), without scipy."""
    lab = np.zeros(mask.shape, dtype=np.int32)
    n = 0
    h, w = mask.shape
    for y, x in zip(*np.nonzero(mask)):
        if lab[y, x]:
            continue
        n += 1
        stack = [(y, x)]
        lab[y, x] = n
        while stack:
            cy, cx = stack.pop()
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = n
                    stack.append((ny, nx))
    return lab, n


def tighten(page: pymupdf.Page, box) -> tuple[pymupdf.Rect, str]:
    rough = pymupdf.Rect(box) & page.rect
    if rough.is_empty:
        return pymupdf.Rect(box), "off_page"
    mx = max(MIN_MARGIN, MARGIN * rough.width)
    my = max(MIN_MARGIN, MARGIN * rough.height)
    area = pymupdf.Rect(rough.x0 - mx, rough.y0 - my, rough.x1 + mx, rough.y1 + my) & page.rect
    ink = _ink(page, area)
    if not ink.any():
        return rough, "blank"
    joined = _dilate(ink, max(1, int(round(JOIN * SCALE / 2))), max(1, int(round(JOIN_V * SCALE / 2))))
    lab, n = _labels(joined)
    # the rough box in the pixels of `area`
    rx0, ry0 = int((rough.x0 - area.x0) * SCALE), int((rough.y0 - area.y0) * SCALE)
    rx1, ry1 = int((rough.x1 - area.x0) * SCALE), int((rough.y1 - area.y0) * SCALE)
    in_box = np.zeros_like(ink)
    in_box[ry0:ry1, rx0:rx1] = True
    shares = {}
    for b in set(np.unique(lab[in_box & ink])) - {0}:
        blob = (lab == b) & ink
        shares[b] = (blob & in_box).sum() / blob.sum()
    if not shares:
        return rough, "blank"
    # a blob the rough box only grazes (the top of the next line) is not what the note is about
    inside = {b for b, sh in shares.items() if sh >= SHARE}
    if not inside:  # the box only grazes writing on every side: which one it means is a guess
        return rough, "kept"
    # in dense writing (a matrix, a fraction) the box's own expression joins its neighbours into one blob that runs out
    # of the box; it then counts as "grazed" and the box would shrink to a fragment (hw4 0884, 7.12: a whole fraction
    # became "1-α"). When the ink dropped inside the box outweighs the ink kept, the rough box is the better one.
    kept_in = sum((((lab == b) & ink) & in_box).sum() for b in inside)
    dropped_in = sum((((lab == b) & ink) & in_box).sum() for b in shares if b not in inside)
    if dropped_in > kept_in:
        return rough, "kept"
    keep = np.isin(lab, list(inside)) & ink
    ys, xs = np.nonzero(keep)
    new = pymupdf.Rect(area.x0 + xs.min() / SCALE - PAD, area.y0 + ys.min() / SCALE - PAD,
                       area.x0 + (xs.max() + 1) / SCALE + PAD, area.y0 + (ys.max() + 1) / SCALE + PAD) & page.rect
    if new.get_area() > MAX_GROWTH * max(rough.get_area(), 1):
        return rough, "kept"
    return new, "tightened"
