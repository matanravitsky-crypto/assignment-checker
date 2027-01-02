"""How a work of an assignment with instructions of its own (calculus_rules.SHEETS: Calculus 1, assignment 7) is drawn.

What the lecturer and the team asked for (December 2026), and what differs from every other assignment:
- The sign of a section stands at its final answer: ✓, ✗, or half a ✓ (a ✓ with a line across it) when a right solution
  misses something, or only its last line is wrong.
- A note is written on the work itself when there is clean paper for it near its box, with a number where boxes stand close
  together. Where it is too crowded it goes to a margin, with a number. Never on the student's writing. Boxes never lie on
  each other.
- Every page is as wide as the first one (_even_pages).
- "טוב מאוד" beside steps done right, only where nothing near it is wrong.
- The first page lists the sections with their signs, and one line with the recommendation for Moodle. No points.
grade.py comes here only when ctx.sheet is set; nothing here runs for another assignment."""
from __future__ import annotations

import copy
import json
import re
from dataclasses import replace

import pymupdf

from moodle import grades

from . import checklist
from . import options as _options
from . import rtl
from .grade import (GREEN, MAX_BYTES, NOTE_EDGE, NOTE_SIZE, ORANGE, RED, TINY_SIDE, Context, Graded, Ink, Mark, PageImage,
                    _archive, _big, _draw_check, _draw_cross, _drawing, _flatten, _gap, _hits, _html, _line_ink, _link,
                    _number, _own_width, _page_ink, _pts, _rescale, _style, _vgap, _work_tool, _write, assigned, check_kind,
                    deduct_tags, hand_scale, page_scale, refine_box, small_content, small_zoom)
from .summary import (BAD, BAD_SOFT, INK, INK2, INK3, LH, NEUTRAL, NEUTRAL_SOFT, NOTE, OK, OK_SOFT, RULE, SHEET2, WARN,
                      WARN_SOFT, H, M, W, _body, _icon, _lines, _notice, _Pen, _rgb, _stack, feedback_blocks, reason_only,
                      shown_labels)

NOT_WRITTEN = "רוב הפתרון הוגש כצילום של פתרון שהסטודנט לא כתב בעצמו, ולא בכתב ידו כנדרש בכללי ההגשה, ולכן העבודה לא נבדקה."
PRINTED = "הפתרון מוקלד, וההנחיות דורשות כתב יד."
PASTED = "נבדק רק מה שנכתב בכתב יד."


# ---------- the answer ----------
def schema(out: dict) -> dict:
    """The answer's schema with what these assignments add: where the final answer is, and whether the solution is typed."""
    out = copy.deepcopy(out)
    box = {"page": {"type": "integer"}, **{k: {"type": "number"} for k in ("x0", "y0", "x1", "y1")}, "text": {"type": "string"}}
    one = out["properties"]["questions"]["items"]
    one["properties"]["answer"] = {"type": "object", "properties": box, "required": list(box), "additionalProperties": False}
    one["required"] = [*one["required"], "answer"]
    out["properties"]["printed"] = {"type": "boolean"}
    out["required"] = [*out["required"], "printed"]
    return checklist.schema(out)


def recommendation(g: Graded) -> str:
    """The one line on the summary page about Moodle (the rubric, part ג, R.1-R.5). The number is grades.hand_in_grade,
    the same one that goes to Moodle; here are only the words."""
    said = f"המלצה: {grades.hand_in_grade(bool(g.not_graded), g.typed, g.submitted)}. "
    if g.not_graded:
        if g.typed:
            return said + ("הפתרון מוקלד, וההנחיות דורשות כתב יד." if g.printed else
                                   "הוגש צילום של פתרון ולא פתרון בכתב יד.")
        if "דף אחד ארוך" in g.not_graded or g.not_graded == _options.NOT_GRADED_ONE_PAGE:
            return said + "העבודה לא נבדקה, כי הוגשה כולה בעמוד אחד ארוך."
        return said + "העבודה לא נבדקה, כי הסריקה אינה קריאה."
    if not any(g.submitted):
        return said + "אין בקובץ פתרון של דף 7."
    return said + "הוגשה עבודה של דף 7."


_FN = r"(?:arc)?(?:sin|cos|tan|cot|ln)[²³]? ?[A-Za-zα-ω](?![\w(])"


_FN_OVER = re.compile(rf"(?P<pre>^|[\s(=\[,:+−-])(?P<top>{_FN})(?=/)")


_OVER_FN = re.compile(rf"/(?P<low>{_FN})")


_DECIMAL_OVER = re.compile(r"(?<![\d.(])(\d+\.\d+)(?=/\d)")


_X_INDEX = re.compile(r"(?<![A-Za-z])([xc])([0-3])(?![\d^²³.])")


_MINUS_FORM = re.compile(r"−(?=∞/)")   # grade.plain quotes a form with its sign only when it is "-": −"∞/±∞" (0177, 30.12)


def drawable(text: str) -> str:
    """What the drawing of fractions needs in order not to split them: (cos x)/(sin x), never cos (x/sin) x (calculus 7,
    0013), (8.5)/2 and not 8.(5/2), and x₀ for x0."""
    text = str(text).replace("`", "")   # the rubric's fixed notes keep their formulas in `...`
    text = _MINUS_FORM.sub("-", text)
    text = _FN_OVER.sub(lambda m: f"{m['pre']}({m['top']})", text)
    text = _OVER_FN.sub(lambda m: f"/({m['low']})", text)
    text = _DECIMAL_OVER.sub(r"(\1)", text)
    return _X_INDEX.sub(lambda m: m[1] + "₀₁₂₃"[int(m[2])], text)


def two_lines(text: str) -> str:
    """A fixed note "שגוי: ... נכון: ..." on two lines. A "/" inside a formula is never a line break (calculus)."""
    text = re.sub(r"\s*/\s*(?=נכון:)", "\n", text)
    return re.sub(r"(?<=\S)(?<!לא)\s+(?=נכון:)", "\n", text) if text.startswith("שגוי") else text


