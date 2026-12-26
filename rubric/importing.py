"""מחוון שכבר קיים (PDF, תמונה, Word, Markdown או טקסט) נכנס לאתר כטיוטה: תמלול מילה במילה, בדיקה של Python והשוואה לניקוד
של המטלה, ומסירה עם הקובץ המקורי (item 18).

1. `save_source` שומרת את הקובץ שהועלה ב-`Draft/Source/` (שם בלי נתיב, סוגים מוכרים וגודל סביר) ופותחת טיוטה בשלב
   "importing". טיוטה קיימת לא נדרסת: רק עם `restart` היא עוברת הצידה (`draft.set_aside`, `Working notes/Earlier drafts/`).
2. `run_import` רצה מהחוט של עבודת הרקע ומחזיקה את המטלה (`draft.holding`): PDF או תמונה הופכים לתמונות עמודים
   (`build.pages`), Word עובר ב-`grade.docx_text` ו-`.md`/`.txt` נמסרים כ-`source.txt`. ריצה אחת של Claude (ההוראות הן
   `references/brief-rubric-from-pdf.md` של מפעל הסקילים ופסקה שמחליפה את שלבי הכתיבה שלו: התפקיד רק מחזיר טקסט) מחזירה את
   ה-Markdown, טבלת הניקוד, כל `[?]` והסך. הכול עובר `privacy.scrub` עם שמות העבודות של המטלה לפני שנכתב. אחר כך Python
   מריץ את `rubric_lint` על תיקייה זמנית (ה-Rubric.md, והפרטים עם `rubric.questions` מהנקודות שהותאמו: ההכרעה P21), ושאלות
   פתוחות, סתירות וסעיפים בלי שורות שלו, ופריטי ה-`unsure` של התמלול, נכנסים לדילמות (`lint`, `import`). הטיוטה מסתיימת ב-step
   "dilemmas", `rendered_from = "imported"`: `Rubric.md` הוא התמלול, `Rubric.pdf` הוא ה-PDF שהועלה (רק כשהמקור PDF);
   `rendered_md`/`rendered_pdf` הם ה-sha256 שלהם (`draft.rendered_hashes`), ושמירת טקסט (`save_text`) מעדכנת את `rendered_md`.
3. `import_points` מפרקת את הניקוד לשאלות ולסעיפים ו-`match_points` מתאימה אותו לתוויות של המטלה בכללים של `deliver.label_matches` (המיפוי היחיד: שם
   מלא, ואחריו סוף התווית אחרי רווח, "8א" של "וקטורים 8א"; תווית שמתאימה ליותר משאלה אחת נדחית). תווית שלא התאימה לכלום, או
   התאימה לשתיים, חוסמת אישור (`refuse_unmatched`, וגם `review`, מיד אחרי הייבוא ואחרי כל שמירה של הטקסט). ערך שונה מהפרטים
   אינו חסימה: האישור עובר דרך `PointsChange` ו"כן" של אדם (Task 6). מטלה שאין לה עדיין שאלות בפרטים (או שאין להן ניקוד, או
   שהן לא מחולקות לסעיפים) מקבלת אותן מהמחוון באישור (`as_rubric` → `deliver.new_rows`): מי שיש לו מחוון לא מקליד אותו שוב.
4. `save_text` שומרת עריכה של ה-Rubric.md (מנוקה משמות) וקוראת מחדש את טבלת הניקוד שבו.

הקובץ המקורי נמסר ל-`Working notes/Imported/` (`deliver.from_draft`). `Assignment details.json` לא נכתב מכאן אף פעם, אלא במסירה (`deliver`).
"""
from __future__ import annotations

import copy
import json
import math
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from grading import claude_jobs, grade
from moodle import atomic, paths

from . import build, deliver, dilemmas, draft, edit, import_points, privacy, schemas, skill

