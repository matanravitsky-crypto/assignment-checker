"""עורך הטבלה של הטיוטה, פתיחה מחדש ואישור (item 15).

`save_table` שומרת את `rubric.json` של הטיוטה ובונה ממנו מחדש את `Rubric.md` ואת `Rubric.pdf`; `check_table` אומרת מה
בטבלה חוסם ומה רק מזהיר. אישור (`approve`) מוסר את הטיוטה דרך הפונקציה האחת (`deliver.deliver`), כותב את שורת האישור
אחרי שורת "נמסר", מוחק את עמודי ההגשות מהמחשב וזורק את הטיוטה.

**חוסם ומזהיר** (`check_table` מחזירה `(חוסם, מזהיר)`): חוסם = שגיאות המאמת של הסקיל; שאלה בטבלה שאין לה שאלה במטלה;
תווית של הבדיקה ששתי שאלות בטבלה מתאימות לה; סך של שאלה שונה מהניקוד כשהניקוד מגיע מהמכוון הרשמי (המסירה לא תעבור
אותו). מזהיר = סך של שאלה (או סעיף) שונה מהניקוד היום (פרטי המטלה או מחוון שנמסר): הטבלה נשמרת, והניקוד משתנה רק
באישור, אחרי `PointsChange` וה"כן" של אדם; וגם סעיף בטבלה שאין לו תווית בבדיקה, ותווית שאין לה סעיף בטבלה (`coverage`).

**מה הטבלה בנויה ממנו** נקבע בקובץ אחד: ה-PDF וה-`Rubric.md` נבנים מ-`rubric.json` ורק ממנו, ו-`State.json` זוכר ממה
(`rendered_from` = ה-sha של `rubric.json` שנבנה, או "imported" לטיוטה מיובאת). אישור מסרב כש-`rendered_from` אינו הטבלה
כמו שהיא עכשיו, כדי שלא יימסר `Rubric.md` שאינו הטבלה שנערכה. מי שכותב את הקבצים רושם גם את ה-sha256 שלהם
(`rendered_md`, `rendered_pdf`: `draft.rendered_hashes`, Ruling F2-render-hash), ואישור מסרב גם כשהקבצים שבמחשב הזה אינם
אלה (`SYNCING`: OneDrive הביא את State.json ואת rubric.json ועוד לא את ה-Rubric.md החדש). State.json בלי ה-sha256 האלה
(מלפני הכלל) נבדק כמו קודם, לפי `rendered_from` בלבד.

**החזקות הן לחוט**: `approve` נקראת מהחוט של עבודת הרקע ולוקחת את `draft.holding` בעצמה.
"""
from __future__ import annotations

import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Callable

from grading import grade
from moodle import atomic, paths

from . import deliver, draft, pdf, work

APPROVED_LINE = "- מאושר ({by}, {date})"        # ביומן השינויים, אחרי "- נמסר"; draft.approved_after_delivery קורא אותה
STEPS = ("dilemmas", "samples", "approve")      # השלבים שאדם יכול לעבור אליהם במסך
KEY, DETAILS, TABLE = "מכוון המרצה", "פרטי המטלה", "מכוון"     # מאיפה הניקוד של שאלה מגיע היום (D6)
IMPORTED = "imported"
NO_DRAFT = "אין טיוטה לערוך: פותחים טיוטה קודם"
STALE = ("ה-PDF וה-Rubric.md של הטיוטה לא נבנו מהטבלה האחרונה (הבנייה האחרונה נכשלה או לא רצתה): "
         "בונים אותם שוב מהמסך לפני האישור")
CHANGED = "הטבלה השתנתה בזמן שה-PDF נבנה: הבנייה של הטבלה החדשה היא הקובעת"
NO_ROWS = ("בפרטי המטלה אין שאלות, והשאלות והניקוד נלקחים מהטבלה, אבל אי אפשר לקחת אותם ממנה: לכל שאלה צריך שם אחר, ולכל סעיף "
           "אות אחרת וניקוד שלם או בחצאים")
