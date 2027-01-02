"""מה שהאתר המחובר עושה, במקום אחד. השלבים עצמם הם הקוד של אורי ב-`moodle/`:

  משיכה  → claude_driver.ClaudeChromeDriver.download + moodle.ingest.ingest(<מזהה מטלה>)
           רק ממודל האמיתי: קודם בודקים שהתוסף של Claude בכרום מחובר ושכרום מחובר למודל, ואז Claude בכרום
           מוריד את ההגשות ממודל והמערכת מחכה שיגיעו. אחר כך: שומר בתיקיית המטלה, מחלץ עם 7-Zip, ממספר ומעדכן את טבלת המפתח.
  בדיקה  → grading.grade.grade_assignment (שלב 2): שולח את ההגשות הממוספרות ל-Claude (API או Claude Code), כותב
           "Grades by <שם>.csv" ועבודות מסומנות. רץ ברקע, והאתר שואל מה המצב.
  חלוקה  → moodle.claims: כל בודק מסמן אילו עבודות הוא לוקח, וכולם רואים (דרך OneDrive) מי לקח מה.
  החזרה  → moodle.upload.prepare_upload(<תיקיית המטלה>)
           בונה ב-"3 - Ready to upload to Moodle" את גיליון הציונים, את קובצי המשוב ואת
           הוראות ההעלאה. מישהו מהצוות מעלה אותם למודל ומאשר.
  העתקות → copying.check.check_assignment: משווה את ההגשות זו לזו (קובץ זהה, מטא-דאטה, עמודים זהים), בלי Claude.
           רץ ברקע, והתוצאה נכתבת ב-Copying check.json בתיקיית המטלה.
  העלאה  → moodle.send.prepare_batch / run_batch
           מכינים אצווה של עבודות מסומנות שהן חדשות או השתנו, ואחרי "כן" של אדם מעלים אותה ברקע
           דרך Claude in Chrome (מי שהעלה נרשם ב-Upload log.csv). האתר שואל מה המצב עד שהיא נגמרת.

כאן רק מחברים את הקוד הזה לאתר, ומכינים לאתר את המצב של כל מטלה, בלי שמות.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
from collections import OrderedDict, deque
from dataclasses import asdict, dataclass, field
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import pymupdf

from copying import check as copying
from grading import grade as grading, grade_edit
from moodle import moodle_verify, schema
from moodle import (anonymize as moodle_anonymize, atomic, claims, claude_code, claude_driver, console_script, grades as moodle_grades, pull_check,
                    ingest as moodle_ingest, lock as moodle_lock, moodle_count, paths, send as moodle_send, settings as cfg,
                    shared_folder, upload as moodle_upload, moodle_table, new_folders, send_grades, upload_log)
from datastore import doctor as integrity_doctor
import report

from . import folder_view, onedrive_check, script_upload, usage as grading_usage


def root_info() -> tuple[Path | None, str | None]:
    try:
        return shared_folder.find_root(), None
    except shared_folder.FolderNotFound as e:
        return None, str(e)


def find_assignment(root: Path, course: str, assignment: str) -> folder_view.Assignment:
    a = folder_view.Assignment(root / course / assignment)
    if not a.dir.is_dir() or paths.root_of(a.dir.resolve()) != root.resolve():
        raise FileNotFoundError(f"המטלה {course} / {assignment} לא נמצאה בתיקייה")
    return a


def _use_root(root: Path) -> None:
    """הקוד של אורי מוצא את התיקייה דרך ASSIGNMENT_DATA."""
    os.environ["ASSIGNMENT_DATA"] = str(root)


def _moodle_id(a: folder_view.Assignment) -> str:
    mid = a.details().get("id")
    if not mid:
        raise ValueError(f"אין מזהה מודל (id) בקובץ {paths.INFO} של המטלה")
    return str(mid)


PRACTICE = "זו מטלת תרגול: מושכים ממנה עבודות, בונים מכוון ובודקים, ולא מחזירים ממנה כלום למודל."


def _pull_from(a: folder_view.Assignment) -> str:
    """המזהה במודל שממנו מושכים: של המטלה עצמה, ובמטלת תרגול (paths.PRACTICE_OF) של המטלה שממנה היא לוקחת עבודות."""
    of = str(a.details().get(paths.PRACTICE_OF) or "")
    return of if of.isdigit() else _moodle_id(a)


def _not_practice(a: folder_view.Assignment) -> None:
    """לפני כל דבר שהולך למודל: מטלת תרגול לא מחזירה כלום."""
    if a.details().get(paths.PRACTICE_OF):
        raise UserError(PRACTICE)


def _hebrew_error(e: Exception, mid: str) -> str:
    text = str(e)
    if moodle_ingest.NO_FOLDERS in text or "not in a folder per student" in text:  # before "incomplete" and "7-Zip"
        return ("ההגשות הגיעו ממודל בלי תיקייה לכל סטודנט, ולכן לא נקלטו: שום הגשה ושום מספר לא השתנו. "
                "בדף ההגשות במודל מסמנים \"הורדת הגשות המאורגנות לתיקיות לפי סטודנט\" (ליד \"פעולות\") ומושכים שוב.")
    if moodle_anonymize.KEY_EMPTY in text:
        return ("טבלת המפתח של המטלה הזו ריקה או פגומה, אבל כבר יש בה הגשות ממוספרות. משיכה עכשיו הייתה נותנת לכל "
                "סטודנט מספר חדש, וציונים היו מגיעים לסטודנט הלא נכון, ולכן שום דבר לא השתנה. צריך לשחזר את "
                f"\"{paths.KEY}\" (למשל מהגרסאות הקודמות של הקובץ ב-OneDrive) לפני שמושכים.")
    if moodle_ingest.INCOMPLETE in text:  # before "7-Zip": this message names 7-Zip too
        return ("ה-ZIP שהגיע ממודל לא שלם: מודל עצר את ההורדה באמצע. שום הגשה ושום מספר לא השתנו. "
                "לוחצים שוב \"משוך הגשות\" כדי להוריד מחדש.")
    if "7-Zip" in text:
        if sys.platform == "darwin":
            return ("7-Zip לא מותקן במחשב הזה. מריצים שוב ב-Terminal את פקודת החיבור של Mac (היא מתקינה אותו), "
                    "או brew install sevenzip, ומנסים שוב.")
        return "7-Zip לא מותקן במחשב הזה. מתקינים פעם אחת: winget install 7zip.7zip, ומנסים שוב."
    if isinstance(e, paths.TwoFolders):
        return (f"מזהה המודל {mid} שמור בשתי תיקיות מטלה, ולכן לא משכתי: לא ברור לאיזו מהן ההגשות שייכות. "
                f"משאירים את המזהה רק בתיקייה הנכונה (ב-{paths.INFO}) ומושכים שוב. ({text})")
    if isinstance(e, moodle_anonymize.KeyBroken) and "changed during the pull" in text:
        return ("טבלת המפתח השתנתה באמצע המשיכה: כנראה מחשב אחר משך את אותה מטלה, ו-OneDrive הביא את הטבלה שלו. "
                "המשיכה החזירה כל קובץ למקומו ולא שינתה כלום. מחכים ש-OneDrive יסיים לסנכרן ומושכים שוב.")
    if isinstance(e, moodle_anonymize.KeyBroken) and "conflict copies" in text:
        return ("ב-OneDrive יש עותקים כפולים של הגשות, ולכן לא משכתי: לא ברור של מי כל קובץ. "
                f"בודקים אותם מול טבלת המפתח ומוחקים את העותק, ואז מושכים שוב. ({text})")
    if isinstance(e, moodle_anonymize.KeyBroken):
        return ("המשיכה נעצרה לפני ששינתה משהו: טבלת המפתח החדשה הייתה מזיזה או מאבדת סטודנט, או נותנת מספר אחד לשניים. "
                f"שום הגשה ושום מספר לא השתנו. צריך לבדוק את \"{paths.KEY}\" לפני משיכה נוספת. ({text})")
    if "No ZIP" in text:
        return (f"לא נמצא ZIP של המטלה בתיקיית ההורדות (Downloads). במודל: \"הצגת כל ההגשות\" ← "
                f"\"הורדת כל ההגשות\", ושם הקובץ צריך להיגמר ב-\"-{mid}.zip\".")
    return text


# ---------- כל אחד בצוות יכול למשוך ----------
# טבלת המפתח יושבת בתיקייה המשותפת, ו-ingest קורא אותה לפני שהוא ממספר, כך שכל סטודנט שומר
# על המספר שלו לא משנה מי משך. הסיכון היחיד: שני אנשים מושכים את אותה מטלה באותו זמן, לפני
# ש-OneDrive סנכרן את טבלת המפתח ביניהם. לכן:
#   * נעילה: בזמן משיכה יש בתיקיית המטלה קובץ שאומר מי מושך. אחרים מחכים.
#   * התנגשות: אם OneDrive בכל זאת יצר עותק כפול של טבלת המפתח, לא מושכים עד שמתקנים.
LOCK_FILE = paths.PULL_LOCK


def key_conflicts(a: folder_view.Assignment) -> list[str]:
    """עותקים כפולים של טבלת המפתח ש-OneDrive יוצר בהתנגשות (למשל "...-DESKTOP-ABC.csv"). הבדיקה עצמה ב-moodle/anonymize.py."""
    return moodle_anonymize.key_conflicts(a.dir)


def _take_lock(a: folder_view.Assignment) -> Path:
    try:
        return moodle_lock.take(a.dir, LOCK_FILE)
    except moodle_lock.Locked as e:
        raise UserError(f"{e.who} מושך את המטלה הזו עכשיו (התחיל ב-{e.since:%H:%M}). "
                        f"כדאי לחכות כמה דקות, לתת ל-OneDrive לסנכרן, ולנסות שוב.") from e


# ---------- משיכה ----------
def new_assignment(root: Path, course: str, assignment: str, moodle_id: str) -> folder_view.Assignment:
    """הגשה שעוד לא נמשכה (מקום ריק מהעשרה): יוצרים לה תיקייה עם מזהה המודל שלה, ואז מושכים כרגיל.

    הכותרת בעברית נכתבת אחרי המשיכה, מתוך שם ה-ZIP של מודל (כמו ב-ingest)."""
    mid = str(moodle_id).strip()
    if not re.fullmatch(r"\d{4,12}", mid):
        raise UserError("מזהה המטלה במודל הוא מספר: המספר שאחרי id= בכתובת של עמוד המטלה.")
    course_dir = next((c for c in folder_view.courses(root) if paths.course_id(c) == course), None)
    n = folder_view.slot(assignment)
    if course_dir is None or n is None or assignment != folder_view.slot_folder(n):
        raise FileNotFoundError(f"המטלה {course} / {assignment} לא נמצאה בתיקייה")
    _use_root(root)
    taken = paths.find_assignment(mid)
    if taken and taken.resolve() != (course_dir / assignment).resolve():
        raise UserError(f"מזהה המודל {mid} כבר שייך למטלה {folder_view.Assignment(taken).title}.")
    other = next((a for a in folder_view.assignments(course_dir) if folder_view.slot(a.dir.name) == n and a.dir.name != assignment), None)
    if other:
        raise UserError(f"ל{folder_view.slot_title(n)} כבר יש תיקייה ({other.dir.name}). כדאי לרענן את הדף.")
    a = folder_view.Assignment(course_dir / assignment)
    old = a.details().get("id")
    if old and str(old) != mid:
        raise UserError(f"ל{a.title} כבר שמור מזהה מודל אחר ({old}).")
    if not old:
        a.dir.mkdir(exist_ok=True)
        _write_info(a, {"id": mid, "course": course_dir.name, "name": assignment})
    return a


def _write_info(a: folder_view.Assignment, info: dict) -> None:
    atomic.write_json_atomic(a.dir / paths.INFO, info)  # atomic: a crash never leaves half a details file


def _title_from_zip(a: folder_view.Assignment, zip_path: Path, mid: str) -> None:
    """הגשה שנוצרה מכאן עוד בלי כותרת: הכותרת של מודל, מתוך שם ה-ZIP ("הגשה 3 - וקטורים")."""
    info = a.details()
    if info and not info.get("title"):
        info["title"] = moodle_ingest.name_from_zip(zip_path, mid)
        _write_info(a, info)


DUE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


def _due_from_moodle(a: folder_view.Assignment, listing: dict) -> None:
    """מועד ההגשה כמו שמודל מראה אותו (download_parts.js קורא אותו מעמוד המטלה): נשמר בפרטי המטלה, וממנו המשיכה
    הלילית (dashboard/scheduler.py) יודעת מתי המטלה נסגרת, בלי שמישהו יקליד. מועד שמודל שינה (הארכה) מתעדכן."""
    due = listing.get("due")
    info = a.details()
    if not info or not isinstance(due, str) or not DUE.fullmatch(due):
        return
    if str(info.get("due") or "")[:16] != due[:16]:
        info["due"] = due
        _write_info(a, info)


SINCE_MARGIN_S = 60 * 60  # משיכה חוזרת מבקשת גם את מה שהשתנה בשעה שלפני המשיכה הקודמת: הגשה שנכנסה בזמן שהיא רצה


def _since(a: folder_view.Assignment) -> int:
    """ממתי לבקש ממודל רק את מה שהשתנה (מילישניות מ-1970): המשיכה האחרונה ב-Pull log.csv, פחות שעה.
    0 (את כולם) כשאין משיכה קודמת או שאין עוד אף הגשה ממוספרת."""
    pulled = moodle_ingest.pulls(a.dir, complete_only=True)  # a pull cut to N students left others out: ask for all
    if not pulled or not a.key_rows():
        return 0
    try:
        last = datetime.fromisoformat(pulled[-1])
    except ValueError:
        return 0
    return max(0, int((last.timestamp() - SINCE_MARGIN_S) * 1000))


# ---------- כמה התקדמה המשיכה ----------
# הבקשה POST /api/pull נשארת פתוחה עד סוף המשיכה (גם 25 דקות של הורדה). בינתיים האתר שואל GET /api/pull
# ומראה מד התקדמות: phase הוא find (מחפש ZIP בהורדות), claude (Claude מבקש את ה-ZIP ממודל),
# parts (כמה חלקים כבר הגיעו לתיקיית ההורדות, מתוך כמה), download (בבתים),
# check ו-extract (באחוזים), number (בתיקיות של סטודנטים). eta_s: בערך כמה שניות נשארו לשלב הזה, לפי הקצב שלו
# עד עכשיו (None כשעוד לא ידוע). בסוף running=False, עם summary או error
@dataclass
class PullProgress:
    course: str = ""
    assignment: str = ""
    running: bool = False
    phase: str = ""
    done: int = 0
    total: int = 0  # 0 בהורדה: לא ידוע כמה גדול ה-ZIP (אין הורדה קודמת להשוות אליה)
    downloaded: bool = False  # ההורדה ממודל כבר התחילה
    summary: str = ""
    error: str = ""
    started_at: str = ""
    eta_s: int | None = None
    phase_at: float = 0.0  # מתי השלב הזה התחיל (time.time()), ו-phase_done: כמה היה גמור אז. מהם הקצב
    phase_done: int = 0
    moved_at: float = 0.0  # מתי done עלה בפעם האחרונה: מאז הזמן שנשאר יורד, ולא עולה בזמן שמחכים לחלק הבא


_pull = PullProgress()
_pull_lock = threading.Lock()


def pull_status() -> dict:
    with _pull_lock:
        return asdict(_pull)


PART_S = 12  # בערך כמה שניות לוקח חלק אחד של הורדה בחלקים, עד שיש קצב אמיתי (15 חלקים ב-~3 דקות, 2026-10-23)


_pull_lock_state: dict = {"path": None, "at": 0.0}
PULL_LOCK_REFRESH_S = 60


def _refresh_pull_lock() -> None:
    """A pull longer than LOCK_MINUTES used to look stuck: the lock's time moves with every progress report (once a minute)."""
    path = _pull_lock_state.get("path")
    if path is None or time.monotonic() - _pull_lock_state.get("at", 0.0) < PULL_LOCK_REFRESH_S:
        return
    _pull_lock_state["at"] = time.monotonic()
    try:
        if Path(path).exists():
            moodle_lock.refresh(Path(path))
    except OSError:
        pass


def _pull_report(phase: str, done: int = 0, total: int = 0) -> None:
    _refresh_pull_lock()
    with _pull_lock:
        now = time.time()
        if phase != _pull.phase or done < _pull.phase_done:
            _pull.phase_at, _pull.phase_done, _pull.moved_at = now, done, now
        elif done > _pull.done:
            _pull.moved_at = now
        _pull.phase, _pull.done, _pull.total = phase, done, total
        _pull.downloaded = _pull.downloaded or phase in ("download", "parts")
        _pull.eta_s = _eta(phase, done, total, _pull.moved_at - _pull.phase_at, done - _pull.phase_done,
                           waiting=now - _pull.moved_at)


def _eta(phase: str, done: int, total: int, elapsed: float, measured: int, waiting: float = 0) -> int | None:
    """כמה שניות נשארו לשלב, לפי הקצב שלו מתחילתו ועד ההתקדמות האחרונה, פחות מה שכבר עבר מאז (`waiting`).
    כך הוא יורד בין חלק לחלק, ולא יורד מתחת לזמן של החלקים שעוד לא התחילו. None כשאין ממה לדעת."""
    if total <= 0 or done >= total:
        return 0 if total > 0 else None
    if measured > 0 and elapsed >= 1:
        each = elapsed / measured
    elif phase == "parts":
        each = PART_S
    else:
        return None
    return round(max(each * (total - done) - waiting, each * (total - done - 1)))


def _expected_zip_size(a: folder_view.Assignment) -> int:
    """בערך כמה גדול ה-ZIP: ההורדה הקודמת הכי גדולה של המטלה (אותן הגשות, ועוד מה שהוגש מאז). 0 אם אין."""
    sizes = []
    for folder in (a.dir, _backup_dir(a)):  # kept on this computer; older pulls kept it in the assignment folder
        for p in folder.glob(f"{paths.DOWNLOAD_PREFIX} *") if folder else []:
            if f"({moodle_ingest.INCOMPLETE})" in p.name:  # a cut download is no measure
                continue
            if p.is_file() and p.suffix.lower() == ".zip":
                sizes.append(p.stat().st_size)
            elif p.is_dir():  # a download in parts
                sizes.append(sum(z.stat().st_size for z in p.glob("*.zip")))
    return max(sizes, default=0)


def _backup_dir(a: folder_view.Assignment) -> Path | None:
    try:
        return paths.backup_dir(a.dir)
    except ValueError:  # an assignment outside the data folder (it can't be pulled from here anyway)
        return None


def pull(root: Path, course: str, assignment: str, moodle_id: str | None = None, full: bool = False,
         limit: int = 0, by_script: bool = False) -> dict:
    """`by_script`: the person downloads, with the script they pasted into the grading page's console (pull_script);
    this waits for its list in Downloads and takes it. Claude does not open Moodle.
    `full`: ask Moodle for everyone. Otherwise, after a first pull, only for students whose submission changed since
    the last one (minutes instead of GBs); the others keep what they have. `limit`: at most that many students (the
    first in Moodle's grading table that have a submission); a later pull without it brings the rest."""
    global _pull
    with _pull_lock:
        _pull = PullProgress(course, assignment, running=True, phase="find",
                             started_at=datetime.now().isoformat(timespec="seconds"))
        job = _pull
    try:
        _script_wait.clear()
        rep = _do_pull(root, course, assignment, moodle_id, full, limit, by_script)
        job.summary = rep["summary"]
        # the copying check no longer starts after a pull: the site dropped its page (Matan, 2026-11-10)
        return rep
    except Exception as e:
        job.error = str(e)
        raise
    finally:
        with _pull_lock:
            job.running = False