ACCEPT = {".pdf", ".png", ".jpg", ".jpeg", ".docx", ".md", ".txt"}
MAX_BYTES = 30_000_000
MAX_TEXT = 500_000                      # תווים בטקסט של מחוון שנשמר מהמסך
KIND = edit.IMPORTED                    # "imported": ה-kind של State.json ו-`rendered_from` של טיוטה מיובאת
INFO = "Import.json"                    # בטיוטה: מה שהתמלול החזיר ({source, points, unsure, total}), מספרים ותוויות בלבד
BRIEF = "brief-rubric-from-pdf.md"
ANCHORS = ("Rubric.md", "[?]", "rubric_lint.py")        # מה שהפסקה שלמטה מחליפה: נעלם מההוראות = SkillChanged
OVERRIDE = """

---

**This run overrides the writing steps above (steps 2 and 3, and the lint of step 4).** Do not write any file and do not run any \
script: Python writes the files and runs `rubric_lint.py` after you answer. Read the file as step 1 says (the page images are in \
`pages/`, or the whole text is `source.txt`). Return the structured answer:
- `markdown`: the whole `Rubric.md` of step 2, word for word, with the points table first;
- `points`: that points table as `{label, points}`, one entry per question or section that has its own points, the label exactly \
as the rubric writes it;
- `unsure`: every `[?]` you wrote, one line each saying where it is and what is unclear (an empty list when there is none);
- `total`: the total points the rubric states.
No student name, ID number or email in any of it.
"""

NO_NAME = "חסר שם לקובץ"
BAD_TYPE = "סוג הקובץ {ext} לא נתמך. אפשר: {accept}"
TOO_BIG = f"הקובץ גדול מדי (עד {MAX_BYTES // 1_000_000} MB)"
EMPTY_FILE = "הקובץ ריק"
HAS_DRAFT = ("כבר יש טיוטה של המחוון. ייבוא פותח טיוטה חדשה: מי שרוצה, מתחיל מחדש, והטיוטה הקיימת עוברת הצידה "
             "(Working notes/Earlier drafts) ולא נמחקת")
NOT_IMPORTING = "אין ייבוא שמחכה לריצה: מעלים את הקובץ מההתחלה"
NOT_IMPORTED = "הטיוטה הזו לא יובאה מקובץ"
STILL_RUNNING = "הייבוא עוד לא הסתיים: מחכים לו, או מעלים את הקובץ מחדש"
EMPTY_TEXT = "המחוון ריק: אין מה לשמור"
TOO_LONG = f"הטקסט ארוך מדי (עד {MAX_TEXT:,} תווים)"
UNREADABLE = "הקובץ לא נקרא כמסמך תקין. מעלים אותו שוב, או בוחרים קובץ אחר"
EMPTY_SOURCE = "בקובץ אין טקסט"
EMPTY_ANSWER = "התמלול חזר ריק: לא נשמר כלום. אפשר להעלות שוב"
LINK = "הניקוד והשאלות של המטלה נקבעים במסך 'פרטי המטלה' (#details)"
REIMPORT = ("זה מחוון מיובא: אין לו טבלה לפתוח ולא סבב הערות. מחוון מיובא משתנה בייבוא מחדש: מעלים את הקובץ החדש "
            "ואחרי האישור הוא מחליף את הנוכחי")
NO_ROUND = "במחוון מיובא אין סבב ועדה: מתקנים את הטקסט של המחוון, שומרים, ואז מסירים את ההערה"
LOG_LINE = "- יובא מ-{source} ({by}, {date})"


def delivered_import(a_dir: Path) -> bool:
    """האם המחוון שנמסר (ואושר או ממתין) הוא מחוון מיובא: יש קובץ מקור ב-`Working notes/Imported/` ואין `rubric.json` שנבנה אחריו
    (מסירה של מחוון מיובא מעבירה את ה-`rubric.json` הקודם לארכיון). לא מתאים אז לפתיחה לעריכה ולסבב הערות."""
    folder = draft.notes_dir(Path(a_dir)) / "Imported"
    has_file = folder.is_dir() and any(p.is_file() for p in folder.iterdir())
    return has_file and not (draft.notes_dir(Path(a_dir)) / paths.RUBRIC_JSON).is_file()


def _clean(x: float) -> int | float:
    return int(x) if float(x).is_integer() else float(x)