def _dark(page: pymupdf.Page, ink: "Ink | None", r: pymupdf.Rect) -> bool:
    """Whether the work is light writing on a dark page (a tablet's dark mode), at r."""
    known = getattr(_drawing, "dark", None)
    if known is None:
        known = _drawing.dark = {}
    key = (id(page.parent), page.number)
    if key not in known:
        pix = page.get_pixmap(dpi=20, colorspace=pymupdf.csGRAY, clip=pymupdf.Rect(0, 0, _own_width(page.rect), page.rect.height))
        data = sorted(pix.samples)
        known[key] = bool(data) and data[len(data) // 2] < 90
    return known[key]


TOUCH, CLOSE = 12, 45   # points: two boxes this near each other, or three this near, get numbers


NUMBER_R, NUMBER_COLUMN = 6.5, 18   # points: a number's circle, and the room it takes at the right of a note on the work


EDGE_REACH, EDGE_THICK = 13, 3   # thousandths of the page: how far an edge may move, and the strip that is looked at


def _off_the_writing(box: pymupdf.Rect, ink: "Ink | None", shown: pymupdf.Rect) -> pymupdf.Rect:
    """The box with each edge that runs through writing moved to the emptiest place near it, usually the space between two
    lines (Noa, 2026-12-30, 0045: a box around one line of a dense solution was drawn through the lines above and below it).
    An edge on clean paper stays where it is, and the box keeps most of its height and width."""
    if ink is None or not ink.usable:
        return box
    fx, fy = 1000 / shown.width, 1000 / shown.height
    e = [box.x0 * fx, box.y0 * fy, box.x1 * fx, box.y1 * fy]
    first, least = list(e), [0.65 * (e[2] - e[0]), 0.65 * (e[3] - e[1])]

    def crossed(side: int, at: float) -> int:
        a, b = at - EDGE_THICK / 2, at + EDGE_THICK / 2
        return ink.count(e[0], a, e[2], b) if side % 2 else ink.count(a, e[1], b, e[3])
    for side in (1, 3, 0, 2):   # top, bottom, left, right
        was = e[side]
        if crossed(side, was) <= 3:
            continue
        best = (crossed(side, was), was)
        for step in range(1, 2 * EDGE_REACH + 1):
            for at in (was - step / 2, was + step / 2):
                other = e[(side + 2) % 4]
                if 2 <= at <= 998 and abs(other - at) >= least[side % 2]:
                    out = at < was if side < 2 else at > was   # outwards it would take in a line that is not its own
                    best = min(best, (crossed(side, at) + step / 2 * (2 if out else 1), at))
        e[side] = best[1]
    return box if e == first else pymupdf.Rect(e[0] / fx, e[1] / fy, e[2] / fx, e[3] / fy)


def _untangle(placed: list, doc: pymupdf.Document, inks: dict[int, Ink | None]) -> list:
    """No box on top of another (the team, 29.12, 0121 135ו: five boxes on each other, nobody could tell which note is
    whose). The larger of two that overlap keeps the part the smaller one does not cover; when nothing is left of it the
    two become one box with both numbers. A box around a whole messy part (K.5), with others inside it, stays."""
    rects = [pymupdf.Rect(b) for _, b in placed]

    def area(r: pymupdf.Rect) -> float:
        return max(r.width, 0) * max(r.height, 0)

    def shared(a: pymupdf.Rect, b: pymupdf.Rect) -> float:
        return max(min(a.x1, b.x1) - max(a.x0, b.x0), 0) * max(min(a.y1, b.y1) - max(a.y0, b.y0), 0)
    around = {i for i, a in enumerate(rects) if sum(
        1 for j, b in enumerate(rects) if j != i and placed[j][0].page == placed[i][0].page and area(b) < 0.5 * area(a) and
        shared(a, b) > 0.8 * area(b)) >= 3}
    for i, (m, _) in enumerate(placed):   # K.5 says "all of this part is messy": its box holds the others whole, and cuts no writing
        if m.row != "K.5" or m.fixed:
            continue
        around.add(i)
        shown = doc[m.page - 1].rect
        s, ink = page_scale(shown), inks.get(m.page)
        for j, b in enumerate(rects):
            if j != i and placed[j][0].page == m.page and placed[j][0].part == m.part and shared(rects[i], b):
                rects[i] = rects[i] | (b + (-4 * s, -4 * s, 4 * s, 4 * s))

        def inked(e: pymupdf.Rect) -> bool:
            return ink is not None and ink.usable and ink.density(
                e.x0 / shown.width * 1000, e.y0 / shown.height * 1000, e.x1 / shown.width * 1000, e.y1 / shown.height * 1000) > 0.0008
        for _ in range(12):
            a, w = rects[i], 3 * s
            dx0, dy0 = -w if inked(pymupdf.Rect(a.x0 - w, a.y0, a.x0 + 1, a.y1)) else 0, -w if inked(pymupdf.Rect(a.x0, a.y0 - w, a.x1, a.y0 + 1)) else 0
            dx1, dy1 = w if inked(pymupdf.Rect(a.x1 - 1, a.y0, a.x1 + w, a.y1)) else 0, w if inked(pymupdf.Rect(a.x0, a.y1 - 1, a.x1, a.y1 + w)) else 0
            if not (dx0 or dy0 or dx1 or dy1):
                break
            rects[i] = pymupdf.Rect(max(a.x0 + dx0, 2), max(a.y0 + dy0, 2), min(a.x1 + dx1, _own_width(shown) - 2), min(a.y1 + dy1, shown.height - 2))
    for _ in range(3):
        moved = False
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                m, n = placed[i][0], placed[j][0]
                if m.page != n.page or i in around or j in around or rects[i] == rects[j] or not shared(rects[i], rects[j]):
                    continue
                big, small = (i, j) if area(rects[i]) >= area(rects[j]) else (j, i)
                if placed[big][0].fixed:
                    big, small = small, big
                if placed[big][0].fixed:
                    continue
                a, b, shown = rects[big], rects[small], doc[m.page - 1].rect
                s, ink = page_scale(shown), inks.get(m.page)
                gap = 3 * s
                left = [pymupdf.Rect(a.x0, a.y0, b.x0 - gap, a.y1), pymupdf.Rect(b.x1 + gap, a.y0, a.x1, a.y1),
                        pymupdf.Rect(a.x0, a.y0, a.x1, b.y0 - gap), pymupdf.Rect(a.x0, b.y1 + gap, a.x1, a.y1)]

                def written(r: pymupdf.Rect) -> bool:
                    return ink is None or not ink.usable or ink.density(
                        r.x0 / shown.width * 1000, r.y0 / shown.height * 1000, r.x1 / shown.width * 1000,
                        r.y1 / shown.height * 1000) > 0.004
                left = [r for r in left if r.width > TINY_SIDE and r.height > TINY_SIDE and area(r) > 0.25 * area(a) and written(r)]
                if left:
                    rects[big] = max(left, key=area)
                else:
                    rects[i] = rects[j] = pymupdf.Rect(a) | b
                moved = True
        if not moved:
            break
    out = []
    for (mark, _), r in zip(placed, rects):
        shown = doc[mark.page - 1].rect
        mark.x0, mark.x1 = r.x0 / shown.width * 1000, r.x1 / shown.width * 1000
        mark.y0, mark.y1 = r.y0 / shown.height * 1000, r.y1 / shown.height * 1000
        out.append((mark, r))
    return out


def _crowded(here: list, s: float) -> set[int]:
    """Of one page's marks (mark, box): which stand so close together that a note beside its box could be read as
    another's. id(mark) of each; all of them get numbers, in order."""
    here, out = [(m, b) for m, b in here if m.text], set()
    for near, least in ((TOUCH * s, 2), (CLOSE * s, 3)):
        left = list(range(len(here)))
        while left:
            group, todo = [], [left.pop()]
            while todo:
                i = todo.pop()
                group.append(i)
                more = [j for j in left if here[i][1].intersects(here[j][1]) or _gap(here[i][1], here[j][1]) < near]
                left = [j for j in left if j not in more]
                todo += more
            if len(group) >= least:
                out |= {id(here[i][0]) for i in group}
    return out


def _reading_order(here: list) -> list:
    """Row after row, and in a row from the left, the way mathematics is written."""
    rows: list[list] = []

    def level(a: pymupdf.Rect, b: pymupdf.Rect) -> bool:
        low, high = sorted((a.height, b.height))
        return low > 0.35 * high and min(a.y1, b.y1) - max(a.y0, b.y0) > 0.5 * low
    for m, b in sorted(here, key=lambda t: (t[1].y0 + t[1].y1) / 2):
        row = next((r for r in rows if any(level(b, o) for _, o in r)), None)
        row.append((m, b)) if row else rows.append([(m, b)])
    return [x for r in rows for x in sorted(r, key=lambda t: t[1].x0)]


def _place_marks(doc: pymupdf.Document, g: Graded, archive, taken: dict[int, list[pymupdf.Rect]] | None = None,
                 lines: dict[int, list[pymupdf.Rect]] | None = None, inks: dict[int, Ink | None] | None = None, tags: dict | None = None,
                 over: set | None = None, sizes: dict[int, float] | None = None,
                 inline: dict[int, tuple[pymupdf.Rect, bool]] | None = None, choose: bool = False) -> list[str]:
    """מצייר את הסימונים: מצמיד כל מלבן לכתב היד, וכותב את ההערה במקום פנוי. משנה את g.marks למה שצויר באמת
    (מלבנים מוצמדים, בלי סימונים שאין להם כתב בסביבה). מחזיר את ההערות שלא היה להן איפה להיצמד.
    קודם מוצמדים כל המלבנים, ורק אז נכתבות ההערות: הערה לא מכסה מלבן אדום של טעות אחרת, ולא חוצה קו הפרדה (lines)."""
    inks = inks if inks is not None else {}
    taken = taken if taken is not None else {}
    lines = lines or {}
    hand = hand_scale(g)
    placed: list[tuple[Mark, pymupdf.Rect]] = []
    unplaced: list[str] = []
    by_index = tags or {}
    tags = {}
    origin: dict[int, int] = {}   # which of g.marks each placed mark is
    inline = inline if inline is not None else {}
    for i, mark in enumerate(g.marks):
        page = doc[mark.page - 1]
        ink = _page_ink(doc, inks, mark.page)
        box = (mark.x0, mark.y0, mark.x1, mark.y1)
        refined = box if mark.fixed else refine_box(ink, box)
        if refined is None:
            if mark.text:
                unplaced.append(f"עמוד {mark.page}: {mark.text}")
            continue
        shown = page.rect
        # never tighter than TINY_SIDE points of the page as shown: a box around one small symbol shows nothing
        # (hw5 0777 p12, 2026-12-08: 16x21; the release check grew it and this tightened it back every time)
        x0, y0, x1, y1 = refined
        side_w = TINY_SIDE * 1.05 / max(shown.width, 1) * 1000   # thousandths of the page as drawn; 5% over the line
        side_h = TINY_SIDE * 1.05 / max(shown.height, 1) * 1000
        if x1 - x0 < side_w:
            c = (x0 + x1) / 2
            x0, x1 = max(c - side_w / 2, 0.0), min(c + side_w / 2, 1000.0)
        if y1 - y0 < side_h:
            c = (y0 + y1) / 2
            y0, y1 = max(c - side_h / 2, 0.0), min(c + side_h / 2, 1000.0)
        mark = replace(mark, x0=x0, y0=y0, x1=x1, y1=y1)
        if i in by_index:
            tags[id(mark)] = by_index[i]
        shown = page.rect  # העמוד כפי שהוא מוצג, אחרי סיבוב
        origin[id(mark)] = i
        placed.append((mark, pymupdf.Rect(mark.x0 / 1000 * shown.width, mark.y0 / 1000 * shown.height,
                                          mark.x1 / 1000 * shown.width, mark.y1 / 1000 * shown.height)))
    placed = [(m, b if m.fixed or m.row == "K.5" else _off_the_writing(b, inks.get(m.page), doc[m.page - 1].rect)) for m, b in placed]
    placed = _untangle(placed, doc, inks)
    drawn: list[tuple[int, pymupdf.Rect]] = []
    for mark, box in placed:
        page = doc[mark.page - 1]
        if (mark.page, box) in drawn:   # two notes on one box
            continue
        drawn.append((mark.page, box))
        scale = page_scale(page.rect)
        style = _style(inks.get(mark.page))
        # מקווקו ודק, כדי שלא יסתיר את כתב היד (מתן, 2026-11-15: "לא הריבוע האדום הבוהק, אלא מקווקו")
        w = 1.3 * scale * style["box"]
        page.draw_rect(box * page.derotation_matrix, color=(1, 0.42, 0.38) if _dark(page, inks.get(mark.page), box) else RED, width=w, dashes=f"[{3.2 * w:.1f} {2.4 * w:.1f}] 0",
                       stroke_opacity=0.85, overlay=True)
        tag = tags.get(id(mark))
        if tag:  # "-1" בצד המלבן, מחוץ לו (מתן, 2026-11-15: "כמה ניקוד ירד, בצד של הריבוע"); ההערות יעקפו אותו
            fs = 11 * scale * style["size"]
            tw = pymupdf.get_text_length(tag, fontname="hebo", fontsize=fs)
            x = box.x1 + 3 * scale if box.x1 + 3 * scale + tw < page.rect.width - 3 else box.x0 - 3 * scale - tw
            if x < 3:  # מלבן על כל רוחב העמוד (אדם מתח אותו): אין מקום בצדדים, אז בפינה שלו מבפנים ולא מחוץ לדף
                x = max(3.0, box.x1 - 3 * scale - tw)
            spot = pymupdf.Rect(x - 1.5, box.y0, x + tw + 1.5, box.y0 + fs * 1.15)
            page.draw_rect(spot * page.derotation_matrix, color=None, fill=(1, 1, 1), fill_opacity=0.85, overlay=True)
            page.insert_text(pymupdf.Point(x, box.y0 + fs * 0.9) * page.derotation_matrix, tag, fontname="hebo",
                             fontsize=fs, color=RED, rotate=page.rotation, overlay=True)
            taken.setdefault(mark.page, []).append(spot)
    for mark, box in placed:   # G.5: ✗ at the mistake itself too, when the final answer (which has its own ✗) is elsewhere
        page = doc[mark.page - 1]
        shown, scale = page.rect, page_scale(page.rect)
        ends = [pymupdf.Rect(a.x0 / 1000 * shown.width, a.y0 / 1000 * shown.height, a.x1 / 1000 * shown.width,
                             a.y1 / 1000 * shown.height) for a in g.answers if a.page == mark.page and a.text == mark.part]
        if mark.deduct < 1 or any(box.intersects(e) for e in ends):
            continue
        d, ink = 15 * scale, _page_ink(doc, inks, mark.page)
        spots = [(box.x1 + 3 * scale, box.y0 + box.height / 2 - d / 2), (box.x1 - d, box.y1 + 3 * scale),
                 (box.x1 - d, box.y0 - d - 3 * scale), (box.x0 - d - 3 * scale, box.y0 + box.height / 2 - d / 2),
                 (box.x0, box.y1 + 3 * scale)]
        spots = [s for s in spots if 2 < s[0] < _own_width(shown) - d and 2 < s[1] < shown.height - d] or [(box.x0 + 2, box.y0 + 2)]

        def crowded(s: tuple[float, float]) -> float:
            q = pymupdf.Rect(s[0], s[1], s[0] + d, s[1] + d)
            dens = ink.density(q.x0 / shown.width * 1000, q.y0 / shown.height * 1000, q.x1 / shown.width * 1000,
                               q.y1 / shown.height * 1000) if ink is not None and ink.usable else 0.0
            return dens + (1.0 if any(q.intersects(t) for t in taken.get(mark.page, [])) else 0.0) + \
                (0.5 if any(q.intersects(b) for m2, b in placed if m2 is not mark and m2.page == mark.page) else 0.0)
        x, y = min(spots, key=crowded)
        taken.setdefault(mark.page, []).append(_badge(page, x, y, d, "cross", scale))
        getattr(_drawing, "signs", {}).setdefault(mark.page, []).append(taken[mark.page][-1])
    if choose:   # the trial drawing (_inline_plan): where on the work itself each note has clean paper
        _choose_inline(doc, placed, origin, taken, inks, hand, inline)
        return []
    on_page: dict[int, pymupdf.Rect] = {}   # the notes on the work itself that carry a number: id(mark) -> the text's place
    for mark, box in placed:   # the notes written on the work itself
        note, numbered = inline.get(origin[id(mark)]) or (None, False)
        if note is None or not mark.text:
            continue
        page = doc[mark.page - 1]
        shown, scale, used = page.rect, page_scale(page.rect), []
        if numbered:
            note = pymupdf.Rect(note.x0, note.y0, note.x1 - NUMBER_COLUMN * scale, note.y1)
        if _dark(page, inks.get(mark.page), note):   # red on a black page can't be read: the note gets white paper of its own
            page.draw_rect((note + (-3 * scale, -2 * scale, 2 * scale, 2 * scale)) * page.derotation_matrix, color=None, fill=(1, 1, 1),
                           fill_opacity=0.94, overlay=True)
        if not _write(page, note, _html(mark.text, NOTE_SIZE * scale * hand * INLINE_SIZE, "#d90000"), archive, backdrop=False, used=used):
            unplaced.append(f"עמוד {mark.page}: {mark.text}")
            continue
        note = used[-1] if used else note
        mark.note = [round(v, 1) for v in (note.x0 / shown.width * 1000, note.y0 / shown.height * 1000,
                                           note.x1 / shown.width * 1000, note.y1 / shown.height * 1000)]
        taken.setdefault(mark.page, []).append(note)
        if numbered:
            on_page[id(mark)] = note
        elif _gap(note, box) > INLINE_NEAR * scale:
            a, b = _link(note, box)
            m_ = page.derotation_matrix
            page.draw_line(a * m_, b * m_, color=RED, width=1.0 * scale, stroke_opacity=0.85, overlay=True)
            mark.link = "line"
    in_margin = [(m, b) for m, b in placed if m.text and origin[id(m)] not in inline]
    with_number = [(m, b) for m, b in placed if id(m) in on_page or any(m is o for o, _ in in_margin)]
    for n in sorted({m.page for m, _ in with_number}):
        page = doc[n - 1]
        shown = page.rect
        own, k = _own_width(shown), _big(shown)
        scale, r = page_scale(shown), NUMBER_R * page_scale(shown)
        ink = inks.get(n)
        size = (sizes or {}).get(n, NOTE_SIZE * scale)
        ordered = _reading_order([(m, b) for m, b in with_number if m.page == n])
        here = [(m, b) for m, b in ordered if id(m) not in on_page]
        x0, x1 = own + 10 * scale, shown.width - 2 * r - 8 * scale
        tall = [rtl.measure(m.text, x1 - x0 - NOTE_EDGE * k, size, lh=1.25, labels=True) + 6 * k for m, _ in here]
        gap = 8 * scale
        tops: list[float] = []
        for (_, b), h in zip(here, tall):   # beside its box, or under the note before it
            tops.append(max(b.y0, tops[-1] + tall[len(tops) - 1] + gap if tops else 6 * scale))
        foot = shown.height - 4 * scale
        for i in range(len(here) - 1, -1, -1):   # and up again from the page's foot when they ran past it
            tops[i] = min(tops[i], foot - tall[i])
            foot = tops[i] - gap
        place = {id(m): (max(top, 2), h) for (m, _), top, h in zip(here, tops, tall)}
        for i, (mark, box) in enumerate(ordered, 1):   # one row of numbers for the page, on the work and in its margin
            note = on_page.get(id(mark))
            if note is None:
                used: list = []
                top, h = place[id(mark)]
                rect = pymupdf.Rect(x0, top, x1, top + h)
                if not _write(page, rect, _html(mark.text, size, "#d90000"), archive, backdrop=False, used=used):
                    unplaced.append(f"עמוד {mark.page}: {mark.text}")
                    continue
                note = used[-1] if used else rect
                mark.note = [round(v, 1) for v in (note.x0 / shown.width * 1000, note.y0 / shown.height * 1000,
                                                   note.x1 / shown.width * 1000, note.y1 / shown.height * 1000)]
                at = pymupdf.Point(x1 + r + 3 * scale, note.y0 + r)
            else:
                at = pymupdf.Point(note.x1 + r + 3 * scale, note.y0 + r)
            # the box and its note carry the same number: by a corner of the box, on empty paper
            # first on the box's own edge, where it can't be read as the box beside it
            corners = [pymupdf.Point(x, y) for y in (box.y0, box.y1) for x in (box.x0, box.x1, box.x0 + box.width / 2)] + [
                       pymupdf.Point(box.x0 + r, box.y0 - r - 2), pymupdf.Point(box.x0 + box.width / 2, box.y0 - r - 2),
                       pymupdf.Point(box.x1 - r, box.y0 - r - 2),
                       pymupdf.Point(box.x0 - r - 2, box.y0 + r), pymupdf.Point(box.x0 - r - 2, box.y1 - r),
                       pymupdf.Point(box.x1 + r + 2, box.y0 + r), pymupdf.Point(box.x1 + r + 2, box.y1 - r),
                       pymupdf.Point(box.x0 + r, box.y1 + r + 2), pymupdf.Point(box.x0 + box.width / 2, box.y1 + r + 2),
                       pymupdf.Point(box.x1 - r, box.y1 + r + 2), pymupdf.Point(box.x0 + r + 1, box.y0 + r + 1)]
            corners = [c for c in corners if r < c.x < own - r and r < c.y < shown.height - r] or \
                [pymupdf.Point(box.x0 + r + 1, box.y0 + r + 1)]

            def busy(c: pymupdf.Point) -> float:
                q = pymupdf.Rect(c.x - r, c.y - r, c.x + r, c.y + r)
                d = ink.density(q.x0 / shown.width * 1000, q.y0 / shown.height * 1000, q.x1 / shown.width * 1000,
                                q.y1 / shown.height * 1000) if ink is not None and ink.usable else 0.0
                others = [b for m2, b in placed if m2 is not mark and m2.page == n and b != box and not b.contains(box)]
                near = min((_gap(q, b) for b in others), default=None)
                return (d + (1.0 if any(q.intersects(t) for t in taken.get(n, [])) else 0.0)
                        + (1.0 if any(q.intersects(b) for b in others) else 0.0)
                        + (0.5 if near is not None and near < _gap(q, box) + r else 0.0))
            free = [c for c in corners if busy(c) < 0.005]
            spot = _number(page, free[0] if free else min(corners, key=busy), i, r)
            spot2 = _number(page, at, i, r)
            taken.setdefault(n, []).extend([note, spot, spot2])
            mark.link = "number"
    g.marks = [m for m, _ in placed]
    return unplaced


def unread(g: "Graded", i: int) -> bool:
    """The rubric's K.2: the section could not be read. No ✓, no half ✓ and no ✗, and a person looks at it."""
    return any("K.2" in m or "אינו קריא" in m for m in (g.mistakes[i] if i < len(g.mistakes) else [])) or \
        "אינו קריא ברמה" in (g.comments[i] if i < len(g.comments) else "")


def known_form(g: "Graded") -> bool:
    """Not graded because of how it was handed in: one long page, or everything in tiny writing. The rubric decides it alone
    (R.5: 100), so no person has to look (the graders, 31.12.2026)."""
    why = g.not_graded or ""
    return "דף אחד ארוך" in why or why in (_options.NOT_GRADED_ONE_PAGE, _options.NOT_GRADED_TOO_SMALL)


def ask_person(g: "Graded", ctx: "Context") -> None:
    """The cases of this course that always go to a person, with what the grader asked itself: a recommendation of 0, a work
    whose scan or writing could not be read and still gets 100 (not known_form), and a section nobody could read (rubric 1.2,
    part ג)."""
    why = []
    said = recommendation(g)
    if said.startswith("המלצה: 0"):
        why.append("ההמלצה לציון היא 0. כדאי שאדם יאשר אותה.")
    elif g.not_graded and not known_form(g):
        why.append("העבודה לא נקראה ומקבלת המלצה 100. כדאי שאדם יבדוק אם אפשר לקרוא אותה.")
    elif not g.not_graded:
        bad = [q.label for i, q in enumerate(ctx.questions) if unread(g, i)]
        if bad:
            why.append(f"סעיף שלא ניתן לקרוא: {', '.join(bad)}.")
    new = [w for w in why if w not in g.review]
    if new:
        g.review = " ".join(filter(None, [g.review, *new]))
        g.review_kind = g.review_kind or "other"


PRAISE = "טוב מאוד"


PRAISE_STEP, PRAISE_WORDS = 30, 32   # points: how far a praised step, and the words themselves, stay from anything not right


def _praise(doc: pymupdf.Document, g: "Graded", taken: dict[int, list[pymupdf.Rect]], inks: dict[int, Ink | None], archive) -> list[int]:
    """"טוב מאוד" in green beside every step done right (Motke, 2026-12-29: with a ✓ only at the end it looks as if only the
    final answer was checked). Drawn last, on paper that is empty of writing, boxes, notes and signs, so it never pushes a
    correction away; a small green ✓ when there is no room for the words. Returns the pages where even that had no place."""
    none, seen = [], []
    signs = getattr(_drawing, "signs", {})
    for m in g.right_lines:
        if not 1 <= m.page <= len(doc):
            continue
        ink = _page_ink(doc, inks, m.page)
        refined = refine_box(ink, (m.x0, m.y0, m.x1, m.y1))
        if refined is None:
            continue
        page = doc[m.page - 1]
        shown, scale, edge = page.rect, page_scale(page.rect), _own_width(page.rect)
        box = pymupdf.Rect(refined[0] / 1000 * shown.width, refined[1] / 1000 * shown.height,
                           refined[2] / 1000 * shown.width, refined[3] / 1000 * shown.height)
        if any(p == m.page and min(b.y1, box.y1) - max(b.y0, box.y0) > 0.6 * min(b.height, box.height) and
               min(b.x1, box.x1) > max(b.x0, box.x0) for p, b in seen):
            continue   # one step, one praise
        wrong = [pymupdf.Rect(b.x0 / 1000 * shown.width, b.y0 / 1000 * shown.height, b.x1 / 1000 * shown.width,
                              b.y1 / 1000 * shown.height) for b in g.marks if b.page == m.page and
                 (b.text or "").startswith(("שגוי", "נובע"))]
        if any((box & b).get_area() > 0.4 * min(box.get_area(), b.get_area()) for b in wrong if box.intersects(b)):
            continue   # a line marked wrong is never praised as well (0177, 130ב)
        # "very good" beside a half ✓, an ✗ or a note says two opposite things (the team, 29.12, 0177): only where all is clean
        sore = list(signs.get(m.page, []))
        for b in g.marks:
            if b.page == m.page:
                sore += [pymupdf.Rect(x0 / 1000 * shown.width, y0 / 1000 * shown.height, x1 / 1000 * shown.width, y1 / 1000 * shown.height)
                         for x0, y0, x1, y1 in ((b.x0, b.y0, b.x1, b.y1), b.note or (b.x0, b.y0, b.x1, b.y1))]
        if any(box.intersects(b) or _gap(box, b) < PRAISE_STEP * scale for b in sore):
            continue
        seen.append((m.page, box))
        busy = taken.setdefault(m.page, [])
        red = [pymupdf.Rect(b.x0 / 1000 * shown.width, b.y0 / 1000 * shown.height, b.x1 / 1000 * shown.width,
                            b.y1 / 1000 * shown.height) for b in g.marks if b.page == m.page]

        def cost(r: pymupdf.Rect) -> float:
            if r.x0 < 4 or r.y0 < 4 or r.x1 > edge - 4 or r.y1 > shown.height - 4:
                return 99.0
            if any(r.intersects(b) or _gap(r, b) < PRAISE_WORDS * scale for b in sore):
                return 99.0
            if any(min(r.y1, b.y1) - max(r.y0, b.y0) > 0.4 * r.height for b in wrong):
                return 99.0   # beside a line marked wrong it reads as praise of that line (0177, 130ב)
            q = r + (-1.5 * scale, -1 * scale, 1.5 * scale, 1 * scale)
            dens = ink.density(q.x0 / shown.width * 1000, q.y0 / shown.height * 1000, q.x1 / shown.width * 1000,
                               q.y1 / shown.height * 1000) if ink is not None and ink.usable else 0.0
            if dens > 0.003 or any(q.intersects(b) for b in busy + red):
                return 99.0
            return _gap(r, box) / scale + 2.0 * _vgap(r, box) / scale
        drawn = False
        for size in (14 * scale, 12 * scale, 10 * scale):
            w, h = rtl.width(PRAISE, size, bold=True) + 2 * scale, size * 1.25
            cy = (box.y0 + box.y1 - h) / 2
            spots = [pymupdf.Rect(x, y, x + w, y + h)
                     for y in (cy, box.y0, box.y1 - h, box.y1 + 1.5 * scale, box.y0 - h - 1.5 * scale, box.y1 + h * 0.6)
                     for x in [box.x1 + 6 * scale + k * w * 0.35 for k in range(10)] +
                              [box.x0 - w - 6 * scale - k * w * 0.35 for k in range(10)] +
                              [box.x0 + k * w * 0.35 for k in range(int(box.width / (w * 0.35)) + 1)]]
            best = min(spots, key=cost)
            if cost(best) < 70:
                green = (0.45, 0.95, 0.5) if _dark(page, ink, best) else GREEN
                lay = rtl.layout(PRAISE, (w + 20 * scale) / size, True)
                rtl.write(page, pymupdf.Rect(best.x0 - 20 * scale, best.y0, best.x1, best.y1), lay, size,
                          "#%02x%02x%02x" % tuple(round(c * 255) for c in green), bold=True, lh=1.25)
                busy.append(best)
                drawn = True
                break
        if not drawn:
            d = 12 * scale
            spots = [pymupdf.Rect(x, y, x + d, y + d) for y in ((box.y0 + box.y1 - d) / 2, box.y1 + 1, box.y0 - d - 1)
                     for x in [box.x1 + 3 * scale + k * d * 0.5 for k in range(12)] + [box.x0 - d - 3 * scale - k * d * 0.5 for k in range(12)]]
            best = min(spots, key=cost)
            if cost(best) >= 99:
                none.append(m.page)
                continue
            _draw_check(page, best.x0, best.y0, d, GREEN, 2 * scale)
            busy.append(best)
    return none


def _badge(page: pymupdf.Page, x: float, y: float, d: float, kind: str, scale: float, score: str | None = None,
           w: float | None = None) -> pymupdf.Rect:
    """עיגול לבן עם מסגרת צבעונית: ✓ ירוק לניקוד מלא; עם score ("2/3"), אליפסה עם הניקוד של הסעיף, כתומה לחלקי
    ואדומה לאפס. (x, y) הפינה השמאלית-העליונה. מחזיר את המלבן שהוא תופס."""
    color = {"check": GREEN, "cross": RED, "half": ORANGE}[kind]
    w = w or d
    r = pymupdf.Rect(x, y, x + w, y + d)
    m = page.derotation_matrix
    page.draw_oval(r * m, color=color, fill=(1, 1, 1), fill_opacity=0.92, width=2 * scale, overlay=True)
    if score is not None:
        fs = d * 0.5
        tw = pymupdf.get_text_length(score, fontname="hebo", fontsize=fs)
        page.insert_text(pymupdf.Point(x + (w - tw) / 2, y + d / 2 + fs * 0.36) * m, score, fontname="hebo", fontsize=fs,
                         color=color, rotate=page.rotation, overlay=True)
        return r
    s, pad = d * 0.56, d * 0.22
    sw = 2.6 * scale
    if kind == "check":
        _draw_check(page, x + pad, y + pad, s, color, sw)
    elif kind == "cross":
        _draw_cross(page, x + pad, y + pad, s, color, sw)
    else:
        # calculus (Motke, 2026-12-29): half a ✓, one ✓ with a line across its long arm
        _draw_check(page, x + pad, y + pad, s, color, sw)
        page.draw_line(pymupdf.Point(x + d * 0.44, y + d * 0.30) * m, pymupdf.Point(x + d * 0.74, y + d * 0.64) * m,
                       color=color, width=sw, overlay=True)
    return r


def _ruled_between(ink: "Ink | None", r: pymupdf.Rect, box: pymupdf.Rect, page: pymupdf.Rect) -> bool:
    """Whether a long horizontal line of the student's own lies between r and box, one above the other."""
    if ink is None or not ink.usable:
        return False
    mid, y = (r.y0 + r.y1) / 2, 0.0
    lo, hi = (box.y1, mid) if mid > box.y1 else (mid, box.y0)
    if hi - lo < 2:
        return False
    x0 = max((box.x0 + box.x1) / 2 - 0.2 * page.width, 0)   # a line much longer than a fraction's or a frame's
    x1 = min(x0 + 0.4 * page.width, page.width)
    y, step = lo - 1, 1.5 * page_scale(page)
    cells = 16
    while y < hi:
        hits = 0
        for i in range(cells):
            a, b = x0 + (x1 - x0) * i / cells, x0 + (x1 - x0) * (i + 1) / cells
            hits += ink.count(a / page.width * 1000, y / page.height * 1000, b / page.width * 1000, (y + 2 * step) / page.height * 1000) \
                >= 0.6 * (ink._px(a / page.width * 1000, 0, b / page.width * 1000, 1)[2] - ink._px(a / page.width * 1000, 0, b / page.width * 1000, 1)[0])
        if hits >= cells - 2:
            return True
        y += step
    return False


def _place_checks(doc: pymupdf.Document, g: Graded, ctx: Context, lines: dict[int, list[pymupdf.Rect]] | None = None,
                  inks: dict[int, Ink | None] | None = None) -> dict[int, list[pymupdf.Rect]]:
    """ליד תחילת התשובה לכל שאלה (g.places, מ-Claude): ✓ ירוק לניקוד מלא, ✗ אדום לאפס, ✓✗ כתום לניקוד חלקי.
    כל סימן בתוך עיגול (_badge), ליד המלבן במקום הפנוי ביותר מכתב יד; שני סימנים לא נערמים זה על זה. שאלה בלי מקום (page 0) לא מסומנת. מחזיר לכל עמוד את המקומות שתפסו, כדי שההערות יעקפו אותם."""
    taken: dict[int, list[pymupdf.Rect]] = {}
    inks = inks if inks is not None else {}
    lines = lines or {}
    big = min(max(hand_scale(g), 1.0), 1.25)
    starts: dict[int, list[tuple[float, float, float, float]]] = {}  # every section's first line, per page
    for place, shown in zip(g.places, assigned(ctx)):
        if shown and place and 1 <= place.page <= len(doc):
            starts.setdefault(place.page, []).append((place.x0, place.y0, place.x1, place.y1))
    ends = g.answers if len(g.answers) == len(g.places) else g.places
    for q, p, place, shown in zip(ctx.questions, g.points, [e if e and e.page else s for e, s in zip(ends, g.places)],
                                  assigned(ctx)):
        if not shown or not place or not 1 <= place.page <= len(doc):
            continue
        if any(unread(g, i) for i, o in enumerate(ctx.questions) if o is q):   # K.2: no sign at all
            continue
        page = doc[place.page - 1]
        shown = page.rect
        scale = page_scale(shown)
        box = pymupdf.Rect(place.x0 / 1000 * shown.width, place.y0 / 1000 * shown.height,
                           place.x1 / 1000 * shown.width, place.y1 / 1000 * shown.height)
        kind = check_kind(p, q.points)
        d = 24 * scale * big  # ליד כתב גדול גם העיגול גדל קצת, עד פי 1.25
        # ניקוד מלא: ✓. חלקי או אפס: הניקוד של הסעיף, "2/3" (נדב, 2026-11-15: "VX זה כתיב מוזר"). בקורס של "רק
        # הערות, בלי ציון" אין נקודות על העבודה: ✓, ✗ או ✓✗ בלבד
        score = None if kind == "check" or ctx.feedback_only else f"{_pts(p)}/{_pts(q.points)}"
        w = d if score is None else \
            max(d * 1.5, pymupdf.get_text_length(score, fontname="hebo", fontsize=d * 0.5) + d * 0.7)
        gap = 5 * scale
        mine = taken.setdefault(place.page, [])
        ink = _page_ink(doc, inks, place.page)  # בלי מסכה: המקום הראשון שפנוי מסימנים אחרים
        cy = box.y0 + (box.height - d) / 2
        others = [pymupdf.Rect(a / 1000 * shown.width, b / 1000 * shown.height, c / 1000 * shown.width, e / 1000 * shown.height)
                  for a, b, c, e in starts.get(place.page, []) if (a, b, c, e) != (place.x0, place.y0, place.x1, place.y1)]
        # ליד מספר הסעיף: מימין, משמאל, מעל או מתחת, במקום שהכי פחות מכסה כתב יד (2026-11-12: מימין למלבן בלבד
        # העיגול ישב על "A=" שאחרי "(ב)")
        spots = [(box.x1 + gap, cy), (box.x0 - gap - w, cy), (box.x1 + gap, box.y0 - d - gap), (box.x0 - gap - w, box.y0 - d - gap),
                 (box.x1 - w, box.y0 - d - gap), (box.x1 + gap, box.y1 + gap), (box.x1 + gap + w, cy), (box.x0 - 2 * gap - 2 * w, cy)]
        # 2026-11-13 (הגשה 1, 7 מ-20 עבודות): כותרת בקצה העמוד והכתב מתחיל מיד אחריה, ושמונת המקומות שליד התווית כולם
        # על כתב. אז מחפשים גם לאורך השורה, שורה מעל ומתחת, ובשוליים בגובה התווית; קרוב עדיף, נקי חשוב יותר
        for dy in (cy, box.y0 - d - gap, box.y1 + gap, box.y0 - 2 * d - gap):
            for k in range(1, 6):
                spots += [(box.x1 + gap + k * w * 0.7, dy), (box.x0 - gap - w - k * w * 0.7, dy)]
        # on a page with a margin the badges stay on the work, where they were before it: the margin is the notes'
        # (hw5 0632, 2026-12-08: the badges took the margin and the notes went back over the writing)
        edge = _own_width(shown)
        spots += [(6 * scale, cy), (edge - w - 6 * scale, cy)]
        # calculus: a full line of an answer has no room at its ends; also all along above it and below it, up to two rows
        n = max(int(box.width / (w * 0.5)), 1)
        for dy in (box.y0 - d - gap, box.y1 + gap, box.y1 + 2 * gap + d * 0.6):
            spots += [(box.x0 + k * w * 0.5, dy) for k in range(-2, n + 2)]

        marked = [pymupdf.Rect(m.x0 / 1000 * shown.width, m.y0 / 1000 * shown.height, m.x1 / 1000 * shown.width,
                               m.y1 / 1000 * shown.height) for m in g.marks if m.page == place.page]

        def cost(xy, i):
            r = pymupdf.Rect(xy[0], xy[1], xy[0] + w, xy[1] + d)
            if r.x0 < 3 or r.y0 < 3 or r.x1 > edge - 3 or r.y1 > shown.height - 3:
                return 99.0
            clash = 9 if any(r.intersects(t) for t in mine) else 0
            clash += 4 if any(r.intersects(b) and not b.contains(r) for b in marked) else 0   # never on a box's line
            # קו בין תרגילים: העיגול לא בצד של התרגיל הקודם (מעל הקו שמעל מספר התרגיל נראה שייך לקודם, 2026-11-14,
            # עבודה 0338). על הקו עצמו מותר: כשהקו צמוד למספר אין מקום אחר, והחלופה הייתה עיגול על כתב היד
            cy_ = (r.y0 + r.y1) / 2
            for t in lines.get(place.page, []):
                ly = (t.y0 + t.y1) / 2
                if r.x1 > t.x0 and r.x0 < t.x1 and not r.y0 < ly < r.y1 and (cy_ - ly) * ((box.y0 + box.y1) / 2 - ly) < 0:
                    clash += 9
            p = r + (-2 * gap, -gap, 2 * gap, gap)  # עיגול שנוגע בכתב גם מכסה אותו
            dens = ink.density(p.x0 / shown.width * 1000, p.y0 / shown.height * 1000,
                               p.x1 / shown.width * 1000, p.y1 / shown.height * 1000) if ink is not None and ink.usable else 0
            far = abs(r.x0 + w / 2 - (box.x0 + box.x1) / 2) + abs(r.y0 + d / 2 - (box.y0 + box.y1) / 2)
            # nearer another section's first line than its own, or above its own line: read as the previous section's
            # mark (critics of 2026-11-28, 7 of 12 works: the ✓ of 12ב sat on 12א's last line)
            theirs = min((_gap(r, o) for o in others), default=None)
            clash += 1.5 if theirs is not None and theirs < 0.5 * _gap(r, box) else 0
            # across a line the student drew between two questions it reads as the other question's (calculus 7, 0049)
            clash += 6 if _ruled_between(ink, r, box, shown) else 0
            return 90 * dens + clash + 0.004 * far / scale + 0.03 * _vgap(r, box) / scale + 0.0002 * i   # 90, not 30: a ✓ never hides a letter
        best = min(enumerate(spots), key=lambda t: cost(t[1], t[0]))[1]
        x, y = best
        if cost(best, 0) >= 99:  # שום מקום לא בתוך העמוד: הכי קרוב שאפשר
            x, y = min(max(box.x1 + gap, 3), edge - w - 3), min(max(cy, 3), shown.height - d - 3)
        mine.append(_badge(page, x, y, d, kind, scale, score, w))
        if kind != "check":
            getattr(_drawing, "signs", {}).setdefault(place.page, []).append(mine[-1])
    return taken


FLAT_STEPS = ((1700, 75), (1500, 65), (1300, 60), (1150, 50), (1000, 45), (800, 40))   # (long side in pixels, JPEG quality)


MARKS_ROOM = 200_000   # what the marks, the notes and the summary page add to the file


def _lighter(pdf: bytes, shares: dict[int, float], room: int) -> bytes:
    """The work before anything is drawn on it, light enough for the limit: each page's writing becomes one JPEG, and the
    marks are then drawn over it as real text. Until 2026-12-29 the finished page, notes included, became the JPEG, and
    small letters (the exponent of 1^∞, 0013) came out blurred."""
    out_pdf = pdf
    for side, quality in FLAT_STEPS:
        if len(out_pdf) <= room:
            break
        with pymupdf.open(stream=pdf, filetype="pdf") as doc, pymupdf.open() as out:
            for i, page in enumerate(doc):
                full = page.rect
                own = pymupdf.Rect(0, 0, full.width * shares.get(i + 1, 1.0), full.height)
                zoom = min(side / max(own.width, own.height), 200 / 72)
                box = small_content(page, own)
                if box is not None:  # a narrow photo on a wide page (grade.small_content)
                    own, zoom = box, small_zoom(box, side)
                pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=own, alpha=False)
                new = out.new_page(width=full.width, height=full.height)
                new.insert_image(own, stream=pix.tobytes("jpeg", jpg_quality=quality), keep_proportion=False)
            out_pdf = out.tobytes(garbage=4, deflate=True)
    return out_pdf


