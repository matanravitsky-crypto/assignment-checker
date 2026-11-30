"""הדוח השמור של כל מטלה, בתיקיית המטלה עצמה, כדי שכל אחד בצוות יוריד אותו בלי להפיק מחדש.

    Assignment 0 - Sets and Complex Numbers/
      Reports/
        Lecturers report.pdf     הדוח המלא האחרון שהופק לסגל ההוראה
        Lecturers report.json    מתי, מי, וכמה עבודות הוא מכיל ("1200 מתוך 1400")

לכל מטלה תיקיית Reports משלה (אפשר להוסיף לה דוחות אחרים, כמו דוח המערכת). הדוח נגזר מהסטטיסטיקה, אז אפשר למחוק אותו והוא
נבנה מחדש. נכתבים שני הקבצים דרך קובץ זמני ו-os.replace, ה-PDF קודם: ה-json הוא מה שאומר שיש דוח.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from moodle import paths


def files_for(assignment_dir: Path) -> tuple[Path, Path]:
    """(ה-PDF, ה-json) של המטלה."""
    d = Path(assignment_dir) / paths.REPORTS
    return d / paths.REPORT_PDF, d / paths.REPORT_INFO


def latest(assignment_dir: Path) -> dict | None:
    """הפרטים של הדוח השמור, או None כשאין (או שה-PDF נמחק)."""
    pdf, info = files_for(assignment_dir)
    try:
        data = json.loads(info.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and pdf.is_file() else None


def read_pdf(assignment_dir: Path) -> bytes | None:
    pdf, _ = files_for(assignment_dir)
    try:
        return pdf.read_bytes()
    except OSError:
        return None


def save(assignment_dir: Path, pdf_bytes: bytes, info: dict) -> None:
    pdf, meta = files_for(assignment_dir)
    pdf.parent.mkdir(parents=True, exist_ok=True)
    for path, data in ((pdf, pdf_bytes), (meta, json.dumps(info, ensure_ascii=False, indent=1).encode("utf-8"))):
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