def _fmt(x) -> str:
    return str(_clean(x))


# ---------- the upload ----------
def _safe_name(name) -> str:
    """שם הקובץ בלי נתיב ובלי תווים שאסורים בשם; ValueError אם אין שם או שהסוג לא מוכר."""
    if not isinstance(name, str):
        raise ValueError(NO_NAME)
    base = re.split(r"[\\/]", name)[-1]
    base = re.sub(r"[\x00-\x1f<>:\"|?*]", "_", base).strip().strip(".").strip()
    if base in ("", ".", ".."):
        raise ValueError(NO_NAME)
    path = Path(base)
    if path.suffix.lower() not in ACCEPT or not path.stem.strip():
        raise ValueError(BAD_TYPE.format(ext=path.suffix.lower() or base, accept=", ".join(sorted(ACCEPT))))
    return path.stem[:100] + path.suffix


def check_upload(name, size: int) -> str:
    """השם המנוקה של קובץ שמותר להעלות; ValueError (בעברית) כשהסוג לא מוכר, הוא ריק או גדול מדי."""
    safe = _safe_name(name)
    if size <= 0:
        raise ValueError(EMPTY_FILE)
    if size > MAX_BYTES:
        raise ValueError(TOO_BIG)
    return safe


def save_source(a_dir: Path, name: str, data: bytes, by: str, *, restart: bool = False) -> Path:
    """שומרת את הקובץ שהועלה ב-`Draft/Source/` ופותחת טיוטה מיובאת בשלב "importing". הקובץ נבדק לפני שנכתב כל דבר.
    טיוטה קיימת (גם תיקייה בלי State.json) לא נדרסת: בלי `restart` זו `ValueError`, ועם `restart` היא עוברת הצידה. `draft.Busy`
    או `draft.Conflict` כשמישהו אחר מחזיק את המטלה. מחזירה את נתיב הקובץ."""
    a_dir = Path(a_dir)
    safe = check_upload(name, len(data))
    with draft.writing(a_dir):
        if draft.read_state(a_dir) is not None or draft.draft_dir(a_dir).exists():
            if not restart:
                raise ValueError(HAS_DRAFT)
            draft.set_aside(a_dir)
        target = draft.draft_dir(a_dir) / draft.SOURCE / safe
        atomic.write_atomic(target, data)
        draft.write_state(a_dir, kind=KIND, step="importing", by=by, source=safe,
                          opened_at=datetime.now().isoformat(timespec="seconds"))
    return target


# ---------- the points against the assignment's ----------
def match_points(points: list[dict], labels: list[str]) -> tuple[dict[str, float], list[str]]:
    """(`matched`, `unmatched`): `matched` תווית של המטלה -> הניקוד שהמחוון נותן לה, `unmatched` התוויות של המחוון (כמו
    שנכתבו, בסדר שלהן) שלא התאימו לשאלה אחת בדיוק. הכללים הם של `deliver.label_matches`, לא חיתוך מחרוזות משלנו."""
    got = import_points.resolve(import_points.questions(points)[0], labels)
    return ({r["match"]: r["points"] for r in got if r["match"]}, [r["label"] for r in got if not r["match"]])


# ---------- reading and writing the draft ----------
def _names(a_dir: Path) -> list[str]:
    """כל השמות (ובסדר הפוך) של עבודות המטלה, מטבלת המפתח: מה ש-`privacy.scrub` מוחקת מטקסט שהתמלול כתב."""
    return sorted({n for names in grade.student_names(a_dir).values() for n in names}, key=len, reverse=True)


def _info(a_dir: Path) -> dict:
    info = atomic.read_json(draft.draft_dir(a_dir) / INFO)
    return info if isinstance(info, dict) else {}


def _state(a_dir: Path) -> dict:
    state = draft.read_state(a_dir)
    if state is None or state.get("kind") != KIND:
        raise ValueError(NOT_IMPORTED)
    return state


