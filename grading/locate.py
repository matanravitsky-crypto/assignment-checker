"""Zoom pass: after grading, every box is placed again on a close-up of its part of the page, and so is where a part
starts (its score is drawn there) when the placed boxes contradict it. The system runs it after each grading, the
skill's `mark` before it draws.

Claude grades a whole page at a time (about 1568 pixels on the long side, a grid line every 10%), while a line of
handwriting is about 4% of the page. So the boxes it returns are roughly right but loose: they often wrap 3-5 lines,
or slip one line down (audit of 20 graded works, 2026-11-12, docs/Meta-evaluator report). Here each box gets a crop
of the page around it, about twice as large, with its own fine grid and the rough box drawn in blue, and a cheaper
model (LOCATE_MODEL, Sonnet by default) is asked for the tight box around exactly what the note is about.
One request per submission, with all its crops. If it fails, the rough boxes stay: this pass can only improve them.

LOCATE=off in .env turns it off.
"""
from __future__ import annotations

import base64
import json
import re
from difflib import SequenceMatcher
from dataclasses import dataclass

import pymupdf

from moodle import settings

from . import mathtext
from .render import _with_grid

DEFAULT_MODEL = "claude-sonnet-5-5"
EFFORT = "high"  # medium: ב-2 מ-22 סימונים חצי שורה ליד (2026-11-12); עדיין כמה סנטים לעבודה
MAX_TOKENS = 4000
# how much page around the rough box: about 2.5 of its heights above and below and 1.5 of its widths to each side,
# within these limits (thousandths of the page). Small writing (a photographed page) gets a closer crop
BAND_Y = (60, 170)
BAND_X = (120, 260)
MIN_H = 180         # a crop is at least this tall, so a box that slipped a line still has its line inside
MIN_W = 300
SIDE = 1568         # long side of a crop, in pixels (more is scaled down by the API anyway)
# second chance: a mark whose expression is not in its close-up gets a tall view of the page around it. On graph paper
# Claude sometimes read the height wrong by a fifth of the page (2026-11-16, Nadav: work 0093, a note on the line
# above the answer it was about), so the close-up never showed the right place
WIDE_Y = 400        # thousandths of the page above and below the rough box
WIDE_X = 350        # and to each side
WRONG_LINE = 0.35   # what the close-up read is this unlike the note's quote: it is on the wrong line
# a part's first line is read whole on both sides, so the right line reads 0.55-0.95 against it, while a line of the
# part above with the same symbols read 0.38-0.41 (0093: "(2-y)/(1+i)=1+i+iy" against "ג. (1+i)x+2y=2+2i")
PLACE_LINE = 0.5
HINT = (0.1, 0.35, 0.95)  # the rough box, drawn in blue on the crop
# where a part starts (the ✓ or "2/3" is drawn there), when the placed marks contradict it, gets the same pass, as a
# "note" that quotes the part's first line (2026-11-16, Nadav: in 0093 the ✓ of 8ג sat in the middle of 8ב, its height
# read wrong like the note above it). One line of writing needs less detail than a mistake: a smaller close-up
PLACE = "תחילת סעיף"
PLACE_SIDE = 900


def enabled() -> bool:
    return settings.get("LOCATE", "on").strip().lower() not in ("off", "0", "false", "no")


def model() -> str:
    return settings.get("LOCATE_MODEL", DEFAULT_MODEL)


