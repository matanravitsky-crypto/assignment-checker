"""The safety checks of a round: what the student handed in against what came back, at no API cost.

Used by `gate.py` (stage A of the 2026-12-07 plan). Only pymupdf and numpy: no import of the system, so every check
here runs, and is tested, on any computer (`py -3 -m unittest discover scripts/tests`).

Five families, each a list of findings `{"severity", "kind", "section", "what"}` like the rest of the gate:

  input      what in the student's file can break the pipeline: ink kept only in annotations (/Ink, /Annots, inline
             /Annots that `insert_pdf` drops), /Rotate, a CropBox that is not the MediaBox, one long page
  ink        the student's ink in the original against the ink on the marked PDF; a grade of 0 or sections "not
             found" on a file that has writing. Severity 3 here = the work is BLOCKED: never shown to a person or a
             student before it is graded again from a flattened copy (`flatten`, `bench.py run --flatten`)
  marks      a box with no writing inside it (on blank paper)
  math       what the student would see raw: LaTeX commands, "$", an index or exponent the drawing cannot shrink
             (a_{i,j}), ASCII arrows, a matrix written as code, brackets that do not close
  style      what reads as written by an AI in a note the student sees: a long dash (— or –), "…", curly quotes,
             emoji, bullets, stock phrases ("חשוב לציין", "כמובן", "בהחלט", "שים לב")
  triage     a work sent to a person for a doubt of 3 points or less, a doubt above 3 not sent, a reason with no
             section; identical files or pages between works of the round (before any API)

The doubt limit is the team's final decision (2026-12-07): **3 points over the whole work**. The team also wants
fewer works sent to a person than today even with the lower limit: the round reports its review rate against
`REVIEW_TARGET` and the reason of every review (`review_kind`), so the loop can close the rubric rows that cause them.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import numpy as np
import pymupdf

DOUBT_LIMIT = 3.0          # points of doubt over the whole work; more goes to a person (the team, 2026-12-07, final)
LONG_PAGE_RATIO = 4.0      # every page taller than 4x its width: one long page, not graded (the standard rule)
PAPER_DARK = 60            # median gray under this: a dark-mode page
PAPER_CLEAN = 240          # median gray at least this and
PAPER_NOISE = 0.05         # under this share of mid-gray: clean paper (hw2, 7.12: tablet pages 0.00-0.02, phone photos 0.07-0.09)
# Calibrated on a real tablet work (LA2, 2026-12-07; all writing in inline /Stamp annotations, pen 0.9 pt): at 36 dpi
# and a cut at 110 the pen gave 35-74 pixels a page, under any threshold. At 72 dpi and a cut at 200: 4,600-7,000
# pixels a written page, 0 on the bare squared paper (its grid lines are lighter than 200, about 5,990 under 240).
SCALE = 1.0                # render at 72 dpi: pixel counts stay comparable when a long page is cut into several
DARK = 200                 # mean of r, g, b under this is ink (squared paper and pale grids stay above it)
WRITTEN = 300              # dark pixels at SCALE that make a page "written" (blank squared paper gives 0)
ANNOT_ONLY = 0.5           # more than half of a page's ink appears only when annotations are drawn: ink in annotations
INK_KEPT = 0.4             # the marked PDF keeps less than 40% of the original's ink: ink lost on the way
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".heic", ".webp", ".bmp", ".tif", ".tiff"}
REVIEW_TARGET = 0.05       # at most 5% of a round's works to a person (LA0, 2026-11-28: 3% of 1,099, all approved)
LEGIT_REVIEW = ("העתק", "זהה", "נכשל", "סריקה", "לא נבדק", "copy", "failed", "scan")


def finding(severity: int, kind: str, what: str, section: str = "") -> dict:
    return {"severity": severity, "kind": kind, "section": section, "what": what}


# ---------------------------------------------------------------- ink

def _dark(pix: pymupdf.Pixmap, drop_red: bool = False) -> int:
    """Dark pixels of a pixmap. With `drop_red`, red and orange ink (the grader's boxes and notes) is not counted."""
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].astype(np.int16)
    dark = a.mean(axis=2) < DARK
    if drop_red:
        red = (a[:, :, 0] - np.maximum(a[:, :, 1], a[:, :, 2])) > 60
        dark &= ~red
    return int(dark.sum())