def _valid_points(raw) -> list[dict]:
    out = []
    for p in raw if isinstance(raw, list) else []:
        try:
            value = float(p.get("points"))
        except (AttributeError, TypeError, ValueError):
            continue
        if math.isfinite(value) and value >= 0 and isinstance(p.get("label"), str):
            out.append({"label": p["label"].strip(), "points": _clean(value)})
    return out


_TABLE_ROW = re.compile(r"^\s*\|(.+)\|\s*$")
_NUMBER = re.compile(r"\d+(\.\d+)?")


def table_rows(markdown: str) -> list[dict]:
    """טבלת הניקוד של ה-Rubric.md: הטבלה הראשונה שיש בה שורה `| תווית | מספר |` (כל כותרת: "נק'", "ניקוד", "Points"), כל שורות
    הניקוד שלה בסדר, בלי שורת הסך. זו אותה קריאה ש-`grade.pedagogy_points` עושה (התא הראשון הוא התווית, השני מספר), כדי שמה שנבדק
    כאן הוא מה שהבדיקה תקרא. ריקה כשאין טבלה כזו."""
    blocks: list[list[list[str]]] = [[]]
    for line in markdown.splitlines():
        m = _TABLE_ROW.match(line)
        if m:
            blocks[-1].append([c.strip().strip("*").strip().strip("`").strip() for c in m.group(1).split("|")])
        elif blocks[-1]:
            blocks.append([])
    for block in blocks:
        rows = [{"label": c[0], "points": _clean(float(c[1]))} for c in block
                if len(c) >= 2 and c[0] and _NUMBER.fullmatch(c[1]) and "סה" not in c[0] and c[0].lower() != "total"]
        if rows:
            return rows
    return []


def _points_confirmed(a_dir: Path, labels: list[str]) -> bool:
    """האם הניקוד של כל שאלה כבר נקבע שלא מהטבלה שבתיקייה הפדגוגית: במכוון, או בפרטי המטלה אחרי שאדם אישר אותו
    (`points_confirmed`). אז בדיקה בלי טבלת ניקוד במחוון המיובא קוראת את הניקוד משם."""
    key = grade.official_key(a_dir)
    if key and all(key.points.get(label) for label in labels):
        return True
    details = grade.read_details(a_dir) or {}
    return bool(details.get("points_confirmed")) and all(edit._source(a_dir, label) != edit.TABLE for label in labels)


def _questions(a_dir: Path) -> tuple[list[dict], list[dict], list[str]]:
    """(השאלות של המחוון עם הסעיפים שלהן, השורות של הטבלה כמו שהן, מה שסותר בהן): הטבלה של ה-Rubric.md השמור קובעת
    (אותו קוראת הבדיקה), והסעיפים שהתמלול פירט נכנסים כשהם מסתכמים אליה (`import_points.merged`)."""
    md = draft.draft_dir(a_dir) / paths.RUBRIC_MD
    rows = table_rows(md.read_text(encoding="utf-8-sig")) if md.is_file() else []
    qs, problems = import_points.merged(rows, _valid_points(_info(a_dir).get("points")))
    return qs, rows, problems


def as_rubric(a_dir: Path) -> dict | None:
    """הניקוד של הטיוטה המיובאת בצורת rubric.json (`{"questions": [...]}`), למסירה ולעבודות לדוגמה: מחוון מיובא קובע את השאלות,
    הסעיפים והניקוד בפרטי המטלה כמו מחוון שנבנה. None לטיוטה שאינה מיובאת, או בלי טבלת ניקוד."""
    a_dir = Path(a_dir)
    state = draft.read_state(a_dir)
    if state is None or state.get("kind") != KIND:
        return None
    qs, rows, _ = _questions(a_dir)
    return import_points.as_rubric(qs, deliver.assignment_labels(a_dir)) if rows else None


