"""בדיקה של הגשה אחת מחוץ למערכת, בדיוק כמו שלב הבדיקה: Claude שבשיחה קורא ובודק, והקוד של grading עושה את כל
השאר. הסקיל exercise-grader (grading/skill/SKILL.md, נבנה ב-tools/extract_skill.py) מריץ את זה דרך `python -m grading`:

  python -m grading prepare <תיקיית עבודה> <קובצי ההגשה...>
      הקבצים (PDF או תמונות, לפי הסדר) הופכים ל-PDF אחד, submission.pdf (grade.submission_pdf), וכל עמוד לתמונה
      שהמערכת שולחת ל-Claude: עם רשת העזר, חתוכה לכתב כמו בבדיקה (render.render_pdf), ועמוד גדול כ-JPEG
      (grade._image_block). page_001.png ... ו-pages.json (העמודים, והחלק של העמוד שכל תמונה מראה).
  python -m grading rules
      הוראות הבדיקה של המערכת (grade.SYSTEM) ומבנה התשובה (grade.SCHEMA), מילה במילה.
  python -m grading rubric <rubric.json | Assignment details.json | תיקיית מטלה>
      המחוון כמו שהבדיקה קוראת אותו (grade.load_context), והטקסט שהמערכת שולחת ל-Claude על המטלה (grade.context_text).
      קוד יציאה 2 = אין מחוון עם ניקוד לכל שאלה (grade.NoRubric): שואלים את המשתמש, לא מחלקים ניקוד לבד.
  python -m grading preview <תיקיית עבודה> <העבודה המסומנת.pdf> [עמודים...]
      עמודים של העבודה המסומנת (ברירת מחדל 1 ו-2) כתמונות PNG בתיקיית העבודה, כדי לבדוק בצעד אחד שעמוד הסיכום
      והסימונים נראים נכון. הכלי Read לא פותח PDF בכל מחשב (צריך poppler), ותמונה קטנה עולה פחות טוקנים.
  python -m grading zoom <תיקיית עבודה> <עמוד> [x0 y0 x1 y1]
      חלק מעמוד (באלפיות של תמונת העמוד שנקראה) בהגדלה, מהעבודה עצמה ובלי רשת: zoom_p<עמוד>.png, לסימן שלא קריא.
  python -m grading mark <תיקיית עבודה> <המחוון, כמו ב-rubric> <answer.json> <קובץ הפלט.pdf> [--no-zoom]
      התשובה של Claude (במבנה של grade.SCHEMA) עוברת דרך grade.parse_answer (ניקוד עד המחוון, בחצאי נקודות, הציון
      מחושב מהניקוד), הסימונים חוזרים מהתמונות החתוכות לעמוד השלם (grade.marks_to_page), מעבר הזום של המערכת
      (locate.py, Sonnet דרך Claude Code שמחובר במחשב; --no-zoom בלעדיו) ממקם מחדש כל סימון ותחילת סעיף שהם סותרים,
      ו-grade.mark_pdf מצייר את
      העבודה המסומנת (מלבנים אדומים צמודים לכתב היד, הערות, עמוד סיכום ראשון, עד 2 MB). מדפיס סיכום JSON וכותב
      אותו ליד ה-PDF (<הפלט>.json). קובץ פלט שכבר קיים לא נדרס: נוסף לשם " (2)", " (3)"...

  python -m grading grade <תיקיית עבודה> <המחוון, כמו ב-rubric> <קובץ הפלט.pdf> [--no-zoom]
      הכול בבקשה אחת, בדיוק כמו המערכת (grade.build_request: הכללים והמחוון במטמון, ואחריהם העמודים), דרך Claude Code
      שמחובר במחשב או ANTHROPIC_API_KEY. התשובה נשמרת כ-answer.json בתיקיית העבודה, ואחר כך mark. 0.6$ לעבודה במקום
      1.6-2.4$ כש-Claude שבשיחה בודק בעצמו (2026-11-28).

כאן לא נכתב כלום בתיקיית מטלה: לא ציונים, לא Grading notes, לא מי בודק מה. בדיקה של מטלה שלמה: `python -m grading <id>`.
"""
from __future__ import annotations

import base64
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

import pymupdf

from moodle import paths

from . import damaged, grade, options, render

