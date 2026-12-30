"""עמוד הסיכום של עבודה בדוקה, בכיוון "תעודה": למעלה הציון בטבעת, שם המטלה ומשפט אחד; באמצע מפה של
השאלות (כל סעיף משבצת: ירוק ✓ ניקוד מלא; כתום או אדום, כמה ירד והניקוד, "-1  2/3"); למטה רק מה שירד, עם ההערה.
תחליף ל-grade._summary_page: אותה חתימה. הצורות מצוירות ב-PyMuPDF, והטקסט העברי ב-grading/rtl.py: כל שורה
מסודרת כאן וכל קטע (עברית / ביטוי מתמטי) נכתב במקומו. עד 2026-11-14 הטקסט נכתב ב-insert_htmlbox, וה-bidi של MuPDF
(שמתעלם מכל סימן כיוון) הפך "-4" ל-"4-" ו-"1+8=-7" ל-"7-=1+8"."""
from __future__ import annotations

import re

import pymupdf

from moodle import grades

from . import rtl
from .grade import (Context, Graded, _FONT, _pts, assigned, part_name, shown_labels)

# ---------- הפלטה של "בודק חכם" (website/styles.css) ----------
def _rgb(h: str) -> tuple[float, float, float]:
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


INK, INK2, INK3 = "#162040", "#4F5A79", "#7F8AA8"
RULE, SHEET2 = "#D7DFEF", "#F5F7FC"
OK, OK_SOFT = "#157A57", "#DFF3EA"
WARN, WARN_SOFT = "#B46A00", "#FBEFD9"
BAD, BAD_SOFT = "#C8102E", "#FCE8EB"
NOTE, NOTE_SOFT = "#2340A8", "#E3E9FA"
NEUTRAL, NEUTRAL_SOFT = "#7F8AA8", "#EEF2F9"

W, H = 595.0, 842.0          # A4: עמוד הסיכום תמיד באותו גודל, גם כשהסריקה בגודל אחר
M = 38.0                     # שוליים

# גופן מודגש מאותה תיקייה של הגופן העברי (ה-archive של grade), לכותרות ולמספרים
_BOLD_NAMES = ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "NotoSansHebrew-Bold.ttf", "FreeSansBold.ttf"]
_BOLD = next((_FONT.parent / n for n in _BOLD_NAMES if _FONT and (_FONT.parent / n).is_file()), None)

_SECTION = re.compile(r"^(.*\d)\s*([א-ת])$")   # "קבוצות 11ב" -> "קבוצות 11", "ב"


def _kind(p: float, full: float) -> str:
    if full <= 0:
        return "none"
    return "full" if p >= full else "zero" if p <= 0 else "part"


_COLORS = {"full": (OK, OK_SOFT), "part": (WARN, WARN_SOFT), "zero": (BAD, BAD_SOFT), "none": (NEUTRAL, NEUTRAL_SOFT)}


def _band(frac: float) -> tuple[str, str]:
    """הצבע של הטבעת והמשפט שליד הציון."""
    if frac >= 1:
        return OK, "כל הכבוד!"
    if frac >= 0.85:
        return OK, "כמעט מושלם"
    if frac >= 0.6:
        return WARN, "יש מה לתקן"
    return BAD, "יש מה לתקן"


class _Pen:
    """טקסט קצר בלי עברית רב-אותית (מספרים, אות סעיף אחת): insert_text, מהיר ומדויק. כל השאר: para (rtl)."""

    def __init__(self, page: pymupdf.Page, archive):
        self.page, self.archive = page, archive
        self.fonts = {}
        for name, path in (("hb", _BOLD), ("hr", _FONT)):
            if path:
                page.insert_font(fontname=name, fontfile=str(path))
                self.fonts[name] = pymupdf.Font(fontfile=str(path))
        if not self.fonts:
            self.fonts["helv"] = pymupdf.Font("helv")

    def _font(self, bold: bool) -> str:
        want = "hb" if bold else "hr"
        return want if want in self.fonts else next(iter(self.fonts))

    def width(self, text: str, size: float, bold: bool = False) -> float:
        return self.fonts[self._font(bold)].text_length(text, fontsize=size)

    def text(self, x: float, y: float, text: str, size: float, color: str, bold: bool = False, align: str = "left") -> None:
        """y = קו הבסיס. align: left / center / right ביחס ל-x."""
        w = self.width(text, size, bold)
        x0 = x - w if align == "right" else x - w / 2 if align == "center" else x
        self.page.insert_text((x0, y), text, fontsize=size, fontname=self._font(bold), color=_rgb(color))

    def para(self, rect: pymupdf.Rect, text: str, size: float, color: str, bold: bool = False, align: str = "right",
             lh: float = 1.25, shrink: bool = True) -> float:
        """עברית (עם ביטויים מתמטיים) במלבן, מלמעלה, מימין לשמאל. מוקטן עד שנכנס. מחזיר את הגובה שנכתב."""
        return rtl.draw(self.page, rect, text, size, color, bold=bold, align=align, lh=lh, shrink=shrink,
                        min_size=2.0) or 0.0


