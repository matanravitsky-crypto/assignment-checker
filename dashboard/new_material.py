"""The exercise sheet and the official solution of one assignment, uploaded from /new (B1, B2).

Both are PDFs the team keeps with the assignment:
- a sheet goes to the assignment's פדגוגי folder (the first of `paths.PEDAGOGY` that exists, else the Hebrew one,
  created) as `Exercise sheet {sheet} - {topic}.pdf`. Grading never reads it (it sends only .md and .txt from there), so
  it may be replaced while grading runs; the rubric builder reads it;
- the official solution goes to `grading.SOLUTION` in the assignment folder, optionally cut to some pages. Grading
  reads it, so it is refused (409) while a grading run of this assignment goes on this computer.
A text file (.md, .txt) is never accepted: whatever is in the pedagogy folder as text goes to Claude with every work.
A file that is replaced moves to `Earlier material/<date time>/` first; nothing is deleted. A refusal raises Refused
and writes nothing.
"""
from __future__ import annotations

import base64
import binascii
import re
from datetime import datetime
from http import HTTPStatus
from pathlib import Path

import pymupdf

from grading import grade as grading
from moodle import paths
from moodle.atomic import write_atomic

MAX_MATERIAL_BYTES = 30_000_000
MAX_PAGES = 200
MAX_SHEET = 99
MAX_TOPIC = 80
BAD, CONFLICT = HTTPStatus.BAD_REQUEST, HTTPStatus.CONFLICT
TEXT_FILE = "קובץ טקסט בתיקיית פדגוגי נשלח ל-Claude עם כל עבודה, ולכן לא מעלים אותו מכאן"
NOT_PDF = "הקובץ צריך להיות PDF"
RUNNING = "בדיקה של המטלה הזאת רצה עכשיו, והפתרון הרשמי נקרא בכל בדיקה. מחליפים אותו אחרי שהיא נגמרת (או עוצרים אותה)."
_SHEET = re.compile(r"^Exercise sheet (\d+) - (.+)\.pdf$")
_BAD_TOPIC = re.compile(r'[/\\:*?"<>|\x00-\x1f\x7f]')


class Refused(Exception):
    def __init__(self, text: str, status: HTTPStatus = BAD):
        super().__init__(text)
        self.text, self.status = text, status


def cut_pages(pdf: bytes, pages: list[int]) -> bytes:
    """The PDF of those pages only (1-based, ascending)."""
    with pymupdf.open(stream=pdf, filetype="pdf") as src, pymupdf.open() as out:
        for n in pages:
            out.insert_pdf(src, from_page=n - 1, to_page=n - 1)
        return out.tobytes(garbage=3, deflate=True)


def _sheet_folder(a_dir: Path) -> Path:
    return next((a_dir / n for n in paths.PEDAGOGY if (a_dir / n).is_dir()), a_dir / paths.PEDAGOGY[1])


def _pages(path: Path) -> int:
    try:
        with pymupdf.open(path) as d:
            return d.page_count
    except Exception:
        return 0


def view(a_dir: Path) -> dict:
    sheets = []
    for p in sorted(_sheet_folder(a_dir).glob("Exercise sheet *.pdf")) if _sheet_folder(a_dir).is_dir() else []:
        m = _SHEET.match(p.name)
        if m:
            sheets.append({"file": p.name, "sheet": int(m.group(1)), "topic": m.group(2)})
    sheets.sort(key=lambda s: (s["sheet"], s["file"]))
    sol = a_dir / grading.SOLUTION
    solution = None
    if sol.is_file():
        st = sol.stat()
        solution = {"file": sol.name, "size": st.st_size, "at": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                    "pages": _pages(sol)}
    earlier = a_dir / paths.EARLIER_MATERIAL
    return {"sheets": sheets, "solution": solution,
            "earlier": sum(1 for p in earlier.rglob("*") if p.is_file()) if earlier.is_dir() else 0}


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _decode(body: dict) -> bytes:
    name, data = body.get("fileName"), body.get("data")
    if not isinstance(name, str) or not name.strip():
        raise Refused(NOT_PDF)
    low = name.strip().lower()
    if low.endswith((".md", ".txt")):
        raise Refused(TEXT_FILE)
    if not low.endswith(".pdf"):
        raise Refused(NOT_PDF)
    if not isinstance(data, str) or not data:
        raise Refused("הקובץ ריק")
    if len(data) > MAX_MATERIAL_BYTES * 4 // 3 + 8:
        raise Refused(f"הקובץ גדול מדי (עד {MAX_MATERIAL_BYTES // 1_000_000} MB)")
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        raise Refused("תוכן הקובץ לא תקין") from None
    if not raw:
        raise Refused("הקובץ ריק")
    if len(raw) > MAX_MATERIAL_BYTES:
        raise Refused(f"הקובץ גדול מדי (עד {MAX_MATERIAL_BYTES // 1_000_000} MB)")
    if not raw.startswith(b"%PDF-"):
        raise Refused(NOT_PDF)
    return raw


