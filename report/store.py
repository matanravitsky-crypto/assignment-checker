"""הדוח השמור של כל מטלה, בתיקייה המשותפת, כדי שכל אחד בצוות יוריד אותו בלי להפיק מחדש.

    Exercise Checking System/
      Reports/
        Linear Algebra/Assignment 0.pdf     הדוח המלא האחרון שהופק
        Linear Algebra/Assignment 0.json    מתי, מי, וכמה עבודות הוא מכיל ("1200 מתוך 1400")

לפי מספר המקום, כמו `Statistics/` (שם תיקיית המטלה משתנה כשנכנסת הכותרת העברית). הדוח נגזר מהסטטיסטיקה, אז אפשר
למחוק אותו והוא נבנה מחדש. נכתבים שני הקבצים דרך קובץ זמני ו-os.replace, ה-PDF קודם: ה-json הוא מה שאומר שיש דוח.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from moodle import paths

_SLOT = re.compile(r"Assignment (\d+)(?: - |$)")


def _slot(folder: str) -> str:
    m = _SLOT.match(folder)
    return m.group(1) if m else folder


def files_for(root: Path, course: str, folder: str) -> tuple[Path, Path]:
    """(ה-PDF, ה-json) של המטלה."""
    n = _slot(folder)
    d = Path(root) / paths.REPORTS / course
    return d / paths.REPORT_PDF.format(n), d / paths.REPORT_INFO.format(n)


def latest(root: Path, course: str, folder: str) -> dict | None:
    """הפרטים של הדוח השמור, או None כשאין (או שה-PDF נמחק)."""
    pdf, info = files_for(root, course, folder)
    try:
        data = json.loads(info.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and pdf.is_file() else None


def read_pdf(root: Path, course: str, folder: str) -> bytes | None:
    pdf, _ = files_for(root, course, folder)
    try:
        return pdf.read_bytes()
    except OSError:
        return None


def save(root: Path, course: str, folder: str, pdf_bytes: bytes, info: dict) -> None:
    pdf, meta = files_for(root, course, folder)
    pdf.parent.mkdir(parents=True, exist_ok=True)
    for path, data in ((pdf, pdf_bytes), (meta, json.dumps(info, ensure_ascii=False, indent=1).encode("utf-8"))):
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
