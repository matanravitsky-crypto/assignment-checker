"""The release checklist (the team, 7.12: "a work is not released until every point we raised is checked").

    py -3 checklist.py <original folder> <graded.pdf> <graded.json>       exit 3 = not released

One work, no Claude, no cost. Every line of `references/release-checklist.md` that a rule can check is checked here
on the marked PDF itself (what the student will see), and the lines only a person or a judge can check are listed
with the question to ask. A work goes out only when every automatic line passes and its judges answered the rest.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mathnotation  # noqa: E402
import notetext  # noqa: E402
import safety  # noqa: E402


def _system():
    """The system's grading package (grade, rtl): in the repo, four folders above this script."""
    root = str(Path(__file__).resolve().parents[4])
    if root not in sys.path:
        sys.path.insert(0, root)
    import grading.grade, grading.rtl  # noqa: E401
    return grading.grade, grading.rtl

TINY_SIDE = 18.0      # pt: a box this small with no writing in it shows nothing (hw5 0034 6א: 13x15 on blank paper)
NOTE_INK = 0.02       # share of the student's ink under a note's text: more is a note over the writing
PLACE_INK = 0.03      # the student's ink under the place the grader drew a note in (grade.Ink): the grader keeps it under 0.02
NOTE_PEAK = 0.08      # the same in the densest twelfth of that place: a note over the corner of a matrix (hw5 0691 p3)
LINK_FAR = 0.15       # of the page's height: a line longer than this from a note to its box (grade.LINK_FAR; hw5 0632 p5)
NOTE_MIN_WIDTH = 90   # pt on a letter page: a note narrower wraps into a word a line (grade.NOTE_MIN_WIDTH; hw5 0632 p1)
ZOOM_FAR = 250        # thousandths of the page: a box the zoom pass moved this far, or grew 4 times, is looked at again
OVERLAP = 0.15        # of the smaller note's area: two notes drawn over each other
NOTE_PT = 7.5         # pt on a letter page: a note's text smaller than this is too small to read (hw5 0900, 8.12)
REPEAT = 3            # the same note more than this many times goes once to the grade page (rubric part ב.6)
ADVICE = re.compile(r"מומלץ|כדאי|עדיף|רצוי|ההסבר המלא|צריך לבדוק|היה אפשר|אפשר גם|נוח יותר|פשוט יותר|קל יותר")  # hw5 0856 8ד, 8.12

# (id, title, families of findings that fail it)
AUTO = [
    ("ink", "לא נעלם דיו, ועבודה כתובה לא קיבלה 0 או \"לא נמצא\"",
     {"ink_lost", "zero_with_ink", "not_found_with_ink", "input_unreadable"}),
    ("improper", "הגשה לא תקינה מסומנת נכון, והסיבה בעמוד הציון מתאימה לקובץ",
     {"improper_scan_on_clean", "improper_unexplained", "one_page_graded"}),
    ("boxes", "כל מלבן בתוך העמוד, על הכתב, ולא זעיר",
     {"box_off_page", "box_on_blank", "box_tiny"}),
    ("notes_place", "שום הערה לא על כתב היד ולא על הערה אחרת (גם בעמוד שהפך לתמונה)",
     {"note_over_writing", "notes_overlap", "note_place_over_writing"}),
    ("links", "הערה רחוקה מהמלבן שלה מחוברת במספר, לא בקו ארוך שחוצה את הדף", {"link_long"}),
    ("notes_size", "כל הערה בגודל שאפשר לקרוא, ביחס לגודל העמוד, ולא בעמודה צרה של מילה בשורה",
     {"note_tiny", "note_narrow"}),
    ("drawn_math", "מה שהסטודנט רואה מצויר כמתמטיקה: שבר עם קו שבר, מטריצה בסוגריים, דטרמיננטה בקווים אנכיים, "
                   "פעולת שורה עם אינדקס (R₂-R₁→R₂)", {"fraction_as_text", "matrix_as_text", "row_op_plain"}),
    ("zoom", "מלבן שמעבר הזום הזיז רחוק או הגדיל הרבה נבדק שוב בעין", {"zoom_moved_far"}),
    ("points", "כל נקודה שירדה מסומנת, וסכום ההורדות בכל סעיף שווה לנקודות שירדו",
     {"deduct_mismatch", "unmarked_deduction"}),
    ("needed", "אין הערות מיותרות: בלי עצות על תשובה נכונה, בלי אותה הערה יותר מ-3 פעמים",
     {"advice_note", "repeated_note"}),
    ("math", "כל ביטוי בכתיב מתמטי (אחרי התיקון האוטומטי)", set()),   # severity 2 of mathnotation
    ("style", "ההערות נשמעות כמו בודק: מקף קצר, בלי ביטויים קבועים, בלי סימני קריאה", set()),
]

