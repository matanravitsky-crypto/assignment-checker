"""המערכת מתעדכנת לבד מ-GitHub בזמן שהיא רצה, כך שכל מחשב בצוות עובד על הגרסה האחרונה של main בלי שאף אחד
יעשה כלום (מתן, 2026-11-03).

start.bat מתעדכן (git pull --ff-only, claude update, pip install) רק כשהוא עולה, ו-autostart.vbs מעלה אותו רק כשהמערכת
למטה. לכן מערכת שנשארה דלוקה רצה על קוד ישן ימים שלמים. התהליכון הזה שואל את GitHub כל UPDATE_CHECK_MINUTES דקות
(.env, ברירת מחדל 60). כש-main זז קדימה הוא עובר אליו, כשכל אלה נכונים:
- התיקייה על main, בלי שינויים בקבצים של הריפו (מי שמפתח כאן מתעדכן בעצמו), ו-main רק התקדם;
- שום דבר לא רץ: משיכה, בדיקה, העלאה, בדיקת העתקות, בדיקת כרום, התחברות או התקנה של Claude Code, ואין משיכת לילה
  שמתקרבת (scheduler.in_night_window). כפתור שנלחץ בדיוק עכשיו מחכה: העצירה מחזיקה את אותה נעילה של הכפתורים;
- השרת רץ תחת keeper.py, על 8765: רק כך מישהו מעלה אותו שוב.

כל מה שלוקח זמן נעשה לפני העצירה, כשהאתר עובד (prepare): claude update, וחזרה של הגרסה החדשה מתיקייה זמנית, שבודקת שהיא
עולה וקוראת בה את התיקייה המשותפת מראש. גרסה שלא עולה לא נלקחת, והמערכת נשארת על הקודמת. אחר כך הקבצים מתקדמים
(advance), השרת נעצר ו-keeper מעלה אותו מיד: כמה שניות, במקום כשתי דקות של "אין חיבור" בכל עדכון (מתן, 2026-12-31).
האתר רואה גרסה חדשה ב-/api/changes וטוען את עצמו מחדש. `AUTO_UPDATE=off` ב-.env מכבה את כל זה.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import zipfile
from datetime import datetime
from pathlib import Path

from grading import claude_cli
from moodle import claude_code, paths

REPO = Path(__file__).resolve().parents[1]
BRANCH = "main"
WATCHED_PORT = 8765  # autostart.vbs בודק רק את הפורט הזה, ו-keeper.py מחזיק רק את השרת שעליו
FIRST_CHECK_S = 10 * 60  # לא מיד אחרי עלייה: מערכת שהרגע התעדכנה נרגעת קודם
BUSY_RETRY_S = 5 * 60  # משהו רץ: בודקים שוב בקרוב
GIT_TIMEOUT_S = 60
REHEARSE_S = 10 * 60  # קריאה מלאה של התיקייה: דקה או שתיים (2026-12-31). מעבר לזה עוברים גם בלי שהיא נגמרה
STATE_FILE = "Self update.json"  # בתיקיית העבודה המקומית: גרסה שלא עלתה בחזרה, ולא מנסים אותה שוב
NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW: שום חלון לא קופץ
QUIETLY = NO_WINDOW | (0x00004000 if os.name == "nt" else 0)  # BELOW_NORMAL: ההכנה לא מאטה את מי שעובד באתר עכשיו

_version: str | None = None


def enabled() -> bool:
    return os.environ.get("AUTO_UPDATE", "on").strip().lower() not in ("off", "0", "no")


def check_s() -> float:
    try:
        return max(5, int(os.environ.get("UPDATE_CHECK_MINUTES", "60"))) * 60
    except ValueError:
        return 60 * 60


def git(*args: str, run=subprocess.run) -> str | None:
    """פלט של פקודת git בתיקיית הריפו, או None כשהיא נכשלה (אין git, אין רשת, קוד יציאה שאינו 0)."""
    try:
        p = run(["git", "-C", str(REPO), *args], capture_output=True, text=True, timeout=GIT_TIMEOUT_S,
                stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    return (p.stdout or "").strip() if p.returncode == 0 else None


def version(git=git) -> str:
    """הגרסה שהשרת הזה רץ עליה (commit קצר), כפי שהייתה כשעלה. "" בלי git. האתר נטען מחדש כשהיא משתנה."""
    global _version
    if _version is None:
        _version = git("rev-parse", "--short", "HEAD") or ""
    return _version


def waiting_update(git=git, running: str | None = None) -> str | None:
    """ה-commit של main ב-GitHub, כשהוא לפני התיקייה הזו ואפשר פשוט להתקדם אליו. None בכל מקרה אחר: ענף אחר,
    שינויים מקומיים, בלי git או בלי רשת, היסטוריה שהתפצלה, או שאין שום חדש."""
    if git("rev-parse", "--abbrev-ref", "HEAD") != BRANCH:
        return None
    if git("status", "--porcelain", "--untracked-files=no") != "":  # None (git נכשל) עוצר כאן גם הוא
        return None
    if git("fetch", "-q", "origin", BRANCH) is None:
        return None
    target = git("rev-parse", f"origin/{BRANCH}")
    if not target:
        return None
    if target == git("rev-parse", "HEAD"):
        # The files are already there, but this server may still run older code: someone ran `git pull` by hand
        # while it ran (2026-11-10: 70 minutes on 7ba9c79 with the checkout on 44ab7cb). Restart then too.
        running = version() if running is None else running
        if not running or target.startswith(running):
            return None
        return target
    if git("merge-base", "--is-ancestor", "HEAD", target) is None:  # לא רק התקדמות: git pull --ff-only ייכשל
        return None
    return target


def claude_update_s() -> float:
    try:
        return max(1, int(os.environ.get("CLAUDE_UPDATE_WAIT_S", "120")))
    except ValueError:
        return 120


def update_claude(run=claude_cli.run_bounded) -> None:
    """claude update, כמו ב-start.bat: גרסה ישנה לא מריצה את המודלים החדשים. נתקע לפעמים (2026-11-03), ולכן מוגבל בזמן."""
    exe = claude_code.find_claude()
    if not exe:
        return
    try:
        run([exe, "update"], capture_output=True, timeout=claude_update_s(), creationflags=QUIETLY)
    except (OSError, subprocess.SubprocessError):
        pass


def rehearse(target: str, git=git, run=claude_cli.run_bounded) -> bool:
    """מריץ את הגרסה target מתיקייה זמנית (`python -m dashboard rehearse`), בלי לגעת בקבצים שהשרת רץ מהם. False רק כשהיא
    לא עולה. כשאי אפשר לדעת (צריך להתקין ספרייה חדשה, אין מקום בדיסק, הקריאה ארוכה) עוברים אליה כמו שעברו תמיד."""
    if git("diff", "--quiet", "HEAD", target, "--", "requirements.txt") is None:
        return True
    try:
        with tempfile.TemporaryDirectory(prefix="bodek-hacham-", ignore_cleanup_errors=True) as tmp:
            packed, code = Path(tmp) / "code.zip", Path(tmp) / "code"
            if git("archive", "--format=zip", "-o", str(packed), target, ".", ":(exclude)tests", ":(exclude)docs") is None:
                return True
            with zipfile.ZipFile(packed) as z:
                z.extractall(code)
            done = run([sys.executable, "-m", "dashboard", "rehearse"], capture_output=True, timeout=REHEARSE_S,
                       cwd=code, creationflags=QUIETLY)
            return done.returncode == 0
    except (OSError, zipfile.BadZipFile, subprocess.SubprocessError):
        return True


def prepare(target: str) -> bool:
    """כל מה שלוקח זמן, כשהשרת עוד עובד. False: הגרסה הזו לא עולה, ונשארים על מה שיש."""
    update_claude()
    return rehearse(target)


def advance(target: str, git=git) -> bool:
    """הקבצים עוברים ל-target, בדיוק ה-commit שנבדק. נכשל (קובץ נערך או נעול): השרת ממשיך לעבוד על הקודמת."""
    return git("merge", "--ff-only", "-q", target) is not None


def _state_path() -> Path:
    return paths.work_dir() / STATE_FILE


def tried(target: str) -> bool:
    try:
        return json.loads(_state_path().read_text(encoding="utf-8")).get("to") == target
    except (OSError, ValueError, AttributeError):
        return False


def remember_try(target: str) -> None:
    try:
        _state_path().parent.mkdir(parents=True, exist_ok=True)
        _state_path().write_text(json.dumps({"to": target, "from": version(),
                                             "at": datetime.now().isoformat(timespec="seconds")}), encoding="utf-8")
    except OSError:
        pass  # בלי הזיכרון: לכל היותר ניסיון נוסף אחרי שעה


def tick(busy, kept: bool, *, waiting=waiting_update, tried=tried, prepare=prepare) -> tuple[str | None, float]:
    """בדיקה אחת. (commit שמוכן לעבור אליו, או None כשנשארים; כמה שניות עד הבדיקה הבאה). `busy()`: מה רץ עכשיו."""
    target = waiting() if kept else None
    if not target or tried(target):
        return None, check_s()
    if busy():
        return None, BUSY_RETRY_S
    if not prepare(target):
        remember_try(target)
        _say(f"הגרסה החדשה ב-GitHub ({target[:7]}) לא עולה במחשב הזה. נשארים על {version()} עד שיש אחרת.")
        return None, check_s()
    return target, 0


def start(port: int, stop_server, lock: threading.Lock, busy, kept: bool = False) -> threading.Thread | None:
    """תהליכון ברקע של השרת. `stop_server` עוצר את השרת כדי שיעלה שוב. `lock` הוא הנעילה של הכפתורים: מחזיקים אותה
    מהבדיקה האחרונה ועד העצירה, כדי שמשיכה לא תתחיל באמצע. `busy()` מחזיר מה רץ (ריק = כלום). `kept`: keeper יעלה אותו."""
    if not enabled() or port != WATCHED_PORT:
        return None
    version()  # הגרסה שהשרת עלה איתה, לפני ש-git pull ידני ישנה את התיקייה

    def loop() -> None:
        wait, sleeper = min(FIRST_CHECK_S, check_s()), threading.Event()
        while not sleeper.wait(wait):
            wait = check_s()
            stopped = held = False
            try:
                if lock.locked():  # כפתור באמצע: מנסים שוב בקרוב
                    wait = BUSY_RETRY_S
                    continue
                target, wait = tick(busy, kept)
                if not target:
                    continue
                wait = BUSY_RETRY_S
                held = lock.acquire(blocking=False)
                if not held or busy():  # מישהו התחיל לעבוד בזמן ההכנה
                    continue
                if not advance(target):
                    wait = check_s()
                    continue
                _say(f"יש גרסה חדשה ב-GitHub ({target[:7]}). השרת עולה מחדש איתה, תוך כמה שניות.")
                stop_server()
                stopped = True
                return
            except Exception:  # noqa: BLE001 - עדכון שנכשל לא מפיל את השרת
                wait = check_s()
            finally:
                if held and not stopped:  # אחרי עצירה הנעילה נשארת תפוסה עד שהתהליך נגמר: שום כפתור לא מתחיל
                    lock.release()

    t = threading.Thread(target=loop, name="self-update", daemon=True)
    t.start()
    return t


def _say(text: str) -> None:
    try:
        print(f"\n{text}", flush=True)  # ל-%TEMP%\\bodek-hacham.log
    except (OSError, ValueError):
        pass