MARGIN = 0.42  # the margin added on the right of a page with notes, of its width


MARGINS = ((0.42, 1.0), (0.5, 1.0), (0.5, 0.9), (0.6, 0.9), (0.7, 0.85), (0.85, 0.8), (1.0, 0.75))  # (margin, note size), the first the notes fit in


INLINE_SIZE = 0.9    # a note on the work itself, against a note's full size


INLINE_REACH = 48    # points of a letter page: no farther than this from its box, or it goes to the margin


INLINE_NEAR = 9      # up to this far no line is needed between a note and its box


INLINE_LINES = 6     # a longer note is too much text for the page: the margin


INLINE_PAGE = 13     # and so are more lines than this on one page (the longest notes go to the margin first)


def _choose_inline(doc, placed, origin, taken, inks, hand: float, out: dict[int, tuple[pymupdf.Rect, bool]]) -> None:
    """A note is written on the work itself when there is clean paper for it near its box (the team, 29.12), also where boxes
    stand close together: there it gets a number, which its box carries too (Noa, 30.12, 0045). A note with no clean paper near its box, or
    one that would make the page crowded with text, goes to the margin. Fills out: the mark's index -> (the note's rectangle in
    points of the page, with its number's column at the right when it has one; whether it has a number)."""
    for n in sorted({m.page for m, _ in placed if m.text}):
        shown, ink = doc[n - 1].rect, _page_ink(doc, inks, n)
        if ink is None or not ink.usable:
            continue
        s, k = page_scale(shown), _big(shown)
        size = NOTE_SIZE * s * hand * INLINE_SIZE
        line_h, pad = size * 1.25, 6 * s
        here = sorted(((m, b) for m, b in placed if m.page == n), key=lambda t: t[1].y0)
        boxes = [b for _, b in here]
        got: list[tuple[int, pymupdf.Rect, bool]] = []
        to_number: list[tuple[Mark, pymupdf.Rect]] = []   # they get a number
        together = _crowded(here, s)

        def clean(r: pymupdf.Rect) -> bool:
            q = r + (-pad, -pad, pad, pad)
            norm = (max(q.x0, 0) / shown.width * 1000, max(q.y0, 0) / shown.height * 1000,
                    min(q.x1, shown.width) / shown.width * 1000, min(q.y1, shown.height) / shown.height * 1000)
            return ink.density(*norm) < 0.0015 and ink.peak(*norm) < 0.006 and ink.pasted(*norm) < 0.02

        for mark, box in here:
            if not mark.text:
                continue
            if id(mark) in together:
                to_number.append((mark, box))
                continue
            busy = [b for b in boxes if b is not box] + list(taken.get(n, [])) + [r for _, r, _ in got]
            cands = []
            for want in (300, 230, 170, 130):
                full = min(want * s, shown.width * 0.6)
                lay = rtl.balance(mark.text, full - NOTE_EDGE * k, size, math=True, labels=True)
                w = max(lay.widths, default=0) * size + NOTE_EDGE * k + 4
                h = rtl.height(lay, size, 1.25) + 4 * k
                if h > INLINE_LINES * line_h:
                    continue
                y = box.y0 - h - INLINE_REACH * s
                while y <= box.y1 + INLINE_REACH * s:
                    x = box.x0 - w - INLINE_REACH * s
                    while x <= box.x1 + INLINE_REACH * s:
                        r = pymupdf.Rect(x, y, x + w, y + h)
                        far = _gap(r, box)
                        if x >= 5 * s and y >= 5 * s and r.x1 <= shown.width - 5 * s and r.y1 <= shown.height - 5 * s \
                                and 3 * s <= far <= INLINE_REACH * s:
                            beside = min(r.y1, box.y1) > max(r.y0, box.y0)   # on its box's own row it reads best
                            cands.append((far / s + (0 if beside else 6) + 0.05 * h / s, r))
                        x += 9 * s
                    y += 6 * s
            for _, r in sorted(cands, key=lambda c: c[0]):
                if any((r + (-pad, -pad, pad, pad)).intersects(t) for t in busy) or not clean(r):
                    continue
                if any(_gap(r, b) < _gap(r, box) + 6 * s for b in boxes if b is not box and not b.contains(box)):
                    continue   # as near to another box as to its own
                if _gap(r, box) > INLINE_NEAR * s:
                    a, b = _link(r, box)
                    if _line_ink(ink, a, b, shown) > 0.004 or any(_hits(a, b, t) for t in busy):
                        continue
                got.append((origin[id(mark)], r, False))
                break
            else:
                to_number.append((mark, box))
        column = NUMBER_COLUMN * s
        for mark, box in sorted(to_number, key=lambda t: -len(t[0].text)):   # the longest first: it has the fewest places
            busy = boxes + list(taken.get(n, [])) + [r for _, r, _ in got]
            best = None
            for want in (360, 300, 230, 170, 130):
                full = min(want * s, shown.width * 0.6)
                lay = rtl.balance(mark.text, full - NOTE_EDGE * k, size, math=True, labels=True)
                w = max(lay.widths, default=0) * size + NOTE_EDGE * k + 4 + column
                h = max(rtl.height(lay, size, 1.25) + 4 * k, 2 * NUMBER_R * s)
                if h > INLINE_LINES * line_h:
                    continue
                y = max(box.y0 - h - INLINE_REACH * s, 7 * s)
                while y <= min(box.y1 + INLINE_REACH * s, shown.height - 7 * s - h):
                    x = max(box.x0 - w - INLINE_REACH * s, 7 * s)
                    while x <= min(box.x1 + INLINE_REACH * s, shown.width - 7 * s - w):
                        r = pymupdf.Rect(x, y, x + w, y + h)
                        cost = _gap(r, box) + 2 * _vgap(r, box) + 0.05 * h
                        if _gap(r, box) <= INLINE_REACH * s and (best is None or cost < best[0]) and clean(r) and \
                                not any((r + (-pad, -pad, pad, pad)).intersects(t) for t in busy):
                            best = (cost, r)
                        x += 6 * s
                    y += 5 * s
            if best:
                got.append((origin[id(mark)], best[1], True))
        while got and sum(r.height for _, r, _ in got) > INLINE_PAGE * line_h:
            got.remove(max(got, key=lambda t: t[1].height))
        out.update({i: (r, numbered) for i, r, numbered in got})