# The final checklist (the user, 9.12): eight questions on every graded work, each answered by the rows above and
# by the findings of `final_findings`. A work is released only when all eight pass.
# (id, title, AUTO rows it rests on, finding kinds of its own)
FINAL = [
    ("final_ink", "שום עבודה לא חוזרת בלי הדיו שלה: כל מה שהסטודנט כתב נמצא בקובץ המסומן", ("ink",), set()),
    ("final_boxes", "המלבנים במקום המדויק ביותר: אחרי מעבר הזום, על הכתב, בתוך העמוד ולא זעירים",
     ("boxes", "zoom"), {"zoom_off"}),
    ("final_notes", "ההערות מדויקות ונכונות, בגודל מתאים ובמיקום שתואם למלבן שלהן",
     ("notes_place", "links", "notes_size", "points", "needed"), set()),
    ("final_math", "הכתיב מתמטי ונכון", ("drawn_math", "math"), set()),
    ("final_zoom", "מה שלא היה ברור נבדק בזום (מעבר הזום רץ, ומלבן שזז רחוק נבדק שוב)", ("zoom",), {"zoom_off"}),
    ("final_rules", "עבודה שלא לפי הוראות ההגשה: 0", ("improper",), {"not_graded_with_points"}),
    ("final_long", "עבודה שהוגשה כדף אחד ארוך: 0", (), {"one_page_graded", "long_page_graded", "not_graded_with_points"}),
    ("final_ai", "אין כתיב שנראה כמו AI", ("style",), {"ai_phrase"}),
]

AI_PHRASES = re.compile(r"חשוב לציין|חשוב לזכור|כמובן|בהחלט|שים לב|שימו לב|נשים לב|יש לציין|ראוי לציין|באופן כללי|"
                        r"למעשה,|בסופו של דבר|לסיכום|כל הכבוד|מצוין|עבודה יפה|ניתן לראות|כפי שניתן|"
                        r"[—–―…“”•✅❌✨🌀-🫿]")

JUDGE = [
    ("true", "כל הורדה נכונה לפי שורת המחוון ולפי מה שכתוב בדף, כולל משפט המסקנה במילים. כשהמחוון נותן שתי "
             "קריאות (\"או דירוג מלא\" מול נוסח מסוים), הקריאה המקלה (הגשה 5, 0034 15א)."),
    ("missing", "כל \"חסר\" באמת חסר: עוברים על כל הסעיף, גם על השוליים ועל משפט הסיום."),
    ("look", "מסתכלים על כל עמוד מסומן כתמונה: המלבן על הרכיב הנכון ובתוך הסעיף שלו, חצים וסוגריים בכיוון "
             "הנכון, מטריצה מצוירת כמטריצה."),
]


def _f(sev: int, kind: str, what: str, section: str = "") -> dict:
    return safety.finding(sev, kind, what, section)


def _share(work: dict, page_no) -> float:
    """The part of the marked page's width the student's page takes: less than 1 when the grader added a margin on
    its right for the notes (grade.mark_pdf, `margins` in the json; hw5, 8.12)."""
    return float((work.get("margins") or {}).get(str(page_no)) or 1.0)


def _rect(m: dict, page: pymupdf.Page, work: dict | None = None) -> pymupdf.Rect | None:
    box = [m.get(k) for k in ("x0", "y0", "x1", "y1")]
    if None in box:
        return None
    unit = 1.0 if max(box) <= 1.0 else 1000.0
    w, h = page.rect.width * _share(work or {}, m.get("page")), page.rect.height
    return pymupdf.Rect(box[0] * w / unit, box[1] * h / unit, box[2] * w / unit, box[3] * h / unit)