PEN_DARK = 128             # the second look of ink_findings: only what is clearly dark (a pen, not a grid line)
PALE = 225                 # and, in the marked page, a grid line that the JPEG made paler than DARK


def page_pen(page: pymupdf.Page) -> dict:
    """The second look at a page's ink, for one that failed the first (ink_findings): what is clearly dark and not
    red ("pen"), what is red ("red"), what is clearly dark in any colour ("strong"), everything dark ("all", the
    first look's count) and everything down to a pale line ("pale")."""
    pix = page.get_pixmap(matrix=pymupdf.Matrix(SCALE, SCALE), annots=True, alpha=False, colorspace=pymupdf.csRGB)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].astype(np.int16)
    gray = a.mean(axis=2)
    red = (a[:, :, 0] - np.maximum(a[:, :, 1], a[:, :, 2])) > 60
    return {"pen": int(((gray < PEN_DARK) & ~red).sum()), "red": int(red.sum()),
            "strong": int((gray < PEN_DARK).sum()), "all": int((gray < DARK).sum()), "pale": int((gray < PALE).sum())}


def pen_kept(original: dict, marked: dict) -> bool:
    """Is what the student wrote in the marked page after all? The first count (dark pixels, the grader's red left
    out of the marked side only) calls ink lost on pages where nothing is missing (LA5, 12.12: 16 works stopped,
    every page whole): squared paper, whose grid lines come out paler in the marked JPEG and are most of the page's
    "ink"; a student who writes in red; a coloured cover page; an empty squared page. So like is compared with like:
    the page is whole when the marked page keeps any kind of writing the original has enough of: the dark pen
    without red, the red (the grader's own red adds to the marked side, so this one is weaker), or everything
    clearly dark. A page with none of these has no pen on it, only pale lines: they are looked for down to PALE."""
    kinds = [k for k in ("pen", "red", "strong") if original[k] >= WRITTEN]
    if kinds:
        return any(marked[k] >= INK_KEPT * original[k] for k in kinds)
    return marked["pale"] >= INK_KEPT * original["all"]


def page_ink(page: pymupdf.Page, annots: bool = True, drop_red: bool = False) -> int:
    """Dark pixels of a page as it is displayed (rotation and CropBox applied), with or without its annotations."""
    pix = page.get_pixmap(matrix=pymupdf.Matrix(SCALE, SCALE), annots=annots, alpha=False, colorspace=pymupdf.csRGB)
    return _dark(pix, drop_red)


def page_paper(page: pymupdf.Page) -> dict:
    """What the page's paper looks like, for the reason of a work that was not graded (hw2, 7.12): `median` gray of
    the page (255 white, 0 black), `noise` the share of mid-gray pixels (a photo's shadow and a dirty background are
    mid-gray; pen strokes on clean paper and a tablet page are not), `vector` no raster image on the page."""
    import numpy as np
    z = 600 / max(page.rect.width, page.rect.height, 1)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), colorspace=pymupdf.csGRAY, alpha=False)
    a = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, :pix.width]
    return {"median": int(np.median(a)), "noise": round(float(((a > 60) & (a < 200)).mean()), 3),
            "vector": not page.get_images()}


def paper_kind(p: dict) -> str:
    """"dark" (a tablet's dark mode: fine by the course, 1.12), "clean" (a tablet page, an app's export, a clean
    scan) or "photo" (anything else: a scan or a photo whose quality the grader may judge)."""
    if p.get("median", 255) < PAPER_DARK:
        return "dark"
    if p.get("vector") or (p.get("median", 0) >= PAPER_CLEAN and p.get("noise", 1) < PAPER_NOISE):
        return "clean"
    return "photo"


