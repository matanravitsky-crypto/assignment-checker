"""מ-HTML ל-PDF עם Chrome (או Edge) שכבר מותקנים במחשב, בלי להתקין כלום: `--headless --print-to-pdf`.

Chrome רץ עם תיקיית פרופיל זמנית משלו, כדי שלא יתחבר ל-Chrome הפתוח של המשתמש (שנכנס למודל) ולא יסגור אותו.
תוכן העניינים דורש שתי הדפסות: הראשונה למצוא באיזה עמוד כל כותרת (`find_pages`, מהסימונים הבלתי נראים של
`render.py`, בעזרת pypdf), והשנייה עם המספרים. בלי pypdf התוכן נשאר בלי מספרי עמודים והדוח עדיין נבנה.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from io import BytesIO
from pathlib import Path

from . import render as _render

TIMEOUT_S = 180
_BROWSERS = (
    r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
    r"%LocalAppData%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
)


class NoBrowser(Exception):
    """לא נמצא Chrome או Edge במחשב הזה."""


class PdfFailed(Exception):
    """Chrome לא הצליח להפיק את ה-PDF."""


def find_browser() -> str:
    """Chrome או Edge. REPORT_BROWSER ב-.env קובע ידנית."""
    forced = os.environ.get("REPORT_BROWSER")
    if forced and Path(forced).is_file():
        return forced
    for p in _BROWSERS:
        p = os.path.expandvars(p)
        if Path(p).is_file():
            return p
    found = next((shutil.which(n) for n in ("chrome", "google-chrome", "msedge", "chromium") if shutil.which(n)), None)
    if found:
        return found
    raise NoBrowser("לא נמצא Chrome או Edge במחשב הזה. הדוח נבנה בעזרתם")


def html_to_pdf(html: str, run=subprocess.run) -> bytes:
    """מדפיס HTML ל-PDF ומחזיר את הבתים."""
    exe = find_browser()
    with tempfile.TemporaryDirectory(prefix="bodek-report-") as tmp:
        src, out, profile = Path(tmp) / "report.html", Path(tmp) / "report.pdf", Path(tmp) / "profile"
        src.write_text(html, encoding="utf-8")
        cmd = [exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", f"--user-data-dir={profile}",
               "--no-pdf-header-footer", "--virtual-time-budget=20000", f"--print-to-pdf={out}", src.as_uri()]
        flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        try:
            run(cmd, capture_output=True, timeout=TIMEOUT_S, **flags)
        except subprocess.TimeoutExpired as e:
            raise PdfFailed("הפקת ה-PDF לקחה יותר מדי זמן") from e
        if not out.is_file() or out.stat().st_size < 1000:
            raise PdfFailed("הדפדפן לא הפיק את ה-PDF")
        return out.read_bytes()


def find_pages(pdf: bytes) -> dict[str, int]:
    """באיזה עמוד כל סימון (`@@Q1@@`) ב-PDF. ריק כש-pypdf לא מותקן."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return {}
    found: dict[str, int] = {}
    for i, page in enumerate(PdfReader(BytesIO(pdf)).pages, 1):
        for m in re.finditer(r"@@(\w+)@@", page.extract_text() or ""):
            found.setdefault(m.group(1), i)
    return found


def build_pdf(model: dict, to_pdf=None) -> bytes:
    """ה-PDF של הדוח, עם מספרי עמודים בתוכן העניינים (הדפסה שנייה אם צריך)."""
    to_pdf = to_pdf or html_to_pdf  # נבחר בזמן הקריאה, כדי שבדיקות יחליפו את ההדפסה
    pdf = to_pdf(_render.render(model))
    if not model["options"].get("toc") or not model["options"].get("detail", True):
        return pdf
    pages = find_pages(pdf)
    for _ in range(2):  # המספרים לא משנים את אורך התוכן, אבל נוודא פעם אחת שהעמודים לא זזו
        if not pages:
            break
        pdf = to_pdf(_render.render(model, pages))
        again = find_pages(pdf)
        if again == pages:
            break
        pages = again
    return pdf
