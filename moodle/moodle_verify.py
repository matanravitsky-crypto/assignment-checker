"""The check after an upload: does Moodle hold, for every student, exactly what was sent for them?

Nobody looks at Moodle by hand for this (Ori, 2026-12-21: "I verify nothing; nobody may get what is not theirs").
The script in the person's Moodle tab (moodle/console_upload.js, the "verify" job) reads Moodle itself after the
upload: a fresh grading worksheet (participant id, email, grade), and for every row of the grading table the SHA-256
of the feedback files and of the submission files Moodle holds for that student. This module compares, by number and
participant id only:
- **feedback**: the file Moodle holds for the participant of number N has exactly the bytes logged as uploaded for N
  ("Upload log.csv"). No file there = Moodle left it out ("missing"); other bytes = "different"; the bytes uploaded
  for another number = "wrong_student";
- **grades**: the grade in Moodle's worksheet for that participant is the grade logged as uploaded for N;
- **submissions** (when the script hashed them): the files graded as N ("1 - Submissions to grade") are the files that
  student has in Moodle, so the work that was marked is theirs, whatever the key says. Other bytes = the student
  submitted again since the pull, or the key is wrong: a person looks.
The table's rows are tied to the worksheet by the email both show; emails are used in memory only and written nowhere.
The result (numbers only) goes to "Upload verification.json" and ".txt" in the assignment folder.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

from . import atomic, lock, paths, send, send_grades, upload, upload_log

JSON_FILE = paths.UPLOAD_VERIFICATION
TEXT_FILE = paths.UPLOAD_VERIFICATION_REPORT
EMAIL = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")
SHA = re.compile(r"^[0-9a-f]{64}$")


class CannotVerify(ValueError):
    """What came from Moodle cannot be compared (a worksheet with no emails, a table with no rows)."""


def _num(text) -> float | None:
    try:
        return float(str(text).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None


def _worksheet(path: Path) -> tuple[dict[str, str], dict[str, str], int]:
    """(email -> participant id, participant id -> grade cell, emails that two rows share)."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f) if r]
    if len(rows) < 2:
        raise CannotVerify("גיליון הציונים של מודל ריק.")
    header, body = rows[0], rows[1:]
    grade = upload.find_column(header, upload.GRADE_HEADERS)
    hits = [sum(1 for r in body if i < len(r) and EMAIL.match(r[i].strip())) for i in range(len(header))]
    mail = max(range(len(header)), key=lambda i: hits[i])
    if hits[mail] * 2 < len(body):
        raise CannotVerify("בגיליון הציונים של מודל אין עמודת דוא\"ל, ולכן אי אפשר לקשור שורה בטבלה למשתתף.")
    by_mail: dict[str, str] = {}
    grades: dict[str, str] = {}
    twice: set[str] = set()
    for r in body:
        try:
            pid = upload.participant_from_identifier(r[0])
        except ValueError:
            continue
        grades[pid] = r[grade].strip() if grade < len(r) else ""
        m = r[mail].strip().lower() if mail < len(r) else ""
        if not EMAIL.match(m):
            continue
        if m in by_mail or m in twice:
            twice.add(m)
            by_mail.pop(m, None)
        else:
            by_mail[m] = pid
    return by_mail, grades, len(twice)


def _hashes(items) -> set[str]:
    return {str(i.get("sha256")) for i in items or [] if isinstance(i, dict) and SHA.match(str(i.get("sha256") or ""))}


