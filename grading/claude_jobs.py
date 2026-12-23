"""ריצה אחת נעולה של Claude Code ב"תפקיד" (בניית מחוון, סבבי הערות, ייבוא), ועבודת רקע שהאתר מדווח עליה.

`run_role` היא אותה ריצה נעולה של claude_cli (`build_command`, `run_bounded`, `log_usage`), אבל לא של הגשה אחת:
הוראות התפקיד הן ה-system, והקבצים שהתפקיד צריך (קבצים או תיקיות) מועתקים לתיקייה זמנית חדשה מחוץ ל-OneDrive
(`rubric-...`) שנמחקת בסוף, גם כשהריצה נכשלה. התשובה היא JSON בסכמה שנתנו. כשל הוא `RoleFailed`, ו-`.limit` אומר
שנגמרה המכסה (לא בעיה בעבודה עצמה: ממשיכים אחרי האיפוס).

`Job` + `start` מריצים תפקיד כזה ברקע: השרת מחזיק את ה-Job והמסך קורא את `view()`.
"""
from __future__ import annotations

import shutil
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from grading import claude_cli
from grading.grade import is_limit
from moodle import claude_code

ROLE_TIMEOUT_S = 1200
ROLE_BUDGET_USD = 5.0

NOT_INSTALLED = "Claude Code לא מותקן במחשב הזה"
READ_FILES = "הקבצים בתיקייה, קרא את כולם עם Read:\n"
NO_FILES = "אין קבצים לקרוא. בצע את ההוראות והחזר רק את התוצאה המובנית."


class RoleFailed(Exception):
    """הריצה לא החזירה תשובה. הטקסט בעברית, `limit` = נגמרה המכסה של Claude."""

    def __init__(self, message: str, limit: bool = False):
        super().__init__(message)
        self.limit = limit


def _copy_inputs(inputs: list[Path], folder: Path) -> list[str]:
    """מעתיק כל קובץ בשמו וכל תיקייה בשמה; מחזיר את הקבצים, נתיב יחסי לכל אחד, מסודר."""
    names: set[str] = set()
    for item in inputs:
        item = Path(item)
        if item.name in names:
            raise ValueError(f"שני קבצים בשם {item.name}")
        names.add(item.name)
    for item in map(Path, inputs):
        if item.is_dir():
            shutil.copytree(item, folder / item.name)
        else:
            shutil.copy2(item, folder / item.name)
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*")
                  if p.is_file() and p.name != "system.txt")


def run_role(prompt: str, inputs: list[Path], schema: dict, *, model: str, effort: str | None = None,
             budget: float = ROLE_BUDGET_USD, timeout: float = ROLE_TIMEOUT_S, tools: str = "Read",
             purpose: str = "rubric", run=claude_cli.run_bounded) -> dict:
    """ריצה אחת של `claude -p` נעולה, והתשובה המובנית שלה (dict). `prompt` = ההוראות (system)."""
    claude = claude_code.find_claude()
    if claude is None:
        raise RoleFailed(NOT_INSTALLED)
    folder = Path(tempfile.mkdtemp(prefix="rubric-")).absolute()
    try:
        names = _copy_inputs(inputs, folder)
        system_file = folder / "system.txt"
        # אותם בייטים בכל מערכת (בלי CRLF)
        system_file.write_text(prompt, encoding="utf-8", newline="\n")
        message = READ_FILES + "\n".join(names) if tools != "" and names else NO_FILES
        cmd = claude_cli.build_command(claude, folder, system_file, schema, model, effort, tools=tools, budget=budget)
        try:
            proc = run(cmd, input=message, capture_output=True, text=True, encoding="utf-8",
                       timeout=timeout, cwd=folder)
        except Exception as e:
            raise RoleFailed(claude_code.failure_message(e, timeout)) from e
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    claude_cli.log_usage(proc.stdout, model, purpose)
    answer, problem = claude_code.read_run(proc)
    if answer is None:
        raise RoleFailed(problem, limit=is_limit(problem))
    return answer


@dataclass
class Job:
    """עבודת רקע אחת, כמו שהמסך רואה אותה. `fn` של `start` מעדכן אותה ב-`step`."""
    kind: str
    key: str
    phase: str = ""
    current: int = 0
    total: int = 0
    message: str = ""
    running: bool = False
    error: str = ""
    limit: bool = False
    result: dict | None = None
    started_at: float | None = None
    finished_at: float | None = None
    stop: threading.Event = field(default_factory=threading.Event, repr=False)

    def step(self, phase: str, current: int = 0, total: int = 0, message: str = "") -> None:
        self.phase, self.current, self.total, self.message = phase, current, total, message

    def view(self) -> dict:
        return {"kind": self.kind, "phase": self.phase, "current": self.current, "total": self.total,
                "message": self.message, "running": self.running, "error": self.error, "limit": self.limit,
                "result": self.result, "startedAt": self.started_at, "finishedAt": self.finished_at}


def start(job: Job, fn: Callable[[Job], dict | None]) -> threading.Thread:
    """מריץ את fn(job) ברקע. התוצאה ב-job.result; שגיאה ב-job.error (ו-job.limit כשנגמרה המכסה)."""
    job.running, job.error, job.limit, job.result = True, "", False, None
    job.started_at, job.finished_at = time.time(), None

    def work() -> None:
        try:
            job.result = fn(job)
        except RoleFailed as e:
            job.error, job.limit = str(e), e.limit
        except Exception as e:
            job.error = str(e) or type(e).__name__
        finally:
            job.finished_at = time.time()
            job.running = False

    thread = threading.Thread(target=work, name=f"job-{job.kind}", daemon=True)
    thread.start()
    return thread