def _inline_plan(pdf: bytes, g: Graded, ctx: Context, archive) -> dict[int, tuple[pymupdf.Rect, bool]]:
    """The notes that have clean paper on the work itself (_choose_inline), from a trial drawing on a copy."""
    out: dict[int, tuple[pymupdf.Rect, bool]] = {}
    trial = copy.deepcopy(g)
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        inks: dict[int, Ink | None] = {}
        _work_tool(doc, trial, inks)
        badges = _place_checks(doc, trial, ctx, {}, inks)
        _place_marks(doc, trial, archive, badges, {}, inks, tags=deduct_tags(trial, ctx), inline=out, choose=True)
    return out


def _margin_plan(pdf: bytes, g: Graded, inline: dict | None = None) -> dict[int, tuple[float, float]]:
    """Calculus: every note is written in a margin beside the work, never on the handwriting and never moved to the
    summary page. Per page with notes: the margin's share of the page's width and the notes' size, the first of
    MARGINS in which all of them fit one under the other."""
    plan: dict[int, tuple[float, float]] = {}
    hand = hand_scale(g)
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        notes = [m for i, m in enumerate(g.marks) if m.text and i not in (inline or {})]
        for n in sorted({m.page for m in notes if 1 <= m.page <= len(doc)}):
            shown = doc[n - 1].rect
            k, scale = _big(shown), page_scale(shown)
            texts = [m.text for m in notes if m.page == n]
            for share, small in MARGINS:
                size = NOTE_SIZE * scale * hand * small
                width = shown.width * share - _margin_edges(scale)
                tall = sum(rtl.measure(s, width - NOTE_EDGE * k, size, lh=1.25, labels=True) + 6 * k for s in texts)
                if tall + 10 * scale * (len(texts) + 1) <= shown.height:
                    break
            plan[n] = (share, size)
    return plan