def review(a_dir: Path) -> dict:
    """מה שמסך האישור של מחוון מיובא מציג, ומה חוסם: {kind, step, source, markdown, points: [{label, points, match}],
    now: {תווית: ניקוד היום}, writes: השאלות והניקוד שהאישור יכתוב בפרטי המטלה או None, unmatched, unsure, problems (חוסמים),
    warnings, pdf}. הניקוד של התוויות שלא התאימו נשאר, כדי שהמסך יראה אותן; מטלה שאין לה עדיין שאלות (`now` ריק) מקבלת אותן
    מהמחוון. `ValueError` כשהטיוטה אינה מיובאת."""
    a_dir = Path(a_dir)
    state = _state(a_dir)
    info = _info(a_dir)
    folder = draft.draft_dir(a_dir)
    md = folder / paths.RUBRIC_MD
    markdown = md.read_text(encoding="utf-8-sig") if md.is_file() else ""
    labels = deliver.assignment_labels(a_dir)
    now = edit.question_points(a_dir) if labels else {}
    qs, rows, problems = _questions(a_dir)                              # the saved Rubric.md is the truth: grading reads this file
    writes = deliver.new_rows(a_dir, None, import_points.as_rubric(qs, labels)) if rows and not problems else None
    fresh = not labels and writes is not None                           # no questions yet: the approval writes them, there is nothing to match
    got = ([{**row, "match": row["label"], "why": ""} for row in writes] if fresh
           else import_points.resolve(qs, labels or [deliver.WHOLE]))
    matched = {r["match"] for r in got if r["match"]}
    problems += [r["why"] for r in got if r["why"]]
    if writes is None:
        reads = grade.pedagogy_points(markdown, labels)                 # points that live only in the table: what grading will read from it
        for r in got:
            if r["match"] and edit._source(a_dir, r["match"]) == edit.TABLE and abs(reads.get(r["match"], -1.0) - float(r["points"])) > 1e-9:
                problems.append(f"{r['label']}: בטבלה {_fmt(r['points'])}, אבל הבדיקה תקרא "
                                f"{_fmt(reads[r['match']]) if r['match'] in reads else 'כלום'} מה-Rubric.md (שורה אחרת באותו שם קובעת): מתקנים בטקסט")
    odd = import_points.differ(rows, _valid_points(info.get("points"))) if info and state.get("step") != "importing" else []
    if odd:
        problems.append(f"הניקוד שהתמלול החזיר שונה מהטבלה שב-Rubric.md ({'; '.join(odd)}): מתקנים את הטבלה בטקסט ושומרים")
    warnings = []
    if not rows:
        if labels and _points_confirmed(a_dir, labels):
            warnings.append("אין טבלת ניקוד במחוון המיובא: הבדיקה תקרא את הניקוד מפרטי המטלה (שאושר)")
        else:
            problems.append(f"אין טבלת ניקוד במחוון המיובא, והניקוד של המטלה עוד לא אושר: מוסיפים טבלה בטקסט, או מאשרים את הניקוד. {LINK}")
    else:
        warnings += [f"{label} בפרטי המטלה ואין לו שורה במחוון המיובא" for label in now if label not in matched]
    stated, summed = info.get("total"), sum(float(q["points"] or 0) for q in qs)
    if isinstance(stated, (int, float)) and not isinstance(stated, bool) and got and abs(float(stated) - summed) > 1e-9:
        warnings.append(f"סכום הניקוד בטבלה ({_fmt(summed)}) שונה מהסך שהמחוון אומר ({_fmt(stated)})")
    top = grade.load_context(a_dir, send_solution=False).max_grade
    if fresh and abs(summed - top) > 1e-9:
        warnings.append(f"סכום הניקוד במחוון ({_fmt(summed)}) שונה מהציון המרבי של המטלה ({_fmt(top)}): הציון יחושב באופן יחסי")
    return {"kind": KIND, "step": state.get("step"), "source": state.get("source") or info.get("source") or "",
            "markdown": markdown, "noTable": not rows,
            "points": [{"label": r["label"], "points": r["points"], "match": r["match"]} for r in got], "now": now, "writes": writes,
            "unmatched": [r["label"] for r in got if not r["match"]],
            "unsure": [u for u in info.get("unsure") or [] if isinstance(u, str)], "problems": problems,
            "warnings": warnings, "pdf": (folder / paths.RUBRIC_PDF).is_file()}