def inline_annots(doc: pymupdf.Document, page: pymupdf.Page) -> bool:
    """The page's /Annots holds dictionaries written inline instead of references: `insert_pdf` drops them (LA3 0595)."""
    kind, value = doc.xref_get_key(page.xref, "Annots")
    return kind == "array" and "<<" in value


def student_pages(folder: Path) -> list[dict]:
    """Every page the student handed in, as displayed: ink with and without annotations, geometry, the source."""
    out: list[dict] = []
    for f in sorted(Path(folder).iterdir()) if Path(folder).is_dir() else []:
        suffix = f.suffix.lower()
        if suffix not in IMAGE_SUFFIXES | {".pdf"}:
            continue
        try:
            doc = pymupdf.open(f)
        except Exception:  # noqa: BLE001 - a file that cannot be opened is reported by the pipeline itself
            out.append({"file": f.name, "page": 0, "error": "cannot open"})
            continue
        with doc:
            if suffix != ".pdf":
                pdf = pymupdf.open("pdf", doc.convert_to_pdf())
            else:
                pdf = doc
            for i, page in enumerate(pdf):
                with_a, without_a = page_ink(page, True), page_ink(page, False)
                rect = page.rect
                out.append({
                    "file": f.name, "page": i + 1, "ink": with_a, "ink_without_annots": without_a,
                    "annots": {t: n for t, n in _annot_types(page).items()},
                    "inline_annots": suffix == ".pdf" and inline_annots(pdf, page),
                    "rotate": page.rotation,
                    "cropbox_differs": suffix == ".pdf" and not _same(page.cropbox, page.mediabox),
                    "ratio": round(rect.height / rect.width, 2) if rect.width else 0,
                    **page_paper(page), "second_look": page_pen(page),
                })
    return out


def _annot_types(page: pymupdf.Page) -> dict[str, int]:
    """The page's annotations by subtype. Inline ones are read from /Annots itself: `page.annots()` does not see
    them (the real LA2 work: 4 inline /Stamp annotations holding all the writing, `annots()` empty)."""
    types: dict[str, int] = {}
    for a in page.annots() or []:
        types[a.type[1]] = types.get(a.type[1], 0) + 1
    kind, value = page.parent.xref_get_key(page.xref, "Annots")
    if kind == "array" and "<<" in value:
        for sub in re.findall(r"/Subtype\s*/(\w+)", value):
            types[sub] = types.get(sub, 0) + 1
    return types


def _same(a: pymupdf.Rect, b: pymupdf.Rect) -> bool:
    return all(abs(x - y) < 0.5 for x, y in zip(a, b))


def input_findings(pages: list[dict]) -> list[dict]:
    found: list[dict] = []
    for p in pages:
        where = f"{p['file']} עמ' {p['page']}"
        if p.get("error"):
            found.append(finding(3, "input_unreadable", f"{where}: הקובץ לא נפתח"))
            continue
        if p["inline_annots"]:
            found.append(finding(2, "inline_annots", f"{where}: אנוטציות inline ב-/Annots (insert_pdf מאבד אותן)"))
        if p["ink"] >= WRITTEN and (p["ink"] - p["ink_without_annots"]) > ANNOT_ONLY * p["ink"]:
            found.append(finding(2 if p["inline_annots"] else 1, "ink_in_annots", f"{where}: {p['ink'] - p['ink_without_annots']} מתוך {p['ink']} "
                                                     f"פיקסלי כתב קיימים רק באנוטציות {p['annots']}"))
        if p["rotate"]:
            found.append(finding(1, "rotated_page", f"{where}: /Rotate {p['rotate']}"))
        if p["cropbox_differs"]:
            found.append(finding(1, "cropbox", f"{where}: CropBox שונה מ-MediaBox"))
    real = [p for p in pages if not p.get("error")]
    if real and all(p["ratio"] > LONG_PAGE_RATIO for p in real):
        found.append(finding(1, "long_page", f"כל העמודים ארוכים פי {LONG_PAGE_RATIO:g} מרוחבם ({len(real)} עמודים)"))
    return found