NOTHING_DELIVERED = "אין מכוון שנמסר, ולכן אין מה לאשר: מוסרים טיוטה"
ALREADY = "המכוון כבר מאושר"
IMPORTED_TEXT = "מכוון מיובא נערך כטקסט (Rubric.md), לא כטבלה: אין לו rubric.json"
SYNCING = ("הטיוטה עוד מסתנכרנת ממחשב אחר: ה-Rubric.md או ה-Rubric.pdf שבמחשב הזה אינם אלה שנבנו. "
           "יש לחכות שהסנכרון יסתיים ולנסות שוב")


def _imported_check(a_dir: Path, state: dict | None) -> None:
    """טיוטה מיובאת (`importing.py`): הייבוא נגמר ואין בה תווית של המחוון שלא מתאימה לשאלה במטלה (`NotDelivered` אחרת). שאלה
    של `importing` ל-`edit` (הניקוד הנוכחי) ושל `edit` ל-`importing` (מה חוסם) היא מעגל: הייבוא כאן, בתוך הפונקציה."""
    if (state or {}).get("kind") == IMPORTED:
        from . import importing
        importing.refuse_unmatched(a_dir)


def _imported_points(a_dir: Path) -> dict | None:
    """הניקוד של טיוטה מיובאת בצורת rubric.json, למסירה (`deliver.deliver(points=...)`); None לטיוטה שנבנתה. ייבוא מעגלי כנ"ל."""
    from . import importing
    return importing.as_rubric(a_dir)


def _clean(x: float) -> int | float:
    return int(x) if float(x).is_integer() else float(x)


def _fmt(x: float) -> str:
    return str(_clean(x))


def _questions(a_dir: Path) -> list:
    try:
        return grade.load_context(a_dir, send_solution=False).questions
    except grade.GradingError as e:
        raise ValueError(str(e)) from e


def question_points(a_dir: Path) -> dict[str, float]:
    """הניקוד של כל שאלה כמו שהבדיקה משתמשת בו עכשיו (`load_context(...).questions`): הפרטים שאושרו, המכוון, או מחוון שנמסר."""
    return {q.label: _clean(q.points) for q in _questions(a_dir)}


def table_points(a_dir: Path, r: dict | None) -> dict[str, float]:
    """`question_points`, ולמטלה שאין בפרטים שלה שאלות: השאלות של הטבלה `r` עצמה, כמו שהאישור יכתוב אותן בפרטים
    (`deliver.first_rows`), בלי ניקוד היום (0). כך טבלה שנבנתה בלי פרטי מטלה נבדקת ומוצגת לפי השאלות שלה."""
    if not isinstance(r, dict) or deliver.assignment_labels(a_dir):
        return question_points(a_dir)
    rows = deliver.first_rows(a_dir, r)
    return {row["label"]: 0 for row in rows} if rows else question_points(a_dir)


def _source(a_dir: Path, label: str) -> str:
    """מאיפה הבדיקה לוקחת היום את הניקוד של השאלה: המכוון, פרטי המטלה (`rubric.questions`), או המחוון שבתיקייה הפדגוגית."""
    key = grade.official_key(a_dir)
    if key and key.points.get(label):
        return KEY
    rubric = (grade.read_details(a_dir) or {}).get("rubric")
    for i, q in enumerate((q for q in (rubric.get("questions") if isinstance(rubric, dict) else None) or []
                           if isinstance(q, dict)), start=1):
        if str(q.get("label") or f"שאלה {i}") == label and q.get("points"):
            return DETAILS
    return TABLE


def _entries(r: dict) -> list[dict]:
    return [q for key in ("questions", "american") for q in (r.get(key) or []) if isinstance(q, dict)]