COMMANDS = ("prepare", "rules", "rubric", "grade", "mark", "preview", "zoom")
BLOCKED_HOLD = "לא לשליחה: הצ'קליסט הסופי נכשל ולא תוקן אוטומטית. לתקן את answer.json ולהריץ mark שוב: "
NO_ZOOM_HOLD = ("לא לשליחה: מעבר הזום לא רץ, והמלבנים לא הוצמדו לכתב מקרוב (על נייר משבצות הם נופלים על השורה "
                "או הסעיף הסמוך). להתחבר ל-Claude Code ולהריץ mark שוב, בלי --no-zoom.")
SUBMISSION = "submission.pdf"
PAGES = "pages.json"
UNTITLED = "מטלה"
PREVIEW_SIDE = 1568  # פיקסלים בצד הארוך: מה ש-Claude רואה בכל מקרה (תמונה גדולה יותר מוקטנת לזה), וההערות קריאות
# קובץ פרטים שמגיע לבד, בלי תיקיית המטלה: official_key_points נכתבים בו רק כשהועלה מכוון (POST /api/official-key),
# אז הוא עומד במקום המכוון, והניקוד שלו גובר כמו במערכת (grade.load_context)
KEY_STAND_IN = f"הניקוד לכל שאלה נלקח ממכוון המרצה (official_key_points ב-{paths.INFO})."


# ---------- המחוון ----------
def _details(data: dict) -> dict:
    """קובץ אחד כ-Assignment details.json: קובץ פרטים של המערכת כמו שהוא, או rubric.json של הסקיל
    ({"title", "course", "max_grade", "questions": [...], "notes", "official_key_points"})."""
    if "rubric" in data or "id" in data:
        return data
    return {"title": data.get("title"), "course_title": data.get("course") or data.get("course_title"),
            "max_grade": data.get("max_grade"),
            "rubric": {"questions": data.get("questions") or [], "notes": data.get("notes") or ""},
            **({"official_key_points": data["official_key_points"]} if "official_key_points" in data else {}),
            **({"moodle_grade": data["moodle_grade"]} if "moodle_grade" in data else {}),
            **({options.KEY: data[options.KEY]} if options.KEY in data else {})}


def context(source: Path) -> grade.Context:
    """המחוון כמו שהבדיקה קוראת אותו. תיקיית מטלה נקראת כמו שהיא (Assignment details.json, פדגוגי/, Official key/).
    קובץ אחד נקרא דרך תיקייה זמנית משלו, באותה פונקציה של המערכת. זורק NoRubric אם לשאלה כלשהי אין ניקוד."""
    source = Path(source)
    if source.is_dir():
        ctx = grade.load_context(source, send_solution=False)
    else:
        text = source.read_text(encoding="utf-8-sig")  # קובץ שלא קיים: OSError, לא "אין מחוון"
        try:
            data = json.loads(text)
        except ValueError as e:  # PDF, Word או טקסט: Claude קורא אותו וכותב rubric.json (SKILL.md, שלב 2)
            raise grade.NoRubric(f"אי אפשר לקרוא את המכוון {source.name}: {e}. {grade.RUBRIC_RULE}") from e
        if not isinstance(data, dict):
            raise grade.NoRubric(f"המכוון {source.name} הוא לא אובייקט JSON. {grade.RUBRIC_RULE}")
        details = _details(data)
        with tempfile.TemporaryDirectory(prefix="exercise-grader-") as tmp:
            # one level down: the folder above it is its "course" (course_rules), and this one has none
            folder = Path(tmp) / "assignment"
            folder.mkdir()
            (folder / paths.INFO).write_text(json.dumps(details, ensure_ascii=False), encoding="utf-8")
            key_points = details.get("official_key_points")
            if isinstance(key_points, dict) and any(grade.to_points(v) for v in key_points.values()):
                (folder / paths.OFFICIAL_KEY_TEXT).write_text(KEY_STAND_IN, encoding="utf-8")
            ctx = grade.load_context(folder, send_solution=False)
        # שם התיקייה הזמנית הוא לא שם המטלה
        ctx.title = str(details.get("title") or UNTITLED)
        ctx.course = str(details.get("course_title") or details.get("course") or "")
    grade.require_rubric(ctx)
    return ctx