SCAN_WORDS = re.compile(r"סריק|איכות|קריא|חשוך|עקום|חתוך|מלוכלך")
LONG_WORDS = re.compile(r"דף אחד ארוך|עמוד אחד ארוך|עמוד אחד|דף אחד")


def _unmarked_majority(written: list[dict], real: list[dict], work: dict) -> bool:
    """Most written pages carry no mark at all: what a grader that saw blank pages leaves. A work that answers only
    some questions has its marks on the pages it wrote (hw4 0884, 7.12: questions 2 and 4 only, 12 of 17 sections
    not handed in, marks on 3 of 4 written pages; blocked by the first version of this check)."""
    marked = {int(m["page"]) for m in work.get("marks") or [] if m.get("page")}
    pages = [i + 1 for i, p in enumerate(real) if p in written]
    return sum(1 for i in pages if i not in marked) * 2 > len(pages)


def improper_findings(pages: list[dict], work: dict) -> list[dict]:
    """A work not graded by the course's rule (1.12): a scan poor all through, or the whole work on one long page.
    It gets 0 in the simulation and its course grade by the questions handed in, with the reason on the grade page.
    One page holding the whole work counts as one long page, however tall (the team, 7.12). The reason must match
    the file. hw2 (7.12): four works of one long page each; two clean tablet pages were told
    "the scan quality does not allow grading", and a dark-mode page (fine by the course) "scan straight and bright"."""
    found: list[dict] = []
    real = [p for p in pages if not p.get("error")]
    if not real:
        return found
    handed_in = [q for q in work.get("questions") or [] if q.get("label") not in set(work.get("not_submitted") or [])]
    if not work.get("not_graded"):
        # the team, 7.12: the whole work on one page is not graded, however tall the page (hw2 0120, 0710)
        if len(real) == 1 and len(handed_in) > 1:
            found.append(finding(2, "one_page_graded", f"כל העבודה ({len(handed_in)} סעיפים) בעמוד אחד, ונבדקה. "
                                                       "לפי הצוות (7.12) עבודה בעמוד אחד לא נבדקת"))
        return found
    said = f"{work.get('not_graded') or ''} {work.get('technical_note') or ''}"
    kinds = {paper_kind(p) for p in real}
    long_page = len(real) == 1 or all(p["ratio"] > LONG_PAGE_RATIO for p in real)
    if SCAN_WORDS.search(said) and kinds <= {"clean", "dark"}:
        what = "מצב כהה (תקין לפי הקורס)" if kinds == {"dark"} else "דף נקי (טאבלט או ייצוא של אפליקציה)"
        found.append(finding(2, "improper_scan_on_clean", f"הסיבה או ההערה הטכנית מדברות על סריקה, והקובץ הוא {what}"))
    if not long_page and not SCAN_WORDS.search(said):
        found.append(finding(2, "improper_unexplained", "לא נבדקה, ואין עמוד אחד, דף ארוך (פי "
                                                        f"{LONG_PAGE_RATIO:g}) או סיבה של סריקה"))
    return found


def graded_pages_ink(graded_pdf: Path, n_student: int) -> list[int]:
    """The ink of the marked PDF's student pages, the grader's red marks left out. The grade page is dropped: the
    page whose text says "לפי המחוון", or, in a PDF flattened to pictures, the first page when there is one page more
    than the student handed in."""
    with pymupdf.open(graded_pdf) as doc:
        pages = list(doc)
        summary = [i for i, p in enumerate(pages) if "לפי המחוון" in p.get_text()]
        skip = set(summary) if summary else ({0} if len(pages) == n_student + 1 else set())
        return [page_ink(p, True, drop_red=True) for i, p in enumerate(pages) if i not in skip]


