"""GET /api/new/marked and /api/new/marked-page: a graded work exactly as the student gets it, for the review screen.

The pages are the ones of `2 - Graded with comments/<number>.pdf`, the file that goes up to Moodle, drawn as pictures by
the page cache of actions.py (never in OneDrive). With them comes where everything stands on those pages, so that the
screen can open and move what is under the mouse without drawing anything of its own over the page:

    {"v": key of the file as it is now, "sizes": [[w, h] of every page, the grade page first], "first": how many pages
     come before the work's own (the grade page), "shares": [per page, the part of its width that is the student's page:
     the rest is the margin added for the notes], "spots": {"<i>": [x0, y0, x1, y1] of the note of mark i, thousandths
     of the marked page}, "drawn": {"<i>": the box of mark i as it is on the page, thousandths of the student's own page,
     when that is a little off the saved one}, "moves": a note can be put elsewhere (not in calculus.py, which places its own),
     "places": [{"page", "x", "y"} where the answer of every question begins, or null]}

A work with no marked PDF (never graded, failed): "sizes" is empty. `spots` is empty when the note file does not say
where the notes of the LAST save were drawn (a work a person saved before 2026-12-31): the boxes can still be opened and
moved there.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from grading import grade as grading
from moodle import paths

from . import actions
from .new_requests import assignment_dir


def _marked(a_dir: Path, number: str) -> tuple[str, Path] | None:
    """The marked PDF and its key (another file, another key). None: this work has none."""
    path = a_dir / paths.MARKED / f"{grading.number_key(number)}.pdf"
    try:
        st = path.stat()
    except OSError:
        return None
    key = hashlib.sha1(json.dumps([str(path.resolve()), "marked", st.st_mtime_ns, st.st_size, actions.PAGE_DPI])
                       .encode("utf-8")).hexdigest()[:24]
    return key, path


def _checked(root: Path, course: str, assignment: str, number: str) -> Path:
    """The assignment's folder, once the work asked for can be one. ValueError, or FileNotFoundError: no such assignment."""
    if not number.isdigit():
        raise ValueError("חסר מספר העבודה")
    return assignment_dir(root, course, assignment)


def _shares(sizes: list, work: list, first: int) -> list[float]:
    """Per marked page, how much of its width is the student's own page: a margin makes the page wider and not higher,
    so the two proportions say it. 1 for the pages before the work."""
    out = [1.0] * min(first, len(sizes))
    for (w, h), (w0, h0) in zip(sizes[first:], work):
        k = (w0 / h0) / (w / h) if min(w, h, w0, h0) > 0 else 1.0
        out.append(round(k, 4) if 0.5 < k < 0.99 else 1.0)
    return out


def _spots(note: dict, key: str = "note") -> dict[str, list[float]]:
    """Where every mark's note stands on the marked page (key "drawn": its box), when the note file says it of the PDF
    that is there now: the grading wrote both, or the last save did (drawn_at, grade_edit._where_drawn)."""
    saved = note.get("reviewed")
    if saved and not (isinstance(saved, dict) and saved.get("at") and note.get("drawn_at") == saved["at"]):
        return {}
    marks = [m for m in note.get("marks") or [] if isinstance(m, dict)]
    return {str(i): m[key] for i, m in enumerate(marks)
            if isinstance(m.get(key), list) and len(m[key]) == 4 and all(isinstance(v, (int, float)) for v in m[key])}


def _places(note: dict) -> list[dict | None]:
    """Where the answer of every question begins, on the work's own page."""
    out = []
    for m in note.get("places") or []:
        ok = isinstance(m, dict) and isinstance(m.get("page"), int) and m["page"] >= 1
        out.append({"page": m["page"], "x": m.get("x0") or 0, "y": m.get("y0") or 0} if ok else None)
    return out


def info(root: Path, course: str, assignment: str, number: str, ahead: bool = False) -> dict:
    a_dir = _checked(root, course, assignment, number)
    work = actions.pages_of(*actions.work_files(root, course, assignment, number), ahead=None)
    found = _marked(a_dir, number)
    if not found:
        return {"v": "", "sizes": [], "first": 0, "shares": [], "spots": {}, "drawn": {}, "places": [], "boxes": False, "moves": False}
    key, path = found
    sizes = actions.pages_of(key, path, ahead)
    first = max(0, len(sizes) - len(work))
    note = grading.read_notes(a_dir, number)
    same = first == 1    # the grade page and then the work, page for page; anything else is shown and not touched
    return {"v": key, "sizes": sizes, "first": first, "shares": _shares(sizes, work, first) if same else [1.0] * len(sizes),
            "spots": _spots(note) if same else {}, "drawn": _spots(note, "drawn") if same else {}, "places": _places(note) if same else [], "boxes": same,
            "moves": same and not grading.load_context(a_dir, send_solution=False).sheet}


def page(root: Path, course: str, assignment: str, number: str, n: int) -> tuple[bytes, str]:
    found = _marked(_checked(root, course, assignment, number), number)
    if not found:
        raise FileNotFoundError(f"לעבודה {number} אין עבודה מסומנת")
    key, path = found
    return actions.drawn_page(key, path, n), key