def _stack(page: pymupdf.Page, rect: pymupdf.Rect, items: list[dict], lh: float) -> None:
    """פסקאות זו מתחת לזו במלבן (text, size, color, bold, mt = רווח מעל). הכול מוקטן יחד עד שנכנס (כמו scale_low=0)."""
    items = [it for it in items if str(it["text"]).strip()]

    def height(s: float) -> float:
        return sum(it.get("mt", 0) * s + rtl.measure(it["text"], rect.width, it["size"] * s, it.get("bold", False), lh)
                   for it in items)
    s = 1.0
    while s > 0.3 and height(s) > rect.height:
        s *= 0.95
    y = rect.y0
    for it in items:
        y += it.get("mt", 0) * s
        size = it["size"] * s
        lay = rtl.layout(it["text"], rect.width / size, it.get("bold", False))
        rtl.write(page, pymupdf.Rect(rect.x0, y, rect.x1, y + 1), lay, size, it["color"], bold=it.get("bold", False), lh=lh)
        y += rtl.height(lay, size, lh)


def _lost(it: dict) -> str:
    """"-2": כמה נקודות ירדו בסעיף שלא קיבל ניקוד מלא; ריק לסעיף מלא או לסעיף שלא נשאל."""
    if it["kind"] not in ("part", "zero"):
        return ""
    return f"-{_pts(it['full'] - it['p'])}"


def _icon(page: pymupdf.Page, x: float, y: float, s: float, kind: str, color: str) -> None:
    """✓ או ✗ בריבוע s שהפינה השמאלית-העליונה שלו ב-(x, y)."""
    sh = page.new_shape()
    if kind == "full":
        sh.draw_polyline([(x + s * .08, y + s * .55), (x + s * .4, y + s * .88), (x + s * .95, y + s * .12)])
    else:
        sh.draw_line((x + s * .15, y + s * .15), (x + s * .85, y + s * .85))
        sh.draw_line((x + s * .85, y + s * .15), (x + s * .15, y + s * .85))
    sh.finish(color=_rgb(color), width=max(1.4, s * .17), lineCap=1, lineJoin=1, closePath=False)
    sh.commit()


def _ring(page: pymupdf.Page, pen: _Pen, cx: float, cy: float, r: float, g: Graded, ctx: Context, color: str) -> None:
    frac = max(0.0, min(1.0, g.grade / ctx.max_grade)) if ctx.max_grade else 0
    sh = page.new_shape()
    sh.draw_circle((cx, cy), r)
    sh.finish(color=_rgb("#E6EBF5"), width=r * .2, fill=(1, 1, 1))
    if frac >= 1:
        sh.draw_circle((cx, cy), r)
        sh.finish(color=_rgb(color), width=r * .2)
    elif frac > 0:   # מלמעלה, עם כיוון השעון (beta שלילי = עם כיוון השעון בעמוד)
        sh.draw_sector((cx, cy), (cx, cy - r), -360 * frac, fullSector=False)
        sh.finish(color=_rgb(color), width=r * .2, lineCap=1, closePath=False)
    sh.commit()
    num = _pts(g.grade)
    size = r * (0.78 if len(num) <= 2 else 0.62)
    pen.text(cx, cy + size * .3, num, size, INK, bold=True, align="center")
    pen.para(pymupdf.Rect(cx - r, cy + size * .42, cx + r, cy + size * .42 + 14), f"מתוך {_pts(ctx.max_grade)}",
             8.5, INK3, align="center")


def _groups(ctx: Context, g: Graded) -> list[dict]:
    """השאלות לפי קבוצה: "קבוצות 11א".."קבוצות 11ה" -> קבוצה "קבוצות 11" עם הסעיפים א..ה."""
    out: list[dict] = []
    rows = zip(ctx.questions, shown_labels(ctx.questions), g.points, g.comments, assigned(ctx))
    for i, (q, label, p, c, shown) in enumerate(rows):
        if not shown:
            continue
        m = _SECTION.match(label)
        name, sec = (m.group(1), m.group(2)) if m else (label, "")
        item = {"i": i, "label": label, "sec": sec, "p": float(p), "full": float(q.points), "comment": c or "",
                "kind": _kind(float(p), float(q.points))}
        if out and out[-1]["name"] == name and sec:
            out[-1]["items"].append(item)
        else:
            out.append({"name": name, "items": [item]})
    return out