def _margin_edges(scale: float) -> float:
    return 34 * scale   # the number's column at the right, and the space at the left


PAGE_WIDTH = 595.0   # A4, like the first page


def _same_look(a: pymupdf.Page, b: pymupdf.Page) -> bool:
    """Whether two pages show the same thing, whatever their size in points: by small blocks, since a photo drawn at two
    sizes never has quite the same pixels (0045, page 4), and a stroke that is gone changes its block a lot."""
    import numpy as np
    got = []
    for p in (a, b):
        pix = p.get_pixmap(matrix=pymupdf.Matrix(300 / p.rect.width, 300 / p.rect.width), colorspace=pymupdf.csGRAY, alpha=False)
        got.append(np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)[:, :pix.width].astype(int))
    if abs(got[0].shape[0] - got[1].shape[0]) > 2:
        return False
    h, w = min(x.shape[0] for x in got) // 8, min(x.shape[1] for x in got) // 8
    a, b = (x[:h * 8, :w * 8].reshape(h, 8, w, 8).mean(axis=(1, 3)) for x in got)
    return not h or not w or float(np.abs(a - b).max()) < 20


def _even_pages(pdf: bytes) -> bytes:
    """Every page of the work as wide as an A4 page (Noa, 2026-12-30, 0045: a photo's page is as many points wide as the
    photo has pixels, 2,030 beside a first page of 595, so the pages jumped in size). Only the size in points changes: the
    photo itself stays as it is. A page that would not look the same stays in its own size."""
    with pymupdf.open(stream=pdf, filetype="pdf") as src:
        if all(abs(p.rect.width - PAGE_WIDTH) < 6 for p in src):
            return pdf
        if any(True for p in src for _ in (p.annots() or ())) or src.is_form_pdf:
            src.bake()   # what the student wrote as annotations becomes part of the page, or show_pdf_page drops it
        with pymupdf.open() as out:
            for i, page in enumerate(src):
                k, turn = PAGE_WIDTH / page.rect.width, page.rotation
                if abs(page.rect.width - PAGE_WIDTH) >= 6:
                    new = out.new_page(width=PAGE_WIDTH, height=page.rect.height * k)
                    page.set_rotation(0)
                    new.show_pdf_page(new.rect, src, i, rotate=-turn)
                    page.set_rotation(turn)
                    if _same_look(page, new):
                        continue
                    out.delete_page(-1)
                out.insert_pdf(src, from_page=i, to_page=i)
            return out.tobytes(garbage=3, deflate=True)