def _coverage(r: dict, labels: list[str]) -> list[str]:
    """Ruling L1c, מזהיר: אות של סעיף בשאלה שמתאימה ברמת הסעיף ואין לה תווית בבדיקה, ותווית של הבדיקה שאף שאלה או סעיף
    בטבלה לא קובעים (שתיהן לפי `deliver.label_matches`, המיפוי היחיד)."""
    lines: list[str] = []
    for q in _entries(r):
        got = deliver.label_matches(q, labels)
        if not any(m["section"] is not None for m in got):
            continue                                    # a question-level question has no section to miss
        n = str(q.get("n", "")).strip()
        for j, sec in enumerate(q.get("sections") or []):
            if not isinstance(sec, dict):
                continue
            for letter in deliver._letters(sec):
                if not any(m["section"] == j and m["letter"] == letter for m in got):
                    lines.append(f"סעיף {letter} של {n} במכוון ואין לו שאלה בפרטי המטלה")
    covered = deliver.rubric_points(r, labels)
    return lines + [f"{label} בפרטי המטלה ואין לו סעיף במכוון" for label in labels if label not in covered]


def coverage(a_dir: Path, r: dict) -> list[str]:
    """השורות של Ruling L1c שהטבלה מזהירה בהן (`check_table` מוסיפה אותן למזהירות): סעיף בטבלה שאין לו תווית בפרטי המטלה,
    ותווית בפרטי המטלה שאין לה סעיף בטבלה. ריקה לטבלה שהמאמת דוחה. המסך מציג אותן עם שאר האזהרות; עריכה במסך לא משנה
    אותן (אותיות ו-`n` לא נערכים שם)."""
    if pdf.problems(r):
        return []
    return _coverage(r, list(table_points(a_dir, r)))


def check_table(a_dir: Path, r: dict) -> tuple[list[str], list[str]]:
    """(חוסם, מזהיר) של טבלה: שורות בעברית, רשימה ריקה = אין. חוסם: שגיאות המאמת, שאלה שאין לה שאלה במטלה, תווית
    שיותר משאלה אחת בטבלה מתאימות לה ("8א מתאים ליותר משאלה אחת במחוון (...)", Ruling L1b), וסך שונה מהניקוד כשהמכוון
    הרשמי קובע אותו. מזהיר: סך של שאלה (או סעיף) שונה מהניקוד היום, לפי "<שאלה>: 45 בטבלה, 50 בפרטי המטלה" (או "במחוון",
    "במכוון"), ו-`coverage` (Ruling L1c). שאלה שאין לה היום ניקוד אינה שינוי (מחוון ראשון)."""
    blocking = list(pdf.problems(r))
    if blocking:
        return blocking, []
    now = table_points(a_dir, r)
    labels = list(now)
    own = not deliver.assignment_labels(a_dir)                # the details have no questions: an approval writes the table's own there
    if own and labels == [deliver.WHOLE]:
        return ([] if grade.read_grades(a_dir) else [NO_ROWS]), []
    for key in ("questions", "american"):
        for q in r.get(key) or []:
            if isinstance(q, dict) and not deliver.rubric_points({"questions": [q]}, labels):
                blocking.append(f"השאלה {str(q.get('n'))!r} שבטבלה לא מתאימה לאף שאלה של המטלה ({', '.join(labels)})")
    owners: dict[str, list[str]] = {}
    for q in _entries(r):
        for label in deliver.question_labels(q, labels):
            owners.setdefault(label, []).append(str(q.get("n", "")).strip())
    for label, ns in owners.items():
        if len(ns) > 1:
            blocking.append(f"{label} מתאים ליותר משאלה אחת במכוון ({', '.join(ns)})")
    warnings: list[str] = []
    for label, new in deliver.rubric_points(r, labels).items():
        if not now[label] or new == now[label]:
            continue
        source = _source(a_dir, label)
        line = f"{label}: {_fmt(new)} בטבלה, {_fmt(now[label])} ב{source}"
        if source == KEY:
            blocking.append(line + ": מכוון המרצה קובע את הניקוד, משנים קודם את מכוון המרצה")
        else:
            warnings.append(line)
    return blocking, warnings + _coverage(r, labels)