def _grid(page: pymupdf.Page, pen: _Pen, groups: list[dict], top: float, budget: float) -> float:
    """המפה: שורה לכל שאלה (שם וסיכום מימין, משבצת לכל סעיף משמאלו). כשאין סעיפים בכלל: שורה אחת של
    משבצות, אחת לכל שאלה. מחזיר את ה-y שבו המפה נגמרת."""
    flat = all(len(gr["items"]) == 1 and not gr["items"][0]["sec"] for gr in groups)
    gap = 6.0
    inner = W - 2 * M
    if flat:   # "שאלה 11", "שאלה 13"...: כרטיס לכל שאלה, בשורה אחת לרוחב העמוד (או כמה)
        items = [gr["items"][0] for gr in groups]
        for it in items:
            it["sec"] = it["label"]
        n = len(items)
        cw = max(92.0, min(118.0, (inner - (n - 1) * gap) / n))
        per = max(1, int((inner + gap) / (cw + gap) + 1e-6))
        k = (n + per - 1) // per
        ch, row_pad = 50.0, 8.0
        while ch > 40 and k * (ch + gap) - gap + 2 * row_pad > budget:
            ch -= 1
        if k * (ch + gap) - gap + 2 * row_pad <= budget:
            for j, it in enumerate(items):
                col, line = j % per, j // per
                x1 = W - M - col * (cw + gap)
                y0 = top + row_pad + line * (ch + gap)
                _tile(page, pen, pymupdf.Rect(x1 - cw, y0, x1, y0 + ch), it)
            y = top + k * (ch + gap) - gap + 2 * row_pad
            page.draw_line((M, y), (W - M, y), color=_rgb(RULE), width=0.6)
            return y
        groups = [{"name": "", "items": items}]   # הרבה שאלות: משבצות בשורה אחת, קטנות יותר

    label_w = 96.0
    longest = max(len(it["sec"]) for gr in groups for it in gr["items"])
    most = max(len(gr["items"]) for gr in groups)
    if longest <= 4:   # רוחב משבצת: 70, וצר יותר (עד 56) כדי שכל הסעיפים של שאלה ייכנסו בשורה אחת
        cw = max(56.0, min(70.0, (inner - label_w - 8 - (most - 1) * gap) / most))
    else:
        cw = 112.0
    lines = []
    for gr in groups:
        avail = inner - (label_w + 8 if gr["name"] else 0)
        per = max(1, int((avail + gap) / (cw + gap) + 1e-6))
        n = len(gr["items"])
        lines.append((n + per - 1) // per)
    # גובה משבצת: 26, וקטן יותר כשיש הרבה שורות (עד 20)
    ch = 26.0 if longest <= 4 else 30.0
    row_pad = 7.0
    while ch > 20 and sum(k * (ch + gap) - gap + 2 * row_pad for k in lines) > budget:
        ch -= 1
        row_pad = max(4.0, row_pad - 0.5)
    y = top
    for gr, k in zip(groups, lines):
        row_h = k * (ch + gap) - gap + 2 * row_pad
        x_right = W - M
        if gr["name"]:
            got = sum(it["p"] for it in gr["items"])
            full = sum(it["full"] for it in gr["items"])
            single = len(gr["items"]) == 1
            box = pymupdf.Rect(x_right - label_w, y + row_pad - 1, x_right, y + row_h)
            h = pen.para(box, gr["name"], 11, INK, bold=True)
            if not single:
                pen.para(pymupdf.Rect(box.x0, box.y0 + h, box.x1, box.y1 + 4), f"{_pts(got)} מתוך {_pts(full)}",
                         8.5, INK3)
            x_right -= label_w + 8
        per = max(1, int((x_right - M + gap) / (cw + gap) + 1e-6))
        for j, it in enumerate(gr["items"]):
            col, line = j % per, j // per
            x1 = x_right - col * (cw + gap)
            r = pymupdf.Rect(x1 - cw, y + row_pad + line * (ch + gap), x1, y + row_pad + line * (ch + gap) + ch)
            _cell(page, pen, r, it)
        y += row_h
        page.draw_line((M, y), (W - M, y), color=_rgb(RULE), width=0.6)
    return y


def _tile(page: pymupdf.Page, pen: _Pen, r: pymupdf.Rect, it: dict) -> None:
    """כרטיס של שאלה בלי סעיפים: למעלה שם השאלה ו-✓/✗, למטה הניקוד בגדול."""
    color, soft = _COLORS[it["kind"]]
    page.draw_rect(r, color=_rgb(color), fill=_rgb(soft), width=0.7, radius=0.16, stroke_opacity=0.4)
    page.draw_rect(pymupdf.Rect(r.x1 - 3.2, r.y0 + 6, r.x1 - 1.3, r.y1 - 6), color=None, fill=_rgb(color), radius=0.5)
    pad = 8.0
    s = 12.0
    lost = _lost(it)
    if it["kind"] == "full":
        _icon(page, r.x0 + pad, r.y0 + pad - 1, s, "full", color)
    elif lost:  # כמה ירד, לא ✗ (נדב, 2026-11-15: "VX זה כתיב מוזר")
        pen.text(r.x0 + pad, r.y0 + pad + s * .8, lost, s * .95, color, bold=True)
        s = pen.width(lost, s * .95, bold=True)
    pen.para(pymupdf.Rect(r.x0 + pad + s + 4, r.y0 + pad - 2.5, r.x1 - pad - 2, r.y0 + pad + 14), it["sec"],
             10.5, INK, bold=True)
    got, full = _pts(it["p"]), _pts(it["full"])
    size = min(16.0, r.height * .32)
    w_got = pen.width(got, size, bold=True)
    w_full = pen.width(f"/{full}", size * .7)
    x0 = (r.x0 + r.x1) / 2 - (w_got + w_full) / 2
    base = r.y1 - pad
    pen.text(x0, base, got, size, color, bold=True)
    pen.text(x0 + w_got, base, f"/{full}", size * .7, INK2)


CELL_GAP = 5.0  # בין "-3" לבין "0/3" במשבצת: ברווח של 2 הם נקראו כמספר אחד


def _cell(page: pymupdf.Page, pen: _Pen, r: pymupdf.Rect, it: dict) -> None:
    """משבצת בשורה אחת, מימין לשמאל: אות הסעיף, הניקוד, ✓/✗."""
    color, soft = _COLORS[it["kind"]]
    page.draw_rect(r, color=_rgb(color), fill=_rgb(soft), width=0.7, radius=0.22, stroke_opacity=0.4)
    page.draw_rect(pymupdf.Rect(r.x1 - 3, r.y0 + 4, r.x1 - 1.2, r.y1 - 4), color=None, fill=_rgb(color), radius=0.5)
    pad = 6.5
    size = min(11.0, r.height * .42)
    base = (r.y0 + r.y1) / 2 + size * .36
    s = size * .95
    lost = _lost(it)
    if it["kind"] == "full":
        _icon(page, r.x0 + pad, (r.y0 + r.y1) / 2 - s / 2, s, "full", color)
    elif lost:  # כמה ירד בסעיף, לא ✗ (נדב, 2026-11-15: "VX זה כתיב מוזר"); נכתב למטה, אחרי שיודעים שיש לו מקום
        s = pen.width(lost, size * .9, bold=True)
    sec = it["sec"]
    sec_w = 0.0
    if sec and (len(sec) == 1 or not re.search(r"[֐-׿]", sec)):
        pen.text(r.x1 - pad - 1.5, base, sec, size, INK, bold=True, align="right")
        sec_w = pen.width(sec, size, bold=True)
    elif sec:   # שם שלם (שאלות בלי מספר קצר)
        sec_w = r.width * .5
        pen.para(pymupdf.Rect(r.x1 - pad - sec_w, r.y0 + 2, r.x1 - pad, r.y1 - 2), sec, 8.5, INK, bold=True, lh=1.15)
    got, full = _pts(it["p"]), _pts(it["full"])
    w_got = pen.width(got, size, bold=True)
    w_full = pen.width(f"/{full}", size * .8)
    # הניקוד באמצע הרווח שבין הסימן לאות
    lost_size = size * .9
    left, right = r.x0 + pad + s + CELL_GAP, r.x1 - pad - 1.5 - sec_w - 3
    if w_got + w_full > right - left:   # "0.5/3": קטן יותר, כדי שלא יעלה על האות
        k = max(0.6, (right - left) / (w_got + w_full))
        if lost and (w_got + w_full) * k > right - left + 0.5:
            # גם מוקטן אין מקום לשניהם: "-3" נגע ב-"0/3" ונקרא "-30/3" (הגשה 4, 0001). הניקוד לבד, בצבע שלו
            lost, left = "", r.x0 + pad
            k = min(1.0, max(0.6, (right - left) / (w_got + w_full)))
        size, w_got, w_full = size * k, w_got * k, w_full * k
    if lost and it["kind"] != "full":
        pen.text(r.x0 + pad, base, lost, lost_size, color, bold=True)
    x0 = (left + right) / 2 - (w_got + w_full) / 2
    pen.text(x0, base, got, size, color, bold=True)
    pen.text(x0 + w_got, base, f"/{full}", size * .8, INK2)


def course_text(g: Graded, ctx: Context) -> str:
    """The line under the grade that says what goes into the course grade and why."""
    got, course = _pts(g.grade), _pts(g.course)
    exam = f"הציון בעיגול ({got}) הוא לפי המחוון, כדי שתראו איך הייתם נבדקים במבחן."
    if not ctx.options.get("exam_word", True):  # הצוות הפדגוגי, 30.11.2026: בלי המילה "מבחן"
        exam = f"הציון בעיגול ({got}) הוא לפי המחוון. לא נרשם במודל."
    if g.course_why:
        return f"{exam} בציון הקורס נספר 0: {g.course_why}."
    labels = [q.label for q in ctx.questions]
    done = list(g.submitted) + [False] * (len(labels) - len(g.submitted))
    if str((ctx.policy or {}).get("per_question") or "") == "any":  # by questions handed in (LA1 on, 2026-11-27)
        groups: dict[str, bool] = {}
        for label, d in zip(labels, done):
            q_ = grades.question_of(label)
            groups[q_] = groups.get(q_, False) or bool(d)
        gone = [q_ for q_, d in groups.items() if not d]
        tail = f" (לא הוגשו: {', '.join(gone)})" if gone else ""
        return (f"{exam} בציון הקורס נספר {course}: לפי השאלות שהוגשו, ללא תלות בנכונות; הוגשו "
                f"{len(groups) - len(gone)} מתוך {len(groups)} שאלות{tail}.")
    missing = [part_name(label) for label, d in zip(labels, done) if not d]
    if not missing:
        return f"{exam} בציון הקורס נספר {course}: הוגשו כל {len(labels)} הסעיפים."
    shown = ", ".join(missing[:8]) + (" ועוד" if len(missing) > 8 else "")
    return f"{exam} בציון הקורס נספר {course}: הוגשו {len(labels) - len(missing)} מתוך {len(labels)} סעיפים (חסרים: {shown})."


NOTICE_SIZE = 13.0  # ההערה הטכנית: מודגשת וגדולה מכל טקסט אחר בעמוד חוץ מהכותרת (הצוות הפדגוגי, 1.12.2026)


def _notice(page: pymupdf.Page, pen: _Pen, top: float, g: Graded, not_graded: str | None = None) -> float:
    """Right under the two grades, bold and large: why the work was not graded, and the technical note on a
    submission that is not in order. Once, here, and not as a small note on the work. Returns where it ends (`top`
    when there is nothing to say). `not_graded`: what to print instead of g.not_graded (_comments_page)."""
    why = g.not_graded if not_graded is None else not_graded
    lines = [t for t in (why, g.technical_note, getattr(g, "pasted_note", "")) if t]
    if not lines:
        return top
    pad, gap, lh = 10.0, 6.0, 1.3
    width = W - 2 * M - 2 * pad - 6
    heights = [rtl.measure(t, width, NOTICE_SIZE, True, lh) for t in lines]
    band = pymupdf.Rect(M, top + 10, W - M, top + 10 + sum(heights) + gap * (len(lines) - 1) + 2 * pad)
    page.draw_rect(band, color=_rgb(BAD), fill=_rgb(BAD_SOFT), width=0.9, radius=0.06)
    page.draw_rect(pymupdf.Rect(band.x1 - 5, band.y0 + 6, band.x1 - 1.5, band.y1 - 6), color=None, fill=_rgb(BAD), radius=0.5)
    y = band.y0 + pad
    for text, h in zip(lines, heights):
        pen.para(pymupdf.Rect(band.x0 + pad, y, band.x1 - pad - 6, y + h + 2), text, NOTICE_SIZE, BAD, bold=True,
                 lh=lh, shrink=False)
        y += h + gap
    return band.y1


def _joined(notes: list[str]) -> str:
    """Several notes of one part in one line: "א; ב.", never "א.; ב." (Noa, 2026-12-29). A note said twice, once."""
    notes = list(dict.fromkeys(notes))
    return "; ".join([n.rstrip(" .;,") for n in notes[:-1]] + notes[-1:])


def summary_page(doc: pymupdf.Document, g: Graded, ctx: Context, archive, extra: list[str] | None = None) -> None:
    """עמוד ראשון חדש: הציון בטבעת, מפת השאלות, איפה ירדו נקודות, המשוב (ואחריו הערות שלא היה להן מקום על העבודה).
    בקורס של "רק הערות, בלי ציון" (ctx.feedback_only): _comments_page, בלי ציון ובלי נקודות."""
    if ctx.feedback_only:
        _comments_page(doc, g, ctx, archive, extra)
        return
    page = doc.new_page(0, width=W, height=H)
    pen = _Pen(page, archive)
    groups = _groups(ctx, g)
    items = [it for gr in groups for it in gr["items"]]
    lost = [it for it in items if it["kind"] in ("part", "zero")]
    notes = [(it, g.mistakes[it["i"]]) for it in items
             if it["kind"] == "full" and it["i"] < len(g.mistakes) and g.mistakes[it["i"]] and it["comment"]]
    # what the page itself says without a deduction, not the section's comment (that is often praise, "נכון: ..."):
    # the critics of 2026-11-28 found the on-page remark missing from this list in 3 of 12 works
    said: dict[str, list[str]] = {}
    for m in g.marks:
        text = " ".join(str(m.text or "").split())
        if m.deduct or not text or text.startswith("ראו הערה"):
            continue
        said.setdefault(" ".join(str(m.part or "").split()), []).append(text.removeprefix("הערה:").strip())
    notes = sorted([({**it, "comment": _joined(said[" ".join(it["label"].split())])}, None) for it in items
                    if it["kind"] == "full" and said.get(" ".join(it["label"].split()))] +
                   [(it, t) for it, t in notes if not said.get(" ".join(it["label"].split()))], key=lambda n: n[0]["i"])
    frac = g.grade / ctx.max_grade if ctx.max_grade else 0
    color, _ = _band(frac)  # רק הצבע של הטבעת; בלי מילת הערכה

    # ---------- הכותרת: כרטיס עם הטבעת משמאל ----------
    head = pymupdf.Rect(M, M, W - M, M + 112)
    page.draw_rect(head, color=_rgb(RULE), fill=_rgb(SHEET2), width=0.8, radius=0.12)
    page.draw_rect(pymupdf.Rect(head.x1 - 5, head.y0 + 14, head.x1 - 1.5, head.y1 - 14), color=None, fill=_rgb(color), radius=0.5)
    r = 41.0
    _ring(page, pen, head.x0 + 26 + r, (head.y0 + head.y1) / 2, r, g, ctx, color)
    graded = [it for it in items if it["kind"] != "none"]
    n_full = sum(it["kind"] == "full" for it in graded)
    unit = "סעיפים" if any(it["sec"] for it in items) and not all(len(gr["items"]) == 1 for gr in groups) else "שאלות"
    if g.not_graded:
        line = "העבודה לא נבדקה."
    elif not graded:
        line = ""
    elif not lost:
        line = f"ניקוד מלא בכל {len(graded)} ה{unit}."
    else:
        one = "בסעיף אחד" if unit == "סעיפים" else "בשאלה אחת"
        two = "בשני סעיפים" if unit == "סעיפים" else "בשתי שאלות"
        where = one if len(lost) == 1 else two if len(lost) == 2 else f"ב-{len(lost)} {unit}"
        line = (f"ניקוד מלא ב-{n_full} מתוך {len(graded)} {unit}. "
                f"ירדו נקודות {where}, {'והוא מפורט' if len(lost) == 1 else 'והם מפורטים'} למטה.")
    _stack(page, pymupdf.Rect(head.x0 + 2 * r + 46, head.y0 + 14, head.x1 - 18, head.y1 - 10), [
        {"text": ctx.course, "size": 9.5, "color": INK3},
        {"text": ctx.title, "size": 16, "color": INK, "bold": True, "mt": 2},
        # בלי מילת הערכה ("כמעט מושלם"): רק המספר, וכל אחד מפרש אותו (מתן, 2026-11-16). כשציון הקורס אחר, הוא כתוב
        # כאן במפורש, כדי שאף אחד לא ייבהל מהציון שבעיגול
        *([{"text": f"ציון לשקלול בציון הקורס: {_pts(g.course)}", "size": 15, "color": OK if g.course else BAD,
            "bold": True, "mt": 7}] if g.course is not None else []),
        {"text": line, "size": 10.5, "color": INK2, "mt": 3 if g.course is not None else 8}], lh=1.3)

    # ---------- מה נכנס לציון הקורס (מתן, 2026-11-18: לפי הסעיפים שהוגשו; 0 למוקלדת או לזהה לעבודה אחרת) ----------
    top = _notice(page, pen, head.y1, g)
    y = top + 22
    if g.course is not None:
        text = course_text(g, ctx)
        band = pymupdf.Rect(M, top + 10, W - M, top + 36)
        page.draw_rect(band, color=None, fill=_rgb(OK_SOFT), radius=0.3)
        page.draw_rect(pymupdf.Rect(band.x1 - 4, band.y0 + 5, band.x1 - 1.5, band.y1 - 5), color=None, fill=_rgb(OK), radius=0.5)
        pen.para(pymupdf.Rect(band.x0 + 10, band.y0 + 7, band.x1 - 12, band.y1), text, 10.5, INK, bold=True)
        y = band.y1 + 24

    if g.not_graded:  # אין ניקוד להראות: רק שני הציונים, ההסבר, ומה נכנס לציון הקורס
        return

    # ---------- המפה ----------
    pen.para(pymupdf.Rect(W / 2, y - 12, W - M, y + 4), "הניקוד בכל שאלה", 12, INK, bold=True)
    y += 7
    page.draw_line((M, y), (W - M, y), color=_rgb(RULE), width=0.6)
    footer = H - M - 4
    blocks = _blocks(g, lost, notes, extra)
    # המפה מקבלת עד 36% מהעמוד, ופחות כשהחלק שמתחתיה צריך את המקום: עם ההערה הטכנית מעליה, 22 סעיפים ומשוב, הטקסט
    # למטה הוקטן עד שלא נקרא (הגשה 3, 0343, 2026-12-01). המפה מצטמצמת עד המשבצות הקטנות ביותר שלה, לא מתחת
    room = (footer - 14) - (y + 14)
    need = _body_run(page, pymupdf.Rect(M, 0, W - M, 1), blocks, BODY_READABLE, False) if blocks else 0.0
    y = _grid(page, pen, groups, y, budget=min(0.36 * H, max(room - need, 0.0)))

    # ---------- איפה ירדו נקודות, הערות בלי הורדה, משוב ----------
    page.draw_line((M, footer - 8), (W - M, footer - 8), color=_rgb(RULE), width=0.5)
    pen.para(pymupdf.Rect(M, footer - 4, W - M, footer + 12),
             "הסימונים וההערות המלאות כתובים על העבודה עצמה, בעמודים הבאים.", 8.5, INK3)

    if blocks:
        _body(page, pymupdf.Rect(M, y + 14, W - M, footer - 14), blocks)


BODY_READABLE = 0.85  # החלק התחתון בגודל הזה (8.5 נקודות) עוד נקרא בנוחות: המפה מפנה לו מקום עד לשם

# the grade in a reason for not grading (options.NOT_GRADED_LONG_PAGE "..., ולכן הציון הוא 0.", NOT_GRADED_TYPED
# "... (ציון 0)."): a course of only comments prints the reason without it (fix round 1 of Task 6c). The texts themselves
# stay as they are, for every other course and for the grading notes
_GRADE_IN_REASON = re.compile(r",?\s*ולכן הציון הוא\s*0(?=\s*\.)|\s*\(\s*ציון\s*0\s*\)")


def reason_only(why: str) -> str:
    """Why the work was not graded, with no grade in it: "העבודה הוגשה כדף אחד ארוך בניגוד להנחיות ההגשה." """
    return _GRADE_IN_REASON.sub("", why)


COMMENTS_LINE = "בעבודה הזו אין ציון: ההערות והמשוב כתובים כאן, והסימונים על העבודה עצמה."


def _comments_page(doc: pymupdf.Document, g: Graded, ctx: Context, archive, extra: list[str] | None) -> None:
    """The first page of a course of "only comments, no grade" (course_settings mode "none", Task 6c): the same card
    with the course and the assignment, the technical note, then what to fix, the remarks with no deduction, the
    feedback and the notes that had no place on the work. No ring, no grade, no map of the points and no "-N": the
    students get only the comments. What is in each list is what the graded page lists (the same sections, the same
    words); only the points are not said."""
    page = doc.new_page(0, width=W, height=H)
    pen = _Pen(page, archive)
    items = [it for gr in _groups(ctx, g) for it in gr["items"]]
    fix = [it for it in items if it["kind"] in ("part", "zero")]
    said: dict[str, list[str]] = {}
    for m in g.marks:
        text = " ".join(str(m.text or "").split())
        if m.deduct or not text or text.startswith("ראו הערה"):
            continue
        said.setdefault(" ".join(str(m.part or "").split()), []).append(text.removeprefix("הערה:").strip())
    notes = []
    for it in items:
        if it["kind"] != "full":
            continue
        mine = said.get(" ".join(it["label"].split()))
        if mine:
            notes.append({**it, "comment": _joined(mine)})
        elif it["i"] < len(g.mistakes) and g.mistakes[it["i"]] and it["comment"]:
            notes.append(it)

    head = pymupdf.Rect(M, M, W - M, M + 92)
    page.draw_rect(head, color=_rgb(RULE), fill=_rgb(SHEET2), width=0.8, radius=0.12)
    page.draw_rect(pymupdf.Rect(head.x1 - 5, head.y0 + 14, head.x1 - 1.5, head.y1 - 14), color=None, fill=_rgb(NOTE), radius=0.5)
    _stack(page, pymupdf.Rect(head.x0 + 18, head.y0 + 14, head.x1 - 18, head.y1 - 10), [
        {"text": ctx.course, "size": 9.5, "color": INK3},
        {"text": ctx.title, "size": 16, "color": INK, "bold": True, "mt": 2},
        {"text": "העבודה לא נבדקה." if g.not_graded else COMMENTS_LINE, "size": 10.5, "color": INK2, "mt": 8}], lh=1.3)
    top = _notice(page, pen, head.y1, g, reason_only(g.not_graded))
    if g.not_graded:
        return

    footer = H - M - 4
    page.draw_line((M, footer - 8), (W - M, footer - 8), color=_rgb(RULE), width=0.6)
    pen.para(pymupdf.Rect(M, footer - 4, W - M, footer + 12),
             "הסימונים וההערות המלאות כתובים על העבודה עצמה, בעמודים הבאים.", 8.5, INK3)
    blocks: list[tuple] = []
    if fix:
        blocks.append(("title", "מה לתקן", WARN, 0, 5))
        blocks.append(("table", [(it["label"], "", WARN, WARN_SOFT, True, it["comment"]) for it in fix]))
    if notes:
        blocks.append(("title", "שימו לב", NOTE, 12, 5))
        blocks.append(("table", [(it["label"], "", NOTE, NOTE_SOFT, False, it["comment"]) for it in notes]))
    if g.feedback:
        blocks += [("title", "משוב", INK, 12, 4)] + feedback_blocks(g.feedback)
    if extra:
        blocks.append(("title", "הערות נוספות", INK, 12, 3))
        blocks += [("p", t, 3) for t in extra]
    if blocks:
        _body(page, pymupdf.Rect(M, top + 22, W - M, footer - 14), blocks)


def _blocks(g: Graded, lost: list[dict], notes: list[tuple], extra: list[str] | None) -> list[tuple]:
    """What the lower part of the grade page holds: where points were lost, notes with no deduction, the feedback."""
    blocks: list[tuple] = []
    if lost:
        blocks.append(("title", "איפה איבדתם נקודות", BAD, 0, 5))
        blocks.append(("table", [(it["label"], f"-{_pts(it['full'] - it['p'])}", *_COLORS[it["kind"]], True, it["comment"])
                                 for it in lost]))
    if notes:
        blocks.append(("title", "שימו לב (בלי הורדת נקודות)", NOTE, 12, 5))
        blocks.append(("table", [(it["label"], "✓", NOTE, NOTE_SOFT, False, it["comment"]) for it, _ in notes]))
    if g.feedback:
        blocks += [("title", "משוב", INK, 12, 4)] + feedback_blocks(g.feedback)
    if extra:
        blocks.append(("title", "הערות נוספות", INK, 12, 3))
        blocks += [("p", t, 3) for t in extra]
    return blocks


LH = 1.35   # גובה שורה בחלק התחתון

_BULLET = re.compile(r"^\s*[-•*–]\s*")
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[^\s\d])")