def materials(source: Path) -> list[str]:
    """מה Claude קורא לפני העמודים, כשהמחוון הוא תיקיית מטלה: רק מה שאין כבר ב-context, כמו בבדיקה של המערכת.
    המכוון כקבצים (תמונה, PDF), והפתרון הרשמי רק כשהמערכת שולחת אותו (grade.send_solution_default: כשבפדגוגי אין
    קובץ פתרונות). קובצי פדגוגי ו-Official key.txt כבר בתוך context (grade.context_text): עד 2026-11-15 הם היו
    גם כאן, ו-Claude קרא את המחוון פעמיים (כ-80 אלף טוקנים נוספים בכל בדיקה)."""
    source = Path(source)
    if not source.is_dir():
        return []
    key = grade.official_key(source)
    found = list(key.files) if key else []
    solution = source / grade.SOLUTION
    if solution.is_file() and grade.send_solution_default(grade.pedagogy_files(source)):
        found.append(solution)
    return [str(p.resolve()) for p in found]


def rubric(source: Path) -> dict:
    ctx = context(source)
    return {"title": ctx.title, "course": ctx.course, "max_grade": ctx.max_grade,
            "total_points": sum(q.points for q in ctx.questions),
            "questions": [{"label": q.label, "points": q.points} for q in ctx.questions],  # the rest is in context
            "official_key": ctx.official_key is not None, "read_first": materials(source),
            "context": grade.context_text(ctx)}


# ---------- העמודים ----------
def prepare(work: Path, files: list[Path], crop: bool = render.CROP_DEFAULT, guard: bool = False) -> dict:
    """submission.pdf, תמונה לכל עמוד (בדיוק מה שהמערכת שולחת ל-Claude), ו-pages.json.
    guard: הגנת הדיו, כמו במערכת כשבמטלה grading_options.ink_guard (grade.submission_pdf)."""
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    pdf, skipped = grade.submission_pdf([Path(f) for f in files], guard=guard)
    if not pdf:
        raise grade.GradingError("אין בהגשה קובץ PDF או תמונה שאפשר לבדוק.")
    for old in work.glob("page_*.*"):  # עמודים של הגשה קודמת באותה תיקייה
        old.unlink()
    (work / SUBMISSION).write_bytes(pdf)
    pages = []
    for img in render.render_pdf(pdf, grid=True, crop=crop):
        block = grade._image_block(img)
        ext = "jpg" if block["source"]["media_type"] == "image/jpeg" else render.IMAGE_FORMAT
        image = work / f"page_{img.page:03d}.{ext}"
        image.write_bytes(base64.b64decode(block["source"]["data"]))
        pages.append({"page": img.page, "image": str(image.resolve()), "width": img.width, "height": img.height,
                      "clip": list(img.clip) if img.clip else None})
    # גובה חלקי רוחב של העמוד הכי פחות גבוה, כמו שהוגש (לפני החיתוך): mark יודע מזה אם כל העבודה היא דף אחד ארוך
    hurt = damaged.pages([Path(f) for f in files], mended=True)
    info = {"pages": pages, "skipped": skipped, "damaged": damaged.message(hurt) if hurt else "",
            "flattest_page": round(grade.flattest_page([Path(f) for f in files]), 3)}
    (work / PAGES).write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return info


# ---------- העבודה המסומנת ----------
def _free(path: Path) -> Path:
    """path, או "<שם> (2).pdf", "(3)"... אם הוא כבר קיים: לא דורסים הגשה או בדיקה קודמת."""
    n = 2
    out = path
    while out.exists():
        out = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return out


def zoom_ask():
    """How the zoom pass asks Claude (Sonnet, like the system): through ANTHROPIC_API_KEY or the Claude Code signed in on
    this computer. None when there is neither, or LOCATE=off: then the boxes stay where the answer put them."""
    from . import locate
    if not locate.enabled():
        return None
    try:
        return grade.claude_ask(locate.SCHEMA, locate.EFFORT)
    except Exception:  # noqa: BLE001 - no Claude Code / not signed in: draw without the pass
        return None


class PagesNotRead(ValueError):
    """A part is "not found" while some page of the work carries no answer and no mark: the page was probably never
    read (2026-11-27, LA1 1035: a grader counted only the .png pages, 3 of 10, and gave 29 instead of 99)."""


def unseen_pages(g: grade.Graded, pages: int, all_read: bool = False) -> list[int]:
    """The pages no answer starts on and no mark sits on. With a part not handed in among them, refuses (PagesNotRead)
    unless the grader says every page was read (`--all-pages-read`: a cover page, a blank page)."""
    used = {m.page for m in g.places if m.page} | {m.page for m in g.marks if m.page}
    unseen = [p for p in range(1, pages + 1) if p not in used]
    missing = [i for i, s in enumerate(g.submitted) if not s]
    if unseen and missing and not all_read:
        raise PagesNotRead(f"{len(missing)} parts are 'not found', and pages {unseen} carry no answer and no mark. "
                           "Read those pages (pages.json lists every page, .png and .jpg) and grade again; if they "
                           "really hold nothing of these parts, run mark again with --all-pages-read.")
    return unseen


