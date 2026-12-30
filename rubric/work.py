"""תיקיית העבודה המקומית של בניית מחוון באתר: `~/.rubric-work-site/<מזהה מודל>/`. נפרדת מ-`~/.rubric-work/` של הסקיל
rubric-builder: האתר לא קורא, לא מנקה ולא מוחק שם שום דבר.

היא ב-home של המחשב, אף פעם לא ב-OneDrive ולא בריפו: בה יושבים עמודי ההגשות כתמונות (`inputs/submissions`), דוחות
הסוכנים (`agents/`) וקבצי הבנייה. עמודי הסטודנטים לא נשארים במחשב לנצח: ללא נגיעה 14 ימים הם נמחקים (`sweep`).
כל הפונקציות מוצאות את התיקייה דרך `root()`: המשתנה RUBRIC_WORK כשהוא קבוע (בדיקות), אחרת `ROOT`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path.home() / ".rubric-work-site"
IDLE_DAYS = 14
PAGES = ("inputs", "submissions")
_MOODLE_ID = re.compile(r"\d{1,12}")


def root() -> Path:
    env = os.environ.get("RUBRIC_WORK")
    return Path(env) if env else ROOT


def _check(moodle_id: str) -> str:
    if not isinstance(moodle_id, str) or not _MOODLE_ID.fullmatch(moodle_id):
        raise ValueError(f"מזהה מודל הוא ספרות בלבד, לא {moodle_id!r}")
    return moodle_id


def folder(moodle_id: str) -> Path:
    return root() / _check(moodle_id)


def pages_dir(moodle_id: str) -> Path:
    """עמודי ההגשות של המטלה (`inputs/submissions`): זה מה שנמחק."""
    return folder(moodle_id).joinpath(*PAGES)


def sample_numbers(moodle_id: str | None) -> list[str]:
    """The numbers of the works a build sampled, while their pages are still here: their names are taken out of every text of the rubric
    that goes to a role."""
    if not moodle_id:
        return []
    try:
        manifest = json.loads((pages_dir(moodle_id) / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [str(n) for key in ("sample", "fresh") for n in (manifest.get(key) or [])] if isinstance(manifest, dict) else []


def _make_writable(folder: Path) -> None:
    for p in folder.rglob("*"):
        try:
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
        except OSError:
            pass


def delete_pages(moodle_id: str) -> bool:
    """מוחק את עמודי ההגשות (ורק אותם). True אם היה מה למחוק."""
    pages = pages_dir(moodle_id)
    if not pages.exists():
        return False
    try:
        shutil.rmtree(pages)
    except PermissionError:  # a read-only file (Windows): make everything writable once and try again
        _make_writable(pages)
        shutil.rmtree(pages)
    return True


def _newest(moodle_id: str) -> float | None:
    """הזמן של הקובץ החדש ביותר בתיקיית המטלה, או None כשאין קבצים."""
    base = folder(moodle_id)
    times = [p.stat().st_mtime for p in base.rglob("*") if p.is_file()] if base.is_dir() else []
    return max(times) if times else None


def deletes_on(moodle_id: str) -> str | None:
    """התאריך (YYYY-MM-DD) שבו עמודי ההגשות יימחקו אם לא יגעו בהם, או None כשאין עמודים."""
    newest = _newest(moodle_id)
    if newest is None or not pages_dir(moodle_id).is_dir():
        return None
    return (datetime.fromtimestamp(newest) + timedelta(days=IDLE_DAYS)).strftime("%Y-%m-%d")


def sweep(now: float | None = None, active: frozenset[str] = frozenset()) -> list[str]:
    """מוחק את עמודי ההגשות של כל מטלה שאף קובץ בתיקייה שלה לא השתנה IDLE_DAYS ימים, חוץ מאלה ב-`active` (ריצה שפועלת
    עכשיו). מחזיר את המזהים שנמחקו. שאר התיקייה (דוחות הסוכנים, קבצי הבנייה) נשאר."""
    now = time.time() if now is None else now
    base = root()
    if not base.is_dir():
        return []
    deleted = []
    for item in sorted(base.iterdir()):
        if not item.is_dir() or not _MOODLE_ID.fullmatch(item.name) or item.name in active:
            continue
        newest = _newest(item.name)
        if newest is not None and now - newest >= IDLE_DAYS * 86400 and delete_pages(item.name):
            deleted.append(item.name)
    return deleted
