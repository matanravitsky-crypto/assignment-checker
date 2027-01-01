"""Decide what goes into the next upload to Moodle: only marked work that is new or changed.

`prepare_batch` looks at the marked files of an assignment and leaves out
    - numbers already returned: every marked file still equals what the log says was uploaded
    - numbers the student resubmitted after the work was marked (the marked file is of the old submission)
and packs the rest into ZIPs of at most `max_bytes` in "3 - Ready to upload to Moodle/", with
    Upload batch <id>/   the batch's ZIPs, in a folder of their own (the manual "Prepare return" can't overwrite
                         them); the folders of earlier batches are removed, but only the ZIPs this code wrote
    Upload batch.json    which ZIP holds which files, with the hash of each ZIP and of each file (see upload_log.py)
    Upload steps.txt     the steps for whoever uploads by hand
It refuses (BatchBlocked) while a pull or an upload of the assignment runs, while OneDrive left a conflict copy of
the key, the log or the batch list, and when the key does not hold together (a number with two participants, a
participant with two numbers, or a folder whose participant id is not the row's). Conflict copies are never deleted.

It also reports what to know before uploading, by number only (no names): files too big for one
upload (their whole number stays out), resubmitted numbers, and numbers nobody approved yet in Grades.csv.
Unapproved work is still uploaded: that list is for the person who confirms the batch.

`run_batch` then hands each ZIP to a driver, which does the upload in Moodle (the driver of Claude in Chrome
is `moodle/claude_driver.py`; tests use a fake one, `tests/fakes.py`). A ZIP goes into the log
(`upload_log.record_zip`) only when the driver's answer matches the number of files in it. Right before each upload
and again before logging it, the ZIP is hashed: if it is no longer the one the person confirmed, the run stops
("stale") and logs nothing. Moodle imported but the numbers are off: "mismatch", which a person checks in Moodle
before anything runs again (the site offers no "resume" for it). A stopped run resumes
where it stopped: ZIPs whose files are all in the log with the same hash are skipped. While it runs, the
assignment has `Upload in progress.txt` (see lock.py), so two people don't upload the same assignment at once.

Nothing in `prepare_batch` talks to Moodle or writes the log.
"""

import csv
import threading
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Protocol

from moodle import anonymize, lock, moodle_table, paths, return_check, upload, upload_log
from moodle import grades as moodle_grades

UPLOAD_LOCK = paths.UPLOAD_LOCK
STALE_MESSAGE = "הקבצים השתנו מאז ההכנה. צריך להכין שוב."
IMPORTED_BUT_MISMATCH = ("מודל כבר ייבא את ה-ZIP, אבל המספרים לא תואמים, ולכן הוא לא נרשם ביומן. "
                         "צריך שאדם יבדוק במודל מה יובא לפני שמריצים שוב")
ZIP_CHANGED_DURING_UPLOAD = ("קובץ ה-ZIP השתנה בזמן ההעלאה, ולכן הוא לא נרשם ביומן. ייתכן שמודל כבר ייבא אותו: "
                             "צריך לבדוק במודל ולהכין שוב.")


class BatchBlocked(ValueError):
    """The batch can't be prepared until someone fixes something. The message is in Hebrew, for the user."""


@dataclass
class BatchSummary:
    id: str
    assignment_id: str
    title: str
    students: int
    files: int
    zips: list[dict]  # {"name", "count", "mb"}
    too_big: list[str]
    resubmitted: list[str]
    not_approved: list[str]
    grades_filled: int | None = None  # grades filled into Moodle's worksheet (a worksheet was given), else None
    worksheet_students: int = 0  # rows in the worksheet Moodle gave
    verified: dict | None = None  # the return check's report (return_check.py): the batch passed it


def is_approved(row: dict | None) -> bool:
    """Same rule as grading.grade.is_approved (not imported: grading/ loads PyMuPDF, moodle/ must not)."""
    return bool(row) and (row.get("approved") or "").strip().lower() not in ("", "0", "no", "false", "לא")