def question_matches(a_dir: Path, r: dict) -> list[list[dict]]:
    """לכל שאלה של `r["questions"]` (לפי המקום), התוויות של הבדיקה שהיא קובעת: `[{"label", "letter"}]`, כש-`letter` היא אות
    הסעיף שהתווית שלו כשהמיפוי ברמת הסעיף ("8א" של "וקטורים 8" סעיף א) ו-"" ברמת השאלה. האות באה מהסעיף שהמיפוי מצא
    (`deliver.label_matches`, המיפוי היחיד), לא מחיתוך התווית; אותיות הסעיפים של שאלה שונות זו מזו (המאמת), ולכן האות אומרת
    למסך איזה סעיף. המסך משווה לפיו ולא מנחש בעצמו."""
    labels = list(table_points(a_dir, r))
    return [[{"label": m["label"], "letter": m["letter"]} for m in deliver.label_matches(q, labels)] if isinstance(q, dict) else []
            for q in r.get("questions") or []]


def _from_table(a_dir: Path, state: dict | None) -> bool:
    mark = (state or {}).get("rendered_from")
    return mark == IMPORTED or (mark is not None and mark == draft.rubric_sha(a_dir))


def rendered(a_dir: Path, state: dict | None = None) -> bool:
    """ה-PDF וה-Rubric.md של הטיוטה נבנו מהטבלה כמו שהיא עכשיו (או שהטיוטה מיובאת), והקבצים שבמחשב הזה הם אלה שנבנו
    (`draft.rendered_files_match`; State.json בלי ה-sha256 שלהם: רק הסימן, כמו קודם)."""
    state = draft.read_state(a_dir) if state is None else state
    return _from_table(a_dir, state) and draft.rendered_files_match(a_dir, state)


def syncing(a_dir: Path, state: dict | None = None) -> bool:
    """State.json ו-rubric.json אומרים שהקבצים נבנו, אבל ה-Rubric.md או ה-Rubric.pdf שבמחשב הזה אינם אלה ש-State.json רשם:
    OneDrive עוד מביא אותם ממחשב אחר. אז `rendered` הוא False והסיבה היא `SYNCING`, לא `STALE`."""
    state = draft.read_state(a_dir) if state is None else state
    return bool(state) and _from_table(a_dir, state) and not draft.rendered_files_match(a_dir, state)


def _refuse_unrendered(a_dir: Path, state: dict) -> None:
    if not rendered(a_dir, state):
        raise deliver.NotDelivered(SYNCING if syncing(a_dir, state) else STALE)


def _why(e: pdf.RenderFailed) -> str:
    if e.kind == "tex":
        return f"בניית ה-PDF נכשלה: {e.text}"
    return e.text