def graded_pages_pen(graded_pdf: Path, n_student: int) -> list[dict]:
    """page_pen of the marked PDF's student pages (the same pages as graded_pages_ink)."""
    with pymupdf.open(graded_pdf) as doc:
        pages = list(doc)
        summary = [i for i, p in enumerate(pages) if "לפי המחוון" in p.get_text()]
        skip = set(summary) if summary else ({0} if len(pages) == n_student + 1 else set())
        return [page_pen(p) for i, p in enumerate(pages) if i not in skip]


def ink_findings(pages: list[dict], graded_pdf: Path | None, work: dict) -> list[dict]:
    """Severity 3 here blocks the work. A grade of 0 or "not found" on a file that has writing is a fault of the
    pipeline until shown otherwise (lessons.md, 2026-12-02)."""
    found: list[dict] = []
    real = [p for p in pages if not p.get("error")]
    written = [p for p in real if p["ink"] >= WRITTEN]
    if not written:
        return found
    original = sum(p["ink"] for p in real)
    if graded_pdf and Path(graded_pdf).is_file():
        kept = graded_pages_ink(Path(graded_pdf), len(real))
        if len(kept) == len(real):  # page by page when the pages line up (no long page was cut)
            pens = None
            for i, (p, k) in enumerate(zip(real, kept)):
                if p["ink"] >= WRITTEN and k < INK_KEPT * p["ink"]:
                    if p.get("second_look"):  # a second look before a person is called: is the pen itself there?
                        pens = pens or graded_pages_pen(Path(graded_pdf), len(real))
                        if pen_kept(p["second_look"], pens[i]):
                            continue
                    found.append(finding(3, "ink_lost", f"{p['file']} עמ' {p['page']}: במקור {p['ink']} פיקסלי כתב, "
                                                        f"בעבודה הבדוקה {k}"))
        elif sum(kept) < INK_KEPT * original:
            found.append(finding(3, "ink_lost", f"במקור {original} פיקסלי כתב, בעבודה הבדוקה {sum(kept)}"))
    if work.get("not_graded"):  # by the course (1.12) a 0 that is explained on the grade page: improper_findings
        return found
    questions = work.get("questions") or []
    missing = set(work.get("not_submitted") or [])
    if work.get("grade") in (0, 0.0) and questions:
        found.append(finding(3, "zero_with_ink", f"ציון 0, ובקובץ שהוגש יש כתב ב-{len(written)} עמודים"))
    elif questions and len(missing) * 2 >= len(questions) and _unmarked_majority(written, real, work):
        found.append(finding(3, "not_found_with_ink", f"{len(missing)} מתוך {len(questions)} סעיפים 'לא נמצאו', "
                                                      f"ובקובץ יש כתב ב-{len(written)} עמודים"))
    return found


def flatten(src: Path, dst: Path, dpi: int = 200) -> Path:
    """The fallback render: every page drawn as displayed, annotations and ink included, rotation and CropBox
    applied, into a new PDF of pictures with /Rotate 0 and CropBox = MediaBox. The grader and the marks then work on
    exactly the same flat page. `src` is never changed."""
    with pymupdf.open(src) as doc:
        if not doc.is_pdf:
            doc = pymupdf.open("pdf", doc.convert_to_pdf())
        out = pymupdf.open()
        for page in doc:
            pix = page.get_pixmap(dpi=dpi, annots=True, alpha=False)
            new = out.new_page(width=page.rect.width, height=page.rect.height)
            new.insert_image(new.rect, pixmap=pix)
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        out.save(dst, garbage=3, deflate=True)
        out.close()
    return Path(dst)


# ---------------------------------------------------------------- marks

