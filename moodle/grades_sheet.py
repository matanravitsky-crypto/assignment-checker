"""The grades for Moodle by hand, on their own: Moodle's grading worksheet that a person downloaded, filled from
Grades for Moodle.csv by participant id, checked, and ready for the person to upload. Nothing here touches Moodle.

    python -m moodle grades <id> [--worksheet PATH] [--feedback]   fill, check, print the steps and the count to expect
    python -m moodle grades <id> --done                            after the upload: delete the sheets with names

Why on its own (LA5 3488631, 2026-12-13): until now only `moodle upload` filled the worksheet, together with building
every ZIP again. The worksheet came after the ZIPs were up, so it was filled by hand, and two uploads failed before
the third went in. This command never touches the ZIPs, so it can run before them, after them, or again.

What Moodle took on 2026-12-13 (`upload.write_sheet`): Moodle's own columns, UTF-8 with BOM, CRLF, quotes only where
a cell needs them, every cell on one line, and grades only by default (`--feedback` adds the short summary, on one
line; a grades-only sheet is what went up for LA0, LA1 and LA5). And in Moodle's form the box "update grades even if
more recent in Moodle" must be ticked: Hebrew Moodle cannot read the dates of its own "last modified (grade)" column,
and the feedback ZIPs give every student a newer grade record, so without it every row is skipped ("no changed
grades were found").

The filled sheet holds Moodle's names, ID numbers and emails, so it is written next to the downloaded one in Downloads
(this computer only), never into the shared folder; `--done` deletes both. The assignment folder keeps only Moodle's
copy without names (moodle_table.save_worksheet).
"""
from __future__ import annotations

import csv
from pathlib import Path

from . import anonymize, moodle_table, paths, schema, upload

READY = "Grades for Moodle - {id} - ready to upload.csv"
IGNORE_MODIFIED_BOX = "עדכון ציונים אשר הוזנו בגיליון האלקטרוני למרות שקיימים ציונים יותר עדכניים במערכת ה-Moodle"


class SheetBroken(ValueError):
    """The filled sheet did not pass the check; it was deleted, nothing is ready."""


def ready_path(worksheet: Path, assignment_id: str) -> Path:
    return worksheet.parent / READY.format(id=assignment_id)


def _num(text) -> float | None:
    try:
        return float(str(text).strip().replace(",", "."))
    except ValueError:
        return None