def submission_files(assignment_dir: Path) -> dict[str, list[Path]]:
    """Number -> its submission files in "1 - Submissions to grade", by the key table (one row per file).

    Not anonymize.read_mapping: that keeps only a number's first row, and a number can have several files.
    """
    to_grade = assignment_dir / paths.TO_GRADE
    out: dict[str, list[Path]] = {}
    with open(assignment_dir / paths.KEY, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if (to_grade / row["anon_file"]).is_file():
                out.setdefault(row["number"], []).append(to_grade / row["anon_file"])
    return out


def newest(files: list[Path]) -> float:
    return max((p.stat().st_mtime for p in files), default=0.0)


KEY_PROBLEMS = {
    "number_has_two_participants": "מספר שמופיע בטבלה עם יותר ממזהה משתתף אחד",
    "participant_has_two_numbers": "מספרים שחולקים אותו מזהה משתתף",
    "folder_does_not_match": "מספר שמזהה המשתתף בשם התיקייה המקורית שלו שונה ממזהה המשתתף בטבלה",
}


def check_can_prepare(assignment_dir: Path) -> None:
    """Raise BatchBlocked (Hebrew, numbers only) while a batch can't be prepared safely: a pull or an upload runs,
    OneDrive made a conflict copy of the key, the log or the batch list, or the key itself does not hold together."""
    pulling = lock.holder(assignment_dir / paths.PULL_LOCK)
    if pulling:
        raise BatchBlocked(f"{pulling[0]} מושך את המטלה הזו עכשיו (מ-{pulling[1]:%H:%M}), וטבלת המפתח עשויה להשתנות. "
                           "אפשר להכין העלאה כשהמשיכה תסתיים.")
    uploading = lock.holder(assignment_dir / UPLOAD_LOCK)
    if uploading:
        raise BatchBlocked(f"{uploading[0]} מעלה את המטלה הזו עכשיו. אפשר להכין העלאה חדשה כשהיא תסתיים.")
    conflicts = anonymize.key_conflicts(assignment_dir)
    if conflicts:
        raise BatchBlocked(
            f"ב-OneDrive נוצר עותק כפול של טבלת המפתח ({', '.join(conflicts)}). "
            f"צריך לאחד אותו עם `{paths.KEY}` ולמחוק את העותק לפני העלאה, כדי ששום סטודנט לא יקבל עבודה של סטודנט אחר.")
    copies = anonymize.submission_conflicts(assignment_dir)
    if copies:
        raise BatchBlocked(f"ב-OneDrive נוצרו עותקים כפולים של הגשות ({', '.join(copies[:5])}): לא ברור של מי כל קובץ. "
                           "צריך לבדוק ולמחוק את העותק לפני העלאה, כדי ששום סטודנט לא יקבל עבודה של סטודנט אחר.")
    conflicts = upload_log.log_conflicts(assignment_dir)
    if conflicts:
        raise BatchBlocked(
            f"ב-OneDrive נוצר עותק כפול של יומן ההעלאה ({', '.join(conflicts)}). "
            f"צריך לאחד אותו עם `{upload_log.LOG_FILE}` ולמחוק את העותק לפני העלאה נוספת.")
    conflicts = upload_log.batch_conflicts(assignment_dir)
    if conflicts:
        raise BatchBlocked(
            f"ב-OneDrive נוצר עותק כפול של רשימת האצווה ({', '.join(conflicts)}). "
            f"צריך לבדוק אם מישהו העלה ממנה, לרשום את מה שהועלה, ולמחוק את העותק לפני העלאה נוספת.")
    problems = anonymize.key_problems(assignment_dir)
    if problems:
        lines = "; ".join(f"{KEY_PROBLEMS[kind]}: {', '.join(numbers)}" for kind, numbers in problems.items())
        raise BatchBlocked(f"טבלת המפתח לא תקינה, ולכן לא מעלים כלום: {lines}. צריך לתקן את הטבלה לפני העלאה.")


class _Progress:
    """How far a preparation is, 0 to 1, by the bytes each step has gone through (several threads report at once)."""
    STEPS = {"hash": 0.05, "zip": 0.70, "check": 0.25}  # each step's share of the time, measured on 1,054 works

    def __init__(self, total: int, tell: Callable[[float], None]):
        self.total, self.tell, self.lock = max(1, total), tell, threading.Lock()
        self.before, self.share, self.done = 0.0, 0.0, 0

    def step(self, name: str) -> Callable[[int], None]:
        with self.lock:
            self.before, self.share, self.done = self.before + self.share, self.STEPS[name], 0
        return self.add

    def add(self, size: int) -> None:
        with self.lock:
            self.done += size
            at = self.before + self.share * min(1.0, self.done / self.total)
        self.tell(min(at, 0.99))


def _hashes(files: list[Path], on_file: Callable[[int], None] = lambda size: None) -> dict[Path, str]:
    def one(path: Path) -> str:
        digest = upload_log.file_hash(path)
        on_file(path.stat().st_size)
        return digest
    with ThreadPoolExecutor(upload.WORKERS) as pool:
        return dict(zip(files, pool.map(one, files)))


def _same_batch(assignment_dir: Path, moodle_id: str, parts: list, hashes: dict[Path, str]) -> tuple[dict, dict] | None:
    """The batch on the disk and its return check, when preparing now would build exactly it: the same works in the
    same ZIPs, the same marked files (by content) for the same students, and every ZIP as it was when it passed the
    check. Else None. So a second click (or a page that was reloaded) gets the ready ZIPs and does not pack again."""
    try:
        batch = upload_log.read_batch(assignment_dir)
    except ValueError:  # an unreadable list: build a new one
        return None
    report = (batch or {}).get("verified")
    folder = upload_log.batch_folder(assignment_dir, batch) if batch else None
    if not report or folder is None or batch.get("assignment_id") != moodle_id:
        return None
    if batch.get("key_sha256") != upload_log.file_hash(assignment_dir / paths.KEY):
        return None
    if [[(f["file"], f["sha256"]) for f in z["files"]] for z in batch["zips"]] \
            != [[(src.name, hashes[src]) for src, _ in part] for part in parts]:
        return None
    zips = [folder / z["name"] for z in batch["zips"]]
    if not all(z.is_file() for z in zips):
        return None
    now = _hashes(zips)
    return (batch, report) if all(now[p] == z["sha256"] for p, z in zip(zips, batch["zips"])) else None


def prepare_batch(assignment_dir: Path, max_bytes: int = upload.CLAUDE_MAX_ZIP_BYTES,
                  worksheet: Path | None = None, per_zip: int | None = None,
                  on_progress: Callable[[float], None] = lambda done: None) -> BatchSummary:
    """`worksheet`: Moodle's grading worksheet a person downloaded (Actions > download the grading worksheet; needs
    "Offline grading worksheet" on). Then the grades are filled into it too, by participant id, never by row order,
    as "Grades for Moodle worksheet.csv", and a copy without anything that identifies a person is kept in the
    assignment folder (moodle_table.save_worksheet). The downloaded file itself (names, emails) is left where it is.
    `per_zip`: at most that many students in a ZIP (upload.plan_parts), for lighter imports.
    `on_progress(0..1)`: how far it is, called from several threads.
    A batch that is ready and still exactly right is given back as it is (_same_batch), not packed again."""
    check_can_prepare(assignment_dir)

    mapping = anonymize.read_mapping(assignment_dir)
    marked_dir = assignment_dir / paths.MARKED
    marked = paths.files_by_number(marked_dir)
    for number, files in marked.items():
        if number not in mapping:
            raise ValueError(f"{files[0].name}: המספר {number} לא בטבלת המפתח")

    returned = upload_log.returned_numbers(assignment_dir, marked)
    submissions = submission_files(assignment_dir)
    resubmitted = sorted(n for n, files in marked.items()
                         if n not in returned and newest(submissions.get(n, [])) > newest(files))
    going = {n for n in marked if n not in returned and n not in resubmitted}

    upload_dir = assignment_dir / paths.UPLOAD
    upload_dir.mkdir(parents=True, exist_ok=True)
    parts, too_big = upload.plan_parts(marked_dir, mapping, max_bytes, going, per_zip=per_zip)
    # Hash before zipping: if a file changes in between, the log then holds the older hash and the number goes up again
    sources = [src for part in parts for src, _ in part]
    progress = _Progress(sum(src.stat().st_size for src in sources), on_progress)
    hashes = _hashes(sources, progress.step("hash"))

    info = paths.read_info(assignment_dir)
    grades = upload.read_results(assignment_dir) if moodle_grades.files(assignment_dir) else {}

    def summary(batch: dict, verified: dict, grades_filled: int | None = None, worksheet_students: int = 0) -> BatchSummary:
        folder = upload_dir / batch["folder"]
        in_batch = {f["number"] for z in batch["zips"] for f in z["files"]}
        return BatchSummary(
            id=batch["id"],
            assignment_id=batch["assignment_id"],
            title=info.get("title") or info.get("name", ""),
            students=len(in_batch),
            files=sum(len(z["files"]) for z in batch["zips"]),
            zips=[{"name": z["name"], "count": len(z["files"]),
                   "mb": round((folder / z["name"]).stat().st_size / 1_000_000, 1)} for z in batch["zips"]],
            too_big=too_big,
            resubmitted=resubmitted,
            not_approved=sorted(n for n in in_batch if not is_approved(grades.get(n))),
            grades_filled=grades_filled,
            worksheet_students=worksheet_students,
            verified=verified,
        )

    ready = _same_batch(assignment_dir, str(info["id"]), parts, hashes) if worksheet is None and parts else None
    if ready:
        return summary(*ready)
    key_sha256 = upload_log.file_hash(assignment_dir / paths.KEY)
    created = datetime.now()
    batch_id = f"{created:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}"
    # The batch's ZIPs get a folder of their own, so "Prepare return" (which rewrites the ZIPs in the upload folder)
    # can't replace them between the person's yes and the upload
    zip_dir = upload_dir / upload_log.batch_dir_name(batch_id)
    zip_dir.mkdir()
    zips = upload.write_zips(zip_dir, parts, progress.step("zip"))
    zip_hashes = _hashes(zips)
    batch = {
        "id": batch_id,
        "assignment_id": str(info["id"]),
        "created_at": created.isoformat(timespec="seconds"),
        "folder": zip_dir.name,
        "zips": [{"name": z.name, "sha256": zip_hashes[z],
                  "files": [{"number": src.stem[:4], "file": src.name, "sha256": hashes[src]} for src, _ in part]}
                 for z, part in zip(zips, parts)],
    }
    upload_log.write_batch(assignment_dir, batch)
    upload_log.remove_old_batch_folders(assignment_dir, keep=zip_dir.name)

    grades_filled, worksheet_students = None, 0
    if worksheet is not None:
        worksheet_students = moodle_table.save_worksheet(assignment_dir, worksheet)["rows"]  # no names kept
        grades_filled = upload.fill_worksheet(worksheet, upload_dir / upload.GRADES_FOR_MOODLE, grades, mapping,
                                              table=moodle_table.read(assignment_dir))

    # Then the check that does not trust any of the above: the ZIPs, the key, the marked files and the filled
    # worksheet are read again from the disk and compared (return_check.py). A failure leaves nothing "ready"
    try:
        verified = return_check.check(assignment_dir, batch, max_bytes, progress.step("check"))
    except return_check.ReturnCheckFailed as bad:
        for z in zips:
            z.unlink(missing_ok=True)
        (upload_dir / upload_log.BATCH_FILE).unlink(missing_ok=True)
        (upload_dir / upload.GRADES_FOR_MOODLE).unlink(missing_ok=True)
        raise BatchBlocked(f"האימות של ההחזרה נכשל, ולכן שום דבר לא מוכן להעלאה ({bad}). "
                           "צריך לבדוק את טבלת המפתח ואת העבודות המסומנות לפני הכנה נוספת.") from bad
    return_check.write(assignment_dir, verified)
    # Only now, after it passed: with its check beside it, the next preparation may give this batch back as it is
    batch = {**batch, "key_sha256": key_sha256, "verified": verified}
    upload_log.write_batch(assignment_dir, batch)

    upload.write_instructions(upload_dir / upload.INSTRUCTIONS_FILE, {
        "assignment_id": batch["assignment_id"],
        "submissions": len(mapping),
        "results": len(grades),
        "missing_results": sorted(set(mapping) - set(grades)),
        "grades_filled": grades_filled,
        "feedback_zips": zips,
        "zip_folder": zip_dir.name,
        "too_big": too_big,
        "verified": True,
    }, max_bytes)

    return summary(batch, verified, grades_filled, worksheet_students)


# ---------- העלאה ----------
@dataclass
class UploadResult:
    """What the driver saw in Moodle for one ZIP.

    status: "imported" | "dry_run_ok" | "needs_login" | "mismatch" | "error"
    rows: how many files Moodle processed (imported + skipped), or the expected count in a dry run (nothing is imported);
    imported / skipped: how many files Moodle imported / left as they were.
    """
    status: str
    rows: int | None = None
    imported: int | None = None
    skipped: int | None = None
    message: str = ""


class MoodleDriver(Protocol):
    def upload_zip(self, info: dict, zip_path: Path, expected: int, dry_run: bool,
                   sha256: str | None = None) -> UploadResult:
        """Upload one ZIP of `expected` files (or, with dry_run, check the page and attach the file, then cancel: nothing is imported).

        `sha256` is the ZIP's hash in the batch list (run_batch always passes it): a driver that copies the ZIP checks its copy against it.
        """
        ...


@dataclass
class RunReport:
    """How a run ended. `done_zips`: every ZIP of the batch that is finished, in this run or an earlier one.
    `recorded`: log rows this run wrote. `stopped`: None when all went through, else why it stopped:
    "user" | "needs_login" | "mismatch" | "error" | "stale" | "locked". Only "user", "needs_login" and "error"
    may be resumed as they are (website/app.js RESUMABLE): "mismatch" means Moodle may have imported, so a person checks first."""
    total_zips: int
    done_zips: list[str] = field(default_factory=list)
    recorded: int = 0
    stopped: str | None = None
    message: str = ""


def current_batch(assignment_dir: Path, batch_id: str) -> dict | None:
    """The batch list, if it is still the one the person confirmed (a new prepare changes the id)."""
    batch = upload_log.read_batch(assignment_dir)
    return batch if batch and batch["id"] == batch_id else None


def counts_match(result: UploadResult, expected: int) -> bool:
    return result.rows == expected and (result.imported or 0) + (result.skipped or 0) == expected


def run_batch(
    assignment_dir: Path,
    batch_id: str,
    driver: MoodleDriver,
    *,
    dry_run: bool = False,
    should_stop: Callable[[], bool] = lambda: False,
    on_progress: Callable[[int, int, str], None] | None = None,
) -> RunReport:
    """Upload the ZIPs of the prepared batch `batch_id` one by one, and log each one Moodle accepted.

    `should_stop` is asked before every ZIP that is still to upload; `on_progress(index, total, zip_name)` is
    called after each ZIP this run finished (index counts from 1 in the batch). With `dry_run` only the first ZIP
    that is still to upload is checked as far as attaching the file (Moodle imports at once, so it never imports), and nothing is logged.
    """
    batch = current_batch(assignment_dir, batch_id)
    if batch is None:
        return RunReport(0, stopped="stale", message=STALE_MESSAGE)
    if upload_log.batch_folder(assignment_dir, batch) is None or not all(z.get("sha256") for z in batch["zips"]):
        return RunReport(len(batch["zips"]), stopped="stale", message=STALE_MESSAGE)  # a list from before ZIPs had hashes
    try:
        lock_file = lock.take(assignment_dir, UPLOAD_LOCK)
    except lock.Locked as busy:
        return RunReport(len(batch["zips"]), stopped="locked",
                         message=f"{busy.who} מעלה את המטלה הזו עכשיו (מ-{busy.since:%H:%M}).")
    try:
        return upload_zips(assignment_dir, batch_id, upload_log.batch_folder(assignment_dir, batch), batch["zips"],
                           driver, dry_run, should_stop, on_progress, lock_file)
    finally:
        lock_file.unlink(missing_ok=True)


def upload_zips(
    assignment_dir: Path,
    batch_id: str,
    zip_dir: Path,
    zips: list[dict],
    driver: MoodleDriver,
    dry_run: bool,
    should_stop: Callable[[], bool],
    on_progress: Callable[[int, int, str], None] | None,
    lock_file: Path,
) -> RunReport:
    """The loop of run_batch, with the lock already taken."""
    report = RunReport(len(zips))
    info = paths.read_info(assignment_dir)
    uploaded = upload_log.last_hashes(assignment_dir)

    def stop(why: str, message: str) -> RunReport:
        report.stopped, report.message = why, message
        return report

    def finished(index: int, name: str) -> None:
        lock.refresh(lock_file)  # a long run keeps its lock alive
        if on_progress:
            on_progress(index, report.total_zips, name)

    for index, entry in enumerate(zips, 1):
        name, files = entry["name"], entry["files"]
        if all(uploaded.get(f["file"]) == f["sha256"] for f in files):
            report.done_zips.append(name)  # an earlier run did this one: that is how a stopped batch resumes
            continue
        if should_stop():
            return stop("user", f"נעצר לבקשתך אחרי {len(report.done_zips)} מתוך {report.total_zips} קבצי ZIP.")
        if current_batch(assignment_dir, batch_id) is None:  # prepared again meanwhile: these ZIPs are not the ones confirmed
            return stop("stale", STALE_MESSAGE)

        # The ZIP is found by name, so check it is still the one the person confirmed (same hash as when prepared)
        zip_path = zip_dir / name
        if upload_log.zip_hash(zip_path) != entry["sha256"]:
            return stop("stale", f"{name}: {STALE_MESSAGE}")

        expected = len(files)
        result = driver.upload_zip(info, zip_path, expected, dry_run, sha256=entry["sha256"])
        if dry_run and result.status == "dry_run_ok" and result.rows == expected:
            report.message = f"בדיקה יבשה עברה: הדף והקובץ נבדקו ({result.rows} קבצים ב-ZIP), שום דבר לא יובא"
            finished(index, name)
            return report
        if not dry_run and result.status == "imported" and counts_match(result, expected):
            # An upload takes minutes: if the batch was prepared again meanwhile, the list now on disk is not the
            # one this ZIP was built from, and record_zip would log the wrong hashes (or fail after Moodle imported).
            # Record nothing; uploading the ZIP again later is safe.
            if current_batch(assignment_dir, batch_id) is None:
                return stop("stale", STALE_MESSAGE)
            if upload_log.zip_hash(zip_path) != entry["sha256"]:  # the ZIP changed while it uploaded: what went up is unknown
                return stop("stale", f"{name}: {ZIP_CHANGED_DURING_UPLOAD}")
            report.recorded += upload_log.record_zip(assignment_dir, name, by=lock.me())
            report.done_zips.append(name)
            finished(index, name)
            continue

        # Anything else stops the run
        numbers = (f"קבצים צפויים: {expected}, קבצים ש-Moodle עיבד: {result.rows}, "
                   f"יובאו: {result.imported or 0}, דולגו: {result.skipped or 0}")
        if result.status == "imported":
            # Moodle imported (in a dry run too), but the numbers are off: a person checks in Moodle before anything
            # runs again. "mismatch" is not resumable in the site; "error" would let one click import the ZIP again
            detail = f"{IMPORTED_BUT_MISMATCH} ({numbers})" + (f" {result.message}" if result.message else "")
            return stop("mismatch", f"{name}: {detail}")
        detail = result.message or (numbers if result.status == "dry_run_ok" else "")
        why = result.status if result.status in ("needs_login", "mismatch", "error") else "error"
        return stop(why, f"{name}: {detail}")

    if dry_run or report.recorded == 0:
        report.message = "אין מה להעלות: כל קבצי ה-ZIP כבר הועלו."
    else:
        report.message = (f"הסתיים: {len(report.done_zips)} מתוך {report.total_zips} קבצי ZIP הועלו, "
                          f"{report.recorded} קבצים נרשמו ביומן.")
    return report