def refuse_unmatched(a_dir: Path) -> None:
    """`deliver.NotDelivered` כשהייבוא לא הסתיים או כשיש תווית במחוון שלא מתאימה לשאלה אחת של המטלה (שם אותה, ומפנה למסך
    פרטי המטלה). ערך שונה מהפרטים לא נעצר כאן: הוא `PointsChange` במסירה."""
    state = _state(Path(a_dir))
    if state.get("step") == "importing":
        raise deliver.NotDelivered(STILL_RUNNING)
    try:
        got = review(a_dir)
    except ValueError as e:
        raise deliver.NotDelivered(str(e)) from e
    if got["problems"]:
        raise deliver.NotDelivered("\n".join([*got["problems"], LINK]))


def save_text(a_dir: Path, markdown: str, by: str) -> dict:
    """שומרת עריכה של ה-Rubric.md של טיוטה מיובאת (בלי שמות, מיילים ומספרי זהות) וקוראת מחדש את טבלת הניקוד שבו; מחזירה
    `review`. שמירה שעדיין יש בה תווית שלא התאימה נשמרת וקובעת `unmatched`: כך מתקנים אותה. `ValueError` על טקסט ריק או ארוך
    מדי, טיוטה שאינה מיובאת, או ייבוא שעוד רץ."""
    a_dir = Path(a_dir)
    if not isinstance(markdown, str) or not markdown.strip():
        raise ValueError(EMPTY_TEXT)
    if len(markdown) > MAX_TEXT:
        raise ValueError(TOO_LONG)
    if _state(a_dir).get("step") == "importing":
        raise ValueError(STILL_RUNNING)
    text = privacy.scrub(markdown.replace("\r\n", "\n"), _names(a_dir)).strip() + "\n"
    found = import_points.flat(import_points.merged(table_rows(text), _valid_points(_info(a_dir).get("points")))[0])
    with draft.writing(a_dir):
        atomic.write_atomic(draft.draft_dir(a_dir) / paths.RUBRIC_MD, text)
        info = _info(a_dir)
        info["points"] = found                                   # the table of the saved text is the points now, also when it is gone
        info["total"] = _clean(sum(p["points"] for p in found)) if found else None
        atomic.write_json_atomic(draft.draft_dir(a_dir) / INFO, info)
        got = review(a_dir)
        draft.write_state(a_dir, edited_by=by, edited_at=datetime.now().isoformat(timespec="seconds"), unmatched=got["unmatched"],
                          rendered_md=draft.rendered_hashes(a_dir)["rendered_md"])       # the text saved here is the one to deliver
    return got


# ---------- the run ----------
def prompt() -> str:
    """ההוראות של התפקיד: `references/brief-rubric-from-pdf.md` של מפעל הסקילים כמו שהוא, ואחריו פסקה שמחליפה את שלבי
    הכתיבה שלו. `SkillChanged` כשהקובץ חסר או שאחד העוגנים שהפסקה מחליפה נעלם ממנו."""
    path = skill.FACTORY / "references" / BRIEF
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as e:
        raise skill.SkillChanged(f"מפעל הסקילים השתנה: הקובץ references/{BRIEF} לא נקרא ({type(e).__name__})") from e
    for anchor in ANCHORS:
        if anchor not in text:
            raise skill.SkillChanged(f'מפעל הסקילים השתנה: ב-references/{BRIEF} חסר הנוסח "{anchor}", שהייבוא מחליף סביבו')
    return text.rstrip() + OVERRIDE


def _inputs(source: Path, scratch: Path) -> list[Path]:
    """מה שהתפקיד קורא: תיקיית `pages/` של תמונות (PDF או תמונה) או `source.txt` (Word, Markdown, טקסט)."""
    ext = source.suffix.lower()
    if ext in (".pdf", ".png", ".jpg", ".jpeg"):
        try:
            made = build.pages(source, scratch / "pages")
        except (RuntimeError, ValueError) as e:             # pymupdf's FileDataError is a RuntimeError
            raise ValueError(UNREADABLE) from e
        if not made:
            raise ValueError(UNREADABLE)
        return [scratch / "pages"]
    text = grade.docx_text(source.read_bytes()) if ext == ".docx" else source.read_text(encoding="utf-8-sig", errors="replace")
    if not text.strip():
        raise ValueError(EMPTY_SOURCE)
    (scratch / "source.txt").write_text(text, encoding="utf-8", newline="\n")
    return [scratch / "source.txt"]