SYSTEM = """אתה מקבל חיתוכים מוגדלים מעבודה בכתב יד של סטודנט במתמטיקה. לכל חיתוך יש הערה של בודק על טעות או על משהו חסר.
המשימה: למצוא בכתב היד את המקום המדויק שההערה מדברת עליו, ולהחזיר מלבן צמוד סביבו. לא בודקים את העבודה מחדש.

- בכל תמונה רשת כתומה, קו כל 100 פיקסלים, ובקצוות מספרי הפיקסלים: אלה הקואורדינטות, בפיקסלים של התמונה הזאת (לא של העמוד). (0, 0) היא הפינה השמאלית העליונה, x עד רוחב התמונה ו-y עד גובהה (הגודל כתוב בכותרת של כל חיתוך). קוראים את המספרים מהרשת, לא מנחשים.
- המלבן הכחול הדק הוא ניחוש גס של המקום. הוא בדרך כלל בסביבה הנכונה, אבל רחב מדי או שורה למעלה או למטה. לא מעתיקים אותו.
- המלבן הכחול יכול גם לטעות לגמרי. קודם קוראים את ההערה ומחפשים בכל החיתוך את הביטוי שהיא מתארת (למשל "חסר סוגר של הזוג" = הביטוי שבו כתוב הזוג, לא שורת חישוב לידו). רק כשיש כמה מקומות שמתאימים באותה מידה, בוחרים את הקרוב למלבן הכחול.
- המלבן מקיף רק את הביטוי שההערה מדברת עליו: בדרך כלל חלק משורה אחת (משוואה, קבוצה, תשובה סופית), לפעמים שורה שלמה, לכל היותר 2-3 שורות כשהטעות באמת נמשכת עליהן. אף פעם לא שורות נכונות מעל או מתחת, ואף פעם לא סעיף שלם.
- הערה על משהו שחסר (סוגר, שייכות ∉, מסקנה, סוגרי קבוצה): המלבן סביב הביטוי שבו זה חסר, למשל התשובה הסופית.
- הערה כללית על נימוק: המלבן סביב שורת הנימוק עצמה.
- המלבן צמוד לכתב: קצת אוויר מסביב, לא חצי רוחב התמונה כשהביטוי קצר. הוא לא חוצה קו הפרדה, כותרת של סעיף אחר או שורה של סעיף אחר.
- found=true רק כשרואים בחיתוך את מה שההערה מדברת עליו. הערה שמצטטת ביטוי של הסטודנט (אחרי "שגוי:", או ביטוי בסוגריים כמו {(3-i),(-2i-2)}): found=true רק אם הביטוי הזה עצמו כתוב בחיתוך, לא ביטוי אחר שדומה לו ולא שורה שכנה. אחרת found=false ושאר השדות 0: אז תישלח תמונה גבוהה יותר של העמוד סביב המלבן הכחול.
- read: מה כתוב בכתב היד בתוך המלבן שבחרת, כמו שהוא כתוב (למשל {(3-i),(-2i-2)}). ריק כש-found=false.
- חיתוך שההערה שלו היא "תחילת סעיף X: «...»": מחפשים את השורה הראשונה של התשובה לסעיף X, זו שמתחילה כמו הציטוט (בדרך כלל עם מספר הסעיף שהסטודנט כתב, כמו ג, 8ג או (ג)). המלבן סביב מספר הסעיף והשורה הזאת בלבד. found=true רק כשזו באמת תחילת הסעיף הזה, לא שורה באמצע סעיף אחר שדומה לה; read הוא מה שכתוב בה.
- i: מספר החיתוך, כמו בכותרת שלו. מחזירים שורה אחת לכל חיתוך."""

SCHEMA = {
    "type": "object",
    "properties": {"boxes": {"type": "array", "items": {
        "type": "object",
        "properties": {"i": {"type": "integer"}, "found": {"type": "boolean"}, "x0": {"type": "number"},
                       "y0": {"type": "number"}, "x1": {"type": "number"}, "y1": {"type": "number"},
                       "read": {"type": "string"}},
        "required": ["i", "found", "x0", "y0", "x1", "y1", "read"], "additionalProperties": False,
    }}},
    "required": ["boxes"],
    "additionalProperties": False,
}


@dataclass
class Crop:
    i: int                       # 1-based, as shown to Claude
    mark: int                    # index in the marks list
    page: int
    area: tuple[float, float, float, float]  # the crop, in thousandths of the page
    png: bytes
    size: tuple[int, int] = (0, 0)           # the image's width and height, in pixels


def _band(lo: float, hi: float, pad: float, least: float) -> tuple[float, float]:
    a, b = max(lo - pad, 0), min(hi + pad, 1000)
    if b - a < least:
        # centred on the band, moved in from an edge. Growing by halves and testing "still too narrow" again sent a
        # band of 179.99999999 out of 180 to the bottom of the page (LA4 0664 2ג, 2026-12-02: a crop of y 820-1000 for
        # a box at 301-324, so the close-up never saw the expression and the tall view put it on empty paper)
        mid = (a + b) / 2
        a = min(max(mid - least / 2, 0), 1000 - least)
        b = a + least
    return a, b