def _do_pull(root: Path, course: str, assignment: str, moodle_id: str | None, full: bool = False,
             limit: int = 0, by_script: bool = False) -> dict:
    # Any computer may pull, a local data folder too (Ori, the pull owner, 2026-10-29): the key table of the folder it
    # pulls into is the one that counts, and anonymize.prepare keeps every number in it
    a = new_assignment(root, course, assignment, moodle_id) if moodle_id else find_assignment(root, course, assignment)
    _take_task_if_free(a.dir.parent, assignment, "pull")
    mid, source = _moodle_id(a), _pull_from(a)
    conflicts = key_conflicts(a)
    if conflicts:
        raise UserError(f"ב-OneDrive נוצר עותק כפול של טבלת המפתח ({', '.join(conflicts)}). "
                        "לפני משיכה נוספת צריך לאחד אותו עם הטבלה הראשית ולמחוק את העותק, כדי ששני סטודנטים לא יקבלו אותו מספר.")
    copies = moodle_anonymize.submission_conflicts(a.dir)
    if copies:
        raise UserError(f"ב-OneDrive נוצרו עותקים כפולים של הגשות ({', '.join(copies[:5])}): שני מחשבים כתבו את אותו מספר. "
                        "לא מושכים עד שמישהו בודק לאיזה סטודנט שייך כל קובץ (לפי טבלת המפתח) ומוחק את העותק.")
    _use_root(root)
    try:
        moodle_anonymize.check_key(a.dir)  # before downloading anything: a broken key would renumber everyone
        target = paths.find_assignment(mid)  # the ZIP of this id goes to this folder, and only to it
    except ValueError as e:  # paths.TwoFolders is one too
        raise UserError(_hebrew_error(e, mid)) from e
    if target is None or target.resolve() != a.dir.resolve():
        raise UserError(f"מזהה המודל {mid} לא מוביל לתיקייה של {a.title}, ולכן לא משכתי. כדאי לרענן את הדף.")
    if not by_script:
        _pull_report("connect")
        try:
            require_moodle(root, paths.course_id_of(a.dir), a.dir.name, "משכתי")
        except RuntimeError as e:  # an upload or another check is using Chrome right now
            raise UserError(str(e)) from e
    old_rows = a.key_rows()
    before = {r["number"] for r in old_rows}
    lock = _take_lock(a)
    _pull_lock_state.update(path=lock, at=time.monotonic())
    try:
        zip_path = _list_from_script(source) if by_script else _zip_from_moodle(a, source, 0 if full else _since(a), limit)
        _title_from_zip(a, zip_path, source)
        listing = _listing(zip_path)
        _due_from_moodle(a, listing)
        without_file = _without_file(zip_path)
        listed = _listed_users(zip_path)
        changed = int(listing.get("changed") or 0) if int(listing.get("since") or 0) > 0 else None
        available = int(listing.get("available") or 0)
        cut = int(listing.get("limit") or 0) if int(listing.get("limit") or 0) and available > int(listing.get("limit") or 0) else 0
        rows = moodle_ingest.ingest(mid, zip_path, on_progress=_pull_report)
    except pull_check.PullCheckFailed as e:
        raise UserError("הבדיקה שבסוף המשיכה מצאה בעיה, ולכן המשיכה בוטלה: כל קובץ חזר למקומו וטבלת המפתח לא השתנתה. "
                        f"מושכים שוב; אם זה חוזר, שולחים את ההודעה הזו לאורי. ({e})") from e
    except (FileNotFoundError, ValueError) as e:
        raise UserError(_hebrew_error(e, mid)) from e
    finally:
        lock.unlink(missing_ok=True)
    numbers = {r["number"] for r in rows}
    new = sorted(numbers - before)
    worksheet_notes = [] if by_script or source != mid else _worksheet_with_pull(a, mid)  # the worksheet came through Claude in Chrome
    return {
        "course": course, "assignment": assignment,
        "result": {"total": len(numbers), "new": len(new), "files": len(rows)},
        "summary": f"{len(numbers)} הגשות" + (f", {len(new)} חדשות" if new else ", אין חדשות"),
        "changed": changed,
        "notes": ([f"המשיכה הוגבלה ל-{cut} הגשות מתוך {available} שהיו במודל. משיכה בלי הגבלה תביא את כל השאר, "
                   "וכל מי שכבר נמשך שומר על המספר שלו."] if cut else [])
                 + ([f"ממודל הורדו רק {changed} סטודנטים שההגשה שלהם השתנתה מאז המשיכה הקודמת. כל השאר נשארו כמו שהיו."
                     if changed else "שום הגשה לא השתנתה במודל מאז המשיכה הקודמת, ולכן שום קובץ לא השתנה."]
                    if changed is not None else [])
                 + _check_notes(a)
                 + worksheet_notes
                 + [f"הקבצים נשמרו ב-\"{paths.TO_GRADE}\". "
                    + (f"ה-ZIP של מודל נשמר רק במחשב הזה, ב-\"{paths.BACKUP}\"." if moodle_ingest.keep_downloads()
                       else "ההורדה ממודל נמחקה מהמחשב הזה אחרי שהמשיכה נבדקה.")]
                 + ([f"{without_file} סטודנטים בטבלת ההגשות במודל הגיעו בלי קובץ (לא הגישו קובץ, או שמודל לא שלח אותו)."]
                    if without_file else [])
                 + ([f"בטבלת ההגשות במודל הופיעו רק {listed} סטודנטים, ובטבלת המפתח יש {known}. אף אחד לא נמחק ואף מספר לא השתנה, "
                     "אבל אם בטבלה במודל יש סינון (למשל \"לא נבדקו\" או אות ראשונה של שם), מבטלים אותו ומושכים שוב כדי לא לפספס הגשות."]
                    if listed and listed < (known := len({r["participant_id"] for r in old_rows})) else []),
        "pulled_at": datetime.now().isoformat(timespec="seconds"),
    }


# ---------- משיכה בסקריפט שהאדם מדביק (אורי, 2026-12-18) ----------
# Claude לא פותח את מודל. האתר נותן לאדם את הסקריפט (moodle/console_script.py) ופותח לו את עמוד ההגשות; הוא מדביק
# ב-console (F12), הסקריפט מוריד בחלקים לתיקיית ההורדות בחיבור שלו, והמשיכה כאן מחכה לרשימת החלקים וקולטת אותה
SCRIPT_PASTE_WAIT_S = 10 * 60  # כמה מחכים שהחלק הראשון יגיע (האדם עוד לא הדביק); בינתיים שאר הכפתורים נעולים
SCRIPT_PART_WAIT_S = 10 * 60  # כמה מחכים בין חלק לחלק לפני שמוותרים (הלשונית נסגרה)
_script_wait = threading.Event()  # "ביטול" באתר בזמן ההמתנה


def pull_script(root: Path, course: str, assignment: str, moodle_id: str | None = None, full: bool = False,
                limit: int = 0, rest: bool = False) -> dict:
    """הסקריפט של המטלה והכתובת של עמוד ההגשות שלה, לכפתור "משוך" באתר. לא מתחיל משיכה ולא נוגע במודל.
    הגשה שעוד לא נמשכה (`moodle_id` מהשדה בעמוד המשיכה): את כולם. `rest`: בלי מי שמשיכה קודמת כבר הביאה
    (moodle/moodle_count.py), אלא אם הגיש שוב."""
    _use_root(root)
    a = None if moodle_id else find_assignment(root, course, assignment)
    mid = str(moodle_id) if a is None else _moodle_id(a)
    source = mid if a is None else _pull_from(a)
    try:
        since = 0 if full or moodle_id else console_script.since_ms(mid)
        have = moodle_count.taken(a.dir) if rest and a is not None and not full else None
        text = console_script.build(source, since, limit, have)
    except ValueError as e:
        raise UserError(_hebrew_error(e, mid)) from e
    return {"id": source, "url": console_script.grading_url(source), "script": text, "since": since, "limit": limit}


def cancel_script_wait() -> dict:
    """"ביטול" בזמן שהמשיכה מחכה לסקריפט: ההמתנה נגמרת, ושום דבר לא נקלט."""
    _script_wait.set()
    return {"ok": True}


def _list_from_script(mid: str) -> Path:
    """מחכה לרשימת החלקים שהסקריפט שומר אחרון בתיקיית ההורדות, ומחזיר אותה. עד שמגיע חלק ראשון השלב הוא "paste"."""
    started = moved = time.time()
    seen = 0
    _pull_report("paste")
    while True:
        try:
            newest = moodle_ingest.find_download(mid)
        except FileNotFoundError:
            newest = None
        if newest is not None and newest.suffix.lower() == moodle_ingest.LIST and newest.stat().st_mtime >= started - 2:
            return newest
        arrived, planned = moodle_ingest.parts_progress(mid, started)
        if arrived > seen:
            seen, moved = arrived, time.time()
        _pull_report("parts", arrived, planned) if arrived else _pull_report("paste")
        if _script_wait.is_set():
            raise UserError("המשיכה בוטלה. שום דבר לא נקלט ושום מספר לא השתנה."
                            + (" הסקריפט עוד רץ בלשונית של מודל: סוגרים אותה." if seen else ""))
        if not seen and time.time() - started > SCRIPT_PASTE_WAIT_S:
            raise UserError("שום חלק לא הגיע לתיקיית ההורדות תוך 10 דקות, אז הפסקתי לחכות. לוחצים שוב \"משוך\", "
                            "ומדביקים את הסקריפט ב-console של עמוד ההגשות (F12 ← Console ← Ctrl+V ← Enter).")
        if seen and time.time() - moved > SCRIPT_PART_WAIT_S:
            raise UserError(f"הגיעו {seen} חלקים ואז ההורדה נעצרה (10 דקות בלי חלק חדש ובלי רשימת החלקים). "
                            "כנראה הלשונית של מודל נסגרה או שהפס שם אדום. שום דבר לא נקלט: לוחצים שוב \"משוך\".")
        _script_wait.wait(DOWNLOAD_POLL_S)


def _worksheet_with_pull(a: folder_view.Assignment, mid: str, downloader=None, downloads: Path | None = None,
                         wait_s: float | None = None) -> list[str]:
    """אחרי המשיכה: Claude מוריד ממודל גם את גיליון הציונים (Offline grading worksheet), והמערכת שומרת אותו בתיקיית
    המטלה בלי שום עמודה שמזהה אדם (moodle_table.save_worksheet) וממלאת אותו מהציונים. המקור (עם שמות ומיילים) נמחק
    מההורדות. כישלון כאן לא מבטל את המשיכה: ההגשות כבר נשמרו. מחזיר שורות לדוח."""
    _pull_report("worksheet")
    try:
        info = paths.read_info(a.dir)
        started = time.time()
        got = (downloader or _make_downloader()).download_worksheet(info)
        status = got.get("status")
        if status == "not_enabled":
            return ['גיליון הציונים לא הורד: במטלה הזו "גיליון ציונים לא מקוון" (Offline grading worksheet) כבוי במודל. '
                    "ההגשות נמשכו כרגיל; כדי שהציונים יעלו למודל, המרצה צריך להפעיל אותו בהגדרות המטלה (סוגי משוב)."]
        if status != "started":
            return [f"גיליון הציונים לא הורד ממודל ({got.get('message') or status}). ההגשות נמשכו כרגיל, "
                    "והגיליון יורד שוב במשיכה הבאה ולפני כל העלאת ציונים."]
        sheet = send_grades.wait_for_worksheet(mid, started, downloads,
                                               send_grades.WORKSHEET_WAIT_S if wait_s is None else wait_s)
        if sheet is None:
            return ["גיליון הציונים לא הגיע להורדות תוך דקה. ההגשות נמשכו כרגיל, והגיליון יורד שוב במשיכה הבאה."]
        try:
            saved = moodle_table.save_worksheet(a.dir, sheet)
        finally:
            sheet.unlink(missing_ok=True)  # יש בו שמות ומיילים: לא נשאר בהורדות
        return [f"גיליון הציונים של מודל נשמר בתיקיית המטלה (\"{paths.MOODLE_WORKSHEET}\", {saved['rows']} סטודנטים, בלי שמות "
                "ובלי מיילים), ומתמלא לבד בכל ציון שניתן או נערך."]
    except Exception as e:  # noqa: BLE001 - המשיכה עצמה כבר הצליחה
        return [f"גיליון הציונים לא נשמר ({e}). ההגשות נמשכו כרגיל."]