def lint_dilemmas(report: dict, names=(), qmap: dict | None = None) -> list[dict]:
    """הדילמות שדוח של `rubric_lint` מעלה (source "lint"): שאלה פתוחה של הקורס, סתירה, וסעיף עם ניקוד בלי שורות. כל נוסח
    עובר `privacy.scrub`. `qmap`: התווית שהבדיקה קיבלה ("11") -> התווית של המטלה ("קבוצות 11"), לשדה `q` של הדילמה."""
    out: list[dict] = []

    def add(q: str, text: str) -> None:
        text = privacy.scrub(text, names).strip()
        if text:
            out.append({"source": "lint", "q": q, "text": text})
    for q in report.get("questions") or []:
        if q.get("state") == "open":
            add("", str(q.get("what") or ""))
    for c in report.get("contradictions") or []:
        add("", f"{c.get('what', '')} (שורה {c['line']} במחוון)" if c.get("line") else str(c.get("what") or ""))
    for label in report.get("sections_without_rows") or []:
        add((qmap or {}).get(str(label), str(label)), f"בסעיף {label} יש ניקוד ואין שורות טעות שהבדיקה מזהה: חסרות במחוון, או כתובות בלי מזהה לשורה (למשל 9א.1)")
    return out


def _lint(a_dir: Path, markdown: str, points: list[dict]) -> dict:
    """`rubric_lint.lint` על תיקייה זמנית (מחוץ ל-OneDrive): `פדגוגי/Rubric.md` ועותק של פרטי המטלה שה-`rubric.questions` שלו הן
    הנקודות שהותאמו (P21: בלי זה `sections_without_rows` לא יכולה לצאת), בתוויות שה-lint יכול להשוות למזהי שורות ("11" של
    "קבוצות 11"): `points` כבר בתוויות האלה (`_lint_points`)."""
    lint = skill.load("rubric_lint")
    with tempfile.TemporaryDirectory(prefix="rubric-lint-", ignore_cleanup_errors=True) as tmp:
        folder = Path(tmp)
        (folder / "פדגוגי").mkdir()
        (folder / "פדגוגי" / paths.RUBRIC_MD).write_text(markdown, encoding="utf-8", newline="\n")
        details = copy.deepcopy(grade.read_details(a_dir) or {})
        details["rubric"] = {"questions": [{"label": p["label"], "points": p["points"]} for p in points]}
        (folder / paths.INFO).write_text(json.dumps(details, ensure_ascii=False), encoding="utf-8", newline="\n")
        return lint.lint(folder)


def _lint_points(qs: list[dict], labels: list[str]) -> tuple[list[dict], dict[str, str]]:
    """הניקוד בתוויות שמזהי השורות של ה-lint מתחילים בהן ("11", "8א": החלק האחרון של תווית המטלה, ובלי שאלות במטלה זו של
    המחוון), ומיפוי חזרה לתווית המטלה."""
    points, back = [], {}
    for r in import_points.resolve(qs, labels) if labels else [{**p, "match": p["label"]} for p in import_points.flat(qs)]:
        if r["match"]:
            tail = r["match"].split()[-1]
            points.append({"label": tail, "points": r["points"]})
            back[tail] = " / ".join(filter(None, [back.get(tail), r["match"]]))
    return points, back


def _sanitized(answer: dict, names) -> tuple[str, list[dict], list[str], float]:
    markdown = privacy.scrub(str(answer.get("markdown") or ""), names).strip()
    if not markdown:
        raise ValueError(EMPTY_ANSWER)
    points = _valid_points(answer.get("points"))
    for p in points:
        p["label"] = privacy.scrub(p["label"], names).strip()
    unsure = [u for u in (privacy.scrub(str(x), names).strip() for x in answer.get("unsure") or []) if u]
    total = answer.get("total")
    total = _clean(float(total)) if isinstance(total, (int, float)) and not isinstance(total, bool) and math.isfinite(total) else None
    return markdown + "\n", points, unsure, total