def crops(pdf: bytes, marks: list, wide: bool = False, only: set[int] | None = None) -> list[Crop]:
    """A close-up of the page around each mark (page coordinates, as the page is shown), with a grid and the rough box.
    wide: a tall view instead (WIDE_Y, WIDE_X), for the second chance. only: the marks (by index) to crop."""
    import numpy as np
    out: list[Crop] = []
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        renders: dict[int, tuple] = {}
        for k, m in enumerate(marks):
            if not 1 <= m.page <= len(doc) or (only is not None and k not in only):
                continue
            if m.page not in renders:
                page = doc[m.page - 1]
                zoom = 2.6 * SIDE / max(page.rect.width, page.rect.height)
                pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csRGB, alpha=False)
                arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)[:, :pix.width * 3]
                renders[m.page] = (arr.reshape(pix.height, pix.width, 3), pix.width, pix.height)
            arr, w, h = renders[m.page]
            if wide:
                x0, x1 = _band(m.x0, m.x1, WIDE_X, MIN_W)
                y0, y1 = _band(m.y0, m.y1, WIDE_Y, MIN_H)
            else:
                bx = min(max(1.5 * (m.x1 - m.x0), BAND_X[0]), BAND_X[1])
                by = min(max(2.5 * (m.y1 - m.y0), BAND_Y[0]), BAND_Y[1])
                x0, x1 = _band(m.x0, m.x1, bx, MIN_W)
                y0, y1 = _band(m.y0, m.y1, by, MIN_H)
            a, b, c, d = int(x0 / 1000 * w), int(y0 / 1000 * h), int(x1 / 1000 * w), int(y1 / 1000 * h)
            sub = np.ascontiguousarray(arr[b:d, a:c])
            piece = pymupdf.Pixmap(pymupdf.csRGB, c - a, d - b, sub.tobytes(), False)
            side = PLACE_SIDE if is_place(m.text) and not wide else SIDE
            scale = min(side / max(piece.width, piece.height), 1.0)
            if scale < 1:
                with pymupdf.open() as tmp:
                    pg = tmp.new_page(width=piece.width, height=piece.height)
                    pg.insert_image(pg.rect, pixmap=piece)
                    piece = pg.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
            # the rough box, in blue, then the grid of the crop
            with pymupdf.open() as tmp:
                pg = tmp.new_page(width=piece.width, height=piece.height)
                pg.insert_image(pg.rect, pixmap=piece)
                fx = lambda v: (v - x0) / (x1 - x0) * piece.width   # noqa: E731
                fy = lambda v: (v - y0) / (y1 - y0) * piece.height  # noqa: E731
                if not wide:  # in the tall view the rough box is known to be off, and it pulled the answer to itself
                    pg.draw_rect(pymupdf.Rect(fx(m.x0), fy(m.y0), fx(m.x1), fy(m.y1)), color=HINT, width=1.2,
                                 stroke_opacity=0.7)
                piece = pg.get_pixmap(alpha=False)
            piece = _with_grid(piece, f"crop {len(out) + 1}", pixels=True)
            out.append(Crop(len(out) + 1, k, m.page, (x0, y0, x1, y1), piece.tobytes("png"), (piece.width, piece.height)))
    return out


WIDE_INTRO = ("סבב שני: אלה תמונות גבוהות של העמוד, בלי מלבן כחול, כי הניחוש הגס היה רחוק מדי. מחפשים בכל החיתוך את "
              "הביטוי שההערה מצטטת, ומחזירים מלבן צמוד סביבו ואת מה שכתוב בו (read). לא מוצאים: found=false.")


# the pedagogical team, 2026-12-02: on a page with several similar matrices the red box sat on the wrong one. The
# close-up chose "the nearest to the blue box" among places that fit the note equally; with an anchor it has what is
# written at the place and which of the similar ones it is, and chooses by that
ANCHOR_INTRO = ("לחלק מהחיתוכים יש \"במקום כתוב: «...»\": מה שהבודק קרא בכתב היד במקום שההערה מדברת עליו, ולפעמים איזה "
                "מבין כמה ביטויים דומים הוא (\"המטריצה השלישית בסעיף, שורה 2: ...\"). כשבחיתוך יש כמה ביטויים דומים "
                "(מטריצות של אותו דירוג, אותה משוואה בכמה שורות), בוחרים את זה שכתוב בו מה שמצוטט, איבר אחרי איבר, "
                "ולא את הקרוב למלבן הכחול. found=true רק כשהביטוי המצוטט עצמו נמצא בחיתוך; ביטוי דומה שאינו הוא: "
                "found=false.")