def tiny_boxes(graded_pdf: Path, work: dict, n_student: int) -> list[dict]:
    out = []
    with pymupdf.open(graded_pdf) as doc:
        offset = 1 if len(doc) == n_student + 1 else 0
        for m in work.get("marks") or []:
            idx = int(m.get("page") or 0) - 1 + offset
            if not 0 <= idx < len(doc):
                continue
            r = _rect(m, doc[idx], work)
            if r is None or min(r.width, r.height) >= TINY_SIDE:
                continue
            inner = (r + (1, 1, -1, -1)) & doc[idx].rect
            pix = doc[idx].get_pixmap(clip=inner, alpha=False, colorspace=pymupdf.csRGB, annots=True)
            # an X on one entry has writing in it; a frame line that only crosses the corner is not writing
            if inner.is_empty or safety._dark(pix, drop_red=True) < 0.2 * pix.width * pix.height:
                out.append(_f(2, "box_tiny", f"עמ' {m['page']}: מלבן {r.width:.0f}x{r.height:.0f} ('{str(m.get('text'))[:40]}')",
                              str(m.get("part") or "")))
    return out


def _red_blocks(page: pymupdf.Page) -> list[tuple[int, pymupdf.Rect]]:
    """The grader's notes on a page: (block, rect) for each piece of red text, cut to its red pixels (a span's bbox may run across
    the line's empty width: hw5 0034, a note beside the writing looked as if it covered it)."""
    import numpy as np
    z = 2.0
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False, colorspace=pymupdf.csRGB)
    a = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3).astype(np.int16)
    red = (a[:, :, 0] - np.maximum(a[:, :, 1], a[:, :, 2])) > 80
    out = []
    for bi, b in enumerate(page.get_text("dict").get("blocks", [])):
        for line in b.get("lines", []):
            for s in line.get("spans", []):
                c = s.get("color", 0)
                r, g, bl = (c >> 16) & 255, (c >> 8) & 255, c & 255
                text = s.get("text", "").strip()
                if not (r > 150 and g < 90 and bl < 90 and text):
                    continue
                if len(text) < 3 or re.fullmatch(r"[-−+]?\d+(\.\d+)?|[XVx✗✓×]", text):
                    continue  # "-2" and an X sit on the writing by design: only a note's words must not
                x0, y0, x1, y1 = (int(v * z) for v in s["bbox"])
                sub = red[max(y0, 0):y1, max(x0, 0):x1]
                ys, xs = np.nonzero(sub)
                if len(xs):
                    out.append((bi, pymupdf.Rect((x0 + xs.min()) / z, (y0 + ys.min()) / z,
                                                 (x0 + xs.max() + 1) / z, (y0 + ys.max() + 1) / z)))
    return out


def _page_scale(page: pymupdf.Page) -> float:
    """The same as grade.page_scale: how big the marks are on this page against a letter page."""
    return max(min(page.rect.width, page.rect.height * 1.3) / 612, 0.8)


def note_sizes(graded_pdf: Path, n_student: int) -> list[dict]:
    """A note written smaller than NOTE_PT points of a letter page. Read from the note's text, so a work whose pages
    were flattened to pictures to fit the size limit is not checked here: the drawing itself never goes below
    grade.NOTE_FLOOR of the note's size."""
    out = []
    with pymupdf.open(graded_pdf) as doc:
        offset = 1 if len(doc) == n_student + 1 else 0
        for i in range(offset, len(doc)):
            page = doc[i]
            k = _page_scale(page)
            for b in page.get_text("dict").get("blocks", []):
                for line in b.get("lines", []):
                    for sp in line.get("spans", []):
                        c = sp.get("color", 0)
                        r, g, bl = (c >> 16) & 255, (c >> 8) & 255, c & 255
                        text = sp.get("text", "").strip()
                        if r > 150 and g < 90 and bl < 90 and len(text) >= 3 and sp["size"] / k < NOTE_PT:
                            out.append(_f(2, "note_tiny", f"עמ' {i + 1 - offset}: הערה בגודל {sp['size'] / k:.1f} "
                                                          f"('{text[:30]}')"))
                            break
                    else:
                        continue
                    break
    return out


