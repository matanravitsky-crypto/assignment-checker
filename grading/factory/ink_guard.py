"""The ink guard: no student's work goes out empty because its ink was lost on the way.

Built in the factory (2026-12-07) as a drop-in for the system; it does not touch the system by itself. Where to call
it there: `references/system-ink-guard.md`. Only pymupdf and numpy.

Two calls, both free (no API):

1. `normalize(files, out_pdf)`: right when a submission is taken from Moodle, before anything reads it. The
   student's files are never changed; a new PDF is written where every page carries its ink in the page itself:
   - a page with any annotation (inline ones included: `page.annots()` does not see them), a /Rotate, or a CropBox
     that is not the MediaBox is drawn as it is displayed, annotations and all, into a flat page (/Rotate 0,
     CropBox = MediaBox);
   - any other page is copied as it is (a scan keeps its own resolution);
   - then every page is checked the way the rest of the pipeline will see it (content only, no annotations):
     a page that kept less than `KEEP` of the ink the student sees is drawn flat; a page still short is an error,
     unless nothing is missing at any place on it (`writing_gone`): the pale squares of the paper, right at the edge
     of what counts as ink, come out a little lighter in the picture, and on an almost empty page they are most of it.
   So a cause nobody has met yet (a hidden layer, a transparency group) is caught by the measure, not by a list.

2. `final_check(original_folder, graded_pdf, graded_json)`: at the end of every run, for every work (it costs
   about a tenth of a second a page): the student's original file against the marked PDF. A grade of 0, half the
   sections "not found", or a page whose ink did not reach the marked PDF, on a file that has writing: BLOCKED.
   A blocked work is not uploaded and not returned; it is graded again from `normalize`'s copy, and if it is
   blocked again it goes to a person with the reason.

    py -3 ink_guard.py normalize <out.pdf> <student files...>
    py -3 ink_guard.py check <original folder> <graded.pdf> <graded.json>      exit 3 = blocked
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pymupdf

from . import safety
from .notelayout import strip_grid
from .. import strokes

DPI = 200      # a flat page: A4 at 200 dpi is 1654 x 2339 px, above what the grader reads (1568 on the long side)
KEEP = 0.9     # a page must keep 90% of the ink the student sees; drawing it flat gives 100-108% (anti-aliasing)
PALER = 40     # a pixel is gone when nothing within one pixel of its place is as dark, give or take 40 of 255 grays
GONE = 0.03    # more than 3% of a page's ink gone from its place: lost (squares made paler: up to 1.5%; a wiped line: 5% and up)
SPOT = (12, 36)   # a small word at 72 dpi (height, width): also a little writing gone from one place is a loss,
SPOT_GONE = 40    # however much ink the rest of the page has


class InkLost(RuntimeError):
    """A page whose ink could not be kept even when drawn flat: the work goes to a person, never out empty."""


def _risky(page: pymupdf.Page) -> str:
    kind, value = page.parent.xref_get_key(page.xref, "Annots")
    if kind == "array" and value.strip() not in ("[]", ""):
        return "annotations"
    if kind == "xref":
        return "annotations"
    if page.rotation:
        return f"rotate {page.rotation}"
    if not safety._same(page.cropbox, page.mediabox):
        return "cropbox"
    return ""


def _flat_page(out: pymupdf.Document, page: pymupdf.Page, dpi: int) -> None:
    pix = page.get_pixmap(dpi=dpi, annots=True, alpha=False)
    new = out.new_page(width=page.rect.width, height=page.rect.height)
    new.insert_image(new.rect, pixmap=pix)


def _gray(page: pymupdf.Page, annots: bool) -> np.ndarray:
    pix = page.get_pixmap(annots=annots, alpha=False, colorspace=pymupdf.csRGB)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, :pix.width * 3].reshape(
        pix.height, pix.width, 3).mean(axis=2)


def writing_gone(page: pymupdf.Page, copy: pymupdf.Page) -> tuple[float, int]:
    """What the student sees on `page` and is not at its place in `copy`: the share of the page's ink, and the most
    pixels of it in one spot the size of a small word. Compared place by place, so ink that only came out a little
    lighter is still there. Hw 7 (2026-12-31): 0392, 0854, 0143 and calculus 0184 were stopped for their squared paper."""
    seen, kept = _gray(page, True), _gray(copy, False)
    if abs(seen.shape[0] - kept.shape[0]) > 1 or abs(seen.shape[1] - kept.shape[1]) > 1:
        return 1.0, int(seen.size)
    h, w = min(seen.shape[0], kept.shape[0]), min(seen.shape[1], kept.shape[1])
    seen, kept = seen[:h, :w], kept[:h, :w]
    ink = strip_grid(seen < safety.DARK)
    if ink.sum() < safety.WRITTEN:   # a dark page, or nothing but lines: nothing here to tell writing by
        return 1.0, int(seen.size)
    pad = np.pad(kept, 1, constant_values=255)
    near = np.min([pad[1 + i:1 + i + h, 1 + j:1 + j + w] for i in (-1, 0, 1) for j in (-1, 0, 1)], axis=0)
    gone = ink & (near > seen + PALER)
    total = np.pad(gone.astype(np.int64).cumsum(axis=0).cumsum(axis=1), ((1, 0), (1, 0)))
    dy, dx = min(SPOT[0], h), min(SPOT[1], w)
    spots = total[dy:, dx:] - total[:-dy, dx:] - total[dy:, :-dx] + total[:-dy, :-dx]
    return float(gone.sum() / ink.sum()), int(spots.max())


def _still_there(page: pymupdf.Page, copy: pymupdf.Page) -> bool:
    share, spot = writing_gone(page, copy)
    return share <= GONE and spot <= SPOT_GONE


def normalize(files: list[Path], out_pdf: Path, dpi: int = DPI) -> list[dict]:
    """One PDF from the student's files, every page with its ink in the page itself. Returns a line per page:
    file, page, what was done and why, the ink the student sees and the ink the pipeline will see."""
    out = pymupdf.open()
    report: list[dict] = []
    for f in files:
        f = Path(f)
        with pymupdf.open(f) as src:
            doc = src if src.is_pdf else pymupdf.open("pdf", src.convert_to_pdf())
            strokes.drop_broken(doc)  # before the ink is counted: a broken stroke's black is not ink
            for i, page in enumerate(doc):
                seen = safety.page_ink(page, annots=True)
                why = _risky(page)
                if why:
                    _flat_page(out, page, dpi)
                else:
                    out.insert_pdf(doc, from_page=i, to_page=i)
                kept = safety.page_ink(out[-1], annots=False)
                if seen >= safety.WRITTEN and kept < KEEP * seen and not why:
                    out.delete_page(-1)  # a cause not on the list: measured, then drawn flat
                    _flat_page(out, page, dpi)
                    why = f"ink lost when copied ({kept} of {seen})"
                    kept = safety.page_ink(out[-1], annots=False)
                line = {"file": f.name, "page": i + 1, "done": "flattened" if why else "kept", "why": why,
                        "ink_seen": seen, "ink_kept": kept}
                report.append(line)
                if seen >= safety.WRITTEN and kept < KEEP * seen and not _still_there(page, out[-1]):
                    raise InkLost(f"{f.name} page {i + 1}: the student sees {seen} pixels of ink, only {kept} kept")
    Path(out_pdf).parent.mkdir(parents=True, exist_ok=True)
    out.save(out_pdf, garbage=3, deflate=True)
    out.close()
    return report


def final_check(original: Path, graded_pdf: Path | None, work: dict) -> dict:
    """The student's original files against what goes out. `blocked` = never upload or return this work."""
    pages = safety.student_pages(Path(original))
    found = safety.ink_findings(pages, graded_pdf, work)
    return {"blocked": safety.blocked(found), "findings": found,
            "written_pages": sum(1 for p in pages if p.get("ink", 0) >= safety.WRITTEN)}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) >= 3 and argv[0] == "normalize":
        try:
            rep = normalize([Path(a) for a in argv[2:]], Path(argv[1]))
        except InkLost as e:
            print(json.dumps({"error": str(e)}, ensure_ascii=False))
            return 3
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        return 0
    if len(argv) == 4 and argv[0] == "check":
        work = json.loads(Path(argv[3]).read_text(encoding="utf-8"))
        res = final_check(Path(argv[1]), Path(argv[2]), work)
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 3 if res["blocked"] else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