def feedback_blocks(feedback: str) -> list[tuple]:
    """המשוב בסדר שנוח לקרוא (מתן, 2026-11-15: "לא זרוק, תרד שורות, בולט פוינטס"): שורת פתיחה, כותרת קטנה
    ("מה לתקן:"), ונקודה לכל תיקון. Claude כותב אותו בשורות (grade.SYSTEM); משוב שהגיע בכל זאת כפסקה אחת ארוכה
    מתפרק למשפטים: הראשון פתיחה, וכל אחד מהבאים נקודה."""
    lines = [l.strip() for l in str(feedback).splitlines() if l.strip()]
    if len(lines) == 1 and len(lines[0]) > 160:
        parts = [s.strip() for s in _SENTENCE.split(lines[0]) if s.strip()]
        lines = parts[:1] + ["- " + s for s in parts[1:]]
    out: list[tuple] = []
    listing = False  # אחרי כותרת כמו "מה לתקן:" כל שורה היא נקודה, גם בלי "- "
    for line in lines:
        if line.endswith(":") and len(line) < 40:
            out.append(("sub", line, 2))
            listing = True
        elif _BULLET.match(line) or listing:
            out.append(("bullet", _BULLET.sub("", line), 2.5))
        else:
            out.append(("p", line, 4))
    return out


