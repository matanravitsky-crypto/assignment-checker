"""Turn a "Download all submissions" ZIP into numbered files ready for grading.

Moodle names the ZIP "<course>-<assignment name>-<assignment id>.zip" and asks
for 7-Zip to open it (Python's zipfile garbles some Hebrew names), so this uses
7-Zip.
"""

import csv
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

from moodle import anonymize, guide, lock, moodle_count, paths, pull_check, settings
from . import atomic

SEVEN_ZIP_PATHS = [r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files (x86)\7-Zip\7z.exe",
                   "/opt/homebrew/bin/7zz", "/usr/local/bin/7zz"]  # Mac: Homebrew's sevenzip (a server's PATH may lack it)
# On a Mac 7-Zip is "7zz" (Homebrew, and 7-zip.org's own build, which website/connect.sh puts in ~/.local/bin)
SEVEN_ZIP_NAMES = ("7z", "7zz")


# What Moodle gives: one ZIP of all submissions, or the list "<name>-<id>.json" that moodle/download_parts.js saves
# last, after its parts "<name>-<id> part 003 of 015.zip" (Moodle cuts a big ZIP early, so the dashboard downloads in parts)
LIST = ".json"
ARCHIVES = (".zip", LIST)
# Chrome's name for a download whose name is taken: "<name>-<id> (1).zip". A person who downloads by hand in parts
# (select 100 students, download) gets the same Moodle name every time, so every part but the first has one
CHROME_COPY = re.compile(r" \(\d+\)$")


def _is_download(p: Path, assignment_id: str, copies: bool) -> bool:
    stem = CHROME_COPY.sub("", p.stem) if copies else p.stem
    return p.is_file() and p.suffix.lower() in ARCHIVES and stem.endswith(f"-{assignment_id}")


def _archives(downloads: Path, assignment_id: str, copies: bool = False) -> list[Path]:
    return [p for p in downloads.iterdir() if _is_download(p, assignment_id, copies)]


def find_download(assignment_id: str, downloads: Path | None = None) -> Path:
    """Return the newest finished ZIP (or list of parts) for this assignment in Downloads (the site's own download:
    a "(1)" copy Chrome made is not taken; a pull by hand takes them all, find_downloads)."""
    downloads = downloads or downloads_dir()
    zips = _archives(downloads, assignment_id)
    if not zips:
        raise FileNotFoundError(f"No ZIP ending in -{assignment_id}.zip in {downloads}")
    return max(zips, key=lambda p: p.stat().st_mtime)


def find_downloads(assignment_id: str, downloads: Path | None = None) -> list[Path]:
    """Everything of this assignment that waits in Downloads, for one pull: a list of parts from
    moodle/download_parts.js (then only the newest list), or every ZIP a person downloaded by hand, oldest first
    (one "download all", or a ZIP per page of the grading table). A ZIP set aside as "(incomplete)" is not taken."""
    downloads = downloads or downloads_dir()
    found = _archives(downloads, assignment_id, copies=True)
    if not found:
        raise FileNotFoundError(f"No ZIP ending in -{assignment_id}.zip in {downloads}")
    lists = [p for p in found if p.suffix.lower() == LIST]
    if lists:
        return [max(lists, key=lambda p: p.stat().st_mtime)]
    return sorted(found, key=lambda p: (p.stat().st_mtime, p.name))


def downloads_dir() -> Path:
    return paths.downloads_dir()


def wait_for_download(assignment_id: str, since: float, downloads: Path | None = None, *,
                      start_s: float = 180, total_s: float = 1800, poll_s: float = 2.0,
                      clock=time.monotonic, sleep=time.sleep, on_size=None) -> Path:
    """Wait for the ZIP that Chrome is downloading to Downloads, and return it once it is whole.

    `since` is a time.time() from before the download was asked for: only a ZIP modified after it counts.
    Chrome writes "<name>.crdownload" (or "Unconfirmed <n>.crdownload") while it downloads, and renames it
    when it is done. Nothing at all within `start_s` means the download never started (say, Chrome asks where to
    save); a ZIP whose size holds still for two polls is done. Raises TimeoutError with the reason in English.
    `on_size(bytes)` hears how much has arrived so far, on every poll.
    """
    downloads = downloads or downloads_dir()
    started = clock()
    seen_partial = False
    last_size = None
    while True:
        zips = [p for p in _archives(downloads, assignment_id) if _mtime(p) >= since - 2]
        newest = max(zips, key=_mtime, default=None)
        if on_size:
            partial = [p for p in downloads.glob("*.crdownload") if _mtime(p) >= since - 2]
            on_size(_size(newest) if newest is not None else max(map(_size, partial), default=0))
        if newest is not None:
            size = _size(newest)
            if size and size == last_size:
                return newest
            last_size = size
        else:
            last_size = None
            seen_partial = seen_partial or any(_mtime(p) >= since - 2 for p in downloads.glob("*.crdownload"))
        waited = clock() - started
        if newest is None and not seen_partial and waited > start_s:
            raise TimeoutError("The download did not start in Chrome")
        if waited > total_s:
            raise TimeoutError("The download did not finish in time")
        sleep(poll_s)