def box_findings(graded_pdf: Path | None, work: dict, n_student: int) -> list[dict]:
    """A box with no writing in it sits on blank paper. The box is in thousandths of the student's page and its page
    is 1 for the first student page (both checked on three graded works, 7.12)."""
    found: list[dict] = []
    marks = work.get("marks") or []
    if not graded_pdf or not Path(graded_pdf).is_file() or not marks:
        return found
    with pymupdf.open(graded_pdf) as doc:
        offset = 1 if len(doc) == n_student + 1 else 0
        for m in marks:
            box = [m.get(k) for k in ("x0", "y0", "x1", "y1")]
            if None in box and isinstance(m.get("box"), (list, tuple)) and len(m["box"]) == 4:
                box = list(m["box"])
            if None in box or not m.get("page"):
                continue
            idx = int(m["page"]) - 1 + offset
            if not 0 <= idx < len(doc):
                found.append(finding(2, "box_off_page", f"עמ' {m['page']} לא קיים", str(m.get("part") or "")))
                continue
            page = doc[idx]
            # a mark's box is in thousandths of the student's page (checked on three graded works, 7.12: read as
            # PDF points, 6 of 11 boxes of hw2 0299 fell "off the page"; as thousandths each sits on its writing)
            unit = 1.0 if max(box) <= 1.0 else 1000.0
            # a page the grader widened for its notes: the student's page is its left part (`margins`, hw5 8.12)
            pw = page.rect.width * float((work.get("margins") or {}).get(str(m["page"])) or 1.0)
            rect = pymupdf.Rect(box[0] * pw / unit, box[1] * page.rect.height / unit,
                                box[2] * pw / unit, box[3] * page.rect.height / unit)
            if not page.rect.intersects(rect):
                found.append(finding(2, "box_off_page", f"המלבן {tuple(round(v) for v in rect)} מחוץ לעמוד",
                                     str(m.get("part") or "")))
                continue
            inner = rect & page.rect
            inner = pymupdf.Rect(inner.x0 + 2, inner.y0 + 2, inner.x1 - 2, inner.y1 - 2)
            if inner.is_empty:
                continue
            pix = page.get_pixmap(matrix=pymupdf.Matrix(1, 1), clip=inner, annots=True, alpha=False,
                                  colorspace=pymupdf.csRGB)
            if _dark(pix, drop_red=True) == 0:
                found.append(finding(1, "box_on_blank", f"עמ' {m['page']}: אין כתב בתוך המלבן "
                                                        f"('{str(m.get('text') or '')[:40]}')", str(m.get("part") or "")))
    return found


# ---------------------------------------------------------------- math

def math_issues(text: str) -> list[tuple[int, str]]:
    """The team's notation standard (7.12.2026, `references/math-notation.md`): math in $...$ / $$...$$ as KaTeX
    LaTeX, matrices in pmatrix on a line of their own, no Hebrew in math, no bare negative number in a Hebrew
    sentence, no ASCII operators, only the commands the renderer draws. `mathnotation.check` holds the rules."""
    from . import mathnotation
    return mathnotation.check(text)


def _student_texts(work: dict) -> list[tuple[str, str]]:
    """Everything the student reads: the notes on the work, the section comments, the feedback."""
    texts: list[tuple[str, str]] = [(str(m.get("part") or ""), str(m.get("text") or "")) for m in work.get("marks") or []]
    texts += [(q.get("label", ""), str(q.get("comment") or "")) for q in work.get("questions") or []]
    fb = work.get("feedback")
    texts += [("", " ".join(map(str, fb)) if isinstance(fb, list) else str(fb or ""))]
    return texts


def math_findings(work: dict) -> list[dict]:
    """Every note, section comment and feedback against the notation standard."""
    found: list[dict] = []
    for section, text in _student_texts(work):
        for sev, kind in math_issues(text):
            found.append(finding(sev, kind, text[:80], section))
    return found


# ---------------------------------------------------------------- style