def _originals(inp: Path) -> list[pymupdf.Page]:
    out = []
    for f in sorted(Path(inp).iterdir()) if Path(inp).is_dir() else []:
        if f.suffix.lower() in safety.IMAGE_SUFFIXES | {".pdf"}:
            d = pymupdf.open(f)
            out += [d[i] for i in range(len(d))] if f.suffix.lower() == ".pdf" else \
                [pymupdf.open("pdf", d.convert_to_pdf())[0]]
    return out


def _ink(src: pymupdf.Page):
    import numpy as np
    import notelayout
    spix = src.get_pixmap(alpha=False, colorspace=pymupdf.csGRAY, annots=True)
    return notelayout.strip_grid(np.frombuffer(spix.samples, np.uint8).reshape(spix.height, spix.stride)[:, :spix.width]
                                 < safety.DARK)  # the squared paper is not writing


def _cells(a, cols: int = 4, rows: int = 3):
    h, w = a.shape
    return [a[j * h // rows:(j + 1) * h // rows, i * w // cols:(i + 1) * w // cols] for i in range(cols) for j in range(rows)]


def _measure(src: pymupdf.Page):
    """(mean, peak) of the student's ink in a rectangle of thousandths of this page: the grader's own measure
    (grade.Ink, which leaves out the squared paper and the printed lines) when it is here, else this file's."""
    try:
        Ink = _system()[0].Ink
        ink = Ink(src)
        if ink.usable:
            return lambda *r: (ink.density(*r), ink.peak(*r))
    except ImportError:
        pass
    a = _ink(src)
    h, w = a.shape

    def own(x0, y0, x1, y1):
        i, j = int(x0 / 1000 * w), int(y0 / 1000 * h)
        area = a[j:max(int(y1 / 1000 * h), j + 1), i:max(int(x1 / 1000 * w), i + 1)]
        if not area.size:
            return 0.0, 0.0
        return float(area.mean()), max((float(c.mean()) for c in _cells(area) if c.size), default=0.0)
    return own


def note_cover(inp: Path, work: dict) -> list[dict]:
    """A note over the student's writing, measured where the grader says it drew the note (`marks[].note`, thousandths
    of the marked page) on the student's own page. Unlike note_places it needs no text in the PDF, so it also checks
    a work whose pages were flattened to pictures to fit the size limit (hw5, 8.12: there note_places saw no red text
    and passed every note in silence)."""
    out = []
    originals = _originals(inp)
    inks: dict = {}
    for m in work.get("marks") or []:
        note, p = m.get("note"), int(m.get("page") or 0)
        if not note or not 1 <= p <= len(originals):
            continue
        k = _share(work, p)
        x0, y0, x1, y1 = note[0] / k / 1000, note[1] / 1000, min(note[2] / k / 1000, 1.0), note[3] / 1000
        if x0 >= 0.99 or x1 <= x0 or y1 <= y0:
            continue      # in the margin beside the work
        if p not in inks:
            inks[p] = _measure(originals[p - 1])
        mean, peak = inks[p](x0 * 1000, y0 * 1000, x1 * 1000, y1 * 1000)
        if mean > PLACE_INK or peak > NOTE_PEAK:
            out.append(_f(2, "note_place_over_writing", f"עמ' {p}: הערה על כתב היד ({mean:.0%} כתב מתחתיה, "
                                                       f"{peak:.0%} בחלק הצפוף) ('{str(m.get('text'))[:40]}')",
                          str(m.get("part") or "")))
    return out


def _page_scale_w(width: float, height: float) -> float:
    return max(min(width, height * 1.3) / 612, 0.8)


def note_links(graded_pdf: Path, work: dict, n_student: int) -> list[dict]:
    """A note far from its box tied to it by a long line (hw5 0632 p5: a line across the page reads as belonging to
    whatever it crosses; the grader draws matching numbers instead). And a note squeezed into a narrow column."""
    out = []
    with pymupdf.open(graded_pdf) as doc:
        offset = 1 if len(doc) == n_student + 1 else 0
        for m in work.get("marks") or []:
            note, p = m.get("note"), int(m.get("page") or 0)
            if not note or not 0 <= p - 1 + offset < len(doc):
                continue
            page = doc[p - 1 + offset]
            W, H = page.rect.width, page.rect.height
            n = pymupdf.Rect(note[0] / 1000 * W, note[1] / 1000 * H, note[2] / 1000 * W, note[3] / 1000 * H)
            own = W * _share(work, p)
            if n.width < NOTE_MIN_WIDTH * max(_page_scale_w(own, H) / 1.6, 1.0) * 0.98:
                out.append(_f(1, "note_narrow", f"עמ' {p}: הערה ברוחב {n.width:.0f} ('{str(m.get('text'))[:40]}')",
                              str(m.get("part") or "")))
            box = _rect(m, page, work)
            if box is None or m.get("link") != "line":
                continue
            gx, gy = max(n.x0 - box.x1, box.x0 - n.x1, 0), max(n.y0 - box.y1, box.y0 - n.y1, 0)
            far = (gx * gx + gy * gy) ** 0.5
            if far > LINK_FAR * H:
                out.append(_f(2, "link_long", f"עמ' {p}: קו של {far / H:.0%} מגובה העמוד ('{str(m.get('text'))[:40]}')",
                              str(m.get("part") or "")))
    return out


def zoom_moves(work: dict) -> list[dict]:
    """A box the zoom pass moved far from where the grader put it, or made much bigger or smaller: right more often
    than not (graph paper), but a person looks once (hw5 0777 p12: a box shrank to 16x21, 8.12)."""
    out = []
    for m in work.get("marks") or []:
        b = m.get("before")
        if not b or None in (m.get("x0"), m.get("y0"), m.get("x1"), m.get("y1")):
            continue
        x0, y0, x1, y1 = (float(m[k]) for k in ("x0", "y0", "x1", "y1"))
        moved = (((x0 + x1) / 2 - (b[0] + b[2]) / 2) ** 2 + ((y0 + y1) / 2 - (b[1] + b[3]) / 2) ** 2) ** 0.5
        grew = (x1 - x0) * (y1 - y0) / max((b[2] - b[0]) * (b[3] - b[1]), 1.0)
        if moved > ZOOM_FAR or grew > 4 or grew < 0.06:
            out.append(_f(1, "zoom_moved_far", f"עמ' {m.get('page')}: הזום הזיז את המלבן {moved:.0f} אלפיות, "
                                               f"שטח פי {grew:.2g} ('{str(m.get('text'))[:40]}')", str(m.get("part") or "")))
    return out


_FRACTION_LEFT = re.compile(r"[\w)²³⁻¹]\s*/\s*[\w(]")
_MATRIX_LEFT = re.compile(r"[(\[|][^()\[\]|\u0590-\u05FF]*;[^()\[\]|\u0590-\u05FF]*[)\]|]")
_ROW_PLAIN = re.compile(r"(?<![A-Za-z])R\d")


def _drawer():
    """The note's text as the grader draws it: private characters stand for the fractions and matrices it draws."""
    grade, rtl = _system()
    return lambda t: rtl._with_matrices(grade.plain(notetext.style(t)))


def drawn_math(work: dict) -> list[dict]:
    """What the student sees, as the grader draws it (grade.plain, then rtl's fractions, matrices and determinants):
    a fraction left as a/b, a matrix or determinant left as (a;b), a row operation without subscripts. hw5, 8.12:
    "a fraction on two lines", "a determinant between vertical lines, not round brackets"."""
    try:
        to_drawn = _drawer()
    except ImportError:
        return [_f(1, "drawn_math_unchecked", "קוד הציור של המערכת לא נמצא כאן: הכתיב המצויר לא נבדק")]
    out = []
    for m in work.get("marks") or []:
        text = str(m.get("text") or "")
        if not text.strip():
            continue
        drawn = to_drawn(text)
        for kind, rx in (("fraction_as_text", _FRACTION_LEFT), ("matrix_as_text", _MATRIX_LEFT), ("row_op_plain", _ROW_PLAIN)):
            hit = rx.search(drawn)
            if hit and not (kind == "fraction_as_text" and re.search(r"\d/\d{3,}", drawn)):   # a date, 1/2026
                out.append(_f(2, kind, f"עמ' {m.get('page')}: '{text[:60]}'", str(m.get("part") or "")))
    return out


def note_places(inp: Path, graded_pdf: Path, n_student: int, work: dict | None = None) -> list[dict]:
    """A note's text over the student's writing (read on the student's own page, under the note), or over another."""
    out = []
    originals = _originals(inp)
    with pymupdf.open(graded_pdf) as doc:
        offset = 1 if len(doc) == n_student + 1 else 0
        for i, src in enumerate(originals):
            if i + offset >= len(doc):
                break
            page = doc[i + offset]
            # a page with a margin: the student's page is at its left, at the same height (grade._with_margin)
            sx, sy = src.rect.width / (page.rect.width * _share(work or {}, i + 1)), src.rect.height / page.rect.height
            pieces = _red_blocks(page)
            ink = _ink(src)
            for _, r in pieces:  # the student's ink under each piece of a note
                clip = pymupdf.Rect(r.x0 * sx + 1, r.y0 * sy + 1, r.x1 * sx - 1, r.y1 * sy - 1) & src.rect
                if clip.is_empty or clip.width < 4 or clip.height < 4:
                    continue
                y0, y1 = int(clip.y0 - src.rect.y0), int(clip.y1 - src.rect.y0) + 1
                x0, x1 = int(clip.x0 - src.rect.x0), int(clip.x1 - src.rect.x0) + 1
                share = float(ink[y0:y1, x0:x1].mean()) if ink[y0:y1, x0:x1].size else 0.0
                if share > NOTE_INK:
                    out.append(_f(2, "note_over_writing", f"עמ' {i + 1}: הערה על כתב היד ({share:.0%} כתב מתחתיה)"))
                    break
            blocks: dict[int, pymupdf.Rect] = {}
            for bi, r in pieces:  # one rect per note block; pieces of one block never count as an overlap
                blocks[bi] = blocks[bi] | r if bi in blocks else pymupdf.Rect(r)
            rects = list(blocks.values())
            for a, r in enumerate(rects):
                for t in rects[a + 1:]:
                    inter = r & t
                    if not inter.is_empty and inter.get_area() > OVERLAP * min(r.get_area(), t.get_area()):
                        out.append(_f(2, "notes_overlap", f"עמ' {i + 1}: שתי הערות זו על זו"))
    return out


def point_findings(work: dict) -> list[dict]:
    out = []
    marks = work.get("marks") or []
    for q in work.get("questions") or []:
        label, lost = q.get("label", ""), round(float(q.get("of") or 0) - float(q.get("points") or 0), 2)
        if q.get("submitted") is False or work.get("not_graded") or label in (work.get("not_submitted") or []):
            continue
        deducted = round(sum(float(m.get("deduct") or 0) for m in marks if str(m.get("part")) == str(label)), 2)
        if lost > 0 and deducted == 0:
            out.append(_f(2, "unmarked_deduction", f"ירדו {lost:g} בלי שום סימון", label))
        elif abs(lost - deducted) > 0.01:
            out.append(_f(2, "deduct_mismatch", f"ירדו {lost:g}, מסומנות {deducted:g}", label))
    return out


def needed_findings(work: dict) -> list[dict]:
    out = []
    full = {q.get("label") for q in work.get("questions") or [] if float(q.get("points") or 0) >= float(q.get("of") or 0)}
    texts = [(str(m.get("part") or ""), str(m.get("text") or "")) for m in work.get("marks") or []]
    for part, t in texts:
        if ADVICE.search(t) and part in full:
            out.append(_f(2, "advice_note", t[:80], part))
    for t, n in Counter(re.sub(r"\s+", " ", t).strip() for _, t in texts).items():
        if t and n > REPEAT:
            out.append(_f(1, "repeated_note", f"{n} פעמים: {t[:60]}"))
    return out


def math_style(work: dict) -> tuple[list[dict], list[dict]]:
    math, style = [], []
    for section, text in safety._student_texts(work):
        if not text.strip():
            continue
        fixed = notetext.normalize(text)
        for sev, kind in mathnotation.check(fixed):
            if sev >= 2:
                math.append(_f(sev, kind, fixed[:80], section))
        for sev, kind in safety.style_issues(fixed):
            style.append(_f(sev, kind, fixed[:80], section))
    return math, style


def final_findings(pages: list[dict], work: dict) -> list[dict]:
    """What the final checklist adds to the rows above: the zoom pass ran, a work not graded got 0, a work of long
    pages was not graded, and no note reads like a chatbot."""
    found: list[dict] = []
    zoom = str(work.get("zoom") or "")
    if work.get("marks") and not work.get("not_graded") and (zoom.startswith("off") or work.get("hold")):
        found.append(_f(2, "zoom_off", "המלבנים צוירו בלי מעבר הזום: לצייר שוב עם הזום"))
    if work.get("not_graded"):
        try:
            grade = float(work.get("grade") or 0)
        except (TypeError, ValueError):
            grade = 0.0
        if grade:
            found.append(_f(2, "not_graded_with_points", f"לא נבדקה ({work['not_graded'][:40]}) וקיבלה {grade:g}"))
    else:
        real = [p for p in pages if not p.get("error")]
        if len(real) > 1 and all(p.get("ratio", 0) > safety.LONG_PAGE_RATIO for p in real):
            found.append(_f(2, "long_page_graded", f"כל העמודים ארוכים (פי {safety.LONG_PAGE_RATIO:g} מהרוחב), "
                                                   "והעבודה נבדקה"))
    for section, text in safety._student_texts(work):
        hit = AI_PHRASES.search(notetext.normalize(text or ""))
        if hit:
            found.append(_f(2, "ai_phrase", f"\"{hit.group(0)}\" ב: {text[:60]}", section))
    return found


def run(inp: Path, graded_pdf: Path, work: dict) -> dict:
    pages = safety.student_pages(inp)
    n = len([p for p in pages if not p.get("error")])
    found = (safety.input_findings(pages) + safety.ink_findings(pages, graded_pdf, work)
             + safety.improper_findings(pages, work) + safety.box_findings(graded_pdf, work, n)
             + tiny_boxes(graded_pdf, work, n) + note_places(inp, graded_pdf, n, work) + note_cover(inp, work)
             + note_links(graded_pdf, work, n) + note_sizes(graded_pdf, n) + zoom_moves(work) + drawn_math(work)
             + point_findings(work) + needed_findings(work))
    final = final_findings(pages, work)
    math, style = math_style(work)
    # a dashed "חסר" box after the section's last line sits on blank paper by the rubric: the judge looks at it
    missing = {str(m.get("text") or "")[:40] for m in work.get("marks") or [] if str(m.get("text") or "").startswith("חסר")}
    lines = []
    for key, title, kinds in AUTO:
        if key == "math":
            items = math
        elif key == "style":
            items = style
        else:
            items = [f for f in found if f["kind"] in kinds
                     and not (f["kind"] == "box_on_blank" and any(t and t in f["what"] for t in missing))]
        lines.append({"id": key, "title": title, "ok": not [f for f in items if f["severity"] >= 2], "findings": items})
    by_id = {x["id"]: x for x in lines}
    finals = []
    for key, title, rows, kinds in FINAL:
        items = [f for f in final + found if f["kind"] in kinds]
        items = list({(f["kind"], f["section"], f["what"]): f for f in items}.values())
        ok = all(by_id[r]["ok"] for r in rows) and not [f for f in items if f["severity"] >= 2]
        finals.append({"id": key, "title": title, "ok": ok, "rows": list(rows), "findings": items})
    return {"released": all(x["ok"] for x in lines) and all(x["ok"] for x in finals), "auto": lines,
            "final": finals, "judge": [{"id": k, "question": q} for k, q in JUDGE]}


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    work = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
    res = run(Path(argv[0]), Path(argv[1]), work)
    for x in res["auto"]:
        print(("✓ " if x["ok"] else "✗ ") + x["title"])
        for f in x["findings"]:
            print(("    " if f["severity"] >= 2 else "    ⚠ ") + f"{f['section']} {f['kind']}: {f['what']}")
    print("\nלשופט (לא אוטומטי):")
    for j in res["judge"]:
        print("  ☐ " + j["question"])
    print("\n" + ("משתחררת אחרי תשובת השופט" if res["released"] else "לא משתחררת: לתקן ולבדוק שוב"))
    return 0 if res["released"] else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