def _lines(page, x0: float, x1: float, y: float, text: str, size: float, color: str, bold: bool, draw: bool,
           align: str = "right") -> float:
    """פסקה ברוחב x0..x1 שמתחילה ב-y. מחזיר את הגובה שלה."""
    lay = rtl.layout(text, (x1 - x0) / size, bold)
    if draw:
        rtl.write(page, pymupdf.Rect(x0, y, x1, y + 1), lay, size, color, bold=bold, align=align, lh=LH)
    return rtl.height(lay, size, LH)   # a line with a fraction or a lim is taller


def _table(page, rect: pymupdf.Rect, y: float, rows: list[tuple], s: float, draw: bool) -> float:
    """טבלה מימין לשמאל: שם השאלה (מודגש, על רקע בצבע), התג ("-4" או ✓) על אותו רקע, וההערה, עם קו דק מתחת.
    מחזיר את הגובה שלה."""
    size, pad = 10 * s, 2.5 * s
    lw = min(max(rtl.width(r[0], size, bold=True) for r in rows), rect.width * 0.4) + 14 * s
    tw = max(rtl.width(r[1], size, bold=r[4]) for r in rows) + 12 * s
    xt = rect.x1 - lw - tw                    # הקצה הימני של עמודת ההערה
    top = y
    for label, tag, color, soft, bold, text in rows:
        h_label = _lines(page, rect.x1 - lw + 2 * s, rect.x1 - 6 * s, y + pad, label, size, INK, True, False)
        h_text = _lines(page, rect.x0 + 2 * s, xt - 8 * s, y + pad, text, size, INK, False, False)
        row_h = max(h_label, h_text, size * LH) + 2 * pad
        if draw:
            page.draw_rect(pymupdf.Rect(xt, y, rect.x1, y + row_h - 1.5 * s), color=None, fill=_rgb(soft))
            page.draw_line((rect.x0, y + row_h - 0.3), (xt, y + row_h - 0.3), color=_rgb(RULE), width=0.6)
            _lines(page, rect.x1 - lw + 2 * s, rect.x1 - 6 * s, y + pad, label, size, INK, True, True)
            _lines(page, xt + 2 * s, rect.x1 - lw, y + pad, tag, size, color, bold, True, align="center")
            _lines(page, rect.x0 + 2 * s, xt - 8 * s, y + pad, text, size, INK, False, True)
        y += row_h
    return y - top


