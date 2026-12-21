"""The pull script a person pastes into their own browser's console (Ori, 2026-12-18).

Claude never opens Moodle, and downloading a big assignment by hand is a page of the grading table at a time. So the
person does what another lecturer does: opens the grading page, presses F12, pastes a script into the Console and
presses Enter. The script is the one the site's pull used (moodle/download_parts.js: parts of ~40 students, each
checked, then the list "<name>-<id>.json"), with moodle/console_watch.js around it to tell the person what is going on.
It runs with the person's own Moodle session and saves to their Downloads; `python -m moodle ingest <id>` takes the
list from there, exactly as it took the site's.

    python -m moodle script <id> [--all] [--limit N]
"""

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from . import anonymize, claude_driver, ingest, paths

WATCH = Path(__file__).with_name("console_watch.js")
UPLOAD = Path(__file__).with_name("console_upload.js")
SINCE_MARGIN_S = 60 * 60  # a submission that came in while the last pull ran (the same hour as dashboard/actions._since)
FILE_NAME = "Moodle pull script {id}.txt"  # in Downloads; not a name `ingest` takes (it takes "...-<id>.zip" / ".json")


def grading_url(assignment_id: str) -> str:
    """The page the script runs in: the assignment's grading table."""
    return claude_driver.GRADING_URL.format(id=assignment_id)


def since_ms(assignment_id: str) -> int:
    """From when to ask Moodle only for what changed (milliseconds since 1970): the last complete pull in
    "Pull log.csv", less an hour. 0 (everyone) for an assignment with no folder, no complete pull or no key yet."""
    target = paths.find_assignment(assignment_id)
    if target is None:
        return 0
    pulled = ingest.pulls(target, complete_only=True)
    if not pulled or not anonymize.existing_rows(target):
        return 0
    try:
        last = datetime.fromisoformat(pulled[-1])
    except ValueError:
        return 0
    return max(0, int((last.timestamp() - SINCE_MARGIN_S) * 1000))


def build(assignment_id: str, since: int = 0, limit: int = 0) -> str:
    """The text to paste: the parts script of this assignment inside the watcher. One expression, no comments."""
    if not str(assignment_id).isdigit():
        raise ValueError(f"A Moodle assignment id is digits only, not {assignment_id!r}")
    parts, _sha = claude_driver.parts_script(str(assignment_id), since, limit)
    lines = WATCH.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    watch = "\n".join(line for line in lines if not line.lstrip().startswith("//")).strip()
    return watch.replace("__PARTS_SCRIPT__", parts.rstrip().rstrip(";")) + "\n"


def build_upload(assignment_id: str, origins: list[str], token: str) -> str:
    """The text a person pastes to return a prepared batch (moodle/console_upload.js): it asks the system on this
    computer for each ZIP, with the run's `token`, through the site's tab that opened Moodle (one of `origins`: Moodle's
    page may not connect to this computer itself), and puts it into Moodle's form with the person's own
    session. It holds no file and no student; without a waiting upload on this computer it does nothing."""
    if not str(assignment_id).isdigit():
        raise ValueError(f"A Moodle assignment id is digits only, not {assignment_id!r}")
    origins = list(origins) if isinstance(origins, (list, tuple)) else []
    if not origins or not all(isinstance(o, str) and re.fullmatch(r"https?://[A-Za-z0-9.-]+(:\d{2,5})?", o) for o in origins):
        raise ValueError(f"The site's addresses must be plain origins, not {origins!r}")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,}", token):
        raise ValueError("The run's token is letters, digits, - and _ only")
    lines = UPLOAD.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    text = "\n".join(line for line in lines if not line.lstrip().startswith("//")).strip()
    return text.replace("__ASSIGNMENT_ID__", str(assignment_id)).replace("__ORIGINS__", json.dumps(origins)).replace("__TOKEN__", token) + "\n"


def save(assignment_id: str, text: str, downloads: Path | None = None) -> Path:
    """The script as a text file in Downloads (it holds no student and no secret), for when the clipboard is lost."""
    path = (downloads or paths.downloads_dir()) / FILE_NAME.format(id=assignment_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def to_clipboard(text: str) -> bool:
    """Put the script on this computer's clipboard, so the person only presses Ctrl+V. False when it can't."""
    if os.name == "nt":
        command, data = ["clip"], text.encode("utf-16")  # clip reads UTF-16 with its mark; anything else garbles Hebrew
    elif sys.platform == "darwin":
        command, data = ["pbcopy"], text.encode("utf-8")
    else:
        return False
    if not shutil.which(command[0]):
        return False
    try:
        return subprocess.run(command, input=data, timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def steps(assignment_id: str, since: int, limit: int, path: Path, copied: bool) -> str:
    """What the person does now, in Hebrew, as the command prints it."""
    url = grading_url(assignment_id)
    what = "את כל ההגשות" if not since else \
        "רק הגשות שהשתנו מאז " + datetime.fromtimestamp(since / 1000).strftime("%d/%m/%Y %H:%M")
    if limit:
        what += f", עד {limit} סטודנטים"
    lines = [
        f"סקריפט המשיכה של מטלה {assignment_id} מוכן: יוריד {what}.",
        "הסקריפט בלוח (Ctrl+V מדביק אותו)." if copied else "הסקריפט לא הועתק ללוח: פתחו את הקובץ, Ctrl+A ואז Ctrl+C.",
        f"הקובץ: {path}",
        "",
        "מה עושים עכשיו, ב-Chrome שמחובר למודל:",
        f"1. פותחים את עמוד ההגשות: {url}",
        '2. מוודאים שמסומן "הורדת הגשות המאורגנות לתיקיות לפי סטודנט" (ליד "פעולות").',
        "3. לוחצים F12 ובוחרים בלשונית Console.",
        '4. מדביקים (Ctrl+V) ולוחצים Enter. בפעם הראשונה Chrome מבקש להקליד allow pasting ואז Enter, ומדביקים שוב.',
        "5. אם Chrome שואל אם לאפשר לאתר להוריד כמה קבצים: מאשרים.",
        "6. פס כחול בראש העמוד מראה את ההתקדמות. לא סוגרים את הלשונית עד שהוא ירוק.",
        f"7. כשהפס ירוק: python -m moodle ingest {assignment_id}",
    ]
    return "\n".join(lines)