def _mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:  # Chrome renamed or removed it between glob and stat
        return 0.0


def _size(p: Path) -> int:
    try:
        return p.stat().st_size
    except OSError:
        return 0


def seven_zip_install() -> str:
    """How to install 7-Zip on this computer, for the message when it is missing."""
    if sys.platform == "darwin":
        return "run the Mac connect command again (website/connect.sh), or: brew install sevenzip"
    return "winget install 7zip.7zip"


def seven_zip() -> str:
    found = (next((w for w in map(shutil.which, SEVEN_ZIP_NAMES) if w), None)
             or next((p for p in SEVEN_ZIP_PATHS if Path(p).exists()), None))
    if not found:
        local = Path.home() / ".local" / "bin" / "7zz"
        found = str(local) if local.is_file() else None
    if not found:
        raise FileNotFoundError(f"7-Zip is not installed ({seven_zip_install()})")
    return found


def run_7z(args: list[str], on_percent=None) -> int:
    """Run 7-Zip and return its exit code. With `on_percent`, 7-Zip prints its progress ("-bsp1") and every new
    percent is passed on, so a big ZIP (2 GB and more) does not look stuck."""
    if not on_percent:
        return subprocess.run([seven_zip(), *args, "-bsp0"]).returncode
    proc = subprocess.Popen([seven_zip(), *args, "-bsp1"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    last = None
    while chunk := proc.stdout.read1(4096):
        found = re.findall(rb"(\d{1,3})%", chunk)
        if found and int(found[-1]) != last:
            last = int(found[-1])
            on_percent(last)
    return proc.wait()


def remove_tree(path: Path) -> None:
    """Delete a folder even when 7-Zip extracted parts of it as read-only."""
    def make_writable_and_retry(function, target, _error):
        os.chmod(target, stat.S_IWRITE)
        function(target)

    shutil.rmtree(path, onexc=make_writable_and_retry)


def name_from_zip(zip_path: Path, assignment_id: str) -> str:
    """'214193210120271-הגשה 0 - קבוצות ומרוכבים-3438636.zip' -> 'הגשה 0 - קבוצות ומרוכבים'."""
    stem = CHROME_COPY.sub("", zip_path.stem).removesuffix(f"-{assignment_id}")
    _course_code, _, name = stem.partition("-")
    return name.strip() or stem


def assignment_folder(assignment_id: str, zip_path: Path, course: str | None, name: str | None) -> Path:
    """The assignment's folder: the existing one, or a new <course>/<name>.

    Folder names are in English, so a new assignment needs both, e.g.
    --course "2026-2027/A/Linear Algebra" --name "Assignment 1 - Vectors" (year, semester A/B/C, course).
    Its Hebrew title, as Moodle shows it, comes from the ZIP's file name.
    """
    existing = paths.find_assignment(assignment_id)
    if existing:
        return existing
    if not course or not name:
        raise ValueError(f"New assignment {assignment_id}: give --course and --name in English, "
                         f"e.g. --course \"2026-2027/A/Linear Algebra\" --name \"Assignment 1 - Vectors\"")
    year, semester, *rest = [*course.replace("\\", "/").strip("/").split("/"), "", ""]
    rest = [r for r in rest if r]
    if len(rest) != 1 or not paths.YEAR_FOLDER.fullmatch(year) or semester not in paths.SEMESTERS:
        raise ValueError(f"--course is <year>/<semester>/<course>, e.g. \"2026-2027/A/Linear Algebra\" "
                         f"(semester A, B or C); got \"{course}\"")
    course_dir = paths.data_dir() / year / semester / rest[0]
    folder = course_dir / name
    # A folder the site opened ahead of the pull ("Assignment 3", details without a Moodle id): the pull takes that one
    # instead of making a second folder for the same number
    wanted = re.match(r"Assignment (\d+)(?: - |$)", name)
    if wanted and not folder.exists() and course_dir.is_dir():
        for sibling in sorted(course_dir.iterdir()):
            found = re.match(r"Assignment (\d+)(?: - |$)", sibling.name)
            details = paths.read_info_or_none(sibling) if (sibling / paths.INFO).is_file() else None
            if found and int(found.group(1)) == int(wanted.group(1)) and details is not None and not details.get("id"):
                folder = sibling
                break
    folder.mkdir(parents=True, exist_ok=True)
    kept = paths.read_info_or_none(folder) or {} if (folder / paths.INFO).is_file() else {}
    if kept.get("id") and str(kept["id"]) != str(assignment_id):
        raise ValueError(f"The folder {folder.name} already belongs to Moodle assignment {kept['id']}, not {assignment_id}")
    info = {**kept, "id": str(assignment_id), "course": rest[0], "name": folder.name,
            "title": name_from_zip(zip_path, assignment_id)}
    atomic.write_json_atomic(folder / paths.INFO, info)  # atomic: a crash never leaves half a details file
    return folder


INCOMPLETE = "incomplete"


def _set_aside(download: Path, why: str) -> None:
    """Rename a broken download to "<name> (incomplete).<ext>", so the next pull does not take it again."""
    aside = download.with_name(f"{download.stem} ({INCOMPLETE}){download.suffix}")
    download.replace(aside)
    raise ValueError(f"The download is {INCOMPLETE} or broken ({why}); renamed to {aside.name}")


def _part_pattern(name: str) -> re.Pattern:
    """A part's file name as the list has it, or as Chrome renames it when the name is taken ("... of 015 (1).zip")."""
    stem = name.removesuffix(".zip")
    return re.compile(re.escape(stem) + r"(?: \(\d+\))?\.zip", re.IGNORECASE)


def parts_progress(assignment_id: str, since: float, downloads: Path | None = None) -> tuple[int, int]:
    """(how many parts of a download in parts are already in Downloads, how many are planned) for the progress bar.

    The page names each part "part 003 of 015": the planned count is the highest "of" so far (a part Moodle cut is
    asked for again in two halves, so it can grow), 0 when no part has come yet."""
    downloads = downloads or downloads_dir()
    pattern = re.compile(rf".*-{assignment_id} part \d{{3}}(?: of (\d{{3}}))?(?: \(\d+\))?\.zip", re.IGNORECASE)
    arrived, planned = 0, 0
    for p in downloads.iterdir():
        m = pattern.fullmatch(p.name)
        if m and _mtime(p) >= since - 2:
            arrived += 1
            planned = max(planned, int(m.group(1) or 0))
    return arrived, max(planned, arrived) if planned else 0


def parts_arrived(assignment_id: str, since: float, downloads: Path | None = None) -> int:
    """How many parts of a download in parts are already in Downloads (for the progress bar)."""
    return parts_progress(assignment_id, since, downloads)[0]


def gather_parts(list_path: Path) -> list[Path]:
    """The parts in Downloads that the list from moodle/download_parts.js names, in order.

    Each part must be there with exactly the size the page saved (the page checked it is a whole ZIP), as a file
    that is not older than an hour before the list. A part that Moodle cut every time is under "failed".
    Anything missing sets the list aside as "(incomplete)", and the next pull downloads again.
    """
    try:
        listed = json.loads(list_path.read_text(encoding="utf-8"))
        files = listed["files"]
        assert isinstance(files, list) and all(isinstance(f.get("name"), str) and isinstance(f.get("size"), int)
                                               for f in files)
    except (OSError, ValueError, KeyError, AssertionError, AttributeError):
        _set_aside(list_path, "not a list of parts")
    if listed.get("failed"):
        _set_aside(list_path, f"parts Moodle cut every time: {listed['failed']}")
    if not files:
        _set_aside(list_path, "no parts")
    newer_than = _mtime(list_path) - 3600
    parts = []
    for f in files:
        pattern = _part_pattern(Path(f["name"]).name)  # a name only: never a path out of Downloads
        found = [p for p in list_path.parent.iterdir()
                 if pattern.fullmatch(p.name) and _size(p) == f["size"] and _mtime(p) >= newer_than]
        if not found:
            _set_aside(list_path, f"missing part {f['name']}")
        parts.append(max(found, key=_mtime))
    return parts


def check_whole(zip_path: Path, on_percent=None, download: Path | None = None) -> None:
    """7-Zip tests every file in the ZIP before anything is moved or deleted.

    Moodle can end a big download early and Chrome still saves it as a finished .zip (on 2026-10-23: 356, 913 and
    889 MB of about 2.4 GB). Then the download (`download`, or the ZIP itself) is set aside as "(incomplete)".
    """
    if run_7z(["t", str(zip_path), "-bso0", "-bse0"], on_percent) != 0:
        _set_aside(download or zip_path, "7-Zip test failed")
    loose = files_without_folder(zip_path)
    if loose:
        _set_aside(download or zip_path, f"{NO_FOLDERS}: {loose} files")


# Moodle's "download in folders" is a personal option for every assignment, and it was off for two parts on
# 2026-10-23 (two pulls at once, each clicking it): a file without its "<name>_<participant id>_assignsubmission_..."
# folder has no participant id, and numbering would have dropped those students
NO_FOLDERS = "not in a folder per student"
IN_FOLDER = re.compile(r"[^/\\]+_\d+_assignsubmission_[a-z]+[/\\].+")


def files_without_folder(zip_path: Path) -> int:
    """How many files in the ZIP are not inside a student's folder. Only the structure is read (zipfile may garble a
    Hebrew name, never a slash or the digits of the participant id)."""
    try:
        with zipfile.ZipFile(zip_path) as z:
            return sum(1 for n in z.namelist() if not n.endswith("/") and not IN_FOLDER.fullmatch(n))
    except (zipfile.BadZipFile, OSError):
        return 0  # 7-Zip already tested it: a ZIP that zipfile cannot read is left to the extraction


def _free_stamp(target: Path) -> str:
    """"2026-10-23 11-15-07" for the kept download, with " (2)" ... when a download of that second is already kept."""
    stamp = datetime.now().strftime("%Y-%m-%d %H-%M-%S")
    taken = lambda s: any((target / f"{paths.DOWNLOAD_PREFIX} {s}{ext}").exists() for ext in ("", ".zip"))
    n, free = 1, stamp
    while taken(free):
        n += 1
        free = f"{stamp} ({n})"
    return free


def _in_steps(report, phase: str, i: int, n: int):
    """A percent of one of n parts → a percent of all of them."""
    return lambda pct: report(phase, (i * 100 + pct) // n, 100)


def ingest(assignment_id: str, zip_path: Path | list[Path] | None = None,
           course: str | None = None, name: str | None = None, on_progress=None,
           expected: int | None = None) -> list[dict]:
    """`on_progress(phase, done, total)` tells the dashboard where it is: "check" and "extract" in percent (of 100),
    "number" in student folders. `expected`: how many submitted, as Moodle's page shows it (a person reads it; the
    code never opens Moodle): the pull's report then says whether that many are in the folder now.

    `zip_path` is one ZIP of all submissions, the list of parts from moodle/download_parts.js (each part is a
    ZIP of some of the students, all in Moodle's folder per student), or several ZIPs a person downloaded by hand
    (a page of the grading table each, "download selected"; Moodle cuts one big ZIP): all are extracted into the same
    folder and numbered once, and a student who is in two of them is taken once. None: whatever waits in Downloads
    (find_downloads). A list of only what changed (its "since") holds only those students: everyone else keeps what
    they have; so does a pull by hand, which brings only the students whose folders are in its ZIPs."""
    report = on_progress or (lambda *_: None)
    if isinstance(zip_path, Path):
        downloads = [zip_path]
    else:
        downloads = list(zip_path or []) or find_downloads(assignment_id)
    first = downloads[0]
    in_parts = len(downloads) == 1 and first.suffix.lower() == LIST
    if in_parts and nothing_changed(first):
        return _log_unchanged(assignment_id, first, course, name)
    zips = gather_parts(first) if in_parts else downloads
    report("check", 0, 100)
    for i, z in enumerate(zips):
        check_whole(z, on_percent=on_progress and _in_steps(report, "check", i, len(zips)),
                    download=first if in_parts else z)
    target = assignment_folder(assignment_id, first, course, name)
    anonymize.check_key(target)  # before anything moves: a broken key must leave the folder as it is

    # The download moves out of Downloads to this computer's work folder (never the shared folder: names; GBs), each
    # under its own stamp, parts together in a folder. A pull that fails leaves it there; one that ends well deletes
    # it (drop_download)
    backup = paths.backup_dir(target)
    backup.mkdir(parents=True, exist_ok=True)
    stamp = _free_stamp(backup)
    kept_dir = None
    if in_parts or len(zips) > 1:
        kept_dir = backup / f"{paths.DOWNLOAD_PREFIX} {stamp}"
        kept_dir.mkdir()
        moved = []
        for i, z in enumerate(zips, 1):
            moved.append(kept_dir / f"part {i:03}.zip")
            shutil.move(z, moved[-1])
        if in_parts:
            shutil.move(first, kept_dir / "parts.json")
        zips = moved
    else:
        kept_zip = backup / f"{paths.DOWNLOAD_PREFIX} {stamp}.zip"
        shutil.move(first, kept_zip)
        zips = [kept_zip]

    original = paths.original_dir(target)
    if original.exists():
        remove_tree(original)
    original.mkdir(parents=True)
    report("extract", 0, 100)
    for i, z in enumerate(zips):
        args = ["x", str(z), f"-o{original}", "-y", "-bso0"]
        code = run_7z(args, on_percent=on_progress and _in_steps(report, "extract", i, len(zips)))
        if code:
            raise subprocess.CalledProcessError(code, ["7z", *args])

    known = anonymize.existing_numbers(target)
    before = set(known.values())
    # Moodle's side of the check: the students whose ZIPs came are exactly the folders that were extracted
    listing = _read_list(kept_dir / "parts.json") if in_parts else {}
    extracted = {anonymize.parse_folder(f.name) for f in original.iterdir() if f.is_dir()}
    moodle, problems = pull_check.moodle_side(listing, extracted)
    if problems:
        raise pull_check.PullCheckFailed("; ".join(problems))
    check: dict = {}
    rows = anonymize.prepare(original, target, on_folder=on_progress and (lambda done, total: report("number", done, total)),
                             check=check)
    result = {"by": lock.me(), "ok": True, **check, **moodle, "expected": expected}
    pull_check.write(target, result)
    pull_check.write_report(target, pull_check.read(target) or result)
    log_pull(target, rows, before, len(zips), partial=partial_of(first, kept_dir / "parts.json" if in_parts else None))
    moodle_count.pulled(target, listing)
    guide.write_guides(paths.data_dir())
    drop_download(kept_dir or zips[0])
    return rows


def keep_downloads() -> bool:
    """KEEP_DOWNLOADS=on in .env: this computer keeps every download after its pull, as all did until 2026-12-28."""
    return settings.get("KEEP_DOWNLOADS", "off").lower() in ("on", "1", "yes", "true")


def drop_download(download: Path) -> bool:
    """Deletes the download of a pull that ended well (Ori, 2026-12-28: 2-3 GB a pull stayed on the puller's computer
    for good, a second copy of what is already numbered in the shared folder and extracted in the work folder). Called
    only after the pull's check held, the key was written and the pull was logged: a pull that fails keeps its download.
    Never fails a pull: a file that cannot be deleted (open elsewhere) stays. True when it is gone."""
    if keep_downloads():
        return False
    try:
        if download.is_dir():
            remove_tree(download)
        else:
            download.unlink()
        for folder in (download.parent, *download.parent.parents):  # the empty folders that held only it
            if folder.name == paths.BACKUP or any(folder.iterdir()):
                break
            folder.rmdir()
    except OSError:
        pass
    return not download.exists()


def _read_list(path: Path) -> dict:
    try:
        listed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return listed if isinstance(listed, dict) else {}


def nothing_changed(list_path: Path) -> bool:
    """A list from download_parts.js that asked only for what changed since the last pull (or for who was not brought yet,
    "rest"), and there was nothing."""
    try:
        listed = json.loads(list_path.read_text(encoding="utf-8"))
        return (int(listed.get("since") or 0) > 0 or listed.get("rest") is True) and listed.get("files") == [] and not listed.get("failed")
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def _log_unchanged(assignment_id: str, list_path: Path, course: str | None, name: str | None) -> list[dict]:
    """Nothing changed in Moodle: no file is touched, the list is kept with the other downloads, and the pull is logged
    (the next one asks only for what changes after it)."""
    target = assignment_folder(assignment_id, list_path, course, name)
    anonymize.check_key(target)
    listing = _read_list(list_path)
    backup = paths.backup_dir(target)
    backup.mkdir(parents=True, exist_ok=True)
    drop_download(Path(shutil.move(list_path, backup / f"{paths.DOWNLOAD_PREFIX} {_free_stamp(backup)} (no changes).json")))
    rows = anonymize.existing_rows(target)
    files = pull_check.snapshot(target / paths.TO_GRADE, anonymize.is_numbered)
    pull_check.write(target, {"by": lock.me(), "ok": True, "nothing_changed": True,
                              "students_before": len({r["participant_id"] for r in rows}),
                              "students_after": len({r["participant_id"] for r in rows}), "new_students": 0,
                              "files_in_folder": len(files)})
    log_pull(target, rows, {int(r["number"]) for r in rows}, 0)
    moodle_count.pulled(target, listing)
    return rows


PULL_LOG_FIELDS = ["pulled_at", "by", "students", "new", "files", "parts", "partial"]


def partial_of(*lists: Path | None) -> int:
    """How many students a capped pull was limited to (the "limit" of the list from download_parts.js), 0 when the pull
    was not cut: no cap, or fewer students than the cap. `lists`: where the list may be (the one Chrome saved, or the
    copy kept with the parts)."""
    for path in lists:
        try:
            listed = json.loads(path.read_text(encoding="utf-8")) if path and path.suffix.lower() == LIST else None
        except (OSError, ValueError):
            continue
        if isinstance(listed, dict):
            limit, available = int(listed.get("limit") or 0), int(listed.get("available") or 0)
            return limit if limit and available > limit else 0
    return 0


def log_pull(target: Path, rows: list[dict], before: set[int], parts: int, partial: int = 0) -> None:
    """One row in the assignment's "Pull log.csv": when, who (as in the lock files), and how many. Numbers only.
    `partial`: the cap the pull was cut to (0 = it brought everyone it asked for): the next pull must then ask for
    everyone, not only for what changed since this one (`pulls(complete_only=True)`)."""
    numbers = {int(r["number"]) for r in rows}
    log = target / paths.PULL_LOG
    _add_log_columns(log)
    new_file = not log.exists()
    with open(log, "a", newline="", encoding="utf-8-sig" if new_file else "utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=PULL_LOG_FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow({"pulled_at": datetime.now().isoformat(timespec="seconds"), "by": lock.me(),
                         "students": len(numbers), "new": len(numbers - before), "files": len(rows), "parts": parts,
                         "partial": partial or ""})


def _add_log_columns(log: Path) -> None:
    """A log written before the column "partial" existed gets it (empty), so the new rows line up with the header."""
    if not log.exists():
        return
    try:
        with open(log, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            old = reader.fieldnames or []
            rows = list(reader)
        if "partial" in old or not old:
            return
        tmp = log.with_name(log.name + ".tmp")
        with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=PULL_LOG_FIELDS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows({**r, "partial": ""} for r in rows)
        os.replace(tmp, log)
    except (OSError, csv.Error):
        pass


def pulls(target: Path, complete_only: bool = False) -> list[str]:
    """When the assignment was pulled (pulled_at of every row in "Pull log.csv"), oldest first. `complete_only`: leave
    out the pulls that were cut to a number of students, since later pulls may not trust them as "everyone is here"."""
    try:
        with open(target / paths.PULL_LOG, encoding="utf-8-sig", newline="") as f:
            return sorted(r["pulled_at"] for r in csv.DictReader(f)
                          if r.get("pulled_at") and not (complete_only and (r.get("partial") or "").strip()))
    except (OSError, csv.Error):
        return []


def pulled_by(target: Path) -> list[dict]:
    """Every row of "Pull log.csv", oldest first: when, who (the computer's user, as in the lock files; `mine`: this
    computer) and how many works were new in it. Numbers only. The new ones of all the rows add up to the works there."""
    try:
        with open(target / paths.PULL_LOG, encoding="utf-8-sig", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r.get("pulled_at")]
    except (OSError, csv.Error):
        return []
    return [{"at": r["pulled_at"], "who": (r.get("by") or "").split(" (")[0].strip(), "mine": r.get("by") == lock.me(),
             "new": int(r["new"]) if (r.get("new") or "").strip().isdigit() else 0} for r in sorted(rows, key=lambda r: r["pulled_at"])]