def _body_run(page: pymupdf.Page, rect: pymupdf.Rect, blocks: list[tuple], s: float, draw: bool) -> float:
    """The lower part at scale s, from rect.y0 down: its height, and drawn when `draw`."""
    if True:
        y = rect.y0
        for k, b in enumerate(blocks):
            if b[0] == "title":
                _, text, color, mt, mb = b
                y += (mt if k else 0) * s
                big = 15 if text == "משוב" else 12
                y += _lines(page, rect.x0, rect.x1, y, text, big * s, color, True, draw) + mb * s
            elif b[0] == "draw":   # a block that draws itself (calculus.py) and says how tall it is
                y += b[1](page, rect, y, s, draw)
            elif b[0] == "p":
                y += _lines(page, rect.x0, rect.x1, y, b[1], 10 * s, INK2, False, draw) + b[2] * s
            elif b[0] == "sub":  # "מה לתקן:"
                strong = b[1].startswith("כדאי לחזק")
                y += 2 * s + _lines(page, rect.x0, rect.x1, y + 2 * s, b[1], (14 if strong else 10) * s,
                                    NOTE if strong else INK, True, draw) + b[2] * s
            elif b[0] == "bullet":  # נקודה עגולה בצד ימין, והטקסט מוזח ממנה
                ind = 13 * s
                if draw:
                    page.draw_circle((rect.x1 - 4.5 * s, y + 10 * s * LH * 0.5), 1.7 * s, color=None, fill=_rgb(INK3))
                y += _lines(page, rect.x0, rect.x1 - ind, y, b[1], 11 * s, INK, False, draw) + b[2] * s
            else:
                y += _table(page, rect, y, b[1], s, draw)
        return y - rect.y0


def _body(page: pymupdf.Page, rect: pymupdf.Rect, blocks: list[tuple]) -> None:
    """החלק התחתון: כותרות, טבלאות ופסקאות זו מתחת לזו. הכול מוקטן יחד עד שנכנס לעמוד אחד."""
    s = 1.0
    while s > 0.3 and _body_run(page, rect, blocks, s, False) > rect.height:
        s *= 0.95
    _body_run(page, rect, blocks, s, True)