def _page_count(raw: bytes) -> int:
    try:
        with pymupdf.open(stream=raw, filetype="pdf") as d:
            n = d.page_count
    except Exception:
        raise Refused("אי אפשר לפתוח את ה-PDF") from None
    if n < 1:
        raise Refused("ב-PDF אין עמודים")
    return n


def _archive(a_dir: Path, files: list[Path]) -> None:
    """Moves each file to Earlier material/<date time>/ (" (2)", " (3)" when that second is taken)."""
    files = [f for f in files if f.is_file()]
    if not files:
        return
    root = a_dir / paths.EARLIER_MATERIAL
    stamp = datetime.now().strftime("%Y-%m-%d %H-%M-%S")
    n, free = 1, stamp
    while (root / free).exists():
        n += 1
        free = f"{stamp} ({n})"
    for f in files:
        write_atomic(root / free / f.name, f.read_bytes())
        f.unlink()


def _sheet_target(body: dict) -> str:
    sheet, topic = body.get("sheet"), body.get("topic")
    if not _is_int(sheet) or not 0 <= sheet <= MAX_SHEET:
        raise Refused(f"מספר הדף צריך להיות בין 0 ל-{MAX_SHEET}")
    if not isinstance(topic, str) or not 1 <= len(topic.strip()) <= MAX_TOPIC:
        raise Refused(f"נושא הדף צריך להיות בין 1 ל-{MAX_TOPIC} תווים")
    topic = topic.strip()
    if _BAD_TOPIC.search(topic):
        raise Refused('נושא הדף לא יכול להכיל / \\ : * ? " < > | או תווי בקרה')
    return f"Exercise sheet {sheet} - {topic}.pdf"


def _chosen_pages(body: dict, count: int) -> list[int]:
    pages = body.get("pages")
    if pages is None:
        return []
    if not isinstance(pages, list) or len(pages) > MAX_PAGES or not all(_is_int(p) for p in pages):
        raise Refused(f"רשימת העמודים צריכה להיות עד {MAX_PAGES} מספרים שלמים")
    for p in pages:
        if not 1 <= p <= count:
            raise Refused(f"עמוד {p} לא קיים בקובץ ({count} עמודים)")
    if len(set(pages)) != len(pages):
        raise Refused("עמוד מופיע יותר מפעם אחת")
    return sorted(pages)


def save(a_dir: Path, body: dict, grading_now: bool) -> dict:
    kind = body.get("kind")
    if kind not in ("sheet", "solution"):
        raise Refused("סוג הקובץ צריך להיות דף תרגילים או פתרון רשמי")
    if kind == "solution" and grading_now:
        raise Refused(RUNNING, CONFLICT)
    raw = _decode(body)
    count = _page_count(raw)
    if kind == "sheet":
        name = _sheet_target(body)
        folder = _sheet_folder(a_dir)
        number = int(_SHEET.match(name).group(1))
        old = [p for p in (sorted(folder.glob("Exercise sheet *.pdf")) if folder.is_dir() else [])
               if (m := _SHEET.match(p.name)) and int(m.group(1)) == number]
        target, content = folder / name, raw
    else:
        pages = _chosen_pages(body, count)
        content = cut_pages(raw, pages) if pages else raw
        target = a_dir / grading.SOLUTION
        old = [target]
    _archive(a_dir, old)
    write_atomic(target, content)
    return view(a_dir)
