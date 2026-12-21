"""The upload driver of the script a person pastes into Moodle's console (moodle/console_upload.js; Ori, 2026-12-21).

Claude never opens Moodle. `moodle.send.run_batch` hands each ZIP of the batch to a driver; this one hands it to the
script running in the person's own Moodle tab, and waits for what the script says Moodle answered:

    the script asks  GET  <home>/next    -> the next ZIP (name, size, sha256, how many files), "wait" or "done"
                     GET  <home>/zip     -> the bytes of that ZIP, and only that one
                     POST <home>/result  -> what Moodle answered for it (status and the numbers in its message)

Every call carries the run's token (made here, written into the script). A ZIP is given out once: if the script
took it and never answered, Moodle may have imported it, so the answer is "imported, numbers unknown" and the run
stops as a mismatch for a person to check. If nobody pasted, or the tab went away before taking a ZIP, nothing went
up and the run stops as an error that may be resumed. Numbers only come back; no name is kept or logged.
"""

import hmac
import secrets
import threading
import time
from collections.abc import Callable
from itertools import combinations
from pathlib import Path

from moodle.send import UploadResult

PASTE_WAIT_S = 10 * 60  # how long to wait for the script's first question (the person has not pasted yet)
GONE_S = 90             # a script that asked before and has been silent this long: the tab is closed
ZIP_WAIT_S = 20 * 60    # how long one ZIP may take in the browser (fetch it, send it, Moodle imports)

CANCELLED = "ההעלאה בוטלה לפני שהקובץ נשלח. שום דבר לא עלה."
NOBODY = ("הסקריפט לא הודבק תוך 10 דקות, אז הפסקתי לחכות. שום דבר לא עלה. לוחצים \"המשך\", "
          "ומדביקים את הסקריפט ב-console של עמוד ההגשות (F12 ← Console ← Ctrl+V ← Enter).")
TAB_GONE = "הלשונית של מודל נסגרה או שהסקריפט נעצר לפני שלקח את הקובץ הבא. הקובץ הזה לא עלה. לוחצים \"המשך\" ומדביקים שוב."
NO_ANSWER = "הסקריפט לקח את הקובץ ולא דיווח מה מודל ענה. ייתכן שמודל ייבא אותו."
NO_MESSAGE = "לא נמצאה הודעת תוצאה ממודל אחרי הייבוא."
UNKNOWN = "הטופס נשלח למודל, אבל התשובה לא נקראה. ייתכן שמודל ייבא."


def read_numbers(numbers: list, expected: int) -> tuple[int | None, bool]:
    """What Moodle's message says against the files in the ZIP: (the count it shows, whether it is the expected one).
    Moodle's wording is not ours to rely on (Hebrew, and BGU's own page), so the rule is by numbers alone: the
    message holds the expected count, or two of its numbers add up to it (files added + files updated)."""
    found = [n for n in numbers if isinstance(n, int) and not isinstance(n, bool) and 0 <= n < 1_000_000][:50]
    if expected in found or any(a + b == expected for a, b in combinations(found, 2)):
        return expected, True
    return (max(found) if found else None), False


class ScriptDriver:
    """A `moodle.send.MoodleDriver` whose hands are the script in the person's Moodle tab."""

    def __init__(self, total: int = 0, done: int = 0, should_stop: Callable[[], bool] = lambda: False):
        self.token = secrets.token_urlsafe(24)
        self.total, self.index = total, done
        self.should_stop = should_stop
        self._cond = threading.Condition()
        self._want: dict | None = None  # the ZIP waiting for the script, or with it
        self._taken_at = 0.0
        self._result: dict | None = None
        self._seen = 0.0  # when the script last asked
        self._end: dict | None = None
        self.fields: list[str] = []  # the form's field names, as a dry run saw them (no values)

    # ---------- the run's side ----------
    def upload_zip(self, info: dict, zip_path: Path, expected: int, dry_run: bool,
                   sha256: str | None = None) -> UploadResult:
        zip_path = Path(zip_path)
        with self._cond:
            self.index += 1
            self._want = {"name": zip_path.name, "path": zip_path, "size": zip_path.stat().st_size,
                          "sha256": sha256, "expected": expected, "dry_run": bool(dry_run)}
            self._taken_at, self._result = 0.0, None
            started = time.time()
            try:
                while self._result is None:
                    self._cond.wait(0.5)
                    now = time.time()
                    if self._taken_at:
                        if now - self._taken_at > ZIP_WAIT_S:
                            return UploadResult("imported", message=NO_ANSWER)
                        continue
                    if self.should_stop():
                        return UploadResult("error", message=CANCELLED)
                    if not self._seen and now - started > PASTE_WAIT_S:
                        return UploadResult("error", message=NOBODY)
                    if self._seen and now - max(self._seen, started) > GONE_S:
                        return UploadResult("error", message=TAB_GONE)
                return self._read(self._result, expected)
            finally:
                self._want = None

    def _read(self, data: dict, expected: int) -> UploadResult:
        status, message = data.get("status"), str(data.get("message") or "")[:400]
        if status == "dry_run_ok":
            self.fields = [str(f)[:60] for f in (data.get("fields") or [])][:40]
            return UploadResult("dry_run_ok", rows=expected)
        if status == "needs_login":
            return UploadResult("needs_login", message=message)
        if status == "imported":
            numbers = data.get("numbers") if isinstance(data.get("numbers"), list) else []
            shown, ok = read_numbers(numbers, expected)
            if ok:
                return UploadResult("imported", rows=expected, imported=expected, skipped=0)
            said = ", ".join(str(n) for n in numbers[:10] if isinstance(n, int))
            return UploadResult("imported", rows=shown, imported=shown,
                                message=f"המספרים בהודעה של מודל: {said}." if said else NO_MESSAGE)
        if status == "unknown":
            return UploadResult("imported", message=message or UNKNOWN)
        return UploadResult("error", message=message or "הסקריפט נעצר בלי הסבר. שום דבר לא עלה.")

    def finish(self, ok: bool, message: str) -> None:
        """The run ended: the script's next question gets this, and its bar turns green or red."""
        with self._cond:
            self._end = {"ok": bool(ok), "message": message}

    @property
    def connected(self) -> bool:
        return bool(self._seen)

    # ---------- the script's side ----------
    def allows(self, token: str) -> bool:
        return isinstance(token, str) and hmac.compare_digest(token.encode(), self.token.encode())

    def next(self) -> dict:
        with self._cond:
            self._seen = time.time()
            if self._end is not None:
                return {"state": "done", **self._end}
            want = self._want
            if want is None or self._taken_at:
                return {"state": "wait"}
            self._taken_at = time.time()
            self._cond.notify_all()
            return {"state": "zip", "name": want["name"], "size": want["size"], "sha256": want["sha256"],
                    "expected": want["expected"], "dry_run": want["dry_run"], "index": self.index, "total": self.total}

    def zip_path(self, name: str) -> Path | None:
        """The ZIP the script holds now, by its name; any other name gets nothing."""
        with self._cond:
            want = self._want
            return want["path"] if want and self._taken_at and name == want["name"] else None

    def result(self, data: dict) -> bool:
        with self._cond:
            want = self._want
            if not want or not self._taken_at or self._result is not None or data.get("name") != want["name"]:
                return False
            self._seen = time.time()
            self._result = data
            self._cond.notify_all()
            return True