def run_import(a_dir: Path, source: Path, job: claude_jobs.Job, *, by: str,
               role=claude_jobs.run_role) -> dict:
    """תמלול של `source` (הקובץ ש-`save_source` שמרה) והטיוטה המיובאת: ראו את ראש הקובץ. רצה מהחוט של עבודת הרקע ומחזיקה
    את המטלה; התפקיד רק מחזיר טקסט, וכל כתיבה כאן. מחזירה {"unmatched": [...], "unsure": n, "dilemmas": n}. `ValueError` (אין
    ייבוא שמחכה, קובץ שלא נקרא או תמלול ריק; תמלול בלי טבלת ניקוד נשמר, וה-review אומר זאת), `claude_jobs.RoleFailed`, `draft.Busy` / `draft.Conflict`,
    `skill.SkillChanged`; הטיוטה נשארת ב-"importing" ואדם מעלה שוב או זורק אותה."""
    a_dir, source = Path(a_dir), Path(source)
    with draft.holding(a_dir) as lock:
        state = draft.read_state(a_dir)
        if state is None or state.get("kind") != KIND or state.get("step") != "importing":
            raise ValueError(NOT_IMPORTING)
        names = _names(a_dir)
        labels = deliver.assignment_labels(a_dir)
        instructions = prompt()
        job.step("import", 0, 1, "מתמללים את המחוון מילה במילה")
        scratch = Path(tempfile.mkdtemp(prefix="rubric-import-")).absolute()
        try:
            inputs = _inputs(source, scratch)
            answer = role(instructions, inputs, schemas.IMPORT, model=build.SONNET, tools="Read", purpose="rubric-import")
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        draft.keep(lock)
        markdown, points, unsure, total = _sanitized(answer, names)
        qs, _ = import_points.merged(table_rows(markdown), points)      # a transcription with no table is still saved: the review says so (never thrown away)
        job.step("lint", 0, 1, "בודקים את המחוון מול הפרטים")
        lint_points, back = _lint_points(qs, labels)
        try:
            found = lint_dilemmas(_lint(a_dir, markdown, lint_points), names, back)
        except (SystemExit, OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            found = [{"source": "lint", "q": "", "text": f"בדיקת המחוון (rubric_lint) לא רצה ({type(e).__name__}): קוראים את המחוון בעצמם"}]
        found += [{"source": "import", "q": "", "text": u} for u in unsure]
        job.step("draft", 0, 1, "שומרים את הטיוטה")
        folder = draft.draft_dir(a_dir)
        with draft.writing(a_dir):
            atomic.write_atomic(folder / paths.RUBRIC_MD, markdown)
            if source.suffix.lower() == ".pdf":
                atomic.write_atomic(folder / paths.RUBRIC_PDF, source.read_bytes())
            atomic.write_json_atomic(folder / INFO, {"source": state.get("source"), "points": points, "unsure": unsure,
                                                     "total": total if total is not None else _clean(sum(p["points"] for p in points))})
            log = folder / paths.RUBRIC_LOG
            line = LOG_LINE.format(source=privacy.scrub(str(state.get("source")), names), by=by, date=f"{datetime.now():%Y-%m-%d}")
            old = log.read_text(encoding="utf-8-sig") if log.is_file() else ""
            atomic.write_atomic(log, old.rstrip("\n") + ("\n" if old.strip() else "") + line + "\n")
            added = dilemmas.add(a_dir, found)
            unmatched = review(a_dir)["unmatched"]
            draft.write_state(a_dir, kind=KIND, step="dilemmas", rendered_from=KIND, unmatched=unmatched,
                              imported_at=datetime.now().isoformat(timespec="seconds"), **draft.rendered_hashes(a_dir))
        job.step("draft", 1, 1, "הטיוטה מוכנה")
        return {"unmatched": unmatched, "unsure": len(unsure), "dilemmas": len(added)}
