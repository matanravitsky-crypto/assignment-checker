"""מצייר עמודים של הגשה לבדיקה הידנית בתהליך נפרד מהשרת.

pymupdf לא משחרר את ה-GIL בזמן שהוא בונה PDF וצייר עמוד, ולכן ציור בתוך השרת עצר את כל הבקשות האחרות: עד 5-10
שניות גם לבקשה שלא מציירת כלום (2026-12-16, אורי: "הבדיקה הידנית איטית"). כאן הציור רץ בתהליכים משלו
(ProcessPoolExecutor ב-actions), והשרת רק מחכה לתוצאה או ממשיך הלאה.

build(page_dir, files, dpi, pages) כותב לתיקיית המטמון של ההגשה את meta.json (גודל כל עמוד) ואת העמודים
שהתבקשו כ-N.jpg, כל קובץ דרך .tmp והחלפה, ומחזיר {"sizes": [...]}. pages=None: כל העמודים.
"""
from __future__ import annotations

import json
import os
from collections import OrderedDict
from pathlib import Path

_docs: OrderedDict = OrderedDict()   # ה-PDF האחרונים שנבנו בתהליך הזה, כדי שעמוד שני של אותה עבודה לא יבנה הכול שוב


def _write(path: Path, data: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
    except OSError:
        pass   # דיסק מלא או תיקייה שלא נכתבת: העמוד פשוט מצויר שוב בפעם הבאה


def _pdf(page_dir: str, files: list[str]) -> bytes:
    if page_dir not in _docs:
        from grading import grade as grading   # כבד: רק בתהליך הציור, פעם אחת
        _docs[page_dir] = grading.submission_pdf([Path(f) for f in files])[0]
        while len(_docs) > 4:
            _docs.popitem(last=False)
    _docs.move_to_end(page_dir)
    return _docs[page_dir]


def build(page_dir: str, files: list[str], dpi: int, pages: list[int] | None) -> dict:
    import pymupdf
    folder = Path(page_dir)
    data = _pdf(page_dir, files)
    if not data:
        _write(folder / "meta.json", json.dumps({"sizes": []}).encode("utf-8"))
        return {"sizes": []}
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        sizes = [[round(p.rect.width, 1), round(p.rect.height, 1)] for p in doc]
        if not (folder / "meta.json").is_file():
            _write(folder / "meta.json", json.dumps({"sizes": sizes}).encode("utf-8"))
        for n in (range(1, doc.page_count + 1) if pages is None else pages):
            if 1 <= n <= doc.page_count and not (folder / f"{n}.jpg").is_file():
                _write(folder / f"{n}.jpg", doc[n - 1].get_pixmap(dpi=dpi).tobytes("jpeg", jpg_quality=80))
    return {"sizes": sizes}