def mark(work: Path, source: Path, answer_file: Path, output: Path, ask=zoom_ask, all_read: bool = False) -> dict:
    """ask: how the zoom pass reaches Claude (a function returning an Ask, or None for none). The pass places every
    mark again on a close-up of the page, and a part's start the marks contradict (locate.py), as in the system: on
    graph paper the rough boxes were off by a fifth of the page (2026-11-16, Nadav: 0093)."""
    work = Path(work)
    ctx = context(source)
    info = json.loads((work / PAGES).read_text(encoding="utf-8"))
    images = [render.PageImage(p["page"], b"", p.get("width") or 0, p.get("height") or 0,
                               tuple(p["clip"]) if p.get("clip") else None) for p in info["pages"]]
    raw = Path(answer_file).read_text(encoding="utf-8-sig")
    if ctx.sheet:
        from . import calculus
        raw = calculus.in_thousandths(raw, images)
    g = grade.parse_answer(raw, ctx, len(images))
    single = len(info.get("pages") or []) == 1 or _pages(work) == 1
    flattest = float(info.get("flattest_page") or 0)
    if ctx.options["long_page"] == "not_graded" and (flattest > ctx.options["long_page_ratio"]
                                                     or (single and flattest > grade.LONG_SINGLE)):
        grade.set_not_graded(g, ctx, options.NOT_GRADED_LONG_PAGE)  # דף אחד ארוך: לא נבדקת, כמו במערכת (grade_one)
    elif ctx.options["technical_note"] and (flattest > ctx.options["long_page_ratio"]
                                            or (single and flattest > grade.LONG_SINGLE)):
        grade.split_note(g)  # דף אחד ארוך שנחתך ונבדק: הערה בעמוד הציון, כמו במערכת (grade_one)
    elif ctx.options["one_page"] and len(images) == 1 and not g.not_graded and sum(map(bool, g.submitted)) > 1:
        grade.set_not_graded(g, ctx, options.NOT_GRADED_ONE_PAGE)  # כל העבודה בעמוד אחד, כמו במערכת (grade_one)
    if not g.not_graded:
        unseen_pages(g, len(images), all_read)
    g.marks = grade.marks_to_page(g.marks, images)
    g.places = grade.marks_to_page(g.places, images)
    g.right_lines = grade.marks_to_page(g.right_lines, images)
    g.answers = grade.marks_to_page(g.answers, images)
    submission = (work / SUBMISSION).read_bytes()
    zoom = "off"
    asker = ask() if ask and not g.not_graded else None
    if asker is not None:
        before = [(m.page, m.x0, m.y0, m.x1, m.y1) for m in g.marks + g.places]
        grade.zoom_marks(submission, g, asker, images if ctx.sheet else None)
        after = [(m.page, m.x0, m.y0, m.x1, m.y1) for m in g.marks + g.places]
        zoom = f"{sum(a != b for a, b in zip(before, after))} of {len(before)} boxes placed again"
    grade.course_grade(g, ctx)  # ציון הקורס לפי מה שהוגש, כשלמטלה יש מדיניות כזו (העתקה נבדקת במערכת, על כל ההגשות)
    grade.clean_text(g, ctx)  # the team's style, and in every assignment no long dash (9.12)
    # counted after the clean-up: a note reworded by it, or written once per work, did not move to the summary (9.12)
    asked = Counter((m.page, m.text) for m in g.marks if m.text)
    # a missing step with no mark gets a "חסר" mark on the part's heading, also when the grader's own had no place
    pdf = grade.draw_marked(submission, g, ctx, len(images))  # g.marks = מה שצויר באמת על העבודה
    if ctx.options["release_check"]:
        # the release checklist as the system runs it (grade_all): it puts right what it can (a tiny box grows) and
        # draws again. Until 2026-12-08 only the system ran it, so the skill sent out hw5 0777's 16x21 box
        try:
            g, pdf = grade.release_check([work / SUBMISSION], submission, pdf, g, ctx)
        except Exception as e:  # noqa: BLE001 - a check that did not run holds the work back too (9.12)
            g.release += [f"הצ'קליסט לא רץ: {e}"]
            g.blocked = [f"הצ'קליסט לא רץ: {e}"]
    if ctx.sheet:
        calculus.ask_person(g, ctx)
    grade.flag_unexplained(g, ctx)  # נקודות שירדו בלי סימון על העבודה, גם אחרי התיקון של auto: לאדם
    moved = asked - Counter((m.page, m.text) for m in g.marks if m.text)
    out = _free(Path(output))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(pdf)
    summary = {"grade": g.grade, "max_grade": ctx.max_grade,
               "questions": [{"label": q.label, "points": p, "of": q.points, "comment": c, "mistakes": m, "unsure": u}
                             for q, p, c, m, u in zip(ctx.questions, g.points, g.comments, g.mistakes, g.unsure)],
               "feedback": g.feedback, "review": g.review, "review_kind": g.review_kind,
               "course_grade": g.course, "course_why": g.course_why, "typed": g.typed,
               "technical_note": g.technical_note, "pasted_note": g.pasted_note, "not_graded": g.not_graded,
               "not_submitted": [q.label for q, d in zip(ctx.questions, g.submitted) if not d],
               "marks": [{k: v for k, v in m.__dict__.items() if (v not in ("", None) or k not in ("row", "anchor", "before", "note", "link", "at")) and (k != "fixed" or v)} for m in g.marks],
               **({"margins": {str(k): v for k, v in g.margins.items()}} if g.margins else {}),
               "notes_moved_to_summary": [f"עמוד {page}: {text}" for (page, text), k in moved.items() for _ in range(k)],
               "zoom": zoom,
               **({"release_check": g.release} if g.release else {}),
               # without the zoom pass the boxes are the rough ones from the whole page, and on graph paper they land on
               # the next line or section (hw5 0691 7ג on 7ב's header, 0480 9 over the separator into 8ה, 8.12):
               # such a work is never sent to a student. Exit code 4; sign in to Claude Code and run mark again
               **({"hold": NO_ZOOM_HOLD} if zoom == "off" and g.marks and not g.not_graded else
                  # the final quality gate (9.12): what the checklist could not put right holds the work, with why
                  {"hold": BLOCKED_HOLD + " | ".join(g.blocked), "blocked": g.blocked} if g.blocked else {}),
               "output": str(out.resolve()), "size_kb": round(len(pdf) / 1024)}
    out.with_suffix(".json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return summary


def _pages(work: Path) -> int:
    """The pages of the submission as handed in (before tall pages are cut for the grader)."""
    try:
        with pymupdf.open(str(Path(work) / SUBMISSION)) as doc:
            return doc.page_count
    except (RuntimeError, ValueError):
        return 0


def auto(work: Path, source: Path, output: Path, ask=None, zoom=zoom_ask, all_read: bool = False) -> dict:
    """The whole grading of one prepared work in ONE request, exactly the system's (`grade.build_request`: the rules
    and the assignment's text in the cached system prompt, then the page images), then `mark`. The skill's Claude
    only runs this and checks the preview: grading the work itself, step by step, re-read the conversation 25-48 times
    and cost $1.6-2.4 a work against the system's $0.54 (2026-11-28, LA1 pilot, Opus 5.5 both). `answer.json` is
    written to the work folder, so a wrong spot can be fixed there and `mark` run again."""
    work = Path(work)
    source = Path(source)
    ctx = grade.load_context(source) if source.is_dir() else context(source)  # a folder: the solution PDF as the system decides
    grade.require_rubric(ctx)
    images = render.render_pdf((work / SUBMISSION).read_bytes(), grid=True, crop=render.CROP_DEFAULT,
                               invert_dark=bool(ctx.options["invert_dark"]))
    ask = grade.with_tiles(ask or grade.claude_ask(), grade.small_writing_tiles((work / SUBMISSION).read_bytes(), images))
    raw = (ask or grade.claude_ask())(grade.build_request(ctx, images, grade.default_model()))
    if ctx.sheet:
        from . import checklist
        raw = checklist.closed_answer(raw, ctx, images, ask or grade.claude_ask(), grade.default_model())
    raw = grade.synced_answer(raw, ctx, images, ask or grade.claude_ask(), grade.default_model())
    # a part it could not read is read again on a close-up (the final quality gate, 9.12)
    raw = grade.zoomed_answer(raw, (work / SUBMISSION).read_bytes(), ctx, images, ask or grade.claude_ask(),
                              grade.default_model())
    answer = work / "answer.json"
    answer.write_text(raw, encoding="utf-8")
    return mark(work, source, answer, output, ask=zoom, all_read=all_read)


def preview(work: Path, pdf: Path, pages: list[int] | None = None) -> dict:
    """עמודים של העבודה המסומנת כתמונות בתיקיית העבודה (check_p1.png...), לבדיקה של הסימונים בקריאה אחת."""
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    out = []
    with pymupdf.open(str(pdf)) as doc:
        for n in pages or [1, 2]:
            if not 1 <= n <= doc.page_count:
                continue
            page = doc[n - 1]
            zoom = PREVIEW_SIDE / max(page.rect.width, page.rect.height)
            path = work / f"check_p{n}.png"
            page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).save(str(path))
            out.append(str(path.resolve()))
    return {"pages": out}