def _listing(download: Path) -> dict:
    """הרשימה של הורדה בחלקים (moodle/download_parts.js), או {} ל-ZIP אחד ולרשימה שאי אפשר לקרוא."""
    if download.suffix.lower() != moodle_ingest.LIST:
        return {}
    try:
        listed = json.loads(download.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return listed if isinstance(listed, dict) else {}


def _check_notes(a: folder_view.Assignment) -> list[str]:
    """מה הבדיקה שבסוף המשיכה מצאה (moodle/pull_check.py, "Pull check.json"), במילים: מספרים בלבד."""
    c = pull_check.read(a.dir)
    if not c or not c.get("ok"):
        return []
    lines = [f"נבדק אחרי המשיכה: אף קובץ לא נעלם ואף סטודנט לא איבד או החליף מספר. "
             f"{c.get('students_before', 0)} סטודנטים היו, {c.get('students_after', 0)} יש עכשיו"
             + (f"; {c['files_written']} קבצים נכתבו, {c.get('files_moved_to_earlier', 0)} גרסאות קודמות עברו ל-\"{paths.EARLIER}\""
                if c.get("files_written") or c.get("files_moved_to_earlier") else "")
             + f"; {c.get('files_unchanged', c.get('files_in_folder', 0))} קבצים לא השתנו."]
    if c.get("with_date_no_file"):
        lines.append(f"במודל {c['with_date_no_file']} סטודנטים יותר מופיעים עם תאריך הגשה ממה שהגיע מהם קבצים "
                     "(אולי הגישו טקסט בלי קובץ). כדאי לבדוק במודל.")
    return lines


def _without_file(download: Path) -> int:
    """בהורדה בחלקים: כמה סטודנטים ביקשנו ממודל ולא הגיעו באף חלק (לפי הרשימה של moodle/download_parts.js)."""
    if download.suffix.lower() != moodle_ingest.LIST:
        return 0
    try:
        listed = json.loads(download.read_text(encoding="utf-8"))
        asked = sum(int(f.get("asked") or 0) for f in listed.get("files") or [])
        came = sum(int(f.get("students") or 0) for f in listed.get("files") or [])
        return max(0, asked - came) + int(listed.get("empty") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        return 0


def _listed_users(download: Path) -> int:
    """בהורדה בחלקים: כמה סטודנטים היו בטבלת ההגשות במודל (0 כשלא ידוע)."""
    if download.suffix.lower() != moodle_ingest.LIST:
        return 0
    try:
        return int(json.loads(download.read_text(encoding="utf-8")).get("users") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        return 0


DOWNLOAD_POLL_S = 2.0  # כל כמה שניות מסתכלים בתיקיית ההורדות אם ה-ZIP הגיע
DOWNLOAD_WAIT_S = 25 * 60  # הכי הרבה שמחכים להורדה: פחות מ-30 הדקות שאחריהן נעילת המשיכה נחשבת תקועה
# הורדה בחלקים (moodle/download_parts.js): הריצה של Claude נגמרת רק כשכל החלקים הגיעו, ואז נשאר לחכות לרשימה
PARTS_LIST_WAIT_S = 180


def _download_safely(downloader, a: folder_view.Assignment, since: int = 0, limit: int = 0) -> dict:
    """downloader.download, בלי לזרוק: התשובה חוזרת מה-thread כמו כל תשובה אחרת. `since`: רק מה שהשתנה מאז.
    `limit`: לא יותר מכמה סטודנטים."""
    try:
        info = paths.read_info(a.dir)
        return downloader.download({**info, **({"since": since} if since else {}), **({"limit": limit} if limit else {})})
    except Exception as e:  # noqa: BLE001 — מוצג באתר
        return {"status": "error", "message": f"ההורדה נכשלה ({type(e).__name__})."}


def _make_downloader():
    return claude_driver.ClaudeChromeDriver()


def _zip_from_moodle(a: folder_view.Assignment, mid: str, since: int = 0, limit: int = 0) -> Path:
    """ההגשות, ממודל עצמו: Claude בכרום מוריד אותן עכשיו. ZIP ישן שמחכה בתיקיית ההורדות לא נלקח: משיכה היא
    תמיד הורדה טרייה ממודל, אחרי שהבדיקה (require_moodle) ראתה שהתוסף והמודל מחוברים."""
    with _send_lock:  # ההורדה, הבדיקה וההעלאה היו מפעילות את אותו כרום
        if _send.running:
            raise UserError("העלאה למודל רצה עכשיו בכרום. אפשר למשוך כשהיא תסתיים.")
        if _checking:
            raise UserError("בדיקת החיבור למודל רצה עכשיו בכרום. כדאי לנסות שוב בעוד דקה.")
    # One download from Moodle at a time on this computer, for any assignment and from any dashboard on it: two at once
    # in the same Chrome each clicked the folders option on 2026-10-23, and parts came without folders
    try:
        chrome_lock = moodle_lock.take(_work_dir(), CHROME_PULL_LOCK)
    except moodle_lock.Locked as e:
        raise UserError(f"{e.who} מושך עכשיו הגשות ממודל במחשב הזה (התחיל ב-{e.since:%H:%M}). "
                        "משיכה אחת בכל פעם: כדאי לחכות שתסתיים ולנסות שוב.") from e
    try:
        return _download_with_chrome(a, mid, since, limit)
    finally:
        chrome_lock.unlink(missing_ok=True)


CHROME_PULL_LOCK = paths.PULL_LOCK  # בתיקיית העבודה המקומית (ASSIGNMENT_WORK), לא בתיקיית המטלה


def _work_dir() -> Path:
    d = paths.work_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d


def _download_with_chrome(a: folder_view.Assignment, mid: str, changed_since: int = 0, limit: int = 0) -> Path:
    """Claude בכרום מוריד ממודל בחלקים, ומחכים שהכול יגיע לתיקיית ההורדות. `changed_since`: רק מה שהשתנה מאז.
    `limit`: לא יותר מכמה סטודנטים."""
    global _checking
    with _send_lock:
        _checking = True
    _pull_report("claude")
    # Claude's run lasts until every part is in (it waits for the page's script), so it runs in a thread and
    # the parts that reach Downloads meanwhile move the progress bar
    answer: dict = {}
    downloader = _make_downloader()
    worker = threading.Thread(target=lambda: answer.update(_download_safely(downloader, a, changed_since, limit)), daemon=True)
    try:
        if isinstance(downloader, claude_driver.ClaudeChromeDriver):
            claude_driver.open_chrome()  # closed Chrome (the night pull, nobody at the computer): open it first
        since = time.time()
        worker.start()
        while worker.is_alive():
            worker.join(DOWNLOAD_POLL_S)
            arrived, planned = moodle_ingest.parts_progress(mid, since)
            if arrived:
                _pull_report("parts", arrived, planned)
        result = answer
    finally:
        with _send_lock:
            _checking = False
    if result.get("status") != "started":
        if result.get("message") == claude_driver.NOT_LOGGED_IN:
            _drop_status_cache()
        if "folder" in (result.get("message") or "").lower():
            raise UserError("ההורדה ממודל נעצרה: האפשרות \"הורדת הגשות המאורגנות לתיקיות לפי סטודנט\" כבויה במודל, "
                            "ובלי תיקייה לכל סטודנט אי אפשר לדעת של מי כל קובץ. מסמנים אותה בדף ההגשות (ליד \"פעולות\") "
                            "ומושכים שוב. שום הגשה ושום מספר לא השתנו.")
        raise UserError(f"ההורדה ממודל לא התחילה: {result.get('message') or 'Claude לא פירט למה.'}")
    parts = result.get("parts") or 0
    expected = _expected_zip_size(a)

    def on_size(n: int) -> None:
        # each part reaches Downloads as soon as it is in, and the list of parts comes last. Claude's answer may lack
        # the number of parts (seen on 2026-10-23): then the parts that arrive still show it, out of an unknown total
        arrived, planned = moodle_ingest.parts_progress(mid, since)
        if parts or arrived:
            _pull_report("parts", min(parts, arrived) if parts else arrived, parts or planned)
        elif n:
            _pull_report("download", n, expected)

    # In parts Claude returned once every part was in: only the list of parts is still on its way
    wait_s = PARTS_LIST_WAIT_S if parts else DOWNLOAD_WAIT_S
    try:
        return moodle_ingest.wait_for_download(mid, since, poll_s=DOWNLOAD_POLL_S, total_s=wait_s,
                                               start_s=wait_s if parts else 180, on_size=on_size)
    except TimeoutError as e:
        if parts:
            raise UserError(f"ההורדה בחלקים ({parts} חלקים) הסתיימה בכרום, אבל רשימת החלקים לא הגיעה לתיקיית ההורדות. "
                            "לוחצים שוב \"משוך הגשות\".") from e
        if "did not start" in str(e):
            raise UserError("Claude ביקש ממודל את ה-ZIP, אבל ההורדה לא התחילה בכרום. אם כרום שואל איפה לשמור, "
                            "מכבים בהגדרות שלו את \"שאל איפה לשמור כל קובץ\" ומושכים שוב.") from e
        raise UserError("ההורדה ממודל לא הסתיימה בזמן. כדאי לבדוק בכרום שמודל פתוח ומחובר, וללחוץ שוב \"משוך הגשות\".") from e


# ---------- החזרה ----------
def prepare_return(root: Path, course: str, assignment: str) -> dict:
    a = find_assignment(root, course, assignment)
    _not_practice(a)
    mid = _moodle_id(a)
    who = _upload_lock_holder(a)
    with _send_lock:
        if not who and _send.running and (_send.course, _send.assignment) == (course, assignment):
            who = moodle_lock.me()  # ההעלאה שלנו רצה
    if who:  # ההכנה כותבת לתיקיית ההעלאה, וזה לא הזמן לגעת בה
        raise UserError(f"{who} מעלה את המטלה הזו עכשיו. אפשר להכין החזרה כשההעלאה תסתיים.")
    _use_root(root)
    worksheet = moodle_upload.find_worksheet(mid)
    rep = moodle_upload.prepare_upload(a.dir, worksheet)
    notes = []
    if rep["missing_results"]:
        notes.append(f"עוד אין ציון ל-{len(rep['missing_results'])} הגשות (למשל {', '.join(rep['missing_results'][:5])}).")
    if rep["unknown_numbers"]:
        notes.append(f"יש ציונים למספרים שלא בטבלת המפתח: {', '.join(rep['unknown_numbers'][:5])}.")
    if rep["grades_filled"] is None:
        notes.append(f"לא נמצא גיליון ציונים של מודל בהורדות. במודל: \"הורדת גיליון ציונים\" (שם הקובץ נגמר ב-\"-{mid}.csv\").")
    if rep["too_big"]:
        notes.append(f"קבצים גדולים מדי למודל: {', '.join(rep['too_big'][:5])}.")
    notes.append(f"ההוראות להעלאה נמצאות בקובץ \"{moodle_upload.INSTRUCTIONS_FILE}\" בתיקייה \"{paths.UPLOAD}\".")
    return {
        "course": course, "assignment": assignment,
        "summary": f"{rep['results']} ציונים מתוך {rep['submissions']} הגשות, {len(rep['feedback_zips'])} קובצי ZIP של משוב",
        "report": rep, "notes": notes,
    }


class UserError(Exception):
    """שגיאה עם הסבר בעברית למשתמש."""


# ---------- בדיקה ----------
@dataclass
class GradeJob:
    """בדיקה אחת שרצה ברקע. האתר שואל מה המצב עד שהיא נגמרת."""
    course: str = ""
    assignment: str = ""
    numbers: list[str] = field(default_factory=list)
    running: bool = False
    done: dict[str, str] = field(default_factory=dict)  # מספר → graded / failed / skipped
    report: dict | None = None
    summary: str = ""
    error: str = ""
    started_at: str = ""
    finished_at: str = ""
    stopping: bool = False  # ביקשו לעצור: הגשות שעוד לא נשלחו ל-Claude לא יישלחו


_job = GradeJob()
_job_lock = threading.Lock()
# הדגל שהבדיקה שרצה בודקת לפני כל הגשה. נפרד מ-_stop של ההעלאה: עצירה של אחת לא עוצרת את השנייה
_grade_stop = threading.Event()


def stop_grading() -> dict:
    """עוצר את הבדיקה שרצה: מה שכבר נשלח ל-Claude מסתיים ונשמר, והשאר נשאר "ממתינה לבדיקה"."""
    with _job_lock:
        if _job.running:
            _job.stopping = True
            _grade_stop.set()
    return grade_status()


def grade_status() -> dict:
    with _job_lock:
        return {**asdict(_job), "total": len(_job.numbers)}


def start_grading(root: Path, course: str, assignment: str, numbers: list[str] | None = None,
                  ask: grading.Ask | None = None, wait: bool = False, **opts) -> dict:
    """מתחיל לבדוק ברקע. זורק NoRubric אם למטלה אין מחוון, NoApiKey אם אין מפתח, ו-RuntimeError אם כבר רצה בדיקה."""
    global _job
    a = find_assignment(root, course, assignment)
    ctx = grading.load_context(a.dir, send_solution=False)
    grading.require_rubric(ctx)
    if ask is None:
        ask = grading.claude_ask()
        # with an ask of its own grade_assignment runs no zoom pass (locate.py). An assignment with a sheet of its own
        # (calculus) needs it: its notes are drawn around the very line they speak of (31.12). The others stay as they were
        zoom = grading.sheet_zoom(ctx)
        if zoom is not None:
            opts["locate_ask"] = zoom
    todo = grading.pending(a.dir) if numbers is None else [grading.number_key(n) for n in numbers]
    with _job_lock:
        if _job.running:
            raise RuntimeError("בדיקה אחרת כבר רצה. כדאי לחכות שתסתיים.")
        _job = GradeJob(course, assignment, todo, running=bool(todo),
                        started_at=datetime.now().isoformat(timespec="seconds"))
        job = _job
        _grade_stop.clear()
    if not todo:
        job.summary = "אין הגשות שמחכות לבדיקה."
        job.finished_at = job.started_at
        return grade_status()

    def progress(n: str, what: str) -> None:
        with _job_lock:
            job.done[n] = what

    def run() -> None:
        try:
            rep = grading.grade_assignment(a.dir, todo, ask=ask, on_progress=progress, stop=_grade_stop, **opts)
            job.report, job.summary = asdict(rep), rep.summary()
        except (grading.NoApiKey, grading.ClaudeLimit) as e:
            job.error = str(e)
        except Exception as e:  # השגיאה מוצגת באתר במקום שהבדיקה תיעלם בשקט
            job.error = f"הבדיקה נכשלה: {e}"
        finally:
            with _job_lock:
                job.running = False
                job.finished_at = datetime.now().isoformat(timespec="seconds")

    t = threading.Thread(target=run, daemon=True)
    t.start()
    if wait:
        t.join()
    return grade_status()


# ---------- העתקות ----------
# בדיקת העתקות אחת בכל פעם בתהליך הזה. היא כותבת רק את Copying check.json, אז שתי בדיקות בשני מחשבים
# לכל היותר דורסות זו את התוצאה של זו, באותו תוכן
@dataclass
class CopyJob:
    course: str = ""
    assignment: str = ""
    running: bool = False
    done: int = 0
    total: int = 0
    summary: str = ""
    error: str = ""
    started_at: str = ""
    finished_at: str = ""


_copy = CopyJob()
_copy_lock = threading.Lock()


def copying_status() -> dict:
    with _copy_lock:
        return asdict(_copy)


def start_copying(root: Path, course: str, assignment: str, wait: bool = False) -> dict:
    """מתחיל בדיקת העתקות ברקע. RuntimeError אם כבר רצה אחת."""
    global _copy
    a = find_assignment(root, course, assignment)
    with _copy_lock:
        if _copy.running:
            raise RuntimeError("בדיקת העתקות כבר רצה. כדאי לחכות שתסתיים.")
        _copy = CopyJob(course, assignment, running=True, started_at=datetime.now().isoformat(timespec="seconds"))
        job = _copy

    def progress(done: int, total: int) -> None:
        with _copy_lock:
            job.done, job.total = done, total

    def run() -> None:
        try:
            job.summary = copying.check_assignment(a.dir, on_progress=progress).summary()
        except Exception as e:  # השגיאה מוצגת באתר במקום שהבדיקה תיעלם בשקט
            job.error = f"בדיקת ההעתקות נכשלה: {e}"
        finally:
            with _copy_lock:
                job.running = False
                job.finished_at = datetime.now().isoformat(timespec="seconds")

    t = threading.Thread(target=run, daemon=True)
    t.start()
    if wait:
        t.join()
    return copying_status()


_copy_reports: dict[str, tuple[int, int, dict]] = {}


def copying_state(assignment_dir: Path) -> dict | None:
    """מה שהאתר מציג בדף "העתקות": הזוגות החשודים (מספרים בלבד), מתי נבדק, והאם הגיעו קבצים מאז."""
    path = copying.report_path(assignment_dir)
    try:
        st = path.stat()
    except OSError:
        return None
    hit = _copy_reports.get(str(path))
    if not hit or hit[:2] != (st.st_size, st.st_mtime_ns):
        hit = (st.st_size, st.st_mtime_ns, copying.read_report(assignment_dir))
        _copy_reports[str(path)] = hit
    rep = hit[2]
    return {"checkedAt": rep.get("checked_at"), "by": rep.get("by") or "", "summary": rep.get("summary") or "",
            "checked": rep.get("checked") or 0, "repeated": rep.get("repeated") or [],
            "pairs": rep.get("pairs") or [], "stale": copying.is_stale(assignment_dir, rep)}


# ---------- חלוקת העבודות בצוות ----------
# כל בודק כותב רק לקובץ שלו ב-"Who grades what" (moodle/claims.py). הנעילה רק מונעת משתי לשוניות באותו מחשב
# לכתוב אותו קובץ בבת אחת. בין מחשבים OneDrive מעביר את הקבצים, והאתר שואל כל כמה שניות (GET /api/claims).
MAX_NAME = 40
_claims_lock = threading.Lock()


def me() -> dict:
    return {"name": claims.me(), "set": claims.name_set()}


def set_my_name(root: Path | None, name: str) -> dict:
    """השם שלי בצוות: נשמר ב-.env של המחשב הזה. מה שכבר לקחתי עובר לשם החדש."""
    name = " ".join(str(name or "").split())
    if not name or len(name) > MAX_NAME:
        raise UserError(f"השם צריך להיות באורך 1 עד {MAX_NAME} תווים.")
    old = claims.me()
    with _claims_lock:
        cfg.save_env("GRADER_NAME", name)
        if root:
            for course_dir in folder_view.courses(root):
                claims.rename_tasks(course_dir, old, name)
                for a in folder_view.assignments(course_dir):
                    claims.rename(a.dir, old, name)
    return me()




def new_course(root: Path, name, title, by: str = "", year=None, semester=None, count=None, start=None) -> dict:
    """קורס חדש (אדמין, POST /api/courses, מסך ההרשאות): נפתח בשנה ובסמסטר עם מטלה אחת (אפשר להגדיל אחר כך מהכפתור
    "הוספה"), כמו כל קורס שנפתח משם. בלי שנה וסמסטר: הסמסטר האחרון שיש בו קורסים. שם שכבר יש לו קורס נדחה: קורס
    קיים מוסיפים לו מטלות מהכפתור "הוספה", לא מכאן. השם בעברית והשם באנגלית נשמרים ב-`Course details.json`."""
    name = " ".join(str(name or "").split())
    taken = {c["name"].lower() for c in new_folders.options(root, folder_view.COURSE_TITLES)["courses"]}
    if name.lower() in taken or name.lower() in {n.lower() for n in paths.NOT_COURSES}:
        raise UserError("כבר יש קורס בשם הזה.")
    if year is None or semester is None:
        year, semester = _default_period(root)
    try:
        made = new_folders.add_course(root, year, semester, name, title, count or 1, 1 if start is None else start,
                                      folder_view.COURSE_TITLES)
    except (new_folders.NewFolderError, RuntimeError) as e:
        raise UserError(str(e)) from None
    forget_views()
    return {"folder": paths.course_name(made["course"]), "title": " ".join(str(title or "").split())[:80], **made}


def _default_period(root: Path) -> tuple[str, str]:
    """הסמסטר האחרון שיש בו קורסים (שם נפתח קורס חדש כשלא אמרו אחרת), ואם אין: הסמסטר הראשון של השנה האחרונה."""
    with_courses = [p for p in paths.period_dirs(root) if any(c.is_dir() for c in p.iterdir())]
    period = (with_courses or paths.period_dirs(root))
    if not period:
        raise UserError("אין שנה וסמסטר בתיקיית הנתונים. פותחים קורס מהכפתור \"הוספה\" ובוחרים שנה וסמסטר.")
    return period[-1].parent.name, period[-1].name


def _course_dir(root: Path, course: str) -> Path:
    d = root / course  # course is the course id: <year>/<semester>/<course>
    if not course or not d.is_dir() or paths.root_of(d.resolve() / "x") != root.resolve():
        raise FileNotFoundError(f"הקורס {course} לא נמצא בתיקייה")
    return d


def set_task(root: Path, course: str, assignment: str, stage: str, take: bool) -> dict:
    """לוקח (או משחרר) את המשיכה או את ההחזרה של מטלה. גם של מטלה שעוד לא נמשכה ואין לה תיקייה."""
    if stage not in claims.STAGES:
        raise UserError("שלב לא מוכר")
    key = claims.task_key(assignment, stage)
    with _claims_lock:
        owner = claims.set_task(_course_dir(root, course), key, take)
    return {"stage": stage, "owner": owner}


def _mine_by_name(owner: dict | None) -> dict | None:
    """משימה שרשומה על אותו אדם בשם אחר ("אורי" / "אורי (אוניברסיטה)") היא שלי: בלי זה הכפתור ננעל לבעליו
    (חדו"א 1 הגשה 7, 2027-01-01)."""
    return {**owner, "who": claims.me()} if owner and claims.same_person(owner["who"], claims.me()) else owner


def _take_task_if_free(course_dir: Path, assignment: str, stage: str) -> None:
    """מי שמושך או מעלה בלי שמישהו לקח את המשימה נרשם עליה, כדי שהצוות יראה מי עושה אותה."""
    key = claims.task_key(assignment, stage)
    with _claims_lock:
        if key not in claims.task_owners(course_dir):
            claims.set_task(course_dir, key, True)


# ---------- מה השתנה בתיקייה ----------
# האתר שואל כל כמה שניות (GET /api/changes) ומקבל חתימה של התיקייה: שמות, זמני שינוי וגדלים של הקבצים שהמצב
# נבנה מהם. כשמשהו השתנה (בודק אחר לקח עבודות, OneDrive הביא ציונים, מישהו משך), החתימה משתנה והאתר טוען מחדש.
_WATCHED = (paths.TO_GRADE, paths.MARKED, paths.UPLOAD, paths.NOTES, paths.CLAIMS, paths.OFFICIAL_KEY)


def _scan(h, folder: Path) -> None:
    try:
        with os.scandir(folder) as it:
            for e in sorted(it, key=lambda e: e.name):
                if e.is_dir(follow_symlinks=False):  # תיקייה: רק השם. Windows מעדכן את הזמן שלה באיחור, ואת התוכן סורקים בנפרד
                    h.update(f"{e.name}/\n".encode("utf-8", "surrogatepass"))
                    continue
                st = e.stat(follow_symlinks=False)
                h.update(f"{e.name}|{st.st_mtime_ns}|{st.st_size}\n".encode("utf-8", "surrogatepass"))
    except OSError:
        h.update(b"-\n")


def _watched_dirs(root: Path) -> list[Path]:
    """התיקיות שהמצב שהאתר מציג נבנה מהן: תיקיית הקורס, "Who does what", הגדרות הקורס, ובכל מטלה התיקייה ו-_WATCHED."""
    out: list[Path] = []
    for course_dir in folder_view.courses(root):
        # Statistics/<קורס>: מסד הנתונים הסטטיסטי (stats/), כדי שעדכון ממחשב אחר יגיע לאתר תוך 5 שניות
        out += [course_dir, course_dir / paths.TASKS, course_dir / paths.COURSE_SETTINGS,
                root / paths.STATISTICS / paths.course_id(course_dir)]
        for a in folder_view.assignments(course_dir):
            out += [a.dir, *(a.dir / sub for sub in _WATCHED)]
    return out


def changes(root: Path) -> str:
    h = hashlib.sha1()
    for folder in _watched_dirs(root):
        if folder.parent == root:
            h.update(f"#{folder.name}\n".encode("utf-8", "surrogatepass"))
        _scan(h, folder)
    with _job_lock:  # הבדיקה שרצה כאן: כל עבודה שנגמרה משנה את מה שהאתר מציג
        h.update(f"{_job.running}|{len(_job.done)}\n".encode())
    return h.hexdigest()


# ---------- "סנכרון": קוראים מחדש מ-OneDrive ----------
UNREADABLE = ("תיקיית OneDrive לא נקראת עכשיו ({error}). בדרך כלל זה אומר ש-OneDrive צריך להתחבר מחדש לאוניברסיטה: "
              "מפעילים את הקיצור \"חיבור OneDrive BGU\" בשולחן העבודה, מתחברים ומאשרים בטלפון, ולוחצים שוב על סנכרון.")
UNREADABLE_MAC = ("תיקיית OneDrive לא נקראת עכשיו ({error}). פותחים את OneDrive מסרגל התפריטים למעלה, מתחברים עם חשבון "
                  "האוניברסיטה אם הוא מבקש, ולוחצים שוב על סנכרון. אם כתוב Operation not permitted, ה-Mac לא נותן "
                  "למערכת לקרוא את התיקייה: הגדרות המערכת → פרטיות ואבטחה, ומאשרים שם.")


def _unreadable(e: OSError) -> str:
    return (UNREADABLE_MAC if sys.platform == "darwin" else UNREADABLE).format(error=e.strerror or e)


def refresh(root: Path) -> dict:
    """הכפתור "סנכרון" באתר: קורא מחדש את כל התיקייה מהדיסק, בלי שום זיכרון מהקריאה הקודמת, ובודק ש-OneDrive
    עצמו מסנכרן אותה במחשב הזה (onedrive_check). מחזיר את המצב המלא, את החתימה שלו (כדי שהאתר לא יטען שוב
    בסיבוב הבא) ומה מצב OneDrive."""
    _notes.clear()
    forget_views()
    try:
        dirs = _watched_dirs(root)
    except OSError as e:
        raise UserError(_unreadable(e)) from e
    od = onedrive_check.status(root, dirs)
    try:
        st = state(root)
    except OSError as e:
        raise UserError(_unreadable(e)) from e
    return {"state": st, "sig": changes(root), "onedrive": od, "at": datetime.now().isoformat(timespec="seconds")}

def _fresh_lock_holder(lock: Path) -> str | None:
    """Who holds a lock that is still alive (younger than LOCK_MINUTES), or None. A stuck lock is not "in progress"."""
    try:
        if not lock.exists() or datetime.now() - datetime.fromtimestamp(lock.stat().st_mtime) >= timedelta(minutes=moodle_lock.LOCK_MINUTES):
            return None
        return moodle_lock.parse(lock.read_text(encoding="utf-8", errors="replace"))[0]
    except OSError:
        return None


def integrity_view(root: Path, course: str | None = None, assignment: str | None = None) -> list[dict]:
    """datastore doctor for every assignment (or one): problems by code and level, numbers only, never names."""
    if course and assignment:
        return [integrity_doctor.check(find_assignment(root, course, assignment).dir).as_dict()]
    import stats

    # כל המטלות: מטלה שהתיקיות שלה לא השתנו לא נבדקת שוב (_memo). הבדיקה של הכול לקחה 32 שניות בכל טעינה של האתר
    return [_memo("integrity", a, lambda a=a: integrity_doctor.check(a).as_dict()) for a in stats.assignment_dirs(root)]


def fix_integrity(root: Path, course: str, assignment: str, dry_run: bool = True) -> dict:
    """What datastore doctor can repair by itself (stuck locks, graders' and claims conflict copies, statistics copies)."""
    a = find_assignment(root, course, assignment)
    done = integrity_doctor.fix(a.dir, dry_run=dry_run)
    forget_views()
    return {"done": done, "dryRun": dry_run, "report": integrity_doctor.check(a.dir).as_dict()}


def stats_view(root: Path, course: str | None = None) -> list[dict]:
    """הסטטיסטיקה של כל המטלות (או של קורס אחד), דרך stats בלבד: הקובץ השמור ב-Statistics/ אם הוא עדיין משקף את
    התיקייה, אחרת חישוב ושמירה. מטלה שהחישוב שלה נכשל לא מסתירה את האחרות."""
    import stats

    out = []
    for a in stats.assignment_dirs(root):
        if course and not paths.is_course(a, course):
            continue
        try:  # מטלה שהתיקיות שלה לא השתנו: מה שכבר נקרא (_memo). הקריאה של הכול לקחה 35 שניות בכל טעינה של האתר
            out.append(report.with_short_texts(_memo("stats", a, lambda a=a: stats.read(a)), a))   # ניסוח הטעות: עמודת "לדוח" במחוון
        except Exception as e:  # noqa: BLE001
            out.append({"key": stats.compute.assignment_key(paths.course_id_of(a), a.name), "course": paths.course_id_of(a),
                        "folder": a.name, "slot": stats.compute.slot(a.name), "error": str(e)})
    return out


def report_view(root: Path, course: str, assignment: str) -> dict:
    """מה שחלון "הפקת דוח" מציג: השאלות והסעיפים לבחירה, והדוח השמור של המטלה (מתי, מי וכמה עבודות)."""
    return report.view(find_assignment(root, course, assignment).dir)


def report_generate(root: Path, course: str, assignment: str, options: dict | None) -> tuple[bytes, str, bool]:
    """הדוח המקצועי כ-PDF: (הבתים, שם הקובץ, האם נשמר כדוח האחרון של המטלה). שגיאות המשתמש כ-UserError, בעברית."""
    a = find_assignment(root, course, assignment).dir
    try:
        out = report.generate(a, options if isinstance(options, dict) else None)
    except report.NothingToReport as e:
        raise UserError(str(e)) from e
    except (report.NoBrowser, report.PdfFailed) as e:
        raise UserError(f"הדוח לא הופק: {e}") from e
    return out["pdf"], report.filename(a), out["saved"]


def report_save_edits(root: Path, course: str, assignment: str, edits) -> dict:
    """עריכות הצוות בדוח (ניסוח אחר לטעות נפוצה, או הסתרה שלה): נשמרות ליד הדוח וחלות על כל דוח שיופק אחר כך. מחזיר את מצב החלון."""
    a = find_assignment(root, course, assignment).dir
    report.save_edits(a, edits)
    return report.view(a)


def report_save_summary(root: Path, course: str, assignment: str, edits) -> dict | None:
    """עריכות הטיוטה של החלק הפותח ("מה למדנו"): נשמרות ליד הדוח. מחזיר את הטיוטה המעודכנת."""
    return report.save_summary(find_assignment(root, course, assignment).dir, edits)


def report_suggest_summary(root: Path, course: str, assignment: str) -> dict | None:
    """מבקש מ-Claude Code שבמחשב הזה הצעה לטיוטה של החלק הפותח. כישלון (לא מותקן, לא מחובר, נכשל) כ-UserError בעברית."""
    try:
        return report.suggest_summary(find_assignment(root, course, assignment).dir)
    except RuntimeError as e:
        raise UserError(str(e)) from e


def report_saved(root: Path, course: str, assignment: str) -> tuple[bytes, str] | None:
    """הדוח השמור של המטלה להורדה, או None."""
    a = find_assignment(root, course, assignment).dir
    data = report.saved_pdf(a)
    return (data, report.filename(a)) if data else None


def claims_view(root: Path, course: str, assignment: str) -> dict:
    """מי לקח מה, ואילו עבודות כבר נבדקו. קל מספיק כדי שהאתר ישאל כל כמה שניות."""
    a = find_assignment(root, course, assignment)
    done = set(grading.read_grades(a.dir)) | set(grading.marked_files(a.dir))
    return {"me": claims.me(), "claims": claims.read_all(a.dir), "graded": sorted(done)}


def change_claims(root: Path, course: str, assignment: str, take: list[str] | None = None,
                  release: list[str] | None = None, next_count: int = 0) -> dict:
    """לוקח עבודות (מספרים מסוימים, או next_count הפנויות הבאות שעוד לא נבדקו) או מחזיר עבודות שלי."""
    a = find_assignment(root, course, assignment)
    existing = set(grading.submission_numbers(a.dir))
    take = [grading.number_key(n) for n in take or [] if grading.number_key(n) in existing]
    out: dict = {"taken": [], "others": {}, "released": []}
    with _claims_lock:
        if next_count:
            # פנויות באקראי ולא הראשונות ברשימה: שניים שלוחצים באותו רגע, לפני ש-OneDrive סנכרן, כמעט לא יקחו
            # את אותן עבודות. מה שבכל זאת נלקח פעמיים נשאר אצל מי שלקח ראשון, והבדיקה של השני מוותרת עליו
            held = claims.read_all(a.dir)
            free = [n for n in grading.pending(a.dir) if n not in held and n not in take]
            take += sorted(random.sample(free, min(next_count, len(free))))
        if take:
            out.update(claims.take(a.dir, take))
        if release:
            out["released"] = claims.release(a.dir, [grading.number_key(n) for n in release])
    return {**claims_view(root, course, assignment), **out}


# ---------- העלאה למודל ----------
# הכנה (prepare_send) בונה אצווה ורושמת אותה ב-Upload batch.json. ההעלאה עצמה (start_send) רצה ברקע,
# ואחרי "כן" של אדם: האתר שולח את ה-id של האצווה שהאדם ראה, ואם בינתיים הוכנה אצווה אחרת, לא מעלים.
# רק העלאה אחת בכל פעם בתהליך הזה, ובין מחשבים הנעילה Upload in progress.txt (moodle/send.py) שומרת.
def _upload_lock_holder(a: folder_view.Assignment) -> str | None:
    """מי מעלה עכשיו את המטלה (נעילה שלא התיישנה, של מישהו אחר או של תהליך אחר שלי שעוד רץ), או None. בלי ה-pid."""
    held = moodle_lock.holder(a.dir / moodle_send.UPLOAD_LOCK)
    return held[0] if held else None


@dataclass
class SendJob:
    """העלאה אחת שרצה ברקע. האתר שואל מה המצב עד שהיא נגמרת."""
    course: str = ""
    assignment: str = ""
    batch_id: str = ""
    dry_run: bool = False
    running: bool = False
    total: int = 0
    done: int = 0
    current: str = ""  # ה-ZIP שמועלה עכשיו
    stopped: str | None = None  # None: הכול עלה. אחרת: user / needs_login / mismatch / error / stale / locked / not_enabled
    message: str = ""
    phase: str = "files"  # files: קובצי ה-ZIP. grades: הציונים, מיד אחריהם באותה ריצה (moodle/send_grades.py)
    grades_status: str = ""  # done / nothing / dry_run_ok / not_enabled / needs_login / mismatch / error / locked
    grades_sent: int = 0
    started_at: str = ""
    finished_at: str = ""
    by_script: bool = False  # האדם מדביק סקריפט בעמוד של מודל (dashboard/script_upload.py); Claude לא פותח את מודל
    verify: dict | None = None  # הווידוא מול מודל אחרי ההעלאה (moodle/moodle_verify.py): ok, complete, וכמה מכל סוג
    script_state: str = ""  # paste: מחכים שידביק. running: הסקריפט רץ בלשונית שלו
    eta_s: int | None = None  # כמה שניות נשארו לקבצים או לווידוא, לפי הקצב. None: עוד מוקדם לדעת
    percent: int | None = None  # בווידוא: כמה אחוזים מהקבצים כבר נקראו ממודל


_send = SendJob()
_script: script_upload.ScriptDriver | None = None  # הנהג של ההעלאה בסקריפט שרצה עכשיו (או האחרונה)
# קובצי ה-ZIP של העלאה בסקריפט: בלי המגבלה של Claude בכרום (9MB), אבל קטנים מספיק כדי שייבוא אחד במודל יהיה קל
SCRIPT_MAX_ZIP_BYTES = 50_000_000
_send_lock = threading.Lock()
_stop = threading.Event()  # "עצור" של ההעלאה: ה-ZIP הבא לא מתחיל (לבדיקה יש _grade_stop משלה)


def send_status() -> dict:
    with _send_lock:
        if _send.by_script and _script is not None:
            _send.script_state = ("running" if _script.connected else "paste") if _send.running else ""
            _send.eta_s = _send.percent = None
            if _send.running and _send.phase == "files":
                _send.eta_s = _script.eta(_send.done, _send.total)
            elif _send.running and _send.phase == "verify":
                _send.percent, _send.eta_s = _script.reading()
        return asdict(_send)


def script_driver(token: str) -> script_upload.ScriptDriver | None:
    """הנהג של ההעלאה בסקריפט, רק למי שמחזיק את האסימון של הריצה הזו (הסקריפט שהאדם הדביק). אחרת None."""
    driver = _script
    return driver if driver is not None and driver.allows(token) else None


def script_again(root: Path, course: str, assignment: str, home) -> dict:
    """הסקריפט של ההעלאה שרצה עכשיו על המטלה הזו, עם אותו אסימון. לא מתחיל כלום."""
    a = find_assignment(root, course, assignment)
    with _send_lock:
        token = getattr(_script, "token", "")
        if not (_send.running and _send.by_script and token and (_send.course, _send.assignment) == (course, assignment)):
            raise RuntimeError("אין העלאה שמחכה לסקריפט.")
    mid = str(paths.read_info(a.dir).get("id") or "")
    return {"url": console_script.grading_url(mid), "script": console_script.build_upload(mid, home, token)}


def stop_send() -> dict:
    """מבקש לעצור: ה-ZIP שמועלה עכשיו מסתיים, והבא אחריו לא מתחיל."""
    with _send_lock:
        if _send.running:
            _stop.set()
        return asdict(_send)


def prepare_send(root: Path, course: str, assignment: str, by_script: bool = False,
                 on_progress=lambda done: None) -> dict:
    a = find_assignment(root, course, assignment)
    who = _upload_lock_holder(a)
    with _send_lock:
        if not who and _send.running and (_send.course, _send.assignment) == (course, assignment):
            who = moodle_lock.me()  # ההעלאה שלנו רצה, גם אם קובץ הנעילה עוד לא נכתב
    if who:  # הכנה חדשה באמצע העלאה הייתה הופכת את האצווה שרצה לישנה
        raise UserError(f"{who} מעלה את המטלה הזו עכשיו. אפשר להכין העלאה חדשה כשהיא תסתיים.")
    try:
        summary = moodle_send.prepare_batch(a.dir, on_progress=on_progress,
                                            **({"max_bytes": SCRIPT_MAX_ZIP_BYTES} if by_script else {}))
    except FileNotFoundError as e:  # למשל אין טבלת מפתח
        raise UserError(f"חסר קובץ במטלה: {Path(e.filename).name if e.filename else e}") from e
    except ValueError as e:  # כולל BatchBlocked: ההודעה כבר בעברית
        raise UserError(str(e)) from e
    rep = asdict(summary)
    in_batch = {f["number"] for z in (upload_log.read_batch(a.dir) or {}).get("zips", []) for f in z.get("files", [])}
    returned = returned_numbers(a.dir, grading.marked_files(a.dir))
    rep["grades"] = _grades_to_send(a.dir, returned | in_batch)
    rep["zeros"] = _unapproved_zeros(a.dir, returned | in_batch)
    rep["by_script"] = by_script
    rep["summary"] = (f'מטלה "{summary.title}" (מודל {summary.assignment_id}): '
                      f"{summary.files} קבצים של {summary.students} סטודנטים, ב-{len(summary.zips)} קובצי ZIP"
                      + (f", ואחריהם {rep['grades']} ציונים." if rep["grades"] else "."))
    return rep


@dataclass
class PrepareJob:
    """ההכנה להעלאה, ברקע. היא של השרת ולא של העמוד: רענון, עמוד אחר או לחיצה שנייה רואים את אותה הכנה ואת התוצאה שלה."""
    course: str = ""
    assignment: str = ""
    running: bool = False
    percent: int = 0
    eta_s: int | None = None   # כמה שניות נשארו, לפי הקצב עד עכשיו. None: עוד מוקדם לדעת
    error: str = ""
    batch: dict | None = None  # מה שמוכן ומחכה לאדם (התשובה של prepare_send)
    started_at: str = ""


_prepare = PrepareJob()
_prepare_lock = threading.Lock()
ETA_AFTER_S = 2  # לפני זה הקצב עוד לא אומר כלום


def prepare_status() -> dict:
    with _prepare_lock:
        return asdict(_prepare)


def start_prepare(root: Path, course: str, assignment: str, by_script: bool = True, release=lambda: None) -> dict:
    """מתחיל להכין ברקע. הכנה של אותה מטלה שכבר רצה לא מתחילה שוב: מוחזר המצב שלה. `release` נקרא כשההכנה
    נגמרת (השרת מחזיק עד אז את הנעילה של הפעולות), או מיד אם לא התחילה חדשה."""
    global _prepare
    try:
        find_assignment(root, course, assignment)
        with _prepare_lock:
            if _prepare.running:
                if (_prepare.course, _prepare.assignment) != (course, assignment):
                    raise RuntimeError("הכנה של מטלה אחרת רצה עכשיו. אפשר להתחיל כשהיא תסתיים.")
                release()
                return asdict(_prepare)
            _prepare = job = PrepareJob(course, assignment, running=True,
                                        started_at=datetime.now().isoformat(timespec="seconds"))
    except BaseException:
        release()
        raise
    began = time.monotonic()

    def progress(done: float) -> None:
        spent = time.monotonic() - began
        with _prepare_lock:
            if done * 100 < job.percent:  # כמה קבצים נארזים יחד: האחוזים רק עולים
                return
            job.percent = int(done * 100)
            job.eta_s = round(spent * (1 - done) / done) if done > 0.02 and spent >= ETA_AFTER_S else None

    def run() -> None:
        batch, error = None, ""
        try:
            batch = prepare_send(root, course, assignment, by_script=by_script, on_progress=progress)
        except UserError as e:
            error = str(e)
        except Exception as e:  # השגיאה מוצגת בחלון במקום פס שנתקע
            error = f"הכנת הקבצים נכשלה: {e}"
        finally:
            release()
            with _prepare_lock:
                job.batch, job.error, job.running = batch, error, False
                job.percent, job.eta_s = (100 if batch else job.percent), None

    threading.Thread(target=run, daemon=True, name="prepare-upload").start()
    return prepare_status()


def forget_prepare() -> dict:
    """"סגירה" על הכנה שהסתיימה, או שההעלאה שלה התחילה: כבר אין מה להציג. הקבצים עצמם נשארים לפעם הבאה."""
    global _prepare
    with _prepare_lock:
        if not _prepare.running:
            _prepare = PrepareJob()
        return asdict(_prepare)


def grades_summary(root: Path, course: str, assignment: str) -> dict:
    """מה הכפתור "העלה ציונים" יעלה: כמה ציונים מחכים (מספרים בלבד). לא נוגע במודל."""
    a = find_assignment(root, course, assignment)
    who = _upload_lock_holder(a)
    numbers = sorted(send_grades.pending(a.dir))
    info = a.details()
    title = info.get("title") or info.get("name") or a.dir.name
    return {"count": len(numbers), "numbers": numbers, "uploading": who,
            "summary": f'מטלה "{title}" (מודל {info.get("id")}): {len(numbers)} ציונים יעלו למודל.'}


def start_grades(root: Path, course: str, assignment: str, driver=None, wait: bool = False,
                 dry_run: bool = False, by_script: bool = False, home=None) -> dict:
    """הכפתור "העלה ציונים", אחרי "כן" של אדם: מעלה ברקע את הציונים שמחכים (moodle/send_grades.py), באותו מקום
    של ההעלאה (העלאה אחת בכל פעם). האתר שואל על המצב ב-GET /api/upload, כמו בקבצים. זורק RuntimeError אם משהו רץ."""
    global _send, _script
    a = find_assignment(root, course, assignment)
    _not_practice(a)
    if not by_script:
        require_moodle(root, course, assignment, "העליתי")
    base_driver = driver if driver is not None else script_upload.ScriptDriver(1, should_stop=_stop.is_set) \
        if by_script else _make_driver()
    script = {}
    if by_script:  # כמו ב-start_send: הסקריפט נבנה לפני שמשהו מתחיל
        mid, token = str(paths.read_info(a.dir).get("id") or ""), getattr(base_driver, "token", "")
        script = {"url": console_script.grading_url(mid),
                  "script": console_script.build_upload(mid, home, token) if home and token else ""}
    with _send_lock:
        if _send.running:
            raise RuntimeError("העלאה אחרת כבר רצה.")
        if _checking and not by_script:  # הבדיקה וההעלאה היו מפעילות את אותו כרום
            raise RuntimeError("בדיקת החיבור למודל רצה עכשיו. אפשר להתחיל בעוד רגע.")
        count = len(send_grades.pending(a.dir))
        if not count:
            raise UserError("אין ציונים חדשים להעלאה.")
        _send = job = SendJob(course, assignment, "", dry_run, running=True, total=count, phase="grades",
                              current="ציונים", started_at=datetime.now().isoformat(timespec="seconds"),
                              by_script=by_script, script_state="paste" if by_script else "")
        _stop.clear()
        if by_script:
            _script = base_driver
    _take_task_if_free(a.dir.parent, assignment, "return")

    def run() -> None:
        try:
            gr = send_grades.send_grades(a.dir, base_driver, dry_run=dry_run, **_worksheet_inbox(base_driver))
            with _send_lock:
                job.grades_status, job.grades_sent, job.message = gr.status, gr.sent, gr.message
                job.done = gr.sent
                if gr.status not in ("done", "nothing", "dry_run_ok"):
                    job.stopped = "user" if by_script and gr.status == "error" and _stop.is_set() else gr.status
            if job.stopped is None and not dry_run and not _stop.is_set():
                _verify_after(a, base_driver, job)
        except Exception as e:  # השגיאה מוצגת באתר במקום שההעלאה תיראה כרצה לנצח
            with _send_lock:
                job.stopped, job.message = "error", f"העלאת הציונים נכשלה: {e}"
        finally:
            with _send_lock:
                job.running, job.current = False, ""
                job.finished_at = datetime.now().isoformat(timespec="seconds")
                if by_script and hasattr(base_driver, "finish"):
                    base_driver.finish(job.stopped is None and _checked(job), job.message or ("העלאת הציונים הסתיימה." if job.stopped is None
                                                                             else "העלאת הציונים נעצרה. הפרטים באתר."))

    t = threading.Thread(target=run, daemon=True)
    try:
        t.start()
    except Exception:
        with _send_lock:
            job.running = False
        raise
    if wait:
        t.join()
    return {**send_status(), **script}


def _grades_after_files(a: folder_view.Assignment, driver, job: SendJob, dry_run: bool) -> None:
    """אחרי שכל הקבצים עלו, באותה ריצה ובאותו "כן": הציונים של העבודות שהקבצים שלהן במודל (moodle/send_grades.py).
    גיליון טרי ממודל, ממולא מאותם ציונים כמו "Grades for Moodle.csv", ונשמר רק אם התצוגה המקדימה של מודל תואמת."""
    with _send_lock:
        job.phase, job.current = "grades", "ציונים"
    gr = send_grades.send_grades(a.dir, driver, dry_run=dry_run, **_worksheet_inbox(driver))
    with _send_lock:
        job.grades_status, job.grades_sent = gr.status, gr.sent
        if gr.status not in ("done", "nothing", "dry_run_ok"):
            job.stopped = gr.status
            job.message = f"הקבצים עלו. הציונים לא עלו: {gr.message}"
        else:
            job.message = " ".join(x for x in (job.message, gr.message if gr.status != "nothing" else "") if x)


AGAIN_ROUNDS = 3  # כמה פעמים באותה ריצה מעלים שוב קבצים שמודל לא שמר, לפני שעוצרים עם המספרים


def _missing_again(a: folder_view.Assignment, base_driver, tracked, job: SendJob) -> None:
    """הדבקה אחת, מקצה לקצה (Ori, 2026-12-21): קובץ שהווידוא מצא שמודל לא שמר עולה שוב באותה ריצה, ואחריו וידוא
    נוסף של כולם, עד שהכול במקום או אחרי AGAIN_ROUNDS סבבים. עולים רק הקבצים שכבר אושרו ועלו בריצה הזו: אם
    בינתיים מחכה להעלאה עבודה אחרת (נבדקה עכשיו), היא לא עולה בלי "כן" של אדם, והסבב נעצר."""
    for _ in range(AGAIN_ROUNDS):
        rep = moodle_verify.read(a.dir) or {}
        missing = set((rep.get("files") or {}).get("missing") or [])
        with _send_lock:
            v = job.verify or {}
            # קובץ או ציון אחד שלא תואם לא משאיר את החסרים בחוץ (חדו"א 1 הגשה 7, 2027-01-01: 14 חיכו בגלל אחד).
            # רק קובץ אצל סטודנט אחר עוצר: שם אולי המפתח לא נכון, ואסור להעלות עוד
            fine = v.get("ok") is not None and not v.get("wrong_student") and job.stopped in (None, "mismatch")
        if not missing or not fine or _stop.is_set():
            return
        moodle_send.prepare_batch(a.dir, max_bytes=SCRIPT_MAX_ZIP_BYTES)
        batch = upload_log.read_batch(a.dir) or {}
        numbers = {f["number"] for z in batch.get("zips", []) for f in z["files"]}
        if not numbers or not numbers <= missing:
            with _send_lock:
                job.message += (" הקבצים החסרים לא הועלו שוב אוטומטית, כי מחכות להעלאה גם עבודות אחרות: "
                                "לוחצים \"העלה למודל\" ומאשרים.")
            return
        with _send_lock:
            job.stopped = None  # הווידוא שאחרי הסבב קובע מחדש
            job.phase, job.batch_id, job.total = "files", batch["id"], job.total + len(batch["zips"])
            job.message = f"{len(numbers)} קבצים שמודל לא שמר הועלו שוב."
        if isinstance(base_driver, script_upload.ScriptDriver):
            base_driver.total += len(batch["zips"])
        again = moodle_send.run_batch(a.dir, batch["id"], tracked, should_stop=_stop.is_set)
        if again.stopped is not None:
            with _send_lock:
                job.stopped, job.message = again.stopped, again.message
            return
        with _send_lock:
            job.done += len(again.done_zips)
        _verify_after(a, base_driver, job, submissions=False)  # ההגשות כבר הושוו בריצה הזו: חצי מהזמן


def _checked(job: SendJob) -> bool:
    """הפס במודל ירוק רק כשהווידוא מול מודל רץ, הכול נבדק והכול תואם (או כשלא היה וידוא: בדיקה יבשה)."""
    return job.verify is None or bool(job.verify.get("ok") and job.verify.get("complete"))


def _verify_after(a: folder_view.Assignment, driver, job: SendJob, submissions: bool = True) -> None:
    """אחרי הקבצים והציונים, באותה ריצה ובלי שאדם בודק במודל: הסקריפט קורא ממודל עצמו מה יש אצל כל סטודנט
    (גיליון טרי, וטביעת האצבע של קובץ המשוב ושל ההגשה בכל שורה), ו-moodle_verify משווה למה שנשלח. קריאה בלבד."""
    if not isinstance(driver, script_upload.ScriptDriver):
        return
    with _send_lock:
        job.phase, job.current = "verify", "וידוא מול מודל"
    try:
        sheet = driver.download_worksheet({"id": _moodle_id(a)})
        got = driver.verify(submissions) if sheet["status"] == "started" else sheet
        if got["status"] != "verified":
            raise moodle_verify.CannotVerify(got.get("message") or "גיליון הציונים לא הגיע ממודל.")
        path = driver.inbox / driver.sheet_name
        try:
            rep = moodle_verify.check(a.dir, path, got["rows"], submissions=submissions, view=got.get("view", ""))
            if not submissions:  # מה שהווידוא הקודם של הריצה הזו מצא נשאר בדוח
                rep["submissions"] = (moodle_verify.read(a.dir) or {}).get("submissions")
        finally:
            path.unlink(missing_ok=True)  # יש בו שמות
        moodle_verify.write(a.dir, rep)
        again = moodle_verify.mark_missing(a.dir, rep)
        with _send_lock:
            job.verify = {"ok": rep["ok"], "complete": rep["complete"], "at": rep["at"],
                          "files": {k: len(v) for k, v in rep["files"].items()},
                          "grades": {k: len(v) for k, v in rep["grades"].items()},
                          "submissions": {k: len(v) for k, v in (rep["submissions"] or {}).items()},
                          "wrong_student": len(rep["wrong_student"])}
            job.message = " ".join(x for x in (job.message, moodle_verify.summary(rep),
                                               f"{again} קבצים שמודל לא קיבל חזרו לרשימת ההעלאה: לוחצים שוב \"העלה למודל\"."
                                               if again else "") if x)
            if not rep["ok"] and job.stopped is None:
                job.stopped = "mismatch"
    except Exception as e:  # ההעלאה עצמה הסתיימה: וידוא שלא רץ נאמר במפורש, ולא נראה כמו וידוא שעבר
        with _send_lock:
            job.verify = {"ok": None, "complete": False}
            job.message = " ".join(x for x in (job.message, f"הווידוא מול מודל לא רץ: {e}") if x)


def start_verify(root: Path, course: str, assignment: str, home=None, driver=None, wait: bool = False) -> dict:
    """רק הווידוא מול מודל, בלי להעלות כלום: למטלה שכבר עלתה. האדם מדביק את הסקריפט, והוא קורא בלבד."""
    global _send, _script
    a = find_assignment(root, course, assignment)
    base_driver = driver if driver is not None else script_upload.ScriptDriver(1, should_stop=_stop.is_set)
    mid, token = _moodle_id(a), getattr(base_driver, "token", "")
    script = {"url": console_script.grading_url(mid),
              "script": console_script.build_upload(mid, home, token) if home and token else ""}
    with _send_lock:
        if _send.running:
            raise RuntimeError("העלאה אחרת כבר רצה.")
        _send = job = SendJob(course, assignment, "", False, running=True, total=1, phase="verify",
                              current="וידוא מול מודל", started_at=datetime.now().isoformat(timespec="seconds"),
                              by_script=True, script_state="paste")
        _stop.clear()
        _script = base_driver

    def run() -> None:
        try:
            _verify_after(a, base_driver, job)
        finally:
            with _send_lock:
                job.running, job.current = False, ""
                job.finished_at = datetime.now().isoformat(timespec="seconds")
                ok = bool(job.verify and job.verify.get("ok") and job.verify.get("complete"))
                if not ok and job.stopped is None:
                    job.stopped = "error"
            base_driver.finish(ok, job.message or "הווידוא הסתיים.")

    t = threading.Thread(target=run, daemon=True)
    t.start()
    if wait:
        t.join()
    return {**send_status(), **script}


def _worksheet_inbox(driver) -> dict:
    """בהעלאה בסקריפט גיליון הציונים לא יורד ל"הורדות": הסקריפט מוסר אותו לתיקייה של הריצה (script_upload.inbox)."""
    return {"downloads": driver.inbox} if isinstance(driver, script_upload.ScriptDriver) else {}


def _grades_to_send(assignment_dir: Path, returned: set[str]) -> int:
    """כמה ציונים מחכים להעלאה: הקבצים של המספר כבר במודל, והציון שלו עוד לא (moodle/send_grades.py)."""
    try:
        return len(send_grades.pending(assignment_dir, returned=set(returned)))
    except (OSError, ValueError, KeyError):
        return 0


def _unapproved_zeros(assignment_dir: Path, returned: set[str]) -> list[str]:
    """המספרים שעומדים לקבל 0 במודל בלי שאדם אישר. האדם רואה אותם בחלון לפני שמשהו עולה: בחדו"א 1 הגשה 7 עבודה
    אמיתית אחת קיבלה כך 0 (2027-01-01)."""
    try:
        rows = send_grades.pending(assignment_dir, returned=set(returned))
        return sorted(n for n, r in rows.items() if float(r["grade"]) == 0 and not grading.is_approved(r))
    except (OSError, ValueError, KeyError):
        return []


def _make_driver() -> moodle_send.MoodleDriver:
    return claude_driver.ClaudeChromeDriver()


class _Tracking:
    """עוטף את הנהג ורושם ב-SendJob איזה ZIP מועלה עכשיו."""

    def __init__(self, inner: moodle_send.MoodleDriver, job: SendJob):
        self.inner, self.job = inner, job

    def upload_zip(self, info: dict, zip_path: Path, expected: int, dry_run: bool,
                   sha256: str | None = None) -> moodle_send.UploadResult:
        with _send_lock:
            self.job.current = Path(zip_path).name
        return self.inner.upload_zip(info, zip_path, expected, dry_run, sha256=sha256)


def start_send(root: Path, course: str, assignment: str, batch_id: str,
               driver: moodle_send.MoodleDriver | None = None, wait: bool = False,
               dry_run: bool = False, by_script: bool = False, home=None) -> dict:
    """מתחיל להעלות ברקע את האצווה `batch_id`. זורק RuntimeError אם כבר רצה העלאה,
    ו-ValueError("stale") אם האצווה כבר לא זו שבקובץ Upload batch.json (הוכנה אחרת מאז).

    `by_script`: האדם מעלה בסקריפט שהוא מדביק בעמוד ההגשות במודל (moodle/console_upload.js), ו-Claude לא פותח
    את מודל ולא נבדק. התשובה מביאה אז גם את הסקריפט (`script`, עם האסימון של הריצה והכתובת `home` של המערכת
    במחשב הזה) ואת הכתובת של העמוד (`url`). ההעלאה מחכה שידביק, והציונים לא עולים אחריה."""
    global _send, _script
    a = find_assignment(root, course, assignment)
    _not_practice(a)
    if not by_script:
        require_moodle(root, course, assignment, "העליתי")
    base_driver = driver if driver is not None else script_upload.ScriptDriver(should_stop=_stop.is_set) \
        if by_script else _make_driver()
    script = {}
    if by_script:  # לפני שמשהו מתחיל: כתובת או אסימון לא תקינים לא משאירים העלאה שמחכה לסקריפט שלא קיים
        mid, token = _moodle_id(a), getattr(base_driver, "token", "")
        script = {"url": console_script.grading_url(mid),
                  "script": console_script.build_upload(mid, home, token) if home and token else ""}
    with _send_lock:
        if _send.running:
            raise RuntimeError("העלאה אחרת כבר רצה.")
        if _checking and not by_script:  # הבדיקה וההעלאה היו מפעילות את אותו כרום
            raise RuntimeError("בדיקת החיבור למודל רצה עכשיו. אפשר להתחיל בעוד רגע.")
        batch = moodle_send.current_batch(a.dir, batch_id)
        if batch is None:
            raise ValueError("stale")
        uploaded = upload_log.last_hashes(a.dir)
        already = sum(all(uploaded.get(f["file"]) == f["sha256"] for f in z["files"]) for z in batch["zips"])
        _send = job = SendJob(course, assignment, batch_id, dry_run, running=True, total=len(batch["zips"]),
                              done=already, started_at=datetime.now().isoformat(timespec="seconds"),
                              by_script=by_script, script_state="paste" if by_script else "")
        _stop.clear()
        if by_script:
            _script = base_driver
            if isinstance(base_driver, script_upload.ScriptDriver):
                base_driver.total, base_driver.index = len(batch["zips"]), already
    if not dry_run:
        forget_prepare()  # מה שהוכן אושר: מכאן מציגים את ההעלאה
    _take_task_if_free(a.dir.parent, assignment, "return")
    tracked = _Tracking(base_driver, job)

    def progress(index: int, total: int, name: str) -> None:
        with _send_lock:
            job.done = index  # ZIPs שדולגו בהמשך אחרי עצירה נספרים באינדקס

    def run() -> None:
        try:
            rep = moodle_send.run_batch(a.dir, batch_id, tracked, dry_run=dry_run,
                                        should_stop=_stop.is_set, on_progress=progress)
            with _send_lock:
                job.done = len(rep.done_zips)
                job.total = rep.total_zips or job.total
                job.stopped, job.message = rep.stopped, rep.message
                if by_script and rep.stopped == "error" and _stop.is_set():
                    job.stopped = "user"  # "ביטול" בזמן ההמתנה לסקריפט: שום דבר לא נשלח, ואפשר להמשיך
                left = getattr(base_driver, "left_out", None)
                if left:  # מודל לא קיבל חלק מהקבצים (סטודנט שעזב את המטלה, או קובץ שכבר אצלו): כמה, ובאילו קובצי ZIP
                    job.message = (f"{job.message} מודל לא קיבל {sum(left.values())} קבצים: "
                                   + ", ".join(f"{n} ({c})" for n, c in sorted(left.items())) + ".").strip()
            if rep.stopped is None and not _stop.is_set():
                _grades_after_files(a, base_driver, job, dry_run)
                if job.stopped is None and not dry_run and not _stop.is_set():
                    _verify_after(a, base_driver, job)
                    if by_script:
                        _missing_again(a, base_driver, tracked, job)
        except Exception as e:  # השגיאה מוצגת באתר במקום שההעלאה תיראה כרצה לנצח
            with _send_lock:
                job.stopped, job.message = "error", f"ההעלאה נכשלה: {e}"
        finally:
            with _send_lock:
                job.running, job.current = False, ""
                job.finished_at = datetime.now().isoformat(timespec="seconds")
                if by_script and hasattr(base_driver, "finish"):  # הפס בעמוד של מודל: ירוק או אדום, עם אותה הודעה
                    base_driver.finish(job.stopped is None and _checked(job), job.message or ("ההעלאה הסתיימה." if job.stopped is None
                                                                             else "ההעלאה נעצרה. הפרטים באתר."))

    t = threading.Thread(target=run, daemon=True)
    try:
        t.start()
    except Exception:  # אם התהליכון לא עלה, ההעלאה לא נשארת "רצה"
        with _send_lock:
            job.running = False
        raise
    if wait:
        t.join()
    return {**send_status(), **script}


# ---------- התחברות למודל, ומוכנות המחשב להעלאה ----------
# כל אחד בצוות מעלה מהמחשב שלו. לפני ההעלאה האתר בודק שהמחשב הזה מוכן: Claude Code מותקן, מחובר לחשבון של האדם,
# והכרום והמודל מחוברים. מה שחסר מחברים כמה שאפשר אוטומטית: ההתקנה וההתחברות רצות ברקע (ההתחברות פותחת דפדפן,
# והאדם מאשר שם), ובדיקת הכרום היא ריצה קצרה של Claude. את התוצאה של בדיקת הכרום זוכרים 30 דקות לכל מטלה.
MOODLE_STATUS_SECONDS = 60
READY_MINUTES = 30  # כמה זמן תוצאה של בדיקת הכרום נחשבת טרייה
LOGIN_MINUTES = 10  # התחברות שלא נגמרה אחרי זמן הזה נהרגת
INSTALL_MINUTES = 20  # וכך גם התקנה (היא מורידה קובץ, ויכולה לקחת יותר)
LOGIN_STARTED = "נפתח דף התחברות בדפדפן. אחרי ההתחברות המערכת תזהה לבד שזה הסתיים."
def install_command(platform: str = sys.platform) -> list[str]:
    """Anthropic's own Claude Code installer for this computer (the same one connect.ps1 / connect.sh run)."""
    if platform == "win32":
        return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "irm https://claude.ai/install.ps1 | iex"]
    return ["/bin/bash", "-c", "curl -fsSL https://claude.ai/install.sh | bash"]



_moodle_cache: tuple[float, dict] | None = None
_ready_cache: dict[tuple[str, str], tuple[float, dict, str]] = {}  # (קורס, מטלה) → (מתי, התשובה של check, מתי בשעון)
_checking = False  # בדיקת כרום רצה עכשיו (תחת _send_lock): היא והעלאה היו מפעילות את אותו כרום


class _Background:
    """תהליך רקע של האתר (`claude auth login` או ההתקנה): אחד בכל פעם, ונהרג אחרי BACKGROUND_MINUTES."""

    def __init__(self, minutes: float) -> None:
        self.minutes = minutes
        self.ended_seen = False  # כבר דיווחנו (take_ended) שהתהליך הנוכחי נגמר
        self.proc: subprocess.Popen | None = None
        self.timer: threading.Timer | None = None
        self.lock = threading.Lock()

    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def take_ended(self) -> bool:
        """True פעם אחת, אחרי שהתהליך שרץ נגמר (לבד, או נהרג בגלל הזמן): הסטטוס ששמרנו בזמן שרץ כבר לא נכון."""
        if self.proc is not None and self.proc.poll() is not None and not self.ended_seen:
            self.ended_seen = True
            return True
        return False

    def stop(self) -> None:
        proc, self.proc = self.proc, None
        if self.timer:
            self.timer.cancel()
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass

    def start(self, cmd: list[str], restart: bool = False) -> bool:
        """False אם כבר רץ אחד (ו-restart כבוי). זורק OSError אם התהליך לא עלה."""
        with self.lock:
            if self.running():
                if not restart:
                    return False
                self.stop()
            # stdin סגור, והפלט לא נשמר: ההתחברות נעשית בדפדפן, והתהליך נגמר לבד כשהיא הסתיימה
            self.proc = proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                                       stderr=subprocess.DEVNULL, **claude_code.login_env())
            self.ended_seen = False
            self.timer = threading.Timer(self.minutes * 60, self._kill, args=(proc,))
            self.timer.daemon = True
            self.timer.start()
            return True

    @staticmethod
    def _kill(proc: subprocess.Popen) -> None:
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass


_login = _Background(LOGIN_MINUTES)
_install = _Background(INSTALL_MINUTES)


def _make_checker():
    return claude_driver.ClaudeChromeDriver()


def moodle_status() -> dict:
    """האם Claude Code מחובר במחשב הזה. נשמר דקה: הבדיקה מפעילה תהליך, והאתר שואל לעיתים קרובות.

    בזמן התחברות או התקנה (ואחרי שההתקנה הסתיימה) שואלים מחדש כל פעם, כדי שהאתר יראה את השינוי מהר."""
    global _moodle_cache
    # תהליך התחברות או התקנה שזה עתה נגמר: מה ששמרנו בזמן שהוא רץ ("לא מחובר") כבר לא נכון, גם אם עברה פחות מדקה
    ended = [_login.take_ended(), _install.take_ended()]
    if any(ended):
        _moodle_cache = None
    cached = _moodle_cache
    if cached and time.monotonic() - cached[0] < MOODLE_STATUS_SECONDS:
        installed_since = cached[1].get("message") == claude_driver.NOT_INSTALLED and claude_driver.find_claude() is not None
        if not (_login.running() or _install.running() or installed_since):
            return cached[1]
    status = claude_driver.auth_status()
    _moodle_cache = (time.monotonic(), status)
    return status


_status_refresh = threading.Lock()


def refresh_status_soon() -> None:
    """בודק ברקע אם Claude Code מחובר (moodle_status), אם אין כבר בדיקה כזו שרצה. התשובה נשמרת במטמון."""
    if not _status_refresh.acquire(blocking=False):
        return

    def run() -> None:
        try:
            moodle_status()
        except Exception:  # בדיקה שנכשלה לא מפילה את השרת; הבאה תנסה שוב
            pass
        finally:
            _status_refresh.release()
    threading.Thread(target=run, daemon=True).start()


def quick_status() -> dict | None:
    """מה שידוע עכשיו על Claude Code, בלי לחכות: `claude auth status` לוקח במחשב של אורי עד 13 שניות, והאתר לא
    מחכה לו. אם המידע ישן (או שעוד אין), בודקים ברקע. None = עוד לא ידוע."""
    cached = _moodle_cache
    if not cached or time.monotonic() - cached[0] >= MOODLE_STATUS_SECONDS or _login.running() or _install.running():
        refresh_status_soon()
    return cached[1] if cached else None


def quick_via() -> str | None:
    """כמו grading_via, בלי לחכות לבדיקה של Claude Code (quick_status)."""
    if cfg.claude_key():
        return "api"
    st = quick_status()
    return "code" if (st and st.get("logged_in")) or _year_key() else None


def _year_key() -> bool:
    """מפתח שנתי של Claude ב-.env של המחשב הזה: הבדיקה עובדת איתו גם כשההתחברות נגמרה. כרום ומודל לא."""
    return claude_code.has_year_key() and claude_driver.find_claude() is not None


def claude_ends_soon() -> str | None:
    """היום (ISO) שבו ההתחברות ל-Claude עומדת להיגמר, כשהוא קרוב (claude_code.ends_soon). בלי לחכות לבדיקה.
    למי שיש מפתח משלו (שנתי או API) אין מה להזכיר: הבדיקה לא תלויה בהתחברות."""
    return None if cfg.claude_key() or _year_key() else claude_code.ends_soon(quick_status())


def grading_via() -> str | None:
    """איך הבדיקה מדברת עם Claude: "api" (יש ANTHROPIC_API_KEY), "code" (Claude Code מחובר במחשב, grading/claude_cli.py), או None."""
    if cfg.claude_key():
        return "api"
    return "code" if _year_key() or moodle_status()["logged_in"] else None


def _drop_status_cache() -> None:
    global _moodle_cache
    _moodle_cache = None


def running_jobs() -> list[str]:
    """מה רץ עכשיו במחשב הזה. dashboard/updater.py לא מעדכן (ומפעיל מחדש) באמצע אף אחד מהם."""
    jobs = []
    with _pull_lock:
        jobs += ["pull"] if _pull.running else []
    with _job_lock:
        jobs += ["grading"] if _job.running else []
    with _copy_lock:
        jobs += ["copying"] if _copy.running else []
    with _send_lock:
        jobs += (["upload"] if _send.running else []) + (["chrome check"] if _checking else [])
    with _prepare_lock:
        jobs += ["prepare upload"] if _prepare.running else []
    jobs += (["claude login"] if _login.running() else []) + (["claude install"] if _install.running() else [])
    return jobs


def _fresh_check(course: str, assignment: str) -> tuple[dict, str] | None:
    hit = _ready_cache.get((course, assignment))
    if hit and time.monotonic() - hit[0] < READY_MINUTES * 60:
        return hit[1], hit[2]
    return None


def readiness(root: Path, course: str, assignment: str) -> dict:
    """האם המחשב הזה מוכן להעלות את המטלה. מהירה: לא מפעילה בדיקת כרום, רק קוראת את התוצאה האחרונה (אם טרייה)."""
    find_assignment(root, course, assignment)
    installed = claude_driver.find_claude() is not None
    status = moodle_status() if installed else {"logged_in": False, "message": claude_driver.NOT_INSTALLED}
    login_running, installing = _login.running(), _install.running()
    out = {"installed": installed, "logged_in": bool(status["logged_in"]), "chrome": None, "moodle": None,
           "checked_at": None, "message": status["message"], "login_running": login_running, "installing": installing}
    fresh = _fresh_check(course, assignment) if installed and out["logged_in"] else None
    if fresh:
        result, at = fresh
        out.update(chrome=result.get("chrome"), moodle=result.get("moodle"), checked_at=at, message=result.get("message") or "")
    elif out["logged_in"]:
        out["message"] = "עוד לא נבדקו הכרום והמודל."
    return out


def check_moodle(root: Path, course: str, assignment: str) -> dict:
    """האם Chrome ומודל מוכנים להעלאה של המטלה הזו (ריצה קצרה של Claude, בלי להעלות כלום).

    זורק RuntimeError בזמן העלאה (או בדיקה אחרת): היא והבדיקה היו מפעילות את אותו כרום."""
    global _checking
    a = find_assignment(root, course, assignment)
    _moodle_id(a)
    with _send_lock:
        if _send.running:
            raise RuntimeError("העלאה אחרת כבר רצה.")
        if _checking:
            raise RuntimeError("בדיקה אחרת של החיבור כבר רצה.")
        _checking = True
    try:
        result = _make_checker().check(paths.read_info(a.dir))
    finally:
        with _send_lock:
            _checking = False
    if result.get("answered") is True:
        # רק תשובה אמיתית של Claude נשמרת 30 דקות. כשל (זמן קצוב, שגיאה, לא מחובר) לא נשמר, וההעלאה הבאה בודקת מחדש
        stored = {k: result.get(k) for k in ("chrome", "moodle", "message")}
        _ready_cache[(course, assignment)] = (time.monotonic(), stored, datetime.now().isoformat(timespec="seconds"))
    elif result.get("message") == claude_driver.NOT_LOGGED_IN:
        _drop_status_cache()  # Claude Code כבר לא מחובר: הסטטוס ששמרנו התיישן
    return result


def check_ready(root: Path, course: str, assignment: str) -> dict:
    """בודק עכשיו את הכרום והמודל (עולה ריצה קצרה של Claude), מרענן את הזיכרון, ומחזיר את המוכנות."""
    result = check_moodle(root, course, assignment)
    out = readiness(root, course, assignment)
    if result.get("answered") is not True:
        out["check_error"] = result.get("message") or "הבדיקה נכשלה."  # הבדיקה לא נענתה, ולכן chrome ו-moodle נשארים None
    return out


def require_moodle(root: Path, course: str, assignment: str, verb: str) -> None:
    """משיכה והעלאה רק מול מודל האמיתי: התוסף של Claude בכרום מחובר, וכרום מחובר למודל.

    בדיקה מוצלחת מ-30 הדקות האחרונות מספיקה. אחרת בודקים עכשיו (ריצה קצרה של Claude; כרום סגור, למשל במשיכת
    לילה, נפתח קודם). `verb` נכנס להודעה: "משכתי" / "העליתי". זורק UserError כשמשהו לא מחובר, ו-RuntimeError
    כשהעלאה או בדיקה אחרת מפעילות עכשיו את הכרום."""
    fresh = _fresh_check(course, assignment)
    result = fresh[0] if fresh else None
    if not (result and result.get("chrome") and result.get("moodle")):
        claude_driver.open_chrome()
        result = check_moodle(root, course, assignment)
    if result.get("answered") is False or not result.get("chrome"):
        raise UserError(f"התוסף של Claude בכרום לא מחובר, ולכן לא {verb} כלום. פותחים את כרום, מוודאים שהתוסף Claude "
                        f"פעיל ומחובר, ומנסים שוב. ({result.get('message') or 'אין פרטים'})")
    if not result.get("moodle"):
        raise UserError(f"כרום לא מחובר למודל, ולכן לא {verb} כלום. נכנסים למודל בכרום (moodle.bgu.ac.il) ומנסים שוב. "
                        f"({result.get('message') or 'אין פרטים'})")


def start_claude_login(restart: bool = False) -> dict:
    """פותח התחברות ל-Claude ברקע: `claude auth login` פותח דפדפן, האדם מתחבר עם החשבון שלו, והתהליך נגמר לבד.

    בלי --email: כל אחד מתחבר לחשבון שלו. תהליך אחד בכל פעם; עם restart=True הקודם נהרג ומתחיל חדש."""
    global _moodle_cache
    claude = claude_driver.find_claude()
    if not claude:
        return {"started": False, "running": False, "message": claude_driver.NOT_INSTALLED}
    status = claude_driver.auth_status()
    if status["logged_in"] and not claude_code.ends_soon(status):  # בלי התחברות מיותרת (ובלי להרוג התחברות שכבר הצליחה)
        _moodle_cache = None
        return {"started": False, "running": _login.running(), "message": "כבר מחובר ל-Claude."}
    try:
        started = _login.start([claude, "auth", "login"], restart)
    except OSError as e:
        return {"started": False, "running": False, "message": f"ההתחברות לא התחילה: {e}"}
    _moodle_cache = None  # הסטטוס ישתנה בקרוב
    if not started:
        return {"started": False, "running": True, "message": "דף ההתחברות כבר נפתח. אם הוא לא נראה, אפשר ללחוץ 'נסה שוב'."}
    return {"started": True, "running": True, "message": LOGIN_STARTED}


def start_claude_install() -> dict:
    """מתקין את Claude Code ברקע, עם ההתקנה הרשמית של Anthropic. האתר שואל את האדם לפני שהוא קורא לזה."""
    global _moodle_cache
    if claude_driver.find_claude():
        return {"started": False, "running": False, "message": "Claude Code כבר מותקן."}
    try:
        started = _install.start(install_command())
    except OSError as e:
        return {"started": False, "running": False, "message": f"ההתקנה לא התחילה: {e}"}
    _moodle_cache = None
    if not started:
        return {"started": False, "running": True, "message": "ההתקנה כבר רצה."}
    return {"started": True, "running": True, "message": "ההתקנה התחילה ברקע. זה לוקח כדקה."}


# ---------- הוחזרו: לפי יומן ההעלאה ----------
# ה-hash של קובץ נשמר לפי (גודל, זמן שינוי): האתר שואל על המצב כל כמה שניות, ואלפי PDF של 1-2MB
# לא נקראים מחדש אם לא השתנו. קובץ ששונה מקבל גודל או זמן אחרים, ולכן נחשב מחדש.
_hashes: dict[str, tuple[int, int, str]] = {}


def dir_stats(folder: Path) -> dict[str, tuple[int, int]]:
    """שם הקובץ -> (גודל, זמן שינוי) לכל קובץ בתיקייה, בקריאה אחת שלה. שאלה לדיסק על כל קובץ בנפרד עולה ב-OneDrive
    כ-0.4 אלפיות שנייה, והמצב של האתר שאל 53,000 כאלה (23 מתוך 40 שניות, 2026-12-15)."""
    out: dict[str, tuple[int, int]] = {}
    try:
        with os.scandir(folder) as it:
            for e in it:
                if e.is_file():
                    st = e.stat()
                    out[e.name] = (st.st_size, st.st_mtime_ns)
    except OSError:
        pass
    return out


def _stat_of(path: Path, known: dict[str, tuple[int, int]] | None) -> tuple[int, int] | None:
    """(גודל, זמן שינוי) של קובץ: ממה שכבר נקרא מהתיקייה, ואם הוא לא שם, מהדיסק. None כשאין קובץ כזה."""
    hit = known.get(path.name) if known is not None else None
    if hit:
        return hit
    try:
        st = path.stat()
    except OSError:
        return None
    return st.st_size, st.st_mtime_ns


def cached_hash(path: Path, known: dict[str, tuple[int, int]] | None = None) -> str:
    st = _stat_of(path, known)
    if st is None:
        raise FileNotFoundError(str(path))
    hit = _hashes.get(str(path))
    if hit and hit[:2] == st:
        return hit[2]
    digest = upload_log.file_hash(path)
    _hashes[str(path)] = (*st, digest)
    return digest


def returned_numbers(assignment_dir: Path, marked: dict[str, list[Path]],
                     known: dict[str, tuple[int, int]] | None = None) -> set[str]:
    """כמו upload_log.returned_numbers, עם מטמון ל-hash. known: dir_stats של תיקיית העבודות המסומנות, אם כבר נקראה."""
    uploaded = upload_log.last_hashes(assignment_dir)
    return {number for number, files in marked.items()
            if files and all(p.name in uploaded and cached_hash(p, known) == uploaded[p.name] for p in files)}


# ---------- בדיקה ידנית ----------
def save_review(root: Path, course: str, assignment: str, number: str, points: list, comments: list, feedback: str,
                mistakes: list | None = None, reason: str = "", marks: list | None = None,
                submitted: list | None = None) -> dict:
    """אדם אישר עבודה בתור הבדיקה הידנית או ערך ציון (עם סיבה): grading.save_review, עם מי שאישר.
    marks: הסימונים שהוא שינה על העבודה (הזיז, כתב מחדש, מחק); submitted: מה הוגש, כשציון הקורס נקבע לפי זה
    (grade_edit.edit_grade)."""
    a = find_assignment(root, course, assignment)
    out = grading.save_review(a.dir, number, points, comments, feedback, by=moodle_lock.me(), mistakes=mistakes,
                              reason=reason, marks=marks, submitted=submitted)
    # השורה של העבודה כמו שהיא עכשיו בתיקייה: האתר מעדכן רק אותה ועובר מיד לעבודה הבאה, בלי לחכות למצב המלא
    try:
        sub = sub_view(root, course, assignment, number)
    except Exception:  # noqa: BLE001  הציון כבר נשמר: בלי השורה האתר טוען את המצב המלא, כמו קודם
        sub = None
    return {**out, "sub": sub} if isinstance(out, dict) and sub else out


def reference(root: Path, course: str, assignment: str) -> list[dict]:
    """לבדיקה הידנית: לכל שאלה במחוון, נוסח השאלה ופתרון המרצה (report.reference), לפי סדר המחוון."""
    a = find_assignment(root, course, assignment)
    ctx = grading.load_context(a.dir, send_solution=False)
    return report.reference(a.dir, [q.label for q in ctx.questions])


def reference_edit(root: Path, course: str, assignment: str, label, field, text) -> list[dict]:
    """שומר נוסח של הצוות לשאלה, לתשובה או לפתרון של סעיף במחוון (ריק: חוזרים לנוסח המרצה), ומחזיר את הכול מחדש."""
    a = find_assignment(root, course, assignment)
    labels = [q.label for q in grading.load_context(a.dir, send_solution=False).questions]
    if label not in labels:
        raise UserError("הסעיף הזה לא נמצא במכוון של המטלה")
    try:
        report.save_reference_edit(a.dir, label, field, text)
    except ValueError as e:
        raise UserError(str(e)) from e
    return report.reference(a.dir, labels)


def grade_history(root: Path, course: str, assignment: str, number: str) -> list[dict]:
    """יומן העריכות של ציון עבודה אחת (grading/grade_edit.history), מהישנה לחדשה."""
    a = find_assignment(root, course, assignment)
    return grade_edit.history(a.dir, number)


def grade_ledger(root: Path, course: str, assignment: str, number: str) -> list[dict]:
    """כל אירועי הציון של עבודה אחת מיומן האירועים (datastore/ledger.history): בדיקה אוטומטית, כישלון, עריכה,
    שחזור. מהישן לחדש, מספרים בלבד."""
    from datastore import ledger
    a = find_assignment(root, course, assignment)
    return ledger.history(a.dir, number)


# Grading notes של כל העבודות נקראים בכל טעינה של האתר. קובץ שלא השתנה לא נקרא שוב
_notes: dict[str, tuple[int, int, dict]] = {}


def cached_notes(assignment_dir: Path, number: str, known: dict[str, tuple[int, int]] | None = None) -> dict:
    """known: dir_stats של "Grading notes", אם כבר נקראה (קובץ שלא שם: אין הערות)."""
    path = grading.notes_path(assignment_dir, number)
    st = known.get(path.name) if known is not None else _stat_of(path, None)
    if st is None:
        return {}
    hit = _notes.get(str(path))
    if hit and hit[:2] == st:
        return hit[2]
    data = grading.read_notes(assignment_dir, number)
    _notes[str(path)] = (*st, data)
    return data


# עמודי ההגשה כתמונות, לבדיקה הידנית באתר: בלי מציג ה-PDF של הדפדפן, והסימונים של Claude מצוירים מעליהם.
# כל הקבצים של הגשה (0001.pdf, 0001-2.jpg) הם PDF אחד, כמו ש-Claude ראה אותם, כדי שמספרי העמודים בסימונים יתאימו
_docs: OrderedDict[str, bytes] = OrderedDict()
PAGE_DPI = 110
# עמוד שצויר נשמר כ-JPEG בתיקיית העבודה המקומית (paths.work_dir, מחוץ ל-OneDrive, כמו ה-ZIP המחולץ: בעבודות יש
# שמות), ולא מצויר שוב. עד 2026-12-15 כל בקשה של עמוד קראה את תיקיית ההגשות, פתחה את ה-PDF וציירה אותו (חצי שנייה
# עד 4 שניות לעמוד, גם בפעם השנייה), ושש בקשות במקביל בנו את אותו PDF שש פעמים.
PAGE_CACHE_DAYS = 14          # עבודה שלא נפתחה כל כך הרבה זמן נמחקת מהמטמון
PAGE_CACHE_MAX_BYTES = 2_000_000_000
_PRUNE_EVERY_S = 6 * 3600
_render_lock = threading.Lock()   # PDF אחד נבנה ועמוד אחד מצויר בכל רגע
_warm_cv = threading.Condition()
_warm_jobs: deque = deque()       # (key, files) של עבודות שהעמודים שלהן מצוירים ברקע
_warm_thread: threading.Thread | None = None
_pruned_at = 0.0


# משתנה כשהקוד שבונה את ה-PDF של הגשה משתנה (למשל חיתוך עמוד ארוך): עמודים שצוירו לפני כן לא מוגשים עוד
_CODE_STAMP = grading.submission_pdf_stamp()


def work_files(root: Path, course: str, assignment: str, number: str) -> tuple[str, list[Path]]:
    """המפתח של ההגשה כמו שהיא עכשיו (משתנה כשקובץ שלה משתנה) והקבצים שלה. FileNotFoundError אם אין הגשה כזו."""
    a = find_assignment(root, course, assignment)
    files = grading.submission_files(a.dir).get(grading.number_key(number))
    if not files:
        raise FileNotFoundError(f"אין הגשה {number}")
    sig = [[f.name, st.st_mtime_ns, st.st_size] for f in files for st in (f.stat(),)]
    key = hashlib.sha1(json.dumps([str(a.dir.resolve()), grading.number_key(number), sig, PAGE_DPI, _CODE_STAMP])
                       .encode("utf-8")).hexdigest()[:24]
    return key, files


def _doc(key: str, files: list[Path] | Path) -> bytes:
    """ה-PDF האחד של ההגשה. נקרא רק תחת _render_lock. files שהוא נתיב אחד: PDF מוכן (העבודה המסומנת, new_marked.py),
    שנקרא כולו לזיכרון: קובץ פתוח היה עוצר את השמירה שמחליפה אותו."""
    if key not in _docs:
        _docs[key] = files.read_bytes() if isinstance(files, Path) else grading.submission_pdf(files)[0]
        while len(_docs) > 8:
            _docs.popitem(last=False)
    _docs.move_to_end(key)
    return _docs[key]


def _submission_doc(root: Path, course: str, assignment: str, number: str) -> bytes:
    key, files = work_files(root, course, assignment, number)
    with _render_lock:
        return _doc(key, files)


def _page_dir(key: str) -> Path:
    return paths.work_dir() / paths.PAGE_CACHE / key


def _save(path: Path, data: bytes) -> None:
    """שומר במטמון העמודים. דיסק מלא או תיקייה שלא נכתבת: העמוד פשוט מצויר שוב בפעם הבאה."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
    except OSError:
        pass


def _render(key: str, files: list[Path], page: int) -> bytes:
    """מצייר עמוד אחד (מ-1) ושומר אותו. נקרא רק תחת _render_lock. FileNotFoundError אם אין עמוד כזה."""
    with pymupdf.open(stream=_doc(key, files) or None, filetype="pdf") as doc:
        if not 1 <= page <= doc.page_count:
            raise FileNotFoundError(f"אין עמוד {page}")
        data = doc[page - 1].get_pixmap(dpi=PAGE_DPI).tobytes("jpeg", jpg_quality=80)
    _save(_page_dir(key) / f"{page}.jpg", data)
    return data


def page_count(root: Path, course: str, assignment: str, number: str) -> int:
    return len(page_sizes(root, course, assignment, number))


def page_info(root: Path, course: str, assignment: str, number: str, ahead: bool = False) -> dict:
    """{"sizes": [רוחב, גובה] לכל עמוד כפי שהוא מוצג, "v": המפתח של ההגשה כמו שהיא עכשיו}. האתר שומר לכל תמונה את
    המקום שלה לפני שהיא נטענת, ומבקש כל עמוד עם v: עמוד כזה הדפדפן רשאי לשמור אצלו. שאר העמודים מצוירים ברקע.
    ahead: עבודה שהאתר מחמם מראש (הבאות בתור): היא מחכה אחרי העבודה שמוצגת עכשיו."""
    key, files = work_files(root, course, assignment, number)
    return {"sizes": pages_of(key, files, ahead), "v": key}


def pages_of(key: str, files: list[Path] | Path, ahead: bool | None = False) -> list[list[float]]:
    """הגדלים של העמודים (page_info), והציור שלהם ברקע. ahead=None: רק הגדלים, בלי לצייר."""
    meta = _page_dir(key) / "meta.json"
    try:
        sizes = json.loads(meta.read_text(encoding="utf-8"))["sizes"]
    except (OSError, ValueError, KeyError, TypeError):
        with _render_lock:
            data = _doc(key, files)
            sizes = []
            if data:
                with pymupdf.open(stream=data, filetype="pdf") as doc:
                    sizes = [[round(p.rect.width, 1), round(p.rect.height, 1)] for p in doc]
        _save(meta, json.dumps({"sizes": sizes}).encode("utf-8"))
    else:
        try:
            os.utime(meta.parent)   # נפתחה עכשיו: לא תימחק מהמטמון
        except OSError:
            pass
    if sizes and ahead is not None:
        _warm(key, files, ahead)
    return sizes


def page_sizes(root: Path, course: str, assignment: str, number: str) -> list[list[float]]:
    """[רוחב, גובה] של כל עמוד כפי שהוא מוצג: האתר שומר לכל תמונה את המקום שלה לפני שהיא נטענת, והדף לא קופץ."""
    return page_info(root, course, assignment, number)["sizes"]


def page_image_v(root: Path, course: str, assignment: str, number: str, page: int) -> tuple[bytes, str]:
    """עמוד אחד (מ-1) כ-JPEG, והמפתח של ההגשה. FileNotFoundError אם אין הגשה כזו או עמוד כזה."""
    key, files = work_files(root, course, assignment, number)
    return drawn_page(key, files, page), key


def drawn_page(key: str, files: list[Path] | Path, page: int) -> bytes:
    """עמוד אחד (מ-1) כ-JPEG, מהמטמון או מצויר עכשיו."""
    path = _page_dir(key) / f"{int(page)}.jpg"
    try:
        return path.read_bytes()
    except OSError:
        pass
    with _render_lock:
        try:   # אולי צויר בזמן שחיכינו
            return path.read_bytes()
        except OSError:
            return _render(key, files, int(page))


def page_image(root: Path, course: str, assignment: str, number: str, page: int) -> bytes:
    """עמוד אחד (מ-1) כ-JPEG. FileNotFoundError אם אין הגשה כזו או עמוד כזה."""
    return page_image_v(root, course, assignment, number, page)[0]


def _warm(key: str, files: list[Path], ahead: bool) -> None:
    """מצייר ברקע את כל העמודים של ההגשה. עבודה שמוצגת עכשיו נכנסת לראש התור, עבודה שמחממים מראש לסופו."""
    global _warm_thread
    with _warm_cv:
        if any(k == key for k, _ in _warm_jobs):
            if ahead:
                return
            for job in [j for j in _warm_jobs if j[0] == key]:
                _warm_jobs.remove(job)
        (_warm_jobs.append if ahead else _warm_jobs.appendleft)((key, files))
        while len(_warm_jobs) > 12:
            _warm_jobs.pop()
        if _warm_thread is None or not _warm_thread.is_alive():
            _warm_thread = threading.Thread(target=_warm_loop, name="page-cache", daemon=True)
            _warm_thread.start()
        _warm_cv.notify()


def _warm_loop() -> None:
    while True:
        with _warm_cv:
            while not _warm_jobs:
                if not _warm_cv.wait(timeout=60):
                    break
            if not _warm_jobs:
                _prune_pages()
                continue
            key, files = _warm_jobs[0]
        try:
            n = len(json.loads((_page_dir(key) / "meta.json").read_text(encoding="utf-8"))["sizes"])
            todo = next((p for p in range(1, n + 1) if not (_page_dir(key) / f"{p}.jpg").is_file()), None)
            if todo is not None:
                with _render_lock:   # עמוד אחד בכל פעם: בקשה של הדפדפן מחכה לכל היותר עמוד אחד
                    if not (_page_dir(key) / f"{todo}.jpg").is_file():
                        _render(key, files, todo)
                if not (_page_dir(key) / f"{todo}.jpg").is_file():
                    todo = None   # לא נשמר (דיסק מלא?): לא מנסים שוב ושוב
        except Exception:  # noqa: BLE001  קובץ פגום, תיקייה שנעלמה: מדלגים על העבודה הזו
            todo = None
        if todo is None:
            with _warm_cv:
                for job in [j for j in _warm_jobs if j[0] == key]:
                    _warm_jobs.remove(job)
        time.sleep(0.01)   # נותן לבקשה שמחכה לנעילה להיכנס


def _prune_pages() -> None:
    """פעם בכמה שעות: מוחק מהמטמון עבודות שלא נפתחו PAGE_CACHE_DAYS ימים, ואת הישנות ביותר מעל PAGE_CACHE_MAX_BYTES."""
    global _pruned_at
    if time.time() - _pruned_at < _PRUNE_EVERY_S:
        return
    _pruned_at = time.time()
    base = paths.work_dir() / paths.PAGE_CACHE
    try:
        found = []
        with os.scandir(base) as it:
            for e in it:
                if e.is_dir(follow_symlinks=False) and re.fullmatch(r"[0-9a-f]{24}", e.name):
                    with os.scandir(e.path) as inner:
                        size = sum(f.stat().st_size for f in inner if f.is_file())
                    found.append((e.stat().st_mtime, size, e.path))
    except OSError:
        return
    found.sort(reverse=True)   # החדשות קודם
    total, old = 0, time.time() - PAGE_CACHE_DAYS * 86400
    for mtime, size, path in found:
        total += size
        if mtime < old or total > PAGE_CACHE_MAX_BYTES:
            shutil.rmtree(path, ignore_errors=True)


def _note_fields(note: dict, res: dict) -> dict:
    """מה שהאתר צריך מ-Grading notes: הערות וטעויות לכל שאלה, מה Claude לא בטוח בו, הסימונים, ולמה צריך אדם."""
    failed = "" if res.get("grade") else str(note.get("error") or "")
    if grading.is_limit(failed):  # נגמרה המכסה באמצע בדיקה: העבודה עוד לא נבדקה, אין מה לבדוק בה ידנית
        failed = ""
    review = res.get("review") or ""
    # מקרה מיוחד (special ב-Grades.csv, מהבדיקה) קודם; אחרת הסוג מ-Grading notes
    kind = str(res.get("special") or note.get("review_kind") or "") if review else ""
    return {
        "comments": [str(c) for c in note.get("comments") or []],
        "mistakes": [[str(m) for m in ms] for ms in note.get("mistakes") or [] if isinstance(ms, list)],
        "unsure": [bool(u) for u in note.get("unsure") or []],
        # at: איפה אדם שם את ההערה עצמה (grade_edit), רק כשהוא הזיז אותה
        "marks": [{**{k: m.get(k) for k in ("page", "x0", "y0", "x1", "y1", "text", "part", "deduct")}, **({"at": m["at"]} if m.get("at") else {})}
                  for m in (note.get("marks") if isinstance(note.get("marks"), list) else []) if isinstance(m, dict)],
        "failed": failed, "reviewKind": "failed" if failed else (kind or ("other" if review else "")),
        "reviewedBy": (note.get("reviewed") or {}).get("by") or "",
        # מה בדק את העבודה: המודל, דרך מה (api/code) ובאיזה מאמץ. בעבודה שנבדקה לפני שזה נרשם יש רק מודל, או כלום
        "gradedWith": {"model": str(note.get("model") or ""), "via": str(note.get("via") or ""),
                       "effort": str(note.get("effort") or ""), "at": str(note.get("graded_at") or "")} if note.get("model") else None,
        "missing": str(res.get("missing") or "") if review else "",
        # ציון הקורס (מה שעולה למודל כשהוא נקבע לפי מה שהוגש), ומה הוגש לכל סעיף במחוון. None: לא ידוע
        "courseGrade": _score(res.get("course_grade")),
        "submitted": [x is True for x in note["submitted"]] if isinstance(note.get("submitted"), list) and note["submitted"] else None,
        "courseWhy": str(note.get("course_why") or ""),
    }


# ---------- מצב לאתר ----------
# "Moodle download <date>.zip", או תיקייה "Moodle download <date>" של הורדה בחלקים
# "Moodle download 2026-10-23 11-15" (old), "... 11-15-07", "... 11-15-07 (2)", a ZIP or a folder of parts
_DOWNLOAD = re.compile(re.escape(paths.DOWNLOAD_PREFIX)
                       + r" (\d{4}-\d{2}-\d{2} \d{2}-\d{2}(?:-\d{2})?)(?: \(\d+\))?(?:\.zip)?$")


def _download_time(stamp: str) -> datetime:
    return datetime.strptime(stamp, "%Y-%m-%d %H-%M-%S" if len(stamp) > 16 else "%Y-%m-%d %H-%M")


def _downloads(a: folder_view.Assignment) -> list[str]:
    """מתי נמשכה המטלה, מהישן לחדש: מיומן המשיכות ("Pull log.csv", שורה לכל משיכה), ומשיכות ישנות שהשאירו את
    ה-ZIP בתיקיית המטלה. ה-ZIP עצמו נשמר היום רק במחשב שמשך, אז היומן הוא מה שכל המחשבים רואים."""
    times = [datetime.fromisoformat(t) for t in moodle_ingest.pulls(a.dir)]
    times += [_download_time(m.group(1)) for p in a.dir.glob(f"{paths.DOWNLOAD_PREFIX} *") if (m := _DOWNLOAD.match(p.name))]
    return [t.isoformat(timespec="minutes") for t in sorted(times)]


def _last_download(a: folder_view.Assignment) -> str | None:
    return (_downloads(a) or [None])[-1]


def _activity(a: folder_view.Assignment, log: list[dict], comments_only: bool = False) -> list[dict]:
    """יומן הפעילות של המטלה, רק ממה שבאמת קרה בתיקייה: משיכות, עדכון קובצי הציונים והעלאות למודל. בלי שמות של סטודנטים.
    comments_only: קורס של "רק הערות, בלי ציון", אז גם ביומן אין ציונים."""
    out = [{"at": at, "kind": "pull", "text": "נמשכו הגשות ממודל"} for at in _downloads(a)]
    for f in moodle_grades.files(a.dir):  # Grades.csv, וקובץ לכל בודק
        n = sum(1 for r in moodle_grades.read_file(f).values() if r.get("grade"))
        out.append({"at": datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="minutes"),
                    "kind": "grade", "text": f"נבדקו {n} עבודות" if comments_only else f"{f.name} עודכן: {n} ציונים"})
    uploads: dict[tuple[str, str], dict] = {}
    for r in log:  # שורה לכל קובץ שעלה. מקבצים לפי ה-ZIP והדקה
        at = (r.get("uploaded_at") or "")[:16]
        u = uploads.setdefault((r.get("zip") or "", at), {"at": at, "by": r.get("by") or "", "numbers": set()})
        u["numbers"].add(r.get("number"))
    for (zip_name, _), u in uploads.items():
        n = len(u["numbers"])
        out.append({"at": u["at"], "kind": "return", "actor": u["by"],
                    "text": f"הועלו למודל {n} עבודות מסומנות" + (f" ({zip_name})" if zip_name else "")})
    for e in grade_edit.history_all(a.dir):  # עריכות ציון מהיומן (activity_log): מי, מאיזה ציון לאיזה ולמה
        why = (e.get("reason") or "").strip()
        why = f": {why[:120]}" if why else ""
        failed = e.get("action") == grade_edit.ACTION_FAILED
        if comments_only:
            out.append({"at": (e.get("at") or "")[:16], "kind": "error" if failed else "grade", "actor": e.get("by") or "",
                        "text": f"עריכת ההערות בעבודה {e.get('number')} " + ("לא הושלמה" if failed else "נשמרה") + why})
            continue
        out.append({"at": (e.get("at") or "")[:16], "kind": "error" if failed else "grade", "actor": e.get("by") or "",
                    "text": (f"עריכת הציון של עבודה {e.get('number')} לא הושלמה" if failed
                             else f"ציון עבודה {e.get('number')}: {e.get('from') or '—'} ← {e.get('to')}") + why})
    return out


READ_AHEAD = 8   # כמה קבצים נקראים בבת אחת: רוב הזמן של קריאה ראשונה הוא המתנה לפתיחת קבצים ב-OneDrive


def _read_ahead(a_dir: Path, marked: dict[str, list[Path]], marked_stats: dict, notes_stats: dict) -> None:
    """קורא מראש, כמה קבצים במקביל, את ההערות ואת החתימות של העבודות המסומנות אל המטמונים שלהן (cached_notes,
    cached_hash). מה שכבר במטמון ולא השתנה לא נקרא. שגיאה כאן לא נזרקת: הקריאה הרגילה תפגוש אותה במקומה."""
    uploaded = upload_log.last_hashes(a_dir)
    jobs = [(cached_hash, (f, marked_stats)) for files in marked.values() for f in files
            if f.name in uploaded and (_hashes.get(str(f)) or ())[:2] != marked_stats.get(f.name)]
    for name, st in notes_stats.items():
        path = a_dir / paths.NOTES / name
        if path.suffix == ".json" and (_notes.get(str(path)) or ())[:2] != st:
            jobs.append((cached_notes, (a_dir, path.stem, notes_stats)))
    if len(jobs) < 2 * READ_AHEAD:
        return

    def one(job) -> None:
        try:
            job[0](*job[1])
        except Exception:
            pass
    with ThreadPoolExecutor(READ_AHEAD, thread_name_prefix="read-ahead") as pool:
        list(pool.map(one, jobs))


def _subs(root: Path, a: folder_view.Assignment, grading_now: set, only: str | None = None) -> tuple[list[dict], set[str]]:
    """השורות של ההגשות במטלה (או רק של only), ואילו מספרים כבר הוחזרו למודל. כל תיקייה נקראת פעם אחת (dir_stats)."""
    marked, results = grading.marked_files(a.dir), grading.read_grades(a.dir)
    if only is not None:  # עבודה אחת: רק הקבצים המסומנים שלה נבדקים מול יומן ההעלאה
        marked = {n: files for n, files in marked.items() if n == only}
    sub_stats, marked_stats = dir_stats(a.submissions), dir_stats(a.dir / paths.MARKED)
    notes_stats = dir_stats(a.dir / paths.NOTES)
    if only is None:
        _read_ahead(a.dir, marked, marked_stats, notes_stats)
    # הוחזרה = הועלתה למודל בפועל: כל הקבצים המסומנים של המספר זהים למה שביומן ההעלאה
    returned = returned_numbers(a.dir, marked, marked_stats)
    by_number: dict[str, list[tuple[Path, tuple[int, int]]]] = {}
    for r in a.key_rows():  # סטודנט יכול להגיש כמה קבצים: 0001.pdf, 0001-2.pdf
        if not r.get("number") or (only is not None and r["number"] != only):
            continue
        f = a.submissions / r.get("anon_file", "")
        st = sub_stats.get(f.name) if f.parent == a.submissions else None
        if st is None:  # שם באותיות אחרות מאשר בדיסק, או שורה בלי קובץ: שואלים את הדיסק, כמו תמיד
            try:
                real = f.stat()
            except OSError:
                continue
            st = (real.st_size, real.st_mtime_ns)
        by_number.setdefault(r["number"], []).append((f, st))
    held = claims.read_all(a.dir)
    sub_rel, marked_rel = (d.relative_to(root).as_posix() for d in (a.submissions, a.dir / paths.MARKED))

    def marked_file(m: Path) -> dict:
        st = _stat_of(m, marked_stats)
        return {"name": m.name, "pages": 0, "size": st[0] if st else 0, "path": f"{marked_rel}/{m.name}", "marked": True}

    subs = []
    for n, files in sorted(by_number.items(), key=lambda kv: kv[0]):
        res = results.get(grading.number_key(n)) or {}
        grade = res.get("grade")
        graded = n in marked or bool(grade)
        status = "returned" if graded and n in returned else "graded" if graded else "pulled"
        if grading.number_key(n) in grading_now:
            status = "grading"
        newest = max(st[1] for _, st in files) / 1e9
        subs.append({
            "id": n, "name": f"הגשה {n}", "studentId": n, "email": "",
            "submittedAt": datetime.fromtimestamp(newest).isoformat(timespec="minutes"),
            "late": False, "scanned": False, "status": status, "q": grading.parse_points(res.get("points")),
            "score": _score(grade), "feedback": res.get("feedback") or None, "issue": None,
            "approved": grading.is_approved(res), "review": res.get("review") or "",
            "claim": held.get(grading.number_key(n)), "gradedBy": res.get("graded_by") or None,
            **_note_fields(cached_notes(a.dir, n, notes_stats), res),
            "files": [{"name": f.name, "pages": 0, "size": st[0],
                       "path": f"{sub_rel}/{f.name}" if f.parent == a.submissions else f.relative_to(root).as_posix()}
                      for f, st in files]
                     + [marked_file(m) for m in marked.get(n, [])],
        })
    return subs, returned


def sub_view(root: Path, course: str, assignment: str, number: str) -> dict | None:
    """השורה של עבודה אחת כמו שהיא במצב (state): אחרי שמירה בבדיקה הידנית האתר מחליף רק אותה."""
    a = find_assignment(root, course, assignment)
    with _job_lock:
        now = set(_job.numbers) - set(_job.done) if _job.running and (_job.course, _job.assignment) == (course, assignment) else set()
    subs, _ = _subs(root, a, now, only=number)
    return subs[0] if subs else None


def _course_policy(ctx) -> dict | None:
    """מטלה שהציון שלה במודל נקבע לפי מה שהוגש (grades.course_policy): איך סופרים שאלה, ולאיזו שאלה כל סעיף במחוון
    שייך. בבדיקה הידנית אדם מסמן מה הוגש, והאתר מראה את הציון שיעלה. None: למודל עולה ציון המחוון."""
    if ctx.policy is None:
        return None
    return {"perQuestion": str(ctx.policy.get("per_question") or "share"),
            "groups": [moodle_grades.question_of(q.label) for q in ctx.questions]}


def _assignment_view(root: Path, cid: str, ai: int, course_dir: Path, a: folder_view.Assignment, owners: dict,
                     grading_now: set) -> dict:
    """מטלה אחת כמו שהאתר מציג אותה."""
    d = a.details()
    log = upload_log.read_log(a.dir)
    subs, returned = _subs(root, a, grading_now)
    pulled = _last_download(a) or (
        datetime.fromtimestamp((a.dir / paths.KEY).stat().st_mtime).isoformat(timespec="minutes")
        if subs and (a.dir / paths.KEY).exists() else None)
    graded_at = max((f.stat().st_mtime for f in moodle_grades.files(a.dir)), default=None)
    ctx = grading.load_context(a.dir, send_solution=False)
    return {
        "id": f"{cid}a{ai}", "courseId": cid, "course": folder_view.course_title(course_dir),
        "courseFolder": paths.course_id(course_dir), "folder": a.dir.name, "title": a.title,
        "n": ai + 1, "due": d.get("due"), "questions": a.question_count(), "questionLabels": a.question_labels(),
        "pulledAt": pulled, "returnedAt": max((r["uploaded_at"] for r in log), default=None), "moodleId": d.get("id"),
        **({"practiceOf": d[paths.PRACTICE_OF]} if d.get(paths.PRACTICE_OF) else {}),
        "gradedAt": datetime.fromtimestamp(graded_at).isoformat(timespec="minutes") if graded_at else None,
        "rubric": [{"label": q.label, "points": q.points, "criteria": q.criteria, "deductions": q.deductions}
                   for q in ctx.questions],
        # "רק הערות, בלי ציון" (הגדרות הקורס): האתר לא מראה ציון, ממוצע או נקודות בשום מסך של המטלה
        "feedbackOnly": ctx.feedback_only,
        "handInGrade": moodle_grades.course_hand_in(a.dir),  # ובכל זאת 100 או 0 למודל, כמו בעמוד הראשון של העבודה
        "noRubric": ctx.no_rubric, "maxGrade": ctx.max_grade, "coursePolicy": _course_policy(ctx), "solution": (a.dir / grading.SOLUTION).is_file(),
        "rubricFile": rubric_file_state(a.dir, root), "officialKey": official_key_state(a.dir, root),
        "notes": d.get("notes") or "", "rules": d.get("submission_rules") or [],
        "warnings": [f"עותק כפול של טבלת המפתח: {c}" for c in key_conflicts(a)]
                    + [f"עותק כפול של הגשה: {c}" for c in moodle_anonymize.submission_conflicts(a.dir)]
                    + [f"עותק כפול של יומן ההעלאה: {c}" for c in upload_log.log_conflicts(a.dir)]
                    + ([f"משיכה בתהליך: {who_pull}"] if (who_pull := _fresh_lock_holder(a.dir / LOCK_FILE)) else [])
                    + ([f"העלאה בתהליך: {who}"] if (who := _upload_lock_holder(a)) else []),
        "pulls": moodle_ingest.pulled_by(a.dir),  # מי משך כמה: הממשק החדש
        "moodle": moodle_count.view(a.dir),  # כמה הגישו במודל וכמה מהן עוד לא נמשכו: הממשק החדש
        "subs": subs, "log": _activity(a, log, ctx.feedback_only), "owners": owners, "copying": copying_state(a.dir),
        "gradesToSend": _grades_to_send(a.dir, returned),
        # תיקייה שהאתר פתח מראש ועוד לא נמשכה: אין לה מזהה מודל. המשיכה הראשונה מקבלת אותו (new_assignment)
        "empty": not d.get("id") and not subs,
    }


# מטלה שהתיקיות שלה לא השתנו מאז שנבנתה לא נבנית שוב: המצב המלא (20 מטלות, 6,400 עבודות) לקח 30-50 שניות בכל
# טעינה של האתר, גם כשהשתנתה עבודה אחת (2026-12-15). החתימה היא של כל מה שהמטלה נבנית ממנו בתיקייה; מה שלא
# בתיקייה (נעילה שהתיישנה, קוד שהתעדכן) מכוסה ב-VIEW_TTL_S, וכפתור "סנכרון" (refresh) שוכח הכול.
VIEW_TTL_S = 300
_views: dict[str, tuple[str, float, dict]] = {}
_state_lock = threading.RLock()


_memos: dict[tuple[str, str], tuple[str, float, object]] = {}


def _view_dirs(a_dir: Path) -> list[Path]:
    ped = [a_dir / n for n in paths.PEDAGOGY]
    return [a_dir, *(a_dir / sub for sub in _WATCHED), a_dir / paths.ACTIVITY_LOG, *ped,
            *(p / paths.RUBRIC_NOTES for p in ped)]


def _memo(kind: str, a_dir: Path, build):
    """מה ש-build מחזיר למטלה, כל עוד התיקיות שלה לא השתנו ולא עברו VIEW_TTL_S. שגיאה לא נשמרת."""
    sig, key = _view_sig(a_dir), (kind, str(a_dir))
    hit = _memos.get(key)
    if not hit or hit[0] != sig or time.monotonic() - hit[1] > VIEW_TTL_S:
        hit = (sig, time.monotonic(), build())
        _memos[key] = hit
    return hit[2]


def _view_sig(a_dir: Path, *also) -> str:
    h = hashlib.sha1()
    for folder in _view_dirs(a_dir):
        h.update(f"#{folder.name}\n".encode("utf-8", "surrogatepass"))
        _scan(h, folder)
    h.update(json.dumps(also, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8", "surrogatepass"))
    return h.hexdigest()


# המטלות כמו שהאתר מציג אותן נשמרות גם בדיסק, בתיקיית העבודה המקומית (אף פעם לא OneDrive): אחרי שהמערכת עולה
# מחדש (עדכון עצמי, הפעלה של המחשב) מטלה שהתיקיות שלה לא השתנו נקראת משם, במקום חצי דקה של בנייה של הכול
# (2026-12-16, אורי: "זה נראה כאילו זה נתקע"). החתימה כוללת גם את הקוד, אז קוד חדש בונה מחדש.
_VIEW_CODE = hashlib.sha1(Path(__file__).read_bytes() + grading.submission_pdf_stamp().encode()).hexdigest()[:12]


def _view_file(where: str) -> Path:
    return paths.work_dir() / paths.VIEW_CACHE / f"{hashlib.sha1(where.encode('utf-8', 'surrogatepass')).hexdigest()}.json"


def _view_from_disk(where: str, sig: str) -> dict | None:
    try:
        got = json.loads(_view_file(where).read_text(encoding="utf-8"))
        return got["view"] if got.get("sig") == f"{_VIEW_CODE}:{sig}" else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _view_to_disk(where: str, sig: str, view: dict) -> None:
    def write():
        try:
            f = _view_file(where)
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_name(f"{f.name}.{os.getpid()}.{threading.get_ident()}.tmp")
            tmp.write_text(json.dumps({"sig": f"{_VIEW_CODE}:{sig}", "view": view}, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, f)
        except OSError:
            pass  # בלי עותק בדיסק: הפעם הבאה אחרי הפעלה מחדש פשוט בונה
    threading.Thread(target=write, name="view-cache", daemon=True).start()


def wait_for_views(timeout: float = 60) -> None:
    """מחכה שכל המטלות שנבנו ייכתבו לדיסק: תהליך שנגמר מיד אחרי הקריאה (web_server.rehearse) היה מאבד אותן."""
    until = time.monotonic() + timeout
    for t in [t for t in threading.enumerate() if t.name == "view-cache"]:
        t.join(max(0.0, until - time.monotonic()))


def forget_views() -> None:
    """שוכח את כל המטלות, גם את מה שנשמר בדיסק ("סנכרון", תיקון של שער השלמות): הטעינה הבאה בונה הכול מחדש."""
    with _state_lock:
        _views.clear()
        _memos.clear()
        shutil.rmtree(paths.work_dir() / paths.VIEW_CACHE, ignore_errors=True)


def state(root: Path, have: dict[str, str] | None = None) -> dict:
    """הקורסים, המטלות וההגשות כפי שהם בתיקייה. בלי שמות של סטודנטים: רק מספרים.

    לכל מטלה יש "sig", החתימה של מה שהיא נבנתה ממנו. have: {id של מטלה: ה-sig שכבר יש לאתר}; מטלה שלא השתנתה
    מאז חוזרת כ-{"id", "sig", "same": True} בלי התוכן שלה, והאתר ממשיך עם מה שיש לו."""
    have = have or {}
    courses, out = [], []
    with _job_lock:  # הבדיקה שרצה עכשיו במחשב הזה: העבודות שלה שעוד לא נגמרו מוצגות "בבדיקה"
        job = (_job.course, _job.assignment, set(_job.numbers) - set(_job.done)) if _job.running else None
    with _state_lock:
        seen = set()
        for ci, course_dir in enumerate(folder_view.courses(root)):  # המספור לפי כל התיקיות, כדי שהסתרה לא תזיז מזהים
            if not folder_view.is_course(course_dir):
                continue  # תצוגה בלבד: שאריות בדיקה ותיקיות שאינן קורס לא מופיעות בבחירה (נשארות בדיסק ובסנכרון)
            cid = f"c{ci}"
            title = folder_view.course_title(course_dir)
            period = course_dir.parent  # <year>/<semester>
            courses.append({"id": cid, "name": title, "folder": paths.course_id(course_dir),
                            "period": f"{period.parent.name}/{period.name}", "year": period.parent.name,
                            "semester": period.name, "semesterTitle": paths.SEMESTER_NAMES.get(period.name, period.name),
                            "periodTitle": paths.period_label(period.parent.name, period.name)})
            tasks = claims.task_owners(course_dir)  # מי לקח את המשיכה ואת ההחזרה של כל מטלה
            settings = hashlib.sha1()  # הגדרות הקורס (website/new/): שמירה שלהן משנה את coursePolicy של כל המטלות מיד
            _scan(settings, course_dir / paths.COURSE_SETTINGS)
            for ai, a in enumerate(folder_view.assignments(course_dir)):  # רק מטלות שיש להן תיקייה: מספרן משתנה מקורס לקורס
                owners = {st: _mine_by_name(tasks.get(claims.task_key(a.dir.name, st))) for st in claims.STAGES}
                grading_now = job[2] if job and job[:2] == (paths.course_id(course_dir), a.dir.name) else set()
                where = str(a.dir)
                seen.add(where)
                sig = _view_sig(a.dir, str(root), cid, ai, title, owners, sorted(grading_now), claims.me(), settings.hexdigest())
                hit = _views.get(where)
                if not hit and (kept := _view_from_disk(where, sig)) is not None:
                    hit = _views[where] = (sig, time.monotonic(), kept)
                if not hit or hit[0] != sig or time.monotonic() - hit[1] > VIEW_TTL_S:
                    hit = (sig, time.monotonic(), _assignment_view(root, cid, ai, course_dir, a, owners, grading_now))
                    _views[where] = hit
                    _view_to_disk(where, sig, hit[2])
                if have.get(hit[2]["id"]) == sig:
                    out.append({"id": hit[2]["id"], "sig": sig, "same": True})
                else:
                    out.append({**hit[2], "sig": sig})
        for gone in set(_views) - seen:
            del _views[gone]
    periods = [{"year": p.parent.name, "semester": p.name, "semesterTitle": paths.SEMESTER_NAMES.get(p.name, p.name)}
               for p in paths.period_dirs(root)]  # גם סמסטר שעוד אין בו קורס: שנה חדשה נפתחת עם שלושת הסמסטרים
    return {"root": str(root), "courses": courses, "periods": periods, "assignments": out, "me": me(),
            "moodle": False, "claude": quick_via() is not None, "claudeVia": quick_via(), "grading": grade_status(), "sending": send_status(), "preparing": prepare_status(), "copyCheck": copying_status(),
            "usage": grading_usage.summary(root)}


def warm_state_soon(root: Path) -> threading.Thread:
    """קורא את התיקייה ברקע כשהמערכת עולה. אחרי עדכון המטלות השמורות בדיסק לא תקפות (_VIEW_CODE), והקריאה המלאה
    חיכתה עד שמישהו פתח את האתר, שנראה תקוע (נועה, 2026-12-29). מי שנכנס באמצע מחכה לקריאה הזו (_state_lock)."""
    def run() -> None:
        try:
            state(root)
        except Exception:  # הטעינה של האתר תקרא שוב ותגיד מה לא בסדר
            pass
    t = threading.Thread(target=run, name="warm-state", daemon=True)
    t.start()
    return t


RUBRIC_PDF = paths.RUBRIC_PDF
RUBRIC_MD = paths.RUBRIC_MD
RUBRIC_LOG = paths.RUBRIC_LOG
NO_RUBRIC_FILE = {"pdf": False, "pdfAt": None, "path": None, "md": None, "approved": False, "rounds": 0}


def rubric_file_state(a_dir: Path, root: Path | None = None) -> dict:
    """מה המצב של המחוון שבנה הסקיל rubric-builder בתיקיית "פדגוגי" של המטלה: יש Rubric.pdf (ומתי נבנה), האם Rubric.md
    של הבוט מיוצר מאותו מקור (rubric.json) או ישן (מהמועצה), כמה סבבי ועדה היו, והאם אושר (לפי היומן ב-Working notes).
    מספרים ותאריכים בלבד."""
    ped = next((a_dir / n for n in paths.PEDAGOGY if (a_dir / n).is_dir()), None)
    if ped is None:
        return dict(NO_RUBRIC_FILE)
    pdf = ped / RUBRIC_PDF
    md = ped / RUBRIC_MD
    md_kind = None
    if md.is_file():
        head = md.read_text(encoding="utf-8-sig", errors="replace")[:600]
        md_kind = "rendered" if "rubric.json" in head else "council"
    rounds = approved = 0
    log = ped / paths.RUBRIC_NOTES / RUBRIC_LOG
    if log.is_file():
        lines = [l for l in log.read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.startswith("- ")]
        rounds = len({m.group(1) for l in lines for m in re.finditer(r"(?:round|סבב) (\d+)", l, re.I)})
        approved = any("approved" in l.lower() or "מאושר" in l for l in lines)
    rel = None
    if pdf.is_file() and root is not None:
        try:
            rel = pdf.relative_to(root).as_posix()
        except ValueError:
            rel = None
    return {"pdf": pdf.is_file(),
            "pdfAt": datetime.fromtimestamp(pdf.stat().st_mtime).isoformat(timespec="minutes") if pdf.is_file() else None,
            "path": rel, "md": md_kind, "approved": bool(approved), "rounds": rounds}


# ---------- המכוון הרשמי של המרצה (grading.official_key) ----------
KEY_FILE_TYPES = (*grading.KEY_MEDIA, ".docx", ".txt", ".md")
MAX_KEY_BYTES = 30_000_000
MAX_KEY_TEXT = 200_000


def official_key_state(a_dir: Path, root: Path | None = None) -> dict | None:
    """מה האתר מציג על המכוון: הקבצים (עם נתיב לצפייה), אם יש טקסט, הניקוד שהוזן, מי העלה ומתי. None אם אין מכוון."""
    key = grading.official_key(a_dir)
    if key is None:
        return None
    folder = a_dir / paths.OFFICIAL_KEY
    every = sorted(p for p in folder.iterdir() if p.is_file()) if folder.is_dir() else []
    d = grading.read_details(a_dir)
    rel = lambda f: f.relative_to(root).as_posix() if root is not None and f.is_relative_to(root) else None
    return {"files": [{"name": f.name, "path": rel(f), "sent": f.suffix.lower() in grading.KEY_MEDIA} for f in every],
            "text": key.text[:MAX_KEY_TEXT], "points": key.points,
            "by": d.get("official_key_by"), "at": d.get("official_key_at")}


def _write_details(a_dir: Path, d: dict) -> None:
    tmp = a_dir / (paths.INFO + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, a_dir / paths.INFO)


def _retire_key(a_dir: Path) -> None:
    """המכוון הקודם (הקבצים והטקסט) עובר ל-"Earlier official keys/<תאריך>/". שום דבר לא נמחק."""
    old = [p for p in ((a_dir / paths.OFFICIAL_KEY), (a_dir / paths.OFFICIAL_KEY_TEXT)) if p.exists()]
    if not old:
        return
    dest = a_dir / paths.OFFICIAL_KEY_OLD / datetime.now().strftime("%Y-%m-%d %H-%M-%S")
    while dest.exists():
        dest = dest.with_name(dest.name + " (2)")
    dest.mkdir(parents=True)
    for p in old:
        os.replace(p, dest / p.name)


def save_official_key(root: Path, course: str, assignment: str, *, file_name: str | None = None,
                      data: bytes | None = None, text: str | None = None, points: dict | None = None,
                      remove: bool = False) -> dict:
    """שומר את המכוון שהגיע מהמרצה. קובץ חדש או טקסט חדש מחליפים את המכוון הקודם (שעובר ל-Earlier official keys).
    Word: הקובץ נשמר כמו שהוא, והטקסט שלו נשלח ל-Claude. points: {שם שאלה: ניקוד}, רק לשאלות של המטלה.
    remove: המכוון יוצא מהבדיקה (גם הוא עובר ל-Earlier official keys)."""
    a = find_assignment(root, course, assignment)
    if _job.running and _job.assignment == assignment and _job.course == course:
        raise UserError("בדיקה של המטלה הזאת רצה עכשיו. מחליפים את מכוון המרצה אחרי שהיא נגמרת (או עוצרים אותה), "
                        "כדי שכל העבודות ייבדקו לפי אותו מכוון.")
    d = grading.read_details(a.dir)
    if remove:
        _retire_key(a.dir)
        for k in ("official_key_points", "official_key_by", "official_key_at"):
            d.pop(k, None)
        _write_details(a.dir, d)
        return {"officialKey": None}
    text = (text or "").strip() if text is not None else None
    if data is not None:
        name = Path(str(file_name or "")).name.strip()
        ext = Path(name).suffix.lower()
        if not name or ext not in KEY_FILE_TYPES:
            raise UserError("מכוון המרצה צריך להיות PDF, תמונה (PNG/JPG), Word (.docx) או קובץ טקסט.")
        if not data or len(data) > MAX_KEY_BYTES:
            raise UserError(f"הקובץ ריק או גדול מ-{MAX_KEY_BYTES // 1_000_000} MB.")
        extracted = ""
        if ext == ".docx":
            try:
                extracted = grading.docx_text(data)
            except ValueError as e:
                raise UserError(str(e)) from e
        elif ext in (".txt", ".md"):
            extracted = data.decode("utf-8-sig", errors="replace").strip()
        _retire_key(a.dir)
        folder = a.dir / paths.OFFICIAL_KEY
        folder.mkdir()
        (folder / name).write_bytes(data)
        if extracted or text:
            (a.dir / paths.OFFICIAL_KEY_TEXT).write_text(
                "\n\n".join(t for t in (extracted, text) if t) + "\n", encoding="utf-8")
    elif text is not None:
        if len(text) > MAX_KEY_TEXT:
            raise UserError("הטקסט של מכוון המרצה ארוך מדי.")
        if text:
            (a.dir / paths.OFFICIAL_KEY_TEXT).write_text(text + "\n", encoding="utf-8")
        else:
            (a.dir / paths.OFFICIAL_KEY_TEXT).unlink(missing_ok=True)
    if grading.official_key(a.dir) is None:
        raise UserError("עוד אין מכוון מהמרצה: מעלים קובץ או מדביקים את הטקסט שלו.")
    if points is not None:
        labels = {q.label for q in grading.load_context(a.dir, send_solution=False).questions}
        clean = {}
        for label, v in points.items():
            if label not in labels:
                raise UserError(f"אין במטלה שאלה בשם \"{label}\".")
            if v in (None, ""):
                continue
            x = grading.to_points(v, -1)
            if x <= 0 or x > 1000:
                raise UserError(f"הניקוד של \"{label}\" צריך להיות מספר חיובי.")
            clean[label] = x
        d["official_key_points"] = clean
    d["official_key_by"] = claims.me()
    d["official_key_at"] = datetime.now().isoformat(timespec="minutes")
    _write_details(a.dir, d)
    return {"officialKey": official_key_state(a.dir, root)}


def course_options(root: Path) -> dict:
    """מה הטופס "הוספה" באתר מציג (שנים, קורסים שכבר קיימים עם שמם בעברית, כמה מטלות יש בכל אחד)."""
    return new_folders.options(root, folder_view.COURSE_TITLES)


def add_course(root: Path, year, semester, name, title, count, start=None) -> dict:
    """פותח קורס (ואת השנה והסמסטרים שלו, אם עוד אין) עם המטלות שלו, מהכפתור "הוספה" באתר."""
    try:
        done = new_folders.add_course(root, year, semester, name, title, count, start, folder_view.COURSE_TITLES)
    except (new_folders.NewFolderError, RuntimeError) as e:  # RuntimeError: הבדיקה החוזרת מצאה שמשהו חסר אחרי היצירה
        raise UserError(str(e)) from None
    forget_views()
    return done


def _score(raw: str | None) -> float | int | str | None:
    """The grade for the site; NO_GRADE (a checked work with no grade) stays a text: not None, so the work is checked."""
    if (raw or "").strip() == schema.NO_GRADE:
        return schema.NO_GRADE
    try:
        x = float(raw)
    except (TypeError, ValueError):
        return None
    return int(x) if x.is_integer() else x