def _with_margin(pdf: bytes, pages: dict[int, float]) -> tuple[bytes, dict[int, float]]:
    """The work with a white margin on the right of each of these pages (page -> its share of the width), the page
    itself unchanged at the left. Returns the new PDF and, per page, the share of the width the page itself takes."""
    shares: dict[int, float] = {}
    with pymupdf.open(stream=pdf, filetype="pdf") as src, pymupdf.open() as out:
        for i, page in enumerate(src):
            if i + 1 in pages:
                w, h, turn = page.rect.width, page.rect.height, page.rotation
                new = out.new_page(width=w * (1 + pages[i + 1]), height=h)
                page.set_rotation(0)
                new.show_pdf_page(pymupdf.Rect(0, 0, w, h), src, i, rotate=-turn)
                shares[i + 1] = 1 / (1 + pages[i + 1])
            else:
                out.insert_pdf(src, from_page=i, to_page=i)
        return out.tobytes(garbage=3, deflate=True), shares


def _mark_pdf(pdf: bytes, g: Graded, ctx: Context, max_bytes: int = MAX_BYTES) -> bytes:
    """מצייר את הסימונים באדום על העבודה, מוסיף עמוד סיכום בהתחלה, ושומר עד max_bytes אם אפשר.
    A page where a note could only cover the student's writing gets a white margin on its right first (the team,
    2026-12-08: "we are staff, and they take our notes very seriously"): the work itself is unchanged, the notes go
    beside it. g's boxes stay in thousandths of the page itself; g.margins says which pages got a margin."""
    archive = _archive()
    pdf = _even_pages(pdf)
    _drawing.dark = {}
    inline = _inline_plan(pdf, g, ctx, archive)
    _drawing.dark = {}
    plan = _margin_plan(pdf, g, inline)
    shares: dict[int, float] = {}
    if plan:
        pdf, shares = _with_margin(pdf, {n: share for n, (share, _) in plan.items()})
        _rescale(g.marks + g.places + g.answers + g.right_lines, shares)
    g.margins = shares
    inks: dict[int, Ink | None] = {}  # מסכת הדיו של כל עמוד, לפני שמשהו צויר עליו
    if len(pdf) > max_bytes - MARKS_ROOM:   # many files only need packing (0121: 3.3 MB, 1.0 packed), with nothing lost
        with pymupdf.open(stream=pdf, filetype="pdf") as doc:
            pdf = doc.tobytes(garbage=4, deflate=True)
    if len(pdf) > max_bytes - MARKS_ROOM:
        with pymupdf.open(stream=pdf, filetype="pdf") as doc:   # the writing is looked for in the student's own file
            for n in range(1, doc.page_count + 1):
                _page_ink(doc, inks, n)
        pdf = _lighter(pdf, shares, max_bytes - MARKS_ROOM)
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        _drawing.widths = {(round(doc[p - 1].rect.width, 1), round(doc[p - 1].rect.height, 1)): doc[p - 1].rect.width * k
                           for p, k in shares.items()}
        try:
            _drawing.signs = {}
            _work_tool(doc, g, inks)
            lines: dict = {}   # no line between exercises: the sign is at the final answer
            badges = _place_checks(doc, g, ctx, lines, inks)
            unplaced = _place_marks(doc, g, archive, badges, lines, inks, tags=deduct_tags(g, ctx),
                                    sizes={n: size for n, (_, size) in plan.items()}, inline=inline)
            _praise(doc, g, badges, inks, archive)
        finally:
            _rescale(g.marks + g.places + g.answers + g.right_lines, shares, back=True)
            _drawing.widths = {}
        summary_page(doc, g, ctx, archive, g.lost + unplaced)
        doc.subset_fonts()
        out = doc.tobytes(garbage=4, deflate=True)
        # סריקות גדולות: כל עמוד הופך לתמונה קטנה יותר עד שהקובץ נכנס בגודל
        for side, quality in ((1700, 75), (1300, 60), (1000, 45), (800, 40)):
            if len(out) <= max_bytes:
                break
            out = _flatten(doc, side, quality)
    return out