def _rows(path: Path) -> list[list[str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def check(out: Path, downloaded: Path, table: list[dict], max_grade: float | None = None) -> dict:
    """Read the filled sheet again from the disk and compare it with what Moodle gave and with the table.
    Returns {"rows", "filled", "grade_changes"}; raises SheetBroken with the reason (numbers only, never a name)."""
    raw = out.read_bytes()
    if not raw.startswith(b"\xef\xbb\xbf"):
        raise SheetBroken("the sheet does not start with the UTF-8 mark Moodle's own sheet has")
    if raw[3:4] == b'"':
        raise SheetBroken("the first header is in quotes: Moodle then finds no row")
    if raw.count(b"\n") != raw.count(b"\r\n"):
        raise SheetBroken("the line endings are not Moodle's (CRLF)")
    got, given = _rows(out), _rows(downloaded)
    if not got or got[0] != given[0]:
        raise SheetBroken("the columns are not the ones Moodle gave")
    if len(got) != len(given):
        raise SheetBroken(f"{len(got) - 1} rows instead of the {len(given) - 1} Moodle gave")
    width = len(given[0])
    grade_col = upload.find_column(got[0], upload.GRADE_HEADERS)
    by_participant = moodle_table.by_participant(table)
    filled = grade_changes = 0
    for line, (row, before) in enumerate(zip(got[1:], given[1:]), start=2):
        if len(row) != width or any("\n" in c or "\r" in c for c in row):
            raise SheetBroken(f"row {line} is not one line of {width} cells")
        if not row or row[0] != before[0]:
            raise SheetBroken(f"row {line} is not the student Moodle has in that row")
        if not row[0].strip():
            continue
        result = by_participant.get(upload.participant_from_identifier(row[0]))
        expected = row[grade_col] if result is None or schema.valid_grade(result, max_grade) is None else result["grade"]
        if result is not None and schema.valid_grade(result, max_grade) is not None:
            if _num(row[grade_col]) != _num(expected):
                raise SheetBroken(f"row {line}: the grade is not the grade of number {result.get('number')}")
            filled += 1
        elif row[grade_col] != before[grade_col]:
            raise SheetBroken(f"row {line}: a grade changed for a student with no grade of ours")
        grade_changes += _num(row[grade_col]) != _num(before[grade_col])
    return {"rows": len(got) - 1, "filled": filled, "grade_changes": grade_changes}


def prepare(assignment_dir: Path, worksheet: Path, feedback: bool = False) -> dict:
    """Fill `worksheet` (Moodle's, as downloaded) from the table by participant id, write it next to it and check it.
    Returns {"out", "rows", "filled", "grade_changes", "skipped", "left_out", "feedback"}."""
    assignment_id = str(paths.read_info(assignment_dir)["id"])
    built = moodle_table.build(assignment_dir)
    moodle_table.save_worksheet(assignment_dir, worksheet)  # the copy without names in the assignment folder
    table = moodle_table.read(assignment_dir)
    top = moodle_table.max_grade(assignment_dir)
    out = ready_path(worksheet, assignment_id)
    skipped: list[str] = []
    upload.fill_worksheet(worksheet, out, {}, anonymize.read_mapping(assignment_dir), max_grade=top,
                          skipped=skipped, table=table, feedback=feedback)
    try:
        report = check(out, worksheet, table, top)
    except (SheetBroken, ValueError):
        out.unlink(missing_ok=True)
        raise
    invalid = set(skipped) | set(built["left_out"].get("invalid_grade", []))  # the table leaves those out itself
    report.update(out=out, skipped=sorted(invalid), left_out=built["left_out"], feedback=feedback,
                  page=paths.MOODLE_UPLOAD_GRADES_PAGE.format(id=assignment_id))
    return report


def done(assignment_id: str, downloads: Path | None = None) -> list[str]:
    """After the upload: delete this assignment's worksheets from Downloads (Moodle's and the filled one: names,
    ID numbers, emails). Returns the names deleted."""
    downloads = downloads or paths.downloads_dir()
    gone = []
    for sheet in [downloads / READY.format(id=assignment_id), *upload.worksheets(assignment_id, downloads)]:
        if sheet.is_file():
            sheet.unlink()
            gone.append(sheet.name)
    return gone


def steps(report: dict, assignment_id: str) -> list[str]:
    """What the person does now, in Hebrew, with this run's numbers."""
    lines = [
        f"הגיליון מוכן ונבדק: {report['filled']} ציונים מולאו לפי מזהה המשתתף, מתוך {report['rows']} שורות בגיליון של מודל.",
        f"הקובץ להעלאה: {report['out']}",
        "(ב-Downloads, לא בתיקייה המשותפת: יש בו שמות. לא לפתוח ולשמור אותו באקסל, זה משנה את הפורמט.)",
        "",
        f"1. דף העלאת הציונים: {report['page']}",
        "   (או: הגשות ← פעולות ← \"העלאת גיליון ציונים\")",
        f"2. גוררים את \"{report['out'].name}\". משאירים UTF-8 ופסיק.",
        f"3. מסמנים את התיבה \"{IGNORE_MODIFIED_BOX}\".",
        "   בלי הסימון מודל העברי מדלג על כל השורות (\"לא נמצאו ציונים שנערך בהם שינוי\").",
        f"4. בעמוד האישור מאשרים רק אם מספר השינויים בציון הוא {report['grade_changes']}. אחרת מבטלים.",
        f"5. אחרי ההעלאה: python -m moodle grades {assignment_id} --done  (מוחק מ-Downloads את שני הגיליונות עם השמות)",
    ]
    if not report["feedback"]:
        lines.insert(3, "ציונים בלבד: ההערות נמצאות בעבודה המסומנת. משוב טקסטואלי בשורה אחת: --feedback")
    if report["skipped"]:
        lines.append(f"לא מולאו, כי הציון לא תקין: {', '.join(report['skipped'][:30])}")
    why = {"no_participant": "אין להם מזהה משתתף בטבלת המפתח", "key_problem": "טבלת המפתח לא חד-משמעית לגביהם",
           "before_share": moodle_table.BEFORE_SHARE, "zero_waits": moodle_table.ZERO_WAITS}
    for kind, numbers in (report.get("left_out") or {}).items():
        if numbers and kind in why:
            lines.append(f"לא מולאו ({why[kind]}): {', '.join(numbers[:30])}")
    return lines