ZOOM_SIDE = 1500


def zoom(work: Path, page: int, box: list[float] | None = None) -> dict:
    """A close-up of a part of a page, for a symbol that can't be made out on the page image: the box in thousandths of
    that page image (the cropped one, with the grid), from the submission itself, about 1500 pixels on the long side,
    with no grid. zoom_p<page>.png in the work folder. Two graders wrote their own crop script for this (2026-11-18)."""
    work = Path(work)
    info = json.loads((work / PAGES).read_text(encoding="utf-8"))
    p = next((x for x in info["pages"] if x["page"] == page), None)
    if p is None:
        raise ValueError(f"אין עמוד {page} בעבודה")
    img = render.PageImage(page, b"", p.get("width") or 0, p.get("height") or 0, tuple(p["clip"]) if p.get("clip") else None)
    x0, y0, x1, y1 = box if box and len(box) == 4 else (0, 0, 1000, 1000)
    (a, b), (c, d) = img.to_page(min(x0, x1), min(y0, y1)), img.to_page(max(x0, x1), max(y0, y1))
    with pymupdf.open(str(work / SUBMISSION)) as doc:
        pg = doc[page - 1]
        r = pg.rect
        clip = pymupdf.Rect(r.x0 + a / 1000 * r.width, r.y0 + b / 1000 * r.height,
                            r.x0 + c / 1000 * r.width, r.y0 + d / 1000 * r.height) & r
        if clip.is_empty:
            raise ValueError("המלבן מחוץ לעמוד")
        scale = ZOOM_SIDE / max(clip.width, clip.height)
        path = work / f"zoom_p{page}.png"
        pg.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=clip).save(str(path))
    return {"image": str(path.resolve())}


