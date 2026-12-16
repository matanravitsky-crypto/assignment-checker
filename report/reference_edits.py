"""העריכות של הצוות למה שהבדיקה הידנית מציגה ליד העבודה: נוסח השאלה, התשובה הסופית ופתרון המרצה של סעיף.

בודק שלא מסכים עם פתרון, או שרוצה לנסח אותו אחרת, כותב נוסח משלו באתר. הנוסח נשמר ב-`Reports/Reference edits.json`
של המטלה (בתיקייה המשותפת, אז כל הצוות רואה אותו) ומוצג במקום הנוסח של המרצה, עם מי ערך ומתי. הנוסח של המרצה
עצמו לא משתנה אף פעם, ואפשר לחזור אליו. העריכות חלות רק על הבדיקה הידנית: הדוח לסגל ממשיך להציג את נוסח המרצה.

`{תווית הסעיף: {"question" | "final" | "solution": {"text", "by", "at"}}}`. הטקסט הוא מה שהאדם כתב: עברית, נוסחאות
בין `$...$`, שורה חדשה היא שורה חדשה. האתר הוא שמציג אותו (math-text.js).
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from moodle import paths

FIELDS = ("question", "final", "solution")
MAX_TEXT = 20000


def file_for(assignment_dir: Path) -> Path:
    return Path(assignment_dir) / paths.REPORTS / paths.REFERENCE_EDITS


def clean(raw) -> dict:
    """רק עריכות תקפות: תווית שהיא טקסט, שדה מוכר, טקסט לא ריק."""
    out: dict = {}
    for label, fields in (raw.items() if isinstance(raw, dict) else []):
        if not isinstance(label, str) or not isinstance(fields, dict):
            continue
        kept = {}
        for field in FIELDS:
            e = fields.get(field)
            if isinstance(e, dict) and isinstance(e.get("text"), str) and e["text"].strip():
                kept[field] = {"text": e["text"][:MAX_TEXT], "by": str(e.get("by") or ""), "at": str(e.get("at") or "")}
        if kept:
            out[label] = kept
    return out


def read(assignment_dir: Path) -> dict:
    try:
        return clean(json.loads(file_for(assignment_dir).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {}


def save(assignment_dir: Path, label: str, field: str, text, by: str = "") -> dict:
    """שומר נוסח של שדה אחד בסעיף אחד, או מוחק אותו (טקסט ריק: חוזרים לנוסח המרצה). מחזיר את כל העריכות של המטלה."""
    if field not in FIELDS:
        raise ValueError(f"שדה לא מוכר: {field}")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("חסר סעיף")
    if text is not None and not isinstance(text, str):
        raise ValueError("הנוסח צריך להיות טקסט")
    if text and len(text) > MAX_TEXT:
        raise ValueError(f"הנוסח ארוך מדי (עד {MAX_TEXT} תווים)")
    edits = read(assignment_dir)
    fields = edits.setdefault(label, {})
    if text and text.strip():
        fields[field] = {"text": text.strip(), "by": by, "at": datetime.now().isoformat(timespec="seconds")}
    else:
        fields.pop(field, None)
    if not fields:
        edits.pop(label, None)
    path = file_for(assignment_dir)
    if not edits:
        try:
            path.unlink()
        except OSError:
            pass
        return edits
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(edits, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    return edits