def _render(a_dir: Path, r: dict, sha: str, by: str | None) -> dict:
    """בונה את `Rubric.md` ו-`Rubric.pdf` מ-`r` בתיקייה זמנית, מחוץ לכל נעילה (TeX לוקח זמן), ואז מעתיק אותם לטיוטה
    ורושם ב-State.json ממה נבנו. אם הטבלה נשמרה שוב בינתיים, מה שנבנה לא נכתב. בנייה שנכשלה משאירה את הקבצים כמו שהיו
    ואת הטבלה שמורה, וה-State אומר שהם לא ממנה."""
    scratch = Path(tempfile.mkdtemp(prefix="rubric-table-"))
    try:
        error, built = "", None
        try:
            built = pdf.render(r, scratch / "out")
        except pdf.RenderFailed as e:
            error = _why(e)
        try:
            with draft.writing(a_dir):
                state = draft.read_state(a_dir)
                if state is None:
                    return {"rendered": False, "error": "הטיוטה נזרקה בזמן שה-PDF נבנה"}
                if draft.rubric_sha(a_dir) != sha:
                    return {"rendered": False, "error": CHANGED}
                fields: dict = {} if by is None else {"edited_by": by, "edited_at": datetime.now().isoformat(timespec="seconds")}
                if built is not None:
                    md, pdf_file = built
                    folder = draft.draft_dir(a_dir)
                    atomic.write_atomic(folder / paths.RUBRIC_PDF, Path(pdf_file).read_bytes())
                    atomic.write_atomic(folder / paths.RUBRIC_MD, Path(md).read_bytes())
                    fields["rendered_from"] = sha
                    fields.update(draft.rendered_hashes(a_dir))   # what was written here: another computer approves only these bytes
                elif state.get("rendered_from") != sha:
                    fields["rendered_from"] = None
                if fields:
                    draft.write_state(a_dir, **fields)
        except (draft.Busy, draft.Conflict) as e:
            return {"rendered": False, "error": f"{e}. הטבלה נשמרה: בונים את ה-PDF שוב כשהריצה מסתיימת"}
        return {"rendered": built is not None, "error": error}
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def save_table(a_dir: Path, r: dict, by: str) -> dict:
    """שומרת את הטבלה בטיוטה ובונה ממנה את ה-PDF: {"saved": True, "rendered": bool, "error": str, "warnings": [...]}.
    `ValueError` עם השורות כש-`check_table` מוצאת משהו שחוסם (שום דבר לא נכתב); `draft.Busy` או `draft.Conflict` כשמישהו
    אחר מחזיק את הטיוטה (שום דבר לא נכתב). בנייה שנכשלה לא מבטלת את השמירה."""
    state = draft.read_state(a_dir)
    if state is None:
        raise ValueError(NO_DRAFT)
    if state.get("kind") == IMPORTED and draft.read_rubric(a_dir) is None:       # an imported text has no table; one that has a rubric.json is edited as a table
        raise ValueError(IMPORTED_TEXT)
    blocking, warnings = check_table(a_dir, r)
    if blocking:
        raise ValueError("\n".join(blocking))
    with draft.writing(a_dir):                       # the mark is cleared in the same write: a half-saved table is never "rendered"
        sha = draft.save_rubric(a_dir, r)
        draft.write_state(a_dir, rendered_from=None)
    return {"saved": True, **_render(a_dir, r, sha, by), "warnings": warnings + list(pdf.warnings(r))}


def render_again(a_dir: Path) -> dict:
    """בונה שוב את ה-PDF מהטבלה השמורה: {"rendered": bool, "error": str}."""
    state = draft.read_state(a_dir)
    if state is None:
        raise ValueError(NO_DRAFT)
    if state.get("kind") == IMPORTED and draft.read_rubric(a_dir) is None:       # an imported text has no table; one that has a rubric.json is edited as a table
        raise ValueError(IMPORTED_TEXT)
    r, sha = draft.read_rubric(a_dir), draft.rubric_sha(a_dir)
    if r is None or sha is None:
        raise ValueError("בטיוטה אין rubric.json לבנות ממנו PDF")
    return _render(a_dir, r, sha, None)


def render_if_stale(a_dir: Path) -> dict:
    """בונה את ה-PDF וה-Rubric.md רק כשהם לא מהטבלה כמו שהיא עכשיו (הכרעות שנשמרו בלי בנייה, בנייה שנכשלה): {"rendered", "error"}.
    טיוטה בלי טבלה (מחוון מיובא), וקבצים ש-OneDrive עוד מביא ממחשב אחר, לא נבנים כאן."""
    state = draft.read_state(a_dir)
    if state is None:
        raise ValueError(NO_DRAFT)
    if rendered(a_dir, state) or draft.read_rubric(a_dir) is None:
        return {"rendered": rendered(a_dir, state), "error": ""}
    if syncing(a_dir, state):
        return {"rendered": False, "error": SYNCING}
    return render_again(a_dir)