def _drawable_answer(data: dict) -> dict:
    for q in data.get("questions") or []:
        if isinstance(q, dict) and isinstance(q.get("comment"), str):
            q["comment"] = drawable(q["comment"])
    for a in data.get("annotations") or []:
        if isinstance(a, dict) and isinstance(a.get("text"), str):
            a["text"] = drawable(a["text"])
    if isinstance(data.get("feedback"), str):
        data["feedback"] = drawable(data["feedback"])
    return data


def in_thousandths(raw: str, images: list[PageImage]) -> str:
    """The answer with every box in thousandths of its page image. Calculus 7, 0091 (29.12): Claude gave one work's
    boxes in the image's pixels (x up to 1180, y up to 1550 on a 1213x1568 image), so the ✓ of five sections and three
    notes of the lower half fell off the page and others sat a third too low. A number well above 1000
    says the whole answer is in pixels; a little above it is a box that runs over the edge of the page (0177: x up to 1040,
    taken for pixels, and every box went up by a third)."""
    try:
        data = json.loads(raw)
    except ValueError:
        return raw
    boxes = [b for b in (data.get("annotations") or []) + (data.get("questions") or []) if isinstance(b, dict)]
    boxes += [q["answer"] for q in data.get("questions") or [] if isinstance(q, dict) and isinstance(q.get("answer"), dict)]
    boxes += [b for b in data.get("right_lines") or [] if isinstance(b, dict)]
    keys = ("x0", "y0", "x1", "y1")
    if not any(isinstance(b.get(k), (int, float)) and b[k] > 1100 for b in boxes for k in keys):
        return raw
    size = {i.page: (i.width, i.height) for i in images}
    for b in boxes:
        w, h = size.get(b.get("page"), (0, 0))
        if w and h:
            for k, side in zip(keys, (w, h, w, h)):
                if isinstance(b.get(k), (int, float)):
                    b[k] = round(min(b[k] / side * 1000, 1000.0), 1)
    return json.dumps(data, ensure_ascii=False, indent=1)


