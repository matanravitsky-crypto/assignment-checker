"""ה-PDF של המחוון מ-`rubric.json`: בודק, מוצא TeX, ומריץ את make_pdf.py של הסקיל בתיקייה זמנית מחוץ ל-OneDrive.

`render(r, out)` כותב ל-`out` את `Rubric.md` ו-`Rubric.pdf`, ולא כותב כלום כשהיא נכשלת. make_pdf.py יוצא עם 1 בלי לומר
באיזה שלב, ולכן הסוגים נקבעים כאן לפי הסדר: `validate` (המאמת של הסקיל, לפני כל ריצה), `missing` (אין xelatex, שום דבר לא
רץ) ו-`tex` (make_pdf נכשל או לא הסתיים; `.text` הוא סוף הפלט שלו).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import skill, tex

TIMEOUT_S = 600
TAIL = 2000


class RenderFailed(Exception):
    """בניית ה-PDF לא הצליחה. `kind`: "missing" (אין MiKTeX), "validate" (המחוון לא תקין) או "tex" (הבנייה נכשלה); `text` מסביר."""

    def __init__(self, kind: str, text: str):
        super().__init__(text)
        self.kind, self.text = kind, text


def problems(r: dict) -> list[str]:
    """השגיאות של המאמת של הסקיל (validate_rubric.problems): רשימה ריקה = תקין."""
    return list(skill.load("validate_rubric").problems(r))


def warnings(r: dict) -> list[str]:
    """האזהרות של המאמת של הסקיל (validate_rubric.warnings)."""
    return list(skill.load("validate_rubric").warnings(r))


def render(r: dict, out: Path) -> tuple[Path, Path]:
    """Writes out/Rubric.md and out/Rubric.pdf from the rubric `r` and returns them. RenderFailed (nothing written) otherwise."""
    found = problems(r)
    if found:
        raise RenderFailed("validate", "\n".join(found))
    if tex.find() is None:
        raise RenderFailed("missing", tex.MISSING)
    folder = Path(tempfile.mkdtemp(prefix="rubric-pdf-"))
    try:
        src = folder / "rubric.json"
        src.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            p = skill.run_script("make_pdf", str(src), env=tex.env(), timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            raise RenderFailed("tex", f"בניית ה-PDF לא הסתיימה תוך {TIMEOUT_S // 60} דקות") from None
        built_md, built_pdf = folder / "Rubric.md", folder / "rubric.pdf"
        if p.returncode != 0 or not built_md.is_file() or not built_pdf.is_file():
            raise RenderFailed("tex", tex.tail(p.stdout, p.stderr)[-TAIL:] or "בניית ה-PDF נכשלה")
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        md, pdf = out / "Rubric.md", out / "Rubric.pdf"
        shutil.copyfile(built_md, md)
        shutil.copyfile(built_pdf, pdf)
        tex.worked()
        return md, pdf
    finally:
        shutil.rmtree(folder, ignore_errors=True)