def precheck(a_dir: Path, *, grading_now: bool = False) -> deliver.Check | None:
    """מה שאפשר לדעת לפני שמתחילים אישור של טיוטה: None כשאין טיוטה (מחוון שנמסר בצ'אט: רק שורה), אחרת
    `deliver.precheck` של קובצי הטיוטה. `NotDelivered` כשהטיוטה לא נבנתה מהטבלה האחרונה (`STALE`) או כשהקבצים שלה עוד
    מסתנכרנים (`SYNCING`). (ש-`blocking` ריק אינו אומר שהמסירה תעבור: בדיקות המכוון והניקוד רצות רק ב-`deliver`.)"""
    state = draft.read_state(a_dir)
    if state is None:
        return None
    _imported_check(a_dir, state)
    _refuse_unrendered(a_dir, state)
    return deliver.precheck(a_dir, deliver.from_draft(draft.draft_dir(a_dir)), grading_now=grading_now, points=_imported_points(a_dir))


def _append_line(a_dir: Path, line: str) -> None:
    """מוסיף שורה ליומן השינויים של המחוון שנמסר."""
    if not any((draft.pedagogy_dir(a_dir) / name).is_file() for name in (paths.RUBRIC_MD, paths.RUBRIC_PDF)):
        raise deliver.NotDelivered(NOTHING_DELIVERED)
    if draft.approved_after_delivery(a_dir):
        raise deliver.NotDelivered(ALREADY)
    log = draft.notes_dir(a_dir) / paths.RUBRIC_LOG
    with draft.writing(a_dir):
        text = log.read_text(encoding="utf-8-sig") if log.is_file() else ""
        atomic.write_atomic(log, text.rstrip("\n") + ("\n" if text.strip() else "") + line + "\n")


def approve(a_dir: Path, by: str, *, confirm_points: int | None = None,
            publish: Callable[[Path, str], dict] | None = None, grading_now: bool = False) -> dict:
    """מאשר את המחוון: עם טיוטה, מוסר אותה דרך `deliver.deliver` (שכותבת "- נמסר" ואחריה שורת האישור); בלי טיוטה (מחוון
    שנמסר בצ'אט ולא אושר) רק שורת האישור. אחר כך מוחק את עמודי ההגשות ממחשב זה, זורק את הטיוטה, ואם ניתן `publish` קורא
    לו: שגיאה שלו נכנסת לתוצאה והאישור נשאר. נקראת מהחוט של עבודת הרקע, והיא מחזיקה את הטיוטה בעצמה (`draft.holding`).
    מחזירה {"delivered": [...], "line": str, "skill": dict | None}; `NotDelivered` (ו-`PointsChange`, `PartlyDelivered`)
    כשהמסירה לא נעשתה."""
    a_dir = Path(a_dir)
    line = APPROVED_LINE.format(by=by, date=f"{datetime.now():%Y-%m-%d}")
    with draft.holding(a_dir):
        state = draft.read_state(a_dir)
        if state is None:
            _append_line(a_dir, line)
            delivered: list[str] = []
        else:
            _imported_check(a_dir, state)
            _refuse_unrendered(a_dir, state)
            delivered = deliver.deliver(a_dir, deliver.from_draft(draft.draft_dir(a_dir)), by=by,
                                        confirm_points=confirm_points, line=line, grading_now=grading_now,
                                        by_section=True, points=_imported_points(a_dir))["delivered"]
        result: dict = {"delivered": delivered, "line": line, "skill": None}
        moodle_id = (grade.read_details(a_dir) or {}).get("id")
        if moodle_id:
            try:
                work.delete_pages(str(moodle_id))
            except (OSError, ValueError) as e:       # the approval stands; the pages are deleted by the sweep after 14 days
                result["pagesError"] = str(e)
        if state is not None:
            try:
                draft.discard(a_dir)
            except OSError as e:                      # delivered and approved already; only the folder is left behind
                result["draftError"] = f"המכוון נמסר ואושר, אבל תיקיית הטיוטה לא נמחקה ({e}): זורקים אותה ידנית"
        if publish is not None:
            try:
                result["skill"] = publish(a_dir, by)
            except Exception as e:                    # noqa: BLE001 - whatever the build says goes to the screen
                result["skill"] = {"error": str(e) or type(e).__name__}
        return result
