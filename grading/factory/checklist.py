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

from . import mathnotation
from . import notetext
from . import safety

TINY_SIDE = 18.0      # pt: a box this small with no writing in it shows nothing (hw5 0034 6א: 13x15 on blank paper)
NOTE_INK = 0.02       # share of the student's ink under a note's text: more is a note over the writing
OVERLAP = 0.15        # of the smaller note's area: two notes drawn over each other
NOTE_PT = 7.5         # pt on a letter page: a note's text smaller than this is too small to read (hw5 0900, 8.12)
REPEAT = 3            # the same note more than this many times goes once to the grade page (rubric part ב.6)
ADVICE = re.compile(r"מומלץ|כדאי|עדיף|רצוי|ההסבר המלא|צריך לבדוק|היה אפשר|אפשר גם")

# (id, title, families of findings that fail it)
AUTO = [
    ("ink", "לא נעלם דיו, ועבודה כתובה לא קיבלה 0 או \"לא נמצא\"",
     {"ink_lost", "zero_with_ink", "not_found_with_ink", "input_unreadable"}),
    ("improper", "הגשה לא תקינה מסומנת נכון, והסיבה בעמוד הציון מתאימה לקובץ",
     {"improper_scan_on_clean", "improper_unexplained", "one_page_graded"}),
    ("boxes", "כל מלבן בתוך העמוד, על הכתב, ולא זעיר",
     {"box_off_page", "box_on_blank", "box_tiny"}),
    ("notes_place", "שום הערה לא על כתב היד ולא על הערה אחרת", {"note_over_writing", "notes_overlap"}),
    ("notes_size", "כל הערה בגודל שאפשר לקרוא, ביחס לגודל העמוד", {"note_tiny"}),
    ("points", "כל נקודה שירדה מסומנת, וסכום ההורדות בכל סעיף שווה לנקודות שירדו",
     {"deduct_mismatch", "unmarked_deduction"}),
    ("needed", "אין הערות מיותרות: בלי עצות על תשובה נכונה, בלי אותה הערה יותר מ-3 פעמים",
     {"advice_note", "repeated_note"}),
    ("math", "כל ביטוי בכתיב מתמטי (אחרי התיקון האוטומטי)", set()),   # severity 2 of mathnotation
    ("style", "ההערות נשמעות כמו בודק: מקף קצר, בלי ביטויים קבועים, בלי סימני קריאה", set()),
]

JUDGE = [
    ("true", "כל הורדה נכונה לפי שורת המחוון ולפי מה שכתוב בדף, כולל משפט המסקנה במילים. כשהמחוון נותן שתי "
             "קריאות (\"או דירוג מלא\" מול נוסח מסוים), הקריאה המקלה (הגשה 5, 0034 15א)."),
    ("missing", "כל \"חסר\" באמת חסר: עוברים על כל הסעיף, גם על השוליים ועל משפט הסיום."),
    ("look", "מסתכלים על כל עמוד מסומן כתמונה: המלבן על הרכיב הנכון ובתוך הסעיף שלו, חצים וסוגריים בכיוון "
             "הנכון, מטריצה מצוירת כמטריצה."),
]


def _f(sev: int, kind: str, what: str, section: str = "") -> dict:
    return safety.finding(sev, kind, what, section)


def _rect(m: dict, page: pymupdf.Page) -> pymupdf.Rect | None:
    box = [m.get(k) for k in ("x0", "y0", "x1", "y1")]
    if None in box:
        return None
    unit = 1.0 if max(box) <= 1.0 else 1000.0
    w, h = page.rect.width, page.rect.height
    return pymupdf.Rect(box[0] * w / unit, box[1] * h / unit, box[2] * w / unit, box[3] * h / unit)


def tiny_boxes(graded_pdf: Path, work: dict, n_student: int) -> list[dict]:
    out = []
    with pymupdf.open(graded_pdf) as doc:
        offset = 1 if len(doc) == n_student + 1 else 0
        for m in work.get("marks") or []:
            idx = int(m.get("page") or 0) - 1 + offset
            if not 0 <= idx < len(doc):
                continue
            r = _rect(m, doc[idx])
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


def note_places(inp: Path, graded_pdf: Path, n_student: int) -> list[dict]:
    """A note's text over the student's writing (read on the student's own page, under the note), or over another."""
    out = []
    originals = []
    for f in sorted(Path(inp).iterdir()) if Path(inp).is_dir() else []:
        if f.suffix.lower() in safety.IMAGE_SUFFIXES | {".pdf"}:
            d = pymupdf.open(f)
            originals += [d[i] for i in range(len(d))] if f.suffix.lower() == ".pdf" else \
                [pymupdf.open("pdf", d.convert_to_pdf())[0]]
    with pymupdf.open(graded_pdf) as doc:
        offset = 1 if len(doc) == n_student + 1 else 0
        for i, src in enumerate(originals):
            if i + offset >= len(doc):
                break
            page = doc[i + offset]
            sx, sy = src.rect.width / page.rect.width, src.rect.height / page.rect.height
            pieces = _red_blocks(page)
            import numpy as np
            from . import notelayout
            spix = src.get_pixmap(alpha=False, colorspace=pymupdf.csGRAY, annots=True)
            ink = notelayout.strip_grid(np.frombuffer(spix.samples, np.uint8).reshape(spix.height, spix.stride)[:, :spix.width]
                                        < safety.DARK)  # the squared paper is not writing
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


def run(inp: Path, graded_pdf: Path, work: dict) -> dict:
    pages = safety.student_pages(inp)
    n = len([p for p in pages if not p.get("error")])
    found = (safety.input_findings(pages) + safety.ink_findings(pages, graded_pdf, work)
             + safety.improper_findings(pages, work) + safety.box_findings(graded_pdf, work, n)
             + tiny_boxes(graded_pdf, work, n) + note_places(inp, graded_pdf, n) + note_sizes(graded_pdf, n)
             + point_findings(work) + needed_findings(work))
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
    return {"released": all(x["ok"] for x in lines), "auto": lines,
            "judge": [{"id": k, "question": q} for k, q in JUDGE]}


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