_STYLE_RULES = [
    (2, "long_dash", re.compile(r"[—–―]")),          # — – ―  (a minus is "-" or "−")
    (1, "ellipsis_char", re.compile(r"…")),                       # …
    (1, "curly_quotes", re.compile(r"[“”‘’„]")),
    (2, "emoji", re.compile(r"[🌀-🫿✅❌✨⚠]")),
    (1, "bullet", re.compile(r"[•▪●]")),
    (1, "exclamations", re.compile(r"!")),
    (1, "stock_phrase", re.compile(r"חשוב לציין|חשוב לזכור|כמובן|בהחלט|שים לב|שימו לב|יש לציין כי|ראוי לציין|"
                                   r"באופן כללי|למעשה,|בסופו של דבר|כל הכבוד|מצוין!")),
]


def style_issues(text: str) -> list[tuple[int, str]]:
    return [(sev, kind) for sev, kind, rx in _STYLE_RULES if rx.search(text)]


def style_findings(work: dict) -> list[dict]:
    found: list[dict] = []
    for section, text in _student_texts(work):
        for sev, kind in style_issues(text):
            found.append(finding(sev, kind, text[:80], section))
    return found


# ---------------------------------------------------------------- triage

def _doubt(work: dict) -> tuple[float, list[str]]:
    """The doubt over the whole work: the sum of every section's range (hi - lo) and the sections that carry one. The
    field is read as `range`, `points_range` or `doubt` ([lo, hi] or a number); calibrate on a real graded.json."""
    total, where = 0.0, []
    for q in work.get("questions") or []:
        r = q.get("range", q.get("points_range", q.get("doubt")))
        if isinstance(r, (list, tuple)) and len(r) == 2:
            width = abs(float(r[1]) - float(r[0]))
        elif isinstance(r, (int, float)):
            width = float(r)
        else:
            continue
        if width:
            total += width
            where.append(str(q.get("label", "")))
    return total, where


def _reason(review) -> str:
    if isinstance(review, dict):
        return " ".join(str(v) for v in review.values())
    if isinstance(review, (list, tuple)):
        return " ".join(map(str, review))
    return review if isinstance(review, str) else ""


def review_kind(work: dict) -> str | None:
    """Why a work went to a person: copy, failed, scan, doubt (sections with a range), or unexplained."""
    review = work.get("review")
    if not review:
        return None
    reason = _reason(review)
    for kind, words in (("copy", ("העתק", "זהה", "copy")), ("failed", ("נכשל", "לא נבדק", "failed")),
                        ("scan", ("סריקה", "scan"))):
        if any(w in reason for w in words):
            return kind
    return "doubt" if _doubt(work)[0] > 0 else "unexplained"


def review_rate(works: dict[str, dict]) -> dict:
    """The round's review rate against the target, and its reasons. Above the target is a finding on the loop, not on
    the works: the doubt sections it lists are rubric rows that do not decide (a question for the team, or a
    decisiveness rule in the skeleton), never a reason to raise the limit."""
    kinds_: dict[str, int] = {}
    sections: dict[str, int] = {}
    for w in works.values():
        k = review_kind(w)
        if k:
            kinds_[k] = kinds_.get(k, 0) + 1
            if k == "doubt":
                for s in _doubt(w)[1]:
                    sections[s] = sections.get(s, 0) + 1
    n = len(works)
    sent = sum(kinds_.values())
    rate = sent / n if n else 0.0
    return {"works": n, "sent": sent, "rate": round(rate, 3), "target": REVIEW_TARGET, "over": rate > REVIEW_TARGET,
            "by_reason": kinds_, "doubt_sections": dict(sorted(sections.items(), key=lambda kv: -kv[1]))}


