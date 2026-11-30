"""הדוחות של הלשונית "סטטיסטיקה": דוח מקצועי לסגל ההוראה על מטלה, כ-PDF (ראו README.md).

- `model.py` מה נכנס לדוח (בלי HTML), `render.py` HTML להדפסה, `pdf.py` Chrome שמדפיס אותו, `sources.py` התשובות של המרצה,
  `store.py` הדוח השמור בתיקייה המשותפת.
- `view(assignment_dir)` מה שחלון "הפקת דוח" מציג לבחירה (וגם הדוח השמור), `generate(assignment_dir, options)` הדוח עצמו,
  `save_if_complete(assignment_dir, stats)` שומר את הדוח המלא כשכל העבודות נבדקו.
הדוח קורא את הסטטיסטיקה דרך `stats.read` בלבד, ולא מחשב שום מספר בעצמו.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import stats
from moodle import claims, paths

from . import model as _model
from . import pdf as _pdf
from . import sources as _sources
from . import store as _store

# הממשק: מה שחלקים אחרים מותר להם לקחת מכאן. tests/test_modularity.py נופל כשקוד מחוץ לחלק לוקח משהו שלא ברשימה.
INTERFACE = {
    "": ["view", "generate", "saved", "saved_pdf", "save_if_complete", "is_complete", "filename", "DEFAULT_OPTIONS",
         "NothingToReport", "NoBrowser", "PdfFailed"],
}

DEFAULT_OPTIONS = _model.DEFAULT_OPTIONS
NothingToReport = _model.NothingToReport
NoBrowser = _pdf.NoBrowser
PdfFailed = _pdf.PdfFailed


def _root(a: Path) -> Path:
    return a.parent.parent


def _inputs(assignment_dir: Path, st: dict | None = None) -> tuple[dict, list[dict], dict]:
    a = Path(assignment_dir)
    return st or stats.read(a), _sources.blocks(a), paths.read_info(a)


def is_complete(st: dict) -> bool:
    """כל ההגשות נבדקו, ואין עבודה שמחכה לאדם או שהבדיקה שלה נכשלה."""
    c = st.get("counts") or {}
    return bool(c.get("submitted")) and c.get("graded", 0) >= c["submitted"] and not c.get("needs_review") and not c.get("failed")


def _sha(st: dict) -> str:
    """מה שהדוח נשען עליו: אותם קובצי ציונים והערות = אותו דוח."""
    return hashlib.sha256(json.dumps(st.get("sources") or {}, sort_keys=True).encode()).hexdigest()[:16]


def _info(st: dict, by: str | None) -> dict:
    c = st.get("counts") or {}
    return {"generated_at": datetime.now().isoformat(timespec="seconds"), "by": by or claims.me() or "",
            "graded": c.get("graded") or 0, "submitted": c.get("submitted") or 0, "needs_review": c.get("needs_review") or 0,
            "complete": is_complete(st), "sources": _sha(st)}


def saved(assignment_dir: Path) -> dict | None:
    """הפרטים של הדוח השמור (מתי, מי, וכמה עבודות), או None."""
    a = Path(assignment_dir)
    return _store.latest(_root(a), a.parent.name, a.name)


def saved_pdf(assignment_dir: Path) -> bytes | None:
    a = Path(assignment_dir)
    return _store.read_pdf(_root(a), a.parent.name, a.name)


def view(assignment_dir: Path) -> dict:
    """מה שהחלון מציג: האם יש על מה להפיק, השאלות והסעיפים לבחירה, והדוח השמור."""
    st, blocks, _ = _inputs(assignment_dir)
    c = st.get("counts") or {}
    return {"ready": bool(c.get("graded")), "graded": c.get("graded") or 0, "submitted": c.get("submitted") or 0,
            "complete": is_complete(st), "questions": _model.view(st, blocks), "options": DEFAULT_OPTIONS,
            "saved": saved(assignment_dir)}


def filename(assignment_dir: Path) -> str:
    """שם הקובץ להורדה. שם התיקייה באנגלית מכיל רק אותיות, ספרות, רווח ומקף."""
    a = Path(assignment_dir)
    return f"{a.parent.name} - {a.name} - report.pdf"


def _is_full(options: dict | None) -> bool:
    return not options or all(options.get(k) == v for k, v in DEFAULT_OPTIONS.items())


def generate(assignment_dir: Path, options: dict | None = None, by: str | None = None) -> dict:
    """מפיק דוח. מחזיר `{"pdf", "saved", "info"}`. רק דוח מלא (בלי בחירה של חלק מהסעיפים או מהפרקים) נשמר כדוח האחרון
    של המטלה, כדי שדוח חלקי לא ידרוס את זה שכולם מורידים. `NothingToReport` / `NoBrowser` / `PdfFailed` כשלא ניתן."""
    a = Path(assignment_dir)
    st, blocks, details = _inputs(a)
    model = _model.build(st, blocks, options, details=details,
                         texts=lambda b: _sources.question_text(a, b), solutions=lambda b: _sources.solution_text(a, b),
                         lookup=_sources.sheet_lookup(a))
    data = _pdf.build_pdf(model)
    info = _info(st, by)
    keep = _is_full(options)
    if keep:
        _store.save(_root(a), a.parent.name, a.name, data, info)
    return {"pdf": data, "saved": keep, "info": info}


def save_if_complete(assignment_dir: Path, st: dict | None = None, by: str | None = None) -> bool:
    """אחרי בדיקה, אישור או עריכת ציון: כשכל העבודות נבדקו והדוח השמור לא משקף את הקבצים הנוכחיים, מפיק ושומר דוח מלא.
    מחזיר אם הופק. כישלון (אין Chrome, שגיאה) לא מפיל כלום: מי שרוצה לוחץ על הכפתור."""
    a = Path(assignment_dir)
    st = st or stats.read(a)
    if not is_complete(st):
        return False
    kept = saved(a)
    if kept and kept.get("sources") == _sha(st) and kept.get("complete"):
        return False
    try:
        generate(a, None, by)
    except (NothingToReport, NoBrowser, PdfFailed, OSError):
        return False
    return True
