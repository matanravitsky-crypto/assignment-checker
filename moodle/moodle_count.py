"""How many works Moodle has, next to how many were pulled (Matan, 2026-12-31).

Claude never opens Moodle and the server has no way into it, so the numbers come only from what a person's own browser read
there: the pull script reads the whole grading table and says how many students it shows with a submission date
("submitted") and how many of them were not brought by an earlier pull, or submitted again since ("waiting"). It says so
before a pull (moodle/console_count.js, saved by `counted`) and in the list it leaves after one (`pulled`).

"Moodle count.json" in the assignment folder, numbers only:
    counted_at  when the table was read             users      students in the table
    written_at  when it was saved here              submitted  how many of them submitted
    by          the computer                        waiting    how many were left to pull then
    taken       {when a pull read the table (ms): [Moodle's user ids it asked for]}: who is not asked for again unless they
                submit again (download_parts.js __HAVE__), so "25" and then "25 more" are 50 works. The ids are Moodle's
                own numbers; which submission number they are is not here, and not known (pull_check.moodle_side)

An assignment that was last pulled before this file existed: `view` says what that pull itself showed, where it did
(a pull by the script that was not cut to a number brought everything Moodle had; a person may have typed the count).
Otherwise None: not known, and the site says so."""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

from moodle import atomic, lock, paths, pull_check

SAME_PULL = timedelta(minutes=10)  # the check and the log row of one pull are written one after the other
MAX = 100_000


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def read(target: Path) -> dict:
    try:
        got = json.loads((target / paths.MOODLE_COUNT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def _write(target: Path, data: dict) -> None:
    # tries again while the site or OneDrive holds the file open
    atomic.write_json_atomic(target / paths.MOODLE_COUNT, {"by": lock.me(), "written_at": _now(), **data}, indent=None)


def _whole(value) -> int | None:
    return value if type(value) is int and 0 <= value <= MAX else None


def taken(target: Path) -> dict[int, list[int]]:
    """{when a pull read the table (ms): [the students it asked for]}, for the next pull script. Anything odd: nobody, so
    the next pull asks for them again (a work that comes twice keeps its number)."""
    got = read(target).get("taken")
    try:
        return {int(ms): [int(i) for i in ids] for ms, ids in (got or {}).items()}
    except (TypeError, ValueError, AttributeError):
        return {}


def counted(target: Path, users, submitted, waiting, keep: bool = True) -> dict:
    """What the script found before a pull, as `view` shows it, and kept in the assignment (unless `keep` is False).
    ValueError when these are not three counts of one table."""
    users, submitted, waiting = _whole(users), _whole(submitted), _whole(waiting)
    if users is None or submitted is None or waiting is None or not waiting <= users or not submitted <= users:
        raise ValueError("המספרים שהגיעו ממודל לא תקינים")
    at = _now()
    if keep:
        _write(target, {"counted_at": at, "users": users, "submitted": submitted, "waiting": waiting,
                        "taken": read(target).get("taken") or {}})
    return {"submitted": submitted, "waiting": waiting, "at": at}


def pulled(target: Path, listing: dict) -> None:
    """After a pull that ended well: the list of download_parts.js. A list of an older script (or a ZIP by hand) says
    none of this, and then nothing is written: `view` knows the pull is newer than the count. The works are already in
    the folder, so a count that could not be written is said and does not fail the pull."""
    submitted, asked = _whole(listing.get("submitted")), listing.get("taken")
    try:
        read_at, ids = int(listing["read_at"]), [int(i) for i in asked]
    except (KeyError, TypeError, ValueError):
        return
    if submitted is None:
        return
    everyone = not int(listing.get("since") or 0) and not int(listing.get("limit") or 0) and not listing.get("rest")
    now = set(ids)
    held = {} if everyone else {ms: left for ms, was in taken(target).items() if (left := [i for i in was if i not in now])}
    if ids:
        held[read_at] = ids
    try:
        _write(target, {"counted_at": datetime.fromtimestamp(read_at / 1000).isoformat(timespec="seconds"),
                        "users": int(listing.get("users") or 0), "submitted": submitted,
                        "waiting": max(0, int(listing.get("available") or 0) - len(ids)), "taken": held})
    except OSError as e:
        print(f"{paths.MOODLE_COUNT} was not written ({type(e).__name__}); the pull itself is complete", file=sys.stderr)


def _last_pull(target: Path) -> dict | None:
    try:
        with open(target / paths.PULL_LOG, encoding="utf-8-sig", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r.get("pulled_at")]
    except (OSError, csv.Error):
        return None
    return max(rows, key=lambda r: r["pulled_at"]) if rows else None


def _by_pull(target: Path, last: dict) -> dict | None:
    """What the last pull itself showed of Moodle, for a pull from before "Moodle count.json"."""
    try:
        at, students = datetime.fromisoformat(last["pulled_at"]), int(last.get("students") or 0)
        check = pull_check.read(target) or {}
        same = bool(check) and abs(datetime.fromisoformat(check["checked_at"]) - at) <= SAME_PULL
    except (KeyError, TypeError, ValueError):
        return None
    if same and _whole(check.get("expected")):  # a person read it on Moodle's page
        return {"submitted": check["expected"], "waiting": max(0, check["expected"] - students), "at": last["pulled_at"]}
    if (last.get("partial") or "").strip():
        return None
    if (last.get("parts") or "").strip() == "0":  # the script asked what changed, and nothing had
        return {"submitted": students, "waiting": 0, "at": last["pulled_at"]}
    if same and check.get("moodle_students"):     # by the script, and not cut: everything Moodle had is here
        return {"submitted": students + int(check.get("with_date_no_file") or 0), "waiting": 0, "at": last["pulled_at"]}
    return None


def view(target: Path) -> dict | None:
    """{"submitted", "waiting", "at"} as the site shows it; None when nobody knows how many Moodle has. waiting is None
    when a pull came after the count and did not say how many are left (an older version of the system pulled)."""
    count, last = read(target), _last_pull(target)
    submitted = _whole(count.get("submitted"))
    if submitted is not None and (not last or str(count.get("written_at") or "") >= last["pulled_at"]):
        return {"submitted": submitted, "waiting": _whole(count.get("waiting")), "at": count.get("counted_at")}
    by_pull = _by_pull(target, last) if last else None
    if by_pull or submitted is None:
        return by_pull
    return {"submitted": submitted, "waiting": None, "at": count.get("counted_at")}
