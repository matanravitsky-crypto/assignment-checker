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

The grades go the same way, after the files (`moodle.send_grades.GradesDriver`): the script fetches Moodle's fresh
grading worksheet and hands it to this computer (POST <home>/worksheet, into `inbox`, a folder of this run outside
the shared folder: the sheet has names), Python fills it by participant id, and the script puts the filled sheet
into Moodle's form, counts the grade lines of Moodle's confirmation page and confirms only when they are the
expected count; otherwise it leaves the page unconfirmed and nothing changes.
"""

import hmac
import secrets
import shutil
import tempfile
import threading
import time
from collections.abc import Callable
from itertools import combinations
from pathlib import Path

from moodle.send import UploadResult
from moodle.send_grades import WORKSHEET_NAME, GradesResult

PASTE_WAIT_S = 10 * 60  # how long to wait for the script's first question (the person has not pasted yet)
GONE_S = 90             # a script that asked before and has been silent this long: the tab is closed
ZIP_WAIT_S = 20 * 60    # how long one ZIP may take in the browser (fetch it, send it, Moodle imports)
VERIFY_WAIT_S = 3 * 60 * 60  # reading every student's files back from Moodle (several GB for 1,000 students)

CANCELLED = "ההעלאה בוטלה לפני שהקובץ נשלח. הקובץ הזה לא עלה."
NOBODY = ("הסקריפט לא הודבק תוך 10 דקות, אז הפסקתי לחכות. שום דבר לא עלה. לוחצים \"המשך\", "
          "ומדביקים את הסקריפט ב-console של עמוד ההגשות (F12 ← Console ← Ctrl+V ← Enter).")
TAB_GONE = "הלשונית של מודל נסגרה או שהסקריפט נעצר לפני שלקח את הקובץ הבא. הקובץ הזה לא עלה. לוחצים \"המשך\" ומדביקים שוב."
NOT_SENT = {"cancelled": CANCELLED, "nobody": NOBODY, "gone": TAB_GONE,
            "lost": "הסקריפט במודל לא לקח את הקובץ. שום דבר ממנו לא עלה. לוחצים \"המשך\" ומדביקים שוב."}
NO_ANSWER = "הסקריפט לקח את הקובץ ולא דיווח מה מודל ענה. ייתכן שמודל ייבא אותו."
NO_MESSAGE = "לא נמצאה הודעת תוצאה ממודל אחרי הייבוא."
UNKNOWN = "הטופס נשלח למודל, אבל התשובה לא נקראה. ייתכן שמודל ייבא."
GRADES_UNKNOWN = ("האישור נשלח למודל, אבל התשובה לא נקראה. ייתכן שהציונים כבר עודכנו. "
                  "העלאה חוזרת של אותם ציונים בטוחה: מודל משנה רק מה שהשתנה.")
NO_SHEET = "הסקריפט לא הביא את גיליון הציונים ממודל."
WORKSHEET_MAX_BYTES = 20_000_000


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
        self._taken_by = ""     # which pasted script has it (its own random id)
        self._fetched = False   # did it come for the file: until then nothing of it can be in Moodle
        self._result: dict | None = None
        self._seen = 0.0  # when the script last asked
        self._pace: tuple[float, int, float] | None = None  # (its first question, ZIPs done then, when the last one ended)
        self._pace_done = 0
        self._read_at: tuple[float, int, int] | None = None  # the check: (since when, files read, of how many)
        self._end: dict | None = None
        self.fields: list[str] = []  # the form's field names, as a dry run saw them (no values)
        self._inbox: Path | None = None
        self.left_out: dict[str, int] = {}  # ZIP name -> files of it Moodle did not list for import
        self.sheet_name = ""

    # ---------- the run's side ----------
    def _hand(self, want: dict) -> tuple[str, dict | None]:
        """Give the script one thing to do and wait for what it says: ("answer", data), or why there is none:
        "no_answer" (it took the job and went silent), "cancelled", "nobody" (never pasted), "gone" (the tab closed)."""
        with self._cond:
            self._want = want
            self._taken_at, self._taken_by, self._fetched, self._result = 0.0, "", False, None
            self._read_at = None
            started = time.time()
            try:
                while self._result is None:
                    self._cond.wait(0.5)
                    now = time.time()
                    if self._taken_at:
                        if now - self._taken_at > want.get("wait", ZIP_WAIT_S):
                            return "no_answer", None
                        if "path" in want and not self._fetched and now - self._taken_at > GONE_S:
                            return "lost", None
                        continue
                    if self.should_stop():
                        return "cancelled", None
                    if not self._seen and now - started > PASTE_WAIT_S:
                        return "nobody", None
                    if self._seen and now - max(self._seen, started) > GONE_S:
                        return "gone", None
                return "answer", self._result
            finally:
                self._want = None

    def upload_zip(self, info: dict, zip_path: Path, expected: int, dry_run: bool,
                   sha256: str | None = None) -> UploadResult:
        zip_path = Path(zip_path)
        self.index += 1
        how, data = self._hand({"kind": "zip", "name": zip_path.name, "path": zip_path, "size": zip_path.stat().st_size,
                                "sha256": sha256, "expected": expected, "dry_run": bool(dry_run)})
        if how == "no_answer":
            return UploadResult("imported", message=NO_ANSWER)
        if how != "answer":
            return UploadResult("error", message=NOT_SENT[how])
        return self._read(data, expected)

    # ---------- the grades (moodle.send_grades.GradesDriver) ----------
    @property
    def inbox(self) -> Path:
        """Where the worksheet the script brought waits for Python: this run's own folder, never the shared one."""
        if self._inbox is None:
            self._inbox = Path(tempfile.mkdtemp(prefix="moodle-worksheet-"))
        return self._inbox

    def download_worksheet(self, info: dict) -> dict:
        self.sheet_name = WORKSHEET_NAME.format(id=info["id"])
        how, data = self._hand({"kind": "worksheet", "name": "worksheet"})
        if how != "answer":
            return {"status": "error", "message": NO_SHEET if how == "no_answer" else NOT_SENT[how]}
        status = data.get("status")
        return {"status": status if status in ("started", "not_enabled", "needs_login") else "error",
                "message": str(data.get("message") or "")[:400]}

    def upload_grades(self, info: dict, csv_path: Path, expected: int, dry_run: bool,
                      sha256: str | None = None) -> GradesResult:
        csv_path = Path(csv_path)
        how, data = self._hand({"kind": "grades", "name": csv_path.name, "path": csv_path,
                                "size": csv_path.stat().st_size, "sha256": sha256, "expected": expected,
                                "dry_run": bool(dry_run)})
        if how == "no_answer":
            return GradesResult("error", message=GRADES_UNKNOWN)
        if how != "answer":
            return GradesResult("error", message=NOT_SENT[how])
        status, message = data.get("status"), str(data.get("message") or "")[:400]
        count = lambda v: v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 1_000_000 else None
        if status == "unknown":
            return GradesResult("error", message=GRADES_UNKNOWN)
        if status not in ("imported", "dry_run_ok", "mismatch", "needs_login", "not_enabled"):
            return GradesResult("error", message=message or "הסקריפט נעצר בלי הסבר. שום ציון לא השתנה.")
        numbers = [n for n in (data.get("numbers") or []) if count(n) is not None] if status == "imported" else []
        return GradesResult(status, count(data.get("preview")), 0, numbers[0] if len(numbers) == 1 else None, message)

    def verify(self, submissions: bool = True) -> dict:
        """What Moodle holds now, as the script read it from the grading table: {"status": "verified", "rows": [...]},
        or "error" with why. Read only: nothing in Moodle changes."""
        how, data = self._hand({"kind": "verify", "name": "verify", "submissions": bool(submissions),
                                "wait": VERIFY_WAIT_S})
        if how != "answer":
            return {"status": "error", "message": "הסקריפט לא סיים את הקריאה ממודל." if how == "no_answer" else NOT_SENT[how]}
        if data.get("status") != "verified" or not isinstance(data.get("rows"), list):
            return {"status": "error", "message": str(data.get("message") or "הסקריפט לא החזיר את מה שקרא ממודל.")[:400]}
        return {"status": "verified", "rows": data["rows"], "view": str(data.get("message") or "")[:400]}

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
            # BGU Moodle lists every file it is about to import and waits for a confirmation (seen 2026-12-21): the
            # script confirmed only a list of exactly `expected` files, and that list is Moodle's own count
            listed = data.get("preview")
            if isinstance(listed, int) and not isinstance(listed, bool) and 0 < listed < expected:
                # Moodle takes no feedback for a student who left the assignment, and skips a file it already has
                # (about 1.5% in LA1). Ori, 2026-12-21: confirm such a ZIP too and say how many Moodle left out
                self.left_out[str(data.get("name"))] = expected - listed
                return UploadResult("imported", rows=expected, imported=expected, skipped=0)
            if ok or listed == expected:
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
            inbox, self._inbox = self._inbox, None
        if inbox is not None:
            shutil.rmtree(inbox, ignore_errors=True)

    def eta(self, done: int, total: int) -> int | None:
        """Seconds left for the ZIPs, by the pace since the script was pasted. None until the first one went up."""
        with self._cond:
            if self._pace is None:
                return None
            began, at_first, last = self._pace
            now = time.time()
            if done != self._pace_done:
                self._pace, self._pace_done, last = (began, at_first, now), done, now
            if done <= at_first:
                return None
            each = (last - began) / (done - at_first)
            return max(0, round(each * (total - done) - (now - last)))

    def reading(self) -> tuple[int | None, int | None]:
        """The check against Moodle: (percent read, seconds left), or (None, None) before the script said."""
        with self._cond:
            if self._read_at is None:
                return None, None
            began, done, of = self._read_at
            spent = time.time() - began
            return round(100 * done / of), (round(spent * (of - done) / done) if done and spent >= 5 else None)

    @property
    def connected(self) -> bool:
        return bool(self._seen)

    # ---------- the script's side ----------
    def allows(self, token: str) -> bool:
        return isinstance(token, str) and hmac.compare_digest(token.encode(), self.token.encode())

    def next(self, run: str = "") -> dict:
        """What the script should do now. A script asks only when it has nothing in hand, so the same script (`run`,
        its own id) asking again for a file it never came for did not get our answer: it gets the same thing again
        (Calculus 7, 2027-01-01: one lost answer on a busy computer, and the upload waited for nothing). Another
        script (pasted twice) never gets what the first one has: that would import a ZIP twice."""
        with self._cond:
            self._seen = time.time()
            if self._pace is None:
                self._pace, self._pace_done = (self._seen, max(0, self.index - 1), self._seen), max(0, self.index - 1)
            if self._end is not None:
                return {"state": "done", **self._end}
            want = self._want
            lost = bool(self._taken_at and run and run == self._taken_by and not self._fetched and self._result is None)
            if want is None or (self._taken_at and not lost):
                return {"state": "wait"}
            self._taken_at, self._taken_by = time.time(), run
            self._cond.notify_all()
            if want["kind"] == "worksheet":
                return {"state": "worksheet"}
            if want["kind"] == "verify":
                return {"state": "verify", "name": "verify", "submissions": want["submissions"]}
            return {"state": want["kind"], "name": want["name"], "size": want["size"], "sha256": want["sha256"],
                    "expected": want["expected"], "dry_run": want["dry_run"], "index": self.index, "total": self.total}

    def progress(self, done: int, of: int) -> None:
        """The script, in the middle of the check: how many files it has read. Gives it nothing to do."""
        with self._cond:
            if self._want and self._want["kind"] == "verify" and self._taken_at and 0 <= done <= of and of:
                self._seen = time.time()
                self._read_at = (self._read_at[0] if self._read_at else self._seen, done, of)

    def zip_path(self, name: str) -> Path | None:
        """The file the script holds now (a ZIP, or the filled grades sheet), by its name; any other name gets nothing."""
        with self._cond:
            want = self._want
            if not want or not self._taken_at or name != want["name"] or not want.get("path"):
                return None
            self._fetched = True
            return want["path"]

    def worksheet(self, data: bytes) -> bool:
        """Moodle's grading worksheet, as the script fetched it. Kept only when the run is waiting for exactly that."""
        with self._cond:
            want = self._want
            if (not want or want["kind"] != "worksheet" or not self._taken_at or self._result is not None
                    or not data or len(data) > WORKSHEET_MAX_BYTES or not self.sheet_name):
                return False
            (self.inbox / self.sheet_name).write_bytes(data)
            self._seen = time.time()
            self._result = {"status": "started"}
            self._cond.notify_all()
            return True

    def result(self, data: dict) -> bool:
        with self._cond:
            want = self._want
            if not want or not self._taken_at or self._result is not None or data.get("name") != want["name"]:
                return False
            self._seen = time.time()
            self._result = data
            self._cond.notify_all()
            return True
