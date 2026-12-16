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
     a page that kept less than `KEEP` of the ink the student sees is drawn flat; a page still short is an error.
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

import pymupdf

from . import safety
from .. import strokes

DPI = 200      # a flat page: A4 at 200 dpi is 1654 x 2339 px, above what the grader reads (1568 on the long side)
KEEP = 0.9     # a page must keep 90% of the ink the student sees; drawing it flat gives 100-108% (anti-aliasing)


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
                if seen >= safety.WRITTEN and kept < KEEP * seen:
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