def triage_findings(work: dict) -> list[dict]:
    found: list[dict] = []
    review = work.get("review")
    reason = _reason(review)
    doubt, where = _doubt(work)
    legit = any(w in reason for w in LEGIT_REVIEW)
    if review and not legit and doubt <= DOUBT_LIMIT:
        found.append(finding(2, "review_below_limit", f"נשלחה לבודק עם ספק של {doubt:g} נק' (הסף {DOUBT_LIMIT:g})"))
    if not review and doubt > DOUBT_LIMIT:
        found.append(finding(2, "doubt_not_sent", f"ספק של {doubt:g} נק' ב-{', '.join(where)} ולא נשלחה לבודק"))
    if review and not legit:
        labels = [str(q.get("label", "")) for q in work.get("questions") or []]
        if not any(lab and lab in reason for lab in labels):
            found.append(finding(2, "review_without_section", f"נימוק בלי סעיף: '{reason[:60]}'"))
    return found


def _ahash(page: pymupdf.Page) -> str:
    pix = page.get_pixmap(matrix=pymupdf.Matrix(0.2, 0.2), colorspace=pymupdf.csGRAY, alpha=False)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    ys = np.linspace(0, pix.height, 17).astype(int)
    xs = np.linspace(0, pix.width, 17).astype(int)
    cells = np.array([[a[ys[i]:max(ys[i + 1], ys[i] + 1), xs[j]:max(xs[j + 1], xs[j] + 1)].mean()
                       for j in range(16)] for i in range(16)])
    bits = (cells < cells.mean()).flatten()
    return "".join("1" if b else "0" for b in bits)


def fingerprints(folder: Path) -> dict:
    """Hashes of a work's files (sha256) and of its written pages (a 16x16 average hash), computed before any API."""
    files, pages = [], []
    for f in sorted(Path(folder).iterdir()) if Path(folder).is_dir() else []:
        if f.suffix.lower() not in IMAGE_SUFFIXES | {".pdf"}:
            continue
        files.append(hashlib.sha256(f.read_bytes()).hexdigest())
        try:
            with pymupdf.open(f) as doc:
                pdf = doc if doc.is_pdf else pymupdf.open("pdf", doc.convert_to_pdf())
                pages += [_ahash(p) for p in pdf if page_ink(p) >= WRITTEN]
        except Exception:  # noqa: BLE001
            continue
    return {"files": files, "pages": pages}


def duplicate_findings(prints: dict[str, dict]) -> dict[str, list[dict]]:
    """Works of one round with the same file (severity 3: a person checks the copying) or the same written page
    (severity 1: it may be the printed question every student pasted)."""
    out: dict[str, list[dict]] = {n: [] for n in prints}
    by_file: dict[str, set[str]] = {}
    by_page: dict[str, set[str]] = {}
    for n, fp in prints.items():
        for h in fp["files"]:
            by_file.setdefault(h, set()).add(n)
        for h in fp["pages"]:
            by_page.setdefault(h, set()).add(n)
    for groups, sev, kind, word in ((by_file, 3, "identical_file", "קובץ זהה"), (by_page, 1, "identical_page", "עמוד זהה")):
        for owners in groups.values():
            if len(owners) > 1:
                for n in owners:
                    others = ", ".join(sorted(owners - {n}))
                    if not any(f["kind"] == kind and f["what"].endswith(others) for f in out[n]):
                        out[n].append(finding(sev, kind, f"{word} לעבודות {others}"))
    return out


def work_findings(inp: Path, graded_pdf: Path | None, work: dict) -> list[dict]:
    """Every per-work family at once (duplicates need the whole round: `duplicate_findings`)."""
    pages = student_pages(inp)
    n = len([p for p in pages if not p.get("error")])
    return (input_findings(pages) + ink_findings(pages, graded_pdf, work) + improper_findings(pages, work) + box_findings(graded_pdf, work, n)
            + math_findings(work) + style_findings(work) + triage_findings(work))


BLOCKING = {"ink_lost", "zero_with_ink", "not_found_with_ink", "input_unreadable"}


def blocked(found: list[dict]) -> bool:
    """A work with one of these is never shown before it is graded again from a flattened copy."""
    return any(f["kind"] in BLOCKING for f in found)