def read_answers(ctx: Context, got: list[dict], pages: int) -> list[Mark]:
    """Where the final answer of each question is, by its order; page 0 when there is none."""
    from .grade import _box
    out = []
    for q, answer in zip(ctx.questions, got):
        a = answer.get("answer") if isinstance(answer.get("answer"), dict) else {}
        m = _box(a, pages, q.label) or Mark(0, 0, 0, 0, 0, q.label)
        m.anchor = " ".join(str(a.get("text") or "").split())
        out.append(m)
    return out


def findings(g: Graded, failed: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """What the release checklist found that is a fault here too. The notes are in a margin or on clean paper, so what counts
    is only whether two of them touch; an exponent or a limit's "x→π" is small by its nature; and a note that says "כדאי" is
    a row of this rubric, never dropped."""
    failed = {k: v for k, v in failed.items() if k not in ("notes_place", "notes_size", "needed")}
    notes = [(m.page, pymupdf.Rect(m.note)) for m in g.marks if m.text and getattr(m, "note", None)]
    hit = [f"עמ' {p}: שתי הערות זו על זו" for i, (p, a) in enumerate(notes) for q, b in notes[i + 1:] if p == q and a.intersects(b)]
    if hit:
        failed["notes_place"] = [{"what": h, "severity": 3} for h in hit]
    return failed


# ---------- the first page ----------
COMMENTS_LINE = "ההערות המלאות והסימונים כתובים על העבודה עצמה, בעמודים הבאים."


_MARK = {"check": ("full", OK, OK_SOFT), "cross": ("zero", BAD, BAD_SOFT), "half": ("half", WARN, WARN_SOFT)}


HALF_LINE = "חצי ✓ כתום: הדרך נכונה, אבל חסר משהו או שהתשובה הסופית נכתבה לא נכון. הפירוט כתוב ליד הסעיף ועל העבודה."


def _status_table(page: pymupdf.Page, rect: pymupdf.Rect, y: float, rows: list[dict], s: float, draw: bool) -> float:
    """The sections of the sheet, one line each: the section, its ✓ or ✗ (or "חסר" / "לא הוגש"), and what to look at."""
    size, pad = 10 * s, 2.6 * s
    lw, mw = 46 * s, 50 * s
    top = y
    x_text = rect.x1 - lw - mw - 8 * s
    for r in rows:
        h_text = _lines(page, rect.x0 + 4 * s, x_text, y + pad, r["text"], size, INK, False, False)
        h = max(h_text, size * LH) + 2 * pad
        if draw:
            page.draw_rect(pymupdf.Rect(rect.x1 - lw - mw, y, rect.x1, y + h - 1.2 * s), color=None, fill=_rgb(r["soft"]))
            page.draw_line((rect.x0, y + h - 0.6), (rect.x1 - lw - mw, y + h - 0.6), color=_rgb(RULE), width=0.6)
            mid = y + (h - size * LH) / 2
            _lines(page, rect.x1 - lw, rect.x1 - 7 * s, mid, r["label"], size, INK, True, True)
            if r["icon"]:
                x, top_, side = rect.x1 - lw - mw / 2 - 5 * s, y + h / 2 - 5.6 * s, 10 * s
                _icon(page, x, top_, side, "zero" if r["icon"] == "zero" else "full", r["color"])
                if r["icon"] == "half":   # half a ✓: a line across its long arm
                    page.draw_line((x + side * .42, top_ + side * .16), (x + side * .98, top_ + side * .78), color=_rgb(r["color"]), width=1.6 * s)
            else:
                _lines(page, rect.x1 - lw - mw, rect.x1 - lw, mid + 0.6 * s, r["word"], 9 * s, r["color"], True, True, align="center")
            _lines(page, rect.x0 + 4 * s, x_text, y + (h - h_text) / 2, r["text"], size, INK if r["loud"] else INK3, False, True)
        y += h
    return y - top


def _first_page(doc: pymupdf.Document, g: Graded, ctx: Context, archive, extra: list[str] | None) -> None:
    """The first page of a calculus work (the rubric, part ג): the 13 sections with ✓ or ✗ and one line on each, a short
    feedback, and one line with the recommendation for Moodle. No points, no "-N"."""
    page = doc.new_page(0, width=W, height=H)
    pen = _Pen(page, archive)
    rows = []
    for i, (q, label, p, done, said) in enumerate(zip(ctx.questions, shown_labels(ctx.questions), g.points, g.submitted, g.comments)):
        kind = check_kind(p, q.points)
        icon, color, soft = _MARK[kind]
        noted = any(m.text and " ".join(m.part.split()) == " ".join(q.label.split()) for m in g.marks)
        text = "" if kind == "check" and (not noted and not said or said.strip(" .") == "נכון") else said
        if not done:
            icon, color, soft, text = "", NEUTRAL, NEUTRAL_SOFT, "הסעיף לא נמצא בהגשה."
        elif unread(g, i):
            icon, color, soft = "", NEUTRAL, NEUTRAL_SOFT
        rows.append({"label": label, "icon": icon, "color": color, "soft": soft,
                     "word": "לא קריא" if done else "לא הוגש", "text": text or "נכון.", "loud": bool(text)})
    head = pymupdf.Rect(M, M, W - M, M + 80)
    page.draw_rect(head, color=_rgb(RULE), fill=_rgb(SHEET2), width=0.8, radius=0.12)
    page.draw_rect(pymupdf.Rect(head.x1 - 5, head.y0 + 14, head.x1 - 1.5, head.y1 - 14), color=None, fill=_rgb(NOTE), radius=0.5)
    _stack(page, pymupdf.Rect(head.x0 + 18, head.y0 + 11, head.x1 - 18, head.y1 - 6), [
        {"text": ctx.course, "size": 9.5, "color": INK3},
        {"text": ctx.title, "size": 16, "color": INK, "bold": True, "mt": 2},
        {"text": "העבודה לא נבדקה." if g.not_graded else COMMENTS_LINE, "size": 10, "color": INK2, "mt": 5}], lh=1.3)
    top = _notice(page, pen, head.y1, g, reason_only(g.not_graded))
    foot = pymupdf.Rect(M, H - M - 30, W - M, H - M)
    page.draw_rect(foot, color=_rgb(RULE), fill=_rgb(SHEET2), width=0.8, radius=0.2)
    pen.para(pymupdf.Rect(foot.x0 + 14, foot.y0 + 8, foot.x1 - 14, foot.y1), "ציון במודל. " + recommendation(g), 10.5, INK, bold=True)
    if g.not_graded:
        return
    blocks: list[tuple] = [("draw", lambda page, rect, y, s, draw: _status_table(page, rect, y, rows, s, draw))]
    if any(r["icon"] == "half" for r in rows):
        blocks.append(("p", HALF_LINE, 2))
    if g.feedback:
        blocks += [("title", "משוב", INK, 12, 4)] + feedback_blocks(g.feedback)
    if extra:
        blocks.append(("title", "הערות נוספות", INK, 12, 3))
        blocks += [("p", t, 3) for t in extra]
    _body(page, pymupdf.Rect(M, top + 14, W - M, foot.y0 - 12), blocks)


def summary_page(doc: pymupdf.Document, g: Graded, ctx: Context, archive, extra: list[str] | None = None) -> None:
    with rtl.facts_apart():
        _first_page(doc, g, ctx, archive, extra)


def mark_pdf(pdf: bytes, g: Graded, ctx: Context, max_bytes: int = MAX_BYTES) -> bytes:
    """grade.mark_pdf for these assignments: the same work in, the same kind of PDF out."""
    with rtl.facts_apart():
        return _mark_pdf(pdf, g, ctx, max_bytes)