def _failed(items) -> bool:
    return any(not isinstance(i, dict) or not SHA.match(str(i.get("sha256") or "")) for i in items or [])


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def check(assignment_dir: Path, worksheet: Path, rows: list, submissions: bool = True, view: str = "") -> dict:
    """Compare what Moodle holds with what was sent. Returns the report (numbers only); raises CannotVerify."""
    by_mail, moodle_grades, shared_mail = _worksheet(worksheet)
    table: dict[str, dict] = {}  # participant id -> the row of the grading table
    unmatched = 0
    for row in rows if isinstance(rows, list) else []:
        pid = by_mail.get(str((row or {}).get("email") or "").lower()) if isinstance(row, dict) else None
        if pid is None or pid in table:
            unmatched += 1
        else:
            table[pid] = row
    if not table:
        raise CannotVerify("אף שורה בטבלת ההגשות של מודל לא נקשרה למשתתף בגיליון הציונים.")

    number_pid: dict[str, str] = {}
    with open(assignment_dir / paths.KEY, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            number_pid.setdefault(r["number"], r["participant_id"])
    pid_number = {}
    for n, pid in number_pid.items():
        pid_number.setdefault(pid, n)

    sent: dict[str, set[str]] = {}  # number -> sha256 of every file of it that went up (its latest upload)
    for name, sha in upload_log.last_hashes(assignment_dir).items():
        sent.setdefault(Path(name).stem.split("-")[0], set()).add(sha)
    owner = {sha: n for n, shas in sent.items() for sha in shas}
    files = {k: [] for k in ("ok", "missing", "different", "not_in_moodle", "not_seen", "unread")}
    for n in sorted(sent):
        pid = number_pid.get(n)
        if pid is None or pid not in moodle_grades:
            files["not_in_moodle"].append(n)  # the student is not in the assignment any more
        elif pid not in table:
            files["not_seen"].append(n)
        else:
            got, row = _hashes(table[pid].get("feedback")), table[pid]
            if sent[n] <= got:
                files["ok"].append(n)
            elif _failed(row.get("feedback")):
                files["unread"].append(n)
            else:
                files["different" if got else "missing"].append(n)
    wrong = []  # [the number whose file it is, the number of the student who holds it]
    for pid, row in table.items():
        for sha in _hashes(row.get("feedback")):
            n = owner.get(sha)
            if n is not None and number_pid.get(n) != pid:
                wrong.append([n, pid_number.get(pid, "")])

    logged = send_grades.last_sent(assignment_dir)  # number -> (grade, feedback hash)
    grades = {k: [] for k in ("ok", "different", "empty", "not_in_moodle")}
    for n in sorted(logged):
        pid = number_pid.get(n)
        if pid is None or pid not in moodle_grades:
            grades["not_in_moodle"].append(n)
            continue
        a, b = _num(moodle_grades[pid]), _num(logged[n][0])
        grades["empty" if a is None else "ok" if b is not None and abs(a - b) < 0.005 else "different"].append(n)

    subs = None
    if submissions:
        subs = {k: [] for k in ("same", "changed", "none_in_moodle", "not_seen", "unread")}
        ours = send.submission_files(assignment_dir)
        for n in sorted(sent):
            pid = number_pid.get(n)
            if pid is None or pid not in table:
                subs["not_seen"].append(n)
                continue
            row = table[pid]
            got = _hashes(row.get("submission"))
            sizes = {i.get("size") for i in row.get("submission") or [] if isinstance(i, dict)}
            mine = ours.get(n, [])
            if not got and not _failed(row.get("submission")):
                subs["none_in_moodle"].append(n)
            # a file of another size cannot be the same file, so it is not read (it may be only in the cloud)
            elif mine and all(p.stat().st_size in sizes and _sha(p) in got for p in mine):
                subs["same"].append(n)
            else:
                subs["unread" if _failed(row.get("submission")) else "changed"].append(n)

    ok = not wrong and not files["different"] and not grades["different"]
    complete = ok and not any(files[k] for k in ("missing", "not_seen", "unread")) and not grades["empty"]
    return {"ok": ok, "complete": complete, "at": datetime.now().isoformat(timespec="seconds"),
            "moodle_rows": len(table), "rows_not_tied": unmatched, "shared_emails": shared_mail,
            # the grading table shows what the person's filter lets through; the worksheet has everyone
            "worksheet_rows": len(moodle_grades), "table_view": view if len(table) < len(moodle_grades) else "",
            "sent_files": len(sent), "sent_grades": len(logged),
            "files": files, "wrong_student": wrong, "grades": grades, "submissions": subs}


def _list(numbers: list, limit: int = 40) -> str:
    return ", ".join(numbers[:limit]) + (f" ועוד {len(numbers) - limit}" if len(numbers) > limit else "")


def summary(report: dict) -> str:
    """One Hebrew line for the bar in Moodle and for the site."""
    f, g, s = report["files"], report["grades"], report.get("submissions")
    parts = [f"וידוא מול מודל: {len(f['ok'])} מתוך {report['sent_files']} קובצי משוב נמצאים אצל הסטודנט הנכון, בדיוק כפי שנשלחו",
             f"{len(g['ok'])} מתוך {report['sent_grades']} ציונים תואמים"]
    if s is not None:
        parts.append(f"{len(s['same'])} עבודות זהות להגשה של הסטודנט במודל")
    bad = []
    if report["wrong_student"]:
        bad.append(f"קובץ אצל סטודנט אחר: {len(report['wrong_student'])}")
    for key, label in (("different", "קובץ משוב שונה ממה שנשלח"), ("missing", "קובץ משוב שמודל לא קיבל"),
                       ("not_in_moodle", "סטודנט שכבר לא במטלה"), ("not_seen", "לא נמצא בטבלה"), ("unread", "לא נקרא")):
        if f[key]:
            bad.append(f"{label}: {len(f[key])}")
    if g["different"]:
        bad.append(f"ציון שונה: {len(g['different'])}")
    if g["empty"]:
        bad.append(f"ציון שלא נקלט: {len(g['empty'])}")
    if s is not None and s["changed"]:
        bad.append(f"הגשה שהשתנתה מאז המשיכה: {len(s['changed'])}")
    if f["not_seen"] and report.get("worksheet_rows", 0) > report["moodle_rows"] + report["rows_not_tied"]:
        bad.insert(0, f"טבלת ההגשות במודל הציגה רק {report['moodle_rows']} מתוך {report['worksheet_rows']} סטודנטים "
                      f"(סינון או תצוגה חלקית: {report.get('table_view') or 'לא ידוע'}), ולכן רוב הקבצים לא נבדקו")
    return ". ".join(parts) + ". " + ("לבדיקה: " + "; ".join(bad) + ". המספרים ב-" + TEXT_FILE + "." if bad else "אין חריגות.")


def report_text(report: dict) -> str:
    """The same in full, in Hebrew, with the numbers a person should look at."""
    f, g, s = report["files"], report["grades"], report.get("submissions")
    lines = [f"וידוא ההעלאה מול מודל, {report['at']}", "",
             "תקין: כל מה שנבדק נמצא אצל הסטודנט הנכון." if report["ok"]
             else "לא תקין: יש קובץ או ציון שלא תואם. לא ממשיכים לפני שבודקים את המספרים למטה.",
             f"שורות שנקראו מטבלת ההגשות של מודל: {report['moodle_rows']}"
             + (f" (ועוד {report['rows_not_tied']} שלא נקשרו למשתתף)" if report["rows_not_tied"] else ""), "",
             f"קובצי משוב: {len(f['ok'])} מתוך {report['sent_files']} נמצאים במודל בדיוק כפי שנשלחו."]
    for key, label in (("missing", "מודל לא קיבל את הקובץ (מעלים שוב)"), ("different", "במודל קובץ אחר ממה שנשלח"),
                       ("not_in_moodle", "הסטודנט כבר לא במטלה במודל"), ("not_seen", "לא נמצאו בטבלת ההגשות"),
                       ("unread", "הקובץ במודל לא נקרא, לא נבדק")):
        if f[key]:
            lines.append(f"  {label}: {len(f[key])}: {_list(f[key])}")
    if report["wrong_student"]:
        lines.append("  קובץ של מספר אחד שנמצא אצל סטודנט של מספר אחר (של מי, אצל מי): "
                     + ", ".join(f"{a} אצל {b or '?'}" for a, b in report["wrong_student"][:40]))
    lines += ["", f"ציונים: {len(g['ok'])} מתוך {report['sent_grades']} תואמים למה שנשלח."]
    for key, label in (("different", "במודל ציון אחר"), ("empty", "במודל אין ציון"), ("not_in_moodle", "הסטודנט כבר לא במטלה במודל")):
        if g[key]:
            lines.append(f"  {label}: {len(g[key])}: {_list(g[key])}")
    if s is not None:
        lines += ["", f"ההגשה עצמה: ב-{len(s['same'])} עבודות הקבצים שנבדקו זהים בית-בית להגשה של אותו סטודנט במודל."]
        for key, label in (("changed", "במודל הגשה אחרת (הגיש שוב אחרי המשיכה, או שהמספר לא שלו: אדם בודק)"),
                           ("none_in_moodle", "אין הגשה במודל"), ("not_seen", "לא נמצאו בטבלת ההגשות"),
                           ("unread", "ההגשה במודל לא נקראה, לא נבדקה")):
            if s[key]:
                lines.append(f"  {label}: {len(s[key])}: {_list(s[key])}")
    return "\n".join(lines) + "\n"


NOT_IN_MOODLE = "not in Moodle (verification)"  # the `zip` of a log row that takes an upload back


def mark_missing(assignment_dir: Path, report: dict) -> int:
    """The files Moodle left out go back to "not uploaded": a log row with no hash for each, so the next batch takes
    them again and every reader of the log (the site's counts, `prepare_batch`) sees them as waiting. Returns how many."""
    missing = set(report["files"]["missing"])
    now = datetime.now().isoformat(timespec="seconds")
    rows = [{"number": n, "file": name, "sha256": "", "zip": NOT_IN_MOODLE, "uploaded_at": now, "by": lock.me()}
            for name, sha in upload_log.last_hashes(assignment_dir).items()
            for n in [Path(name).stem.split("-")[0]] if sha and n in missing]
    if rows:
        with open(assignment_dir / paths.UPLOAD / upload_log.LOG_FILE, "a", encoding="utf-8-sig", newline="") as f:
            csv.DictWriter(f, fieldnames=upload_log.LOG_FIELDS).writerows(rows)
    return len(rows)


def write(assignment_dir: Path, report: dict) -> None:
    atomic.write_atomic(assignment_dir / JSON_FILE, json.dumps(report, ensure_ascii=False, indent=2))
    atomic.write_atomic(assignment_dir / TEXT_FILE, report_text(report))


def read(assignment_dir: Path) -> dict | None:
    try:
        return json.loads((assignment_dir / JSON_FILE).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
