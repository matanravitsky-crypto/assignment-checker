"""עריכות של הצוות בדוח, לפני ההפקה: ניסוח אחר לטעות נפוצה, או הסתרה שלה (אריאל, 2-12-2026).

    Assignment 0 - Sets and Complex Numbers/
      Reports/
        Report edits.json   {"mistakes": {"<מזהה סעיף>": {"<הניסוח המקורי>": {"text": "<ניסוח חדש>", "hidden": true}}},
                             "saved_by", "saved_at"}

הטעות מזוהה בניסוח שהדוח היה מציג בלי העריכה (`model.unit_mistakes`, אחרי `_display`), כך שעריכה לא מאבדת את הקשר עם הטעות
כשמפיקים שוב. אם הניסוח המקורי השתנה (הסטטיסטיקה חושבה מחדש), העריכה לא חלה, והטעות מוצגת כמו שהיא. העריכות חלות על כל דוח
שיופק אחר כך, גם על הדוח המלא שנשמר לבד ברקע, והן שמורות ליד הדוח כדי שכל אחד בצוות יראה את אותן עריכות.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from moodle import paths

MAX_TEXT = 600


def file_for(assignment_dir: Path) -> Path:
    return Path(assignment_dir) / paths.REPORTS / paths.REPORT_EDITS


def clean(raw) -> dict:
    """רק מה שמשנה משהו: ניסוח חדש שונה מהמקורי (לא ריק, עד MAX_TEXT תווים) או הסתרה. כל השאר נזרק."""
    out: dict[str, dict] = {}
    mistakes = raw.get("mistakes") if isinstance(raw, dict) else None
    for unit, rows in (mistakes.items() if isinstance(mistakes, dict) else []):
        if not isinstance(unit, str) or not isinstance(rows, dict):
            continue
        for original, e in rows.items():
            if not isinstance(original, str) or not isinstance(e, dict):
                continue
            entry: dict = {}
            text = e.get("text")
            if isinstance(text, str) and text.strip() and text.strip() != original.strip():
                entry["text"] = text.strip()[:MAX_TEXT]
            if e.get("hidden") is True:
                entry["hidden"] = True
            if entry:
                out.setdefault(unit, {})[original] = entry
    return {"mistakes": out}


def read(assignment_dir: Path) -> dict:
    """העריכות השמורות של המטלה (`{"mistakes": {...}}`), ריק כשאין."""
    try:
        return clean(json.loads(file_for(assignment_dir).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {"mistakes": {}}


def info(assignment_dir: Path) -> dict | None:
    """מי שמר ומתי, או None."""
    try:
        data = json.loads(file_for(assignment_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return {"saved_by": data.get("saved_by") or "", "saved_at": data.get("saved_at") or ""} if isinstance(data, dict) else None


def save(assignment_dir: Path, raw, by: str = "") -> dict:
    """שומר את העריכות (אחרי ניקוי) דרך קובץ זמני, ומחזיר אותן. ריק מוחק את הקובץ: אין עריכות."""
    edits = clean(raw)
    path = file_for(assignment_dir)
    if not edits["mistakes"]:
        try:
            path.unlink()
        except OSError:
            pass
        return edits
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({**edits, "saved_by": by, "saved_at": datetime.now().isoformat(timespec="seconds")},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    return edits