def build_request(items: list[Crop], marks: list, model_id: str, intro: str = "") -> dict:
    if any(getattr(marks[c.mark], "anchor", "") for c in items):
        intro = (intro + "\n" if intro else "") + ANCHOR_INTRO
    content: list[dict] = [{"type": "text", "text": (intro + "\n" if intro else "") + f"{len(items)} חיתוכים, לפי הסדר."}]
    for c in items:
        anchor = getattr(marks[c.mark], "anchor", "")
        size = f", {c.size[0]}x{c.size[1]} פיקסלים" if c.size[0] and c.size[1] else ""
        content.append({"type": "text", "text": f"חיתוך {c.i} (מעמוד {c.page}{size}). ההערה: \"{marks[c.mark].text}\""
                                                + (f" במקום כתוב: «{anchor}»" if anchor else "")})
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                    "data": base64.b64encode(c.png).decode("ascii")}})
    return {"model": model_id, "max_tokens": MAX_TOKENS, "system": SYSTEM, "file_prefix": "crop",
            "messages": [{"role": "user", "content": content}],
            "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}}}


def apply(answer: str, items: list[Crop], marks: list, make) -> tuple[list, int]:
    """The new boxes, in thousandths of the page; a mark Claude did not find (or a broken answer) keeps its box.
    `make(page, x0, y0, x1, y1, text)` builds a mark. Returns (marks, how many moved)."""
    try:
        boxes = {int(b["i"]): b for b in json.loads(answer).get("boxes") or [] if isinstance(b, dict)}
    except (ValueError, TypeError, KeyError):
        return marks, 0
    out, moved = list(marks), 0
    for c in items:
        b = boxes.get(c.i)
        if not b or not b.get("found"):
            continue
        try:
            xs, ys = [float(b[k]) for k in ("x0", "x1")], [float(b[k]) for k in ("y0", "y1")]
        except (TypeError, ValueError, KeyError):
            continue
        # the crop's own pixels, as its grid is labelled. Until 2026-12-08 the grid ran 0-1000 and the answer was taken as
        # thousandths unless a number passed 1000, but the model often answers in pixels: a box at pixels 590-950 of a
        # crop 1568 wide was read as 59-95% of it, and moved right and grew by half onto other writing (hw5 0480 14א/ב,
        # 0632 9, 0691 7ג; the same work landed right on one run and wrong on the next)
        w, h = c.size
        if w and h:
            xs, ys = [v / w * 1000 for v in xs], [v / h * 1000 for v in ys]
        bx = sorted(min(max(v, 0), 1000) for v in xs)
        by = sorted(min(max(v, 0), 1000) for v in ys)
        if bx[1] - bx[0] < 5 or by[1] - by[0] < 5:
            continue
        x0, y0, x1, y1 = c.area
        m = marks[c.mark]
        out[c.mark] = make(m.page, x0 + bx[0] / 1000 * (x1 - x0), y0 + by[0] / 1000 * (y1 - y0),
                           x0 + bx[1] / 1000 * (x1 - x0), y0 + by[1] / 1000 * (y1 - y0), m.text)
        for extra in ("part", "deduct", "row", "anchor"):  # what the mark carries besides its box stays with it
            if hasattr(m, extra):
                setattr(out[c.mark], extra, getattr(m, extra))
        # where the grader put it, so a box in a wrong place can be told apart: the grader's or the zoom's
        out[c.mark].before = getattr(m, "before", None) or [round(v, 1) for v in (m.x0, m.y0, m.x1, m.y1)]
        moved += 1
    return out, moved


def relocate(pdf: bytes, marks: list, ask, make, model_id: str | None = None, sure: set[int] | None = None) -> list:
    """The marks with tight boxes, or the same marks when there is nothing to do or the pass fails.
    sure: given a set, the marks (by index) whose anchor was read in their new box are added to it, and a tall view that
    found what the close-up did not is believed wherever it is (calculus: relocate_sheet)."""
    items = crops(pdf, [m for m in marks]) if marks else []
    if not items:
        return marks
    try:
        answer = ask(build_request(items, marks, model_id or model()))
    except Exception as e:  # noqa: BLE001 - this pass only improves the boxes; grading never fails because of it
        import sys
        print(f"מיקום הסימונים בזום לא הצליח, נשארים הסימונים המקוריים: {e}", file=sys.stderr)
        return marks
    out = apply(answer, items, marks, make)[0]
    ok = found(answer)
    reads = _reads(answer)
    # not found, or found something that is not what the note quotes ("{(3-i),(-2i-2)}" read as "(2-y)/(1+i)=1+i+iy"):
    # the same request answered "found" on the wrong line once and "not found" another time (2026-11-16, 0093)
    # 0.35: a wrong line read 0.24-0.30 against the quote, a right box at least 0.40 (a quote over two lines, 0092)
    missing = {c.mark for c in items if c.i not in ok or not fits(
        marks[c.mark], reads.get(c.i, ""), PLACE_LINE if is_place(marks[c.mark].text) else WRONG_LINE)}
    if sure is not None:
        sure |= {c.mark for c in items if c.mark not in missing and _by_anchor(marks[c.mark], reads.get(c.i, ""))}
    # a mark with an anchor whose close-up read something else goes back to where the grader put it: the grader read
    # the place itself, and a box moved onto other writing shows the student a wrong place (LA3 0552 13ב, 2026-12-02:
    # the note on "x=0" was moved 300 points down onto the last word of the next part). The tall view may still find it
    for c in items:
        if c.mark in missing and c.i in ok and anchor_quote(getattr(marks[c.mark], "anchor", "")):
            out[c.mark] = marks[c.mark]
    if not missing:
        return out
    # second chance, only for what the close-up did not show: a tall view of the page around the rough box
    wide = crops(pdf, out, wide=True, only=missing)
    if not wide:
        return out
    try:
        again = ask(build_request(wide, out, model_id or model(), WIDE_INTRO))
    except Exception:  # noqa: BLE001 - as above: the boxes stay as they are
        return out
    # only a box whose writing is what the note quotes replaces the one from the close-up
    try:
        boxes = [b for b in json.loads(again).get("boxes") or [] if isinstance(b, dict) and b.get("found")]
    except (ValueError, TypeError):
        return out
    by_i = {c.i: c for c in wide}
    first = {c.mark: c.area for c in items}

    def outside(b: dict) -> bool:
        # a box the close-up had in view stays as the close-up drew it (tighter); only one beyond it replaces it
        c = by_i[int(b["i"])]
        if sure is not None:   # what the close-up drew there was not it, or it drew nothing: the rough box is no better
            return True
        x0, y0, x1, y1 = c.area
        try:
            cy = y0 + (float(b["y0"]) + float(b["y1"])) / 2 / (c.size[1] or 1000) * (y1 - y0)
        except (TypeError, ValueError, KeyError):
            return False
        fy0, fy1 = first[c.mark][1], first[c.mark][3]
        return not fy0 <= cy <= fy1

    keep = [b for b in boxes if int(b.get("i", 0)) in by_i and outside(b)
            and fits(out[by_i[int(b["i"])].mark], str(b.get("read") or ""), 0.5)]
    if sure is not None:
        sure |= {by_i[int(b["i"])].mark for b in keep if _by_anchor(marks[by_i[int(b["i"])].mark], str(b.get("read") or ""))}
    return apply(json.dumps({"boxes": keep}), wide, out, make)[0]


def _by_anchor(mark, read: str) -> bool:
    """Whether the box was found by what is written in it: the anchor is long enough to tell a place by, and was read."""
    q = anchor_quote(getattr(mark, "anchor", ""))
    return len(re.sub(r"\s", "", q)) >= SURE_QUOTE and fits(mark, read, SURE)


def suspicious(marks: list, places: list, tol: float = 10) -> set[int]:
    """The parts' starts (by index) that the marks, already placed on close-ups, contradict: a part's own mark above its
    start, a mark of an earlier part below it, or two starts out of order, on the same page and in the same column (the
    boxes overlap across). Only these get a close-up: zooming every start was 39 crops in one request, which mixed up
    the notes and ran past 15 minutes (2026-11-16)."""
    out: set[int] = set()
    label = {m.text: k for k, m in enumerate(places)}

    def across(a, b) -> bool:
        return min(a.x1, b.x1) - max(a.x0, b.x0) > 0

    for k, p in enumerate(places):
        if p is None or p.page < 1:
            continue
        for m in marks:
            j = label.get(getattr(m, "part", ""), -1)
            if m.page != p.page or j < 0 or not across(m, p):
                continue
            if (j == k and m.y1 < p.y0 - tol) or (j < k and m.y0 > p.y1 + tol):
                out.add(k)
        for j, q in enumerate(places[:k]):
            if q is not None and q.page == p.page and across(p, q) and q.y0 > p.y1 + tol:
                out |= {j, k}
    return out


DRAGGED = 80  # thousandths: a box the zoom moved this far took its part's start along, when they were put together


def dragged(before: list, after: list, places: list, tol: float = 15) -> dict[int, float]:
    """The parts' starts the grader put at the same rough spot as one of the part's own boxes that the zoom then moved
    far: the same misreading put both there (hw5 0691 7ג, 8.12: box and start on 7ב's lines; the zoom moved the box
    19% of the page down to 7ג's header and the "1/3" stayed inside 7ב). By index: how far that box moved (down +)."""
    label = {p.text: k for k, p in enumerate(places) if p is not None}
    out: dict[int, float] = {}
    for o, n in zip(before, after):
        k = label.get(getattr(o, "part", ""), -1)
        if k < 0 or n is o:
            continue
        p = places[k]
        if p.page != o.page or n.page != o.page:
            continue
        moved = (n.y0 + n.y1) / 2 - (o.y0 + o.y1) / 2
        together = o.y0 < p.y1 + tol and p.y0 < o.y1 + tol
        if abs(moved) > DRAGGED and together and abs(moved) > abs(out.get(k, 0)):
            out[k] = moved
    return out


def relocate_all(pdf: bytes, marks: list, places: list, firsts: list[str], ask, make,
                 model_id: str | None = None) -> tuple[list, list]:
    """The marks, each placed again on a close-up (as always), and then only the parts' starts they contradict
    (suspicious), in a second, small request. A place keeps its label as its text."""
    before = list(marks)
    marks = stay_in_part(relocate(pdf, marks, ask, make, model_id), marks, places) if marks else marks
    firsts = list(firsts) + [""] * (len(places) - len(firsts))
    drag = dragged(before, marks, places)
    # a start that went with its box: moved by exactly what the box moved, no close-up of its own. The box was found
    # by what is written in it; the start's first line looks like the part before it ("A²=-Iₙ, A∈M…"), and a close-up
    # put 7ג's "1/3" by 7ב's header (hw5 0691, 8.12)
    places = list(places)
    for k, dy in drag.items():
        old = places[k]
        places[k] = make(old.page, old.x0, max(old.y0 + dy, 0), old.x1, min(old.y1 + dy, 1000), old.text)
    starts = sorted(suspicious(marks, places) - set(drag))
    if not starts:
        return marks, places
    probes = [make(places[k].page, places[k].x0, places[k].y0, places[k].x1, places[k].y1,
                   place_note(places[k].text, firsts[k])) for k in starts]
    moved = relocate(pdf, probes, ask, make, model_id)
    new_places = list(places)
    for k, m in zip(starts, moved):
        new_places[k] = make(m.page, m.x0, m.y0, m.x1, m.y1, places[k].text)
    return marks, new_places


def relocate_answers(pdf: bytes, answers: list, ask, make, sure: set[int] | None = None) -> list:
    """Where each section's final answer is, placed again on a close-up (calculus: the ✓ or ✗ is drawn beside it)."""
    at = [k for k, a in enumerate(answers) if a.page >= 1 and a.anchor]
    if not at:
        return answers
    probes = []
    for k in at:
        a = answers[k]
        p = make(a.page, a.x0, a.y0, a.x1, a.y1, f"התשובה הסופית או משפט המסקנה של סעיף {a.text}")
        p.part, p.anchor = a.text, a.anchor
        probes.append(p)
    out = list(answers)
    for k, m in zip(at, relocate(pdf, probes, ask, make, None, sure)):
        old = answers[k]
        out[k] = make(m.page, m.x0, m.y0, m.x1, m.y1, old.text)
        out[k].anchor = old.anchor
    return out


def part_at(places: list, page: int, y: float) -> str | None:
    """The label of the part the height y of a page belongs to, by where the parts start: from a part's start to the
    next start. None when it cannot be told (no start on that page, or two parts side by side: their starts overlap
    in height)."""
    here = sorted((p for p in places if p is not None and getattr(p, "page", 0) == page), key=lambda p: p.y0)
    if not here or any(b.y0 < a.y1 for a, b in zip(here, here[1:])):
        return None
    label = None
    for p in here:
        if y >= p.y0:
            label = p.text
    if label is None:  # above the first start on the page: the part that started on an earlier page
        before = [p for p in places if p is not None and 0 < getattr(p, "page", 0) < page]
        return max(before, key=lambda p: (p.page, p.y0)).text if before else None
    return label


SURE_QUOTE = 6      # characters: a shorter anchor ("0/0", "lim") is written in many places of a page
SURE = 0.6
PIXELS_OFF = 15     # thousandths: how much nearer the pixels must be to where the writing was found


def in_pixels(before: list, after: list, sure: set[int], heights: dict[int, float]) -> set[int]:
    """The pages whose boxes came in pixels of the page image and not in thousandths, by the boxes that were found by what
    is written in them (calculus 7, 0295 and 0560, 31.12: a height of 341 on an image of 1568 pixels, and the line is at
    219). No number there passed 1000, so calculus.in_thousandths could not tell, and only some pages of a work were so."""
    off: dict[int, list[tuple[float, float]]] = {}
    for k in sure:
        o, n = before[k], after[k]
        if o.page != n.page or not heights.get(o.page):
            continue
        a, b = (o.y0 + o.y1) / 2, (n.y0 + n.y1) / 2
        off.setdefault(o.page, []).append((abs(a - b), abs(a * 1000 / heights[o.page] - b)))
    mid = lambda v: sorted(v)[(len(v) - 1) // 2]  # noqa: E731
    return {p for p, v in off.items() if mid([x for x, _ in v]) > mid([y for _, y in v]) + PIXELS_OFF}


def relocate_sheet(pdf: bytes, marks: list, places: list, firsts: list[str], answers: list, ask, make,
                   sizes: dict[int, tuple[float, float]], model_id: str | None = None) -> tuple[list, list, list]:
    """relocate_all for an assignment with a sheet of its own (calculus.py), where every mark quotes what is written at its
    place: a box found by its quote stays where it was found, also when the rough start of the part says otherwise, and
    the start follows it. sizes: each page image's width and height in pixels. Returns (marks, places, answers)."""
    before, sure = list(marks), set()
    marks = relocate(pdf, marks, ask, make, model_id, sure) if marks else []
    pages = in_pixels(before, marks, sure, {p: h for p, (_, h) in sizes.items()})

    def scaled(m):
        if m is None or m.page not in pages:
            return m
        w, h = sizes[m.page]
        out = make(m.page, min(m.x0 / w * 1000, 1000), min(m.y0 / h * 1000, 1000), min(m.x1 / w * 1000, 1000),
                   min(m.y1 / h * 1000, 1000), m.text)
        for extra in ("part", "deduct", "row", "anchor"):
            if hasattr(m, extra):
                setattr(out, extra, getattr(m, extra))
        return out

    rough = [scaled(m) for m in before]
    places, answers = [scaled(p) for p in places], [scaled(a) for a in answers]
    again = [k for k, m in enumerate(before) if m.page in pages and k not in sure]
    if again:   # their close-ups were of the wrong place: once more, around where the numbers really point
        found_now: set[int] = set()
        moved = relocate(pdf, [rough[k] for k in again], ask, make, model_id, found_now)
        for j, k in enumerate(again):
            marks[k] = moved[j]
        sure |= {again[j] for j in found_now}
    kept = stay_in_part(marks, rough, places)
    marks = [m if k in sure else s for k, (m, s) in enumerate(zip(marks, kept))]
    firsts = list(firsts) + [""] * (len(places) - len(firsts))
    starts = sorted(suspicious(marks, places))
    if starts:
        probes = [make(places[k].page, places[k].x0, places[k].y0, places[k].x1, places[k].y1,
                       place_note(places[k].text, firsts[k])) for k in starts]
        for k, m in zip(starts, relocate(pdf, probes, ask, make, model_id, set())):
            places[k] = make(m.page, m.x0, m.y0, m.x1, m.y1, places[k].text)
    read: set[int] = set()
    asked = [k for k, a in enumerate(answers) if a.page >= 1 and a.anchor]   # the order relocate_answers asks in
    answers = relocate_answers(pdf, answers, ask, make, read)
    return marks, places, clear_of_next(answers, places, {asked[j] for j in read})


def clear_of_next(answers: list, places: list, read: set[int] = frozenset()) -> list:
    """An answer's box that runs into the start of a part after it on the page ends there: the part's sign is drawn beside
    the box, and it sat under the next part's heading (calculus 7, 0882: the half of 135ג inside 135ו). One that is
    all below that start, and was not found by what is written in it (read), goes to just above it (0295: 109 and 112ב)."""
    label = {p.text: k for k, p in enumerate(places) if p is not None}
    for k, a in enumerate(answers):
        for p in places[label.get(a.text, len(places)) + 1:]:
            if p is None or p.page != a.page or a.page < 1 or min(a.x1, p.x1) <= max(a.x0, p.x0):
                continue   # another page, or another column
            if a.y0 + 5 < p.y0 < a.y1:
                a.y1 = p.y0
            elif a.y0 >= p.y0 - 5 and k not in read:
                a.y0, a.y1 = max(p.y0 - 30, 0), p.y0
            else:
                continue
            break
    return answers


def stay_in_part(moved: list, marks: list, places: list) -> list:
    """A box the zoom moved into the area of another part goes back to where the grader put it, when that was in its
    own part (2026-12-02, LA4: 0664 4ב moved onto a matrix of 4ג, 0785 2ג onto the matrix of 2ד)."""
    out = list(moved)
    for k, (new, old) in enumerate(zip(moved, marks)):
        part = " ".join(str(getattr(old, "part", "") or "").split())
        if not part or new is old:
            continue
        def where(m):
            got = part_at(places, m.page, (m.y0 + m.y1) / 2)
            return None if got is None else " ".join(str(got).split())
        now, was = where(new), where(old)
        if now is not None and now != part and was == part:
            out[k] = old
    return out


def is_place(note: str) -> bool:
    return note.startswith(PLACE)


def place_note(label: str, first: str) -> str:
    """The "note" of where a part starts: its label and its first line as the grader read it."""
    return f"{PLACE} {label}: «{first.strip()}»" if first.strip() else f"{PLACE} {label}"


def quoted(note: str) -> str:
    """The student's expression a note quotes ("שגוי: {(3-i),(-2i-2)} היא ..." -> "{(3-i),(-2i-2)}"), or "" when it
    quotes none: the math right after "שגוי:", up to the first Hebrew word. A part's start quotes its first line."""
    if is_place(note):
        m = re.search(r"«(.*)»", note)
        q = m.group(1).strip() if m else ""
    else:
        m = re.search(r"שגוי:\s*([^֐-׿\n]+)", note)
        q = m.group(1).strip(" ,;.") if m else ""
    return q if len(re.sub(r"\s", "", q)) >= 3 else ""


def anchor_quote(anchor: str) -> str:
    """What an anchor says is written at the place: the words after its last colon ("המטריצה השלישית בסעיף, שורה 2:
    0 1 -3 | 5" -> "0 1 -3 | 5"), or all of it when it only quotes. "" when too short to tell a place by."""
    q = str(anchor or "").rsplit(":", 1)[-1].strip(" ,;.«»\"")
    # two characters are enough to tell a word from a number (LA3 0512 9א: the anchor "כן", the box moved onto a "1")
    return q if len(re.sub(r"\s", "", q)) >= 2 else ""


def fits(mark, read: str, least: float) -> bool:
    """Whether what the zoom pass read in its box is what the mark is about: its anchor's quote when it has one,
    otherwise the expression its note quotes. An anchor that quotes numbers (a row of a matrix, a row operation) must
    have them in the box as written, one after the other with their signs: similar characters are not enough."""
    q = anchor_quote(getattr(mark, "anchor", ""))
    if q and not same_numbers(q, read):
        return False
    # a condition is not the expression it is about (LA4 0809 2ד, 2026-12-02: the anchor "0 α²+2α−1 0", a row of a
    # matrix, and the box moved onto "α≠0, (α²+2α−1≠0" lower down: the same numbers, but a "≠" the quote never had)
    if q and any(c in str(read) and c not in q for c in "≠≤≥<>"):
        return False
    return matches(mark.text, read, least, quote=q) if q else matches(mark.text, read, least)


# R₂ and x² are read as R2 and x2: the grader writes one, the zoom may read the other
_SMALL_DIGITS = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹⁻₋", "01234567890123456789--")
NUMBERS_LEAST = 3  # an anchor with at least this many numbers is checked number by number


def _numbers(s: str) -> str:
    """The digits and the minus signs of a text, in order ("1 0 0 | 1 −2" -> "1001-2")."""
    s = str(s or "").translate(_SMALL_DIGITS)
    for a in ("−", "–", "—"):
        s = s.replace(a, "-")
    return re.sub(r"-(?!\d)", "", re.sub(r"[^\d-]", "", re.sub(r"-\s+(?=\d)", "-", s)))


def same_numbers(quote: str, read: str) -> bool:
    """Whether the numbers the anchor quotes are in what the zoom read, as one run with their signs (2026-12-02, LA4
    0664 4ב: the anchor "1 0 0 | 1 -2" and the read "1 0 | 1 2 0", a matrix of 4ג lower on the page, were 0.77 alike
    by characters, and the box moved there twice). An anchor with fewer numbers is not checked here."""
    q = _numbers(quote)
    if len(re.findall(r"\d", q)) < NUMBERS_LEAST:
        return True
    return q in _numbers(read)


def matches(note: str, read: str, least: float = 0.5, quote: str | None = None) -> bool:
    """Whether what the zoom pass read in its box is the expression the note quotes (no quote: nothing to check)."""
    q = quote if quote is not None else quoted(note)
    if not q:
        return True
    def norm(s: str) -> str:
        s = re.sub(r"\s", "", mathtext.flat(s)).lower()  # A⁻¹ in the note, A^-1 read on the page: the same
        for a, b in (("−", "-"), ("–", "-"), ("φ", "∅"), ("ϕ", "∅"), ("ø", "∅"), ("·", ""), ("ℝ", "r"), ("ℂ", "c"),
                     ("«", ""), ("»", ""), ('"', "")):
            s = s.replace(a, b)
        return s
    return SequenceMatcher(None, norm(q), norm(read)).ratio() >= least


def _reads(answer: str) -> dict[int, str]:
    try:
        return {int(b["i"]): str(b.get("read") or "") for b in json.loads(answer).get("boxes") or [] if isinstance(b, dict)}
    except (ValueError, TypeError, KeyError):
        return {}


def found(answer: str) -> set[int]:
    """The crops (their i) where Claude found what the note is about."""
    try:
        return {int(b["i"]) for b in json.loads(answer).get("boxes") or [] if isinstance(b, dict) and b.get("found")}
    except (ValueError, TypeError, KeyError):
        return set()
