"""מחזיק את השרת: מפעיל אותו, וכשהוא יוצא כדי לקחת עדכון (RESTART) מפעיל אותו שוב מיד.

עד 2026-12-31 שרת שהתעדכן נעצר, ו-autostart.vbs העלה אותו רק בבדיקה הבאה שלו, אחרי משיכה מ-GitHub, עדכון של Claude Code
ו-pip: כשתי דקות שבהן האתר אמר "אין חיבור למערכת", כמה פעמים ביום (מתן). עכשיו כל זה נעשה לפני העצירה, בזמן שהשרת עובד
(updater.prepare), וכאן נשאר רק להפעיל אותו מחדש: כמה שניות.

`python -m dashboard serve` על הפורט הרגיל הוא התהליך הזה, והשרת עצמו רץ כילד שלו. הוא לא טוען את השרת, ולכן הוא קטן,
וקוד חדש של השרת נטען במלואו בכל הפעלה. כל יציאה אחרת (שרת שנפל, Ctrl+C) יוצאת גם מכאן, ו-autostart.vbs (ב-Mac: ה-LaunchAgent)
מעלה את start.bat כמו תמיד.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RESTART = 75       # קוד היציאה של "להפעיל אותי שוב, עם הקוד החדש"
MARK = "BODEK_HACHAM_KEPT"  # בסביבה של הילד: מישהו יעלה אותו שוב
LEAVE_S = 10       # שרת שמבקש הפעלה מחדש ותהליכון שלו לא נגמר: יוצא בכל זאת
PIP_TIMEOUT_S = 10 * 60


def kept() -> bool:
    """האם השרת הזה רץ תחת keeper. נקרא פעם אחת: מה שהשרת יפעיל לא יורש את הסימן."""
    return os.environ.pop(MARK, None) == "1"


def _requirements() -> bytes:
    try:
        return (REPO / "requirements.txt").read_bytes()
    except OSError:
        return b""


def _install() -> None:
    """גרסה שמוסיפה ספרייה: מתקינים כשהשרת למטה, כי Windows לא מחליף ספרייה שבשימוש. כישלון לא עוצר את ההפעלה."""
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", "requirements.txt"],
                       cwd=REPO, timeout=PIP_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError):
        pass


def run(args: list[str], env: dict[str, str], call=subprocess.call, install=_install) -> int:
    """מפעיל את השרת עד שהוא יוצא באמת, ומחזיר את קוד היציאה שלו. `env` היא הסביבה מלפני .env: השרת קורא את .env בעצמו
    בכל הפעלה, ומה ששונה בו בינתיים (השם בצוות) לא נדרס במה שהיה כשהמחשב נדלק."""
    env = {**env, MARK: "1"}
    while True:
        had = _requirements()
        try:
            code = call([sys.executable, "-m", "dashboard", "serve", *args], cwd=REPO, env=env)
        except KeyboardInterrupt:
            return 0
        if code != RESTART:
            return code
        if _requirements() != had:
            install()
        if "--no-open" not in args:
            args = [*args, "--no-open"]  # הדפדפן כבר פתוח


def leave_soon() -> None:
    """השרת בדרך החוצה עם RESTART: תהליכון שלא נגמר לא משאיר את האתר למטה."""
    t = threading.Timer(LEAVE_S, os._exit, (RESTART,))
    t.daemon = True
    t.start()