# ---------- שורת הפקודה ----------
def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    try:
        if cmd == "prepare" and len(args) >= 2:
            out = prepare(Path(args[0]), [Path(a) for a in args[1:]])
        elif cmd == "rules" and len(args) <= 1:
            # עם מחוון (תיקיית מטלה או rubric.json): ההוראות והסכמה של המטלה הזו, עם ה-grading_options שלה
            ctx = context(Path(args[0])) if args else None
            print(grade.system_for(ctx))
            print("\nמבנה התשובה (JSON schema):")
            out = grade.schema_for(ctx)
        elif cmd == "rubric" and len(args) == 1:
            out = rubric(Path(args[0]))
        elif cmd == "mark" and len(args) >= 4 and set(args[4:]) <= {"--no-zoom", "--all-pages-read"}:
            out = mark(*(Path(a) for a in args[:4]), ask=None if "--no-zoom" in args[4:] else zoom_ask,
                       all_read="--all-pages-read" in args[4:])
        elif cmd == "grade" and len(args) >= 3 and set(args[3:]) <= {"--no-zoom", "--all-pages-read"}:
            out = auto(*(Path(a) for a in args[:3]), zoom=None if "--no-zoom" in args[3:] else zoom_ask,
                       all_read="--all-pages-read" in args[3:])
        elif cmd == "zoom" and len(args) in (2, 6):
            out = zoom(Path(args[0]), int(args[1]), [float(a) for a in args[2:]] or None)
        elif cmd == "preview" and len(args) >= 2:
            out = preview(Path(args[0]), Path(args[1]), [int(a) for a in args[2:]] or None)
        else:
            print(__doc__)
            return 1
    except grade.NoRubric as e:
        print(str(e), file=sys.stderr)
        return 2
    except PagesNotRead as e:
        print(str(e), file=sys.stderr)
        return 3
    except (grade.GradingError, OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 1
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if cmd in ("prepare", "mark") and grade._archive() is None:
        print("warning: no Hebrew font found on this computer; the notes may not show", file=sys.stderr)
    if cmd in ("mark", "grade") and isinstance(out, dict) and out.get("hold"):
        print(out["hold"], file=sys.stderr)
        return 4
    return 0
