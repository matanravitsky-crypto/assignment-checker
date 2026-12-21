"""One-time move of the data folder from <course>/<assignment> to <year>/<semester>/<course>/<assignment>.

    python -m tools.migrate_to_periods --period 2026-2027/A                  shows what would move (nothing changes)
    python -m tools.migrate_to_periods --period 2026-2027/A --apply          moves it
    python -m tools.migrate_to_periods --period 2026-2027/A --work-only      this computer's Moodle originals + backups (dry run)
    python -m tools.migrate_to_periods --period 2026-2027/A --work-only --apply

What moves (a folder is renamed, never copied, never deleted, never overwritten):
  - every course folder in the data folder (Linear Algebra, Discrete Mathematics) into <year>/<semester>/. Whatever
    sits inside it (assignments, "Who does what", "Grading skills") goes with it
  - Statistics/<course> into Statistics/<year>/<semester>/<course>
  - the grading skill packages' MANIFEST.json "assignment" field is rewritten to the new path
  - years are opened ahead (default: one year before the period and four after it, each with A, B and C), so the
    site's year and semester pickers always have something to choose; --years 2025-2026..2030-2031 or --years none
  - with --work-only: this computer's "Moodle originals/<course>" and "Backup - Moodle downloads/<course>" the same way
Folders that are not courses (test leftovers, "from nadav") stay where they are and are listed.

It stops, before touching anything, if a pull, an upload or a grading run is in progress, or if a target exists.
After every move it checks that every file is there with the same size, and puts the folder back if not.
Run the data move ONCE, on one computer, while nobody works (the other computers see it through OneDrive); every
computer that pulled runs --work-only for its own folders.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from moodle import paths

LOCK_SUFFIX = " in progress.txt"       # "Pull in progress.txt", "Upload in progress.txt", "Grading part N in progress.txt"
MANIFEST = "MANIFEST.json"             # of a grading skill package (tools/assignment_skill.py)


class MigrationError(Exception):
    """Nothing was changed (or the failed move was put back)."""


@dataclass
class Move:
    src: Path
    dst: Path
    kind: str          # "course", "statistics", "work" or "backup"
    files: int = 0
    size: int = 0


def parse_period(text: str) -> tuple[str, str]:
    m = re.fullmatch(r"(\d{4}-\d{4})/([A-Za-z])", str(text).strip().replace("\\", "/").strip("/"))
    if not m or m.group(2).upper() not in paths.SEMESTERS:
        raise MigrationError(f'התקופה היא <שנה>/<סמסטר>, למשל "2026-2027/A" (סמסטר A, B או C); קיבלתי "{text}"')
    return m.group(1), m.group(2).upper()


def is_course_dir(p: Path) -> bool:
    """A folder with at least one assignment (a folder with its details file) inside."""
    if not p.is_dir() or p.name.startswith(".") or p.name in paths.NOT_COURSES or paths.YEAR_FOLDER.fullmatch(p.name):
        return False
    return any((a / paths.INFO).is_file() for a in p.iterdir() if a.is_dir())


def snapshot(folder: Path) -> dict[str, int]:
    """Every file under the folder, by relative path, with its size."""
    out = {}
    for dirpath, _dirs, files in os.walk(folder):
        for f in files:
            full = Path(dirpath) / f
            out[full.relative_to(folder).as_posix()] = full.stat().st_size
    return out


def running(data: Path) -> list[str]:
    """Locks of a pull, an upload or a grading run in any assignment folder: <course>/<assignment>/<x> in progress.txt."""
    found = []
    for course in sorted(p for p in data.iterdir() if is_course_dir(p)):
        for a in sorted(p for p in course.iterdir() if p.is_dir()):
            found += [f"{course.name}/{a.name}/{f.name}" for f in a.iterdir() if f.is_file() and f.name.endswith(LOCK_SUFFIX)]
    return found


def plan(data: Path, period: str, work: Path | None = None, *, data_too: bool = True) -> tuple[list[Move], list[str]]:
    """(the moves, the folders left where they are). Nothing is changed. A move whose target exists is an error."""
    year, sem = parse_period(period)
    data = Path(data)
    if not data.is_dir():
        raise MigrationError(f"אין תיקיית נתונים: {data}")
    courses = sorted(p for p in data.iterdir() if is_course_dir(p))
    moves: list[Move] = []
    skipped = [p.name for p in sorted(data.iterdir())
               if p.is_dir() and p not in courses and not p.name.startswith(".")
               and p.name not in paths.NOT_COURSES and not paths.YEAR_FOLDER.fullmatch(p.name)]   # Statistics, Access: not courses
    names = [c.name for c in courses]
    if data_too:
        target = data / year / sem
        moves += [Move(c, target / c.name, "course") for c in courses]
        stats = data / paths.STATISTICS
        moves += [Move(stats / n, stats / year / sem / n, "statistics") for n in names if (stats / n).is_dir()]
    if work is not None and Path(work).is_dir():
        work = Path(work)
        # The local folders have no details files (they hold the extracted ZIPs), so a course is known by the data
        # folder: at its top (not moved yet) or already in <year>/<semester>/ (moved by another computer)
        known = set(names) | {p.name for p in (data / year / sem).iterdir() if is_course_dir(p)} if (data / year / sem).is_dir() \
            else set(names)
        moves += [Move(work / n, work / year / sem / n, "work") for n in sorted(known) if (work / n).is_dir()]
        backup = work / paths.BACKUP
        moves += [Move(backup / n, backup / year / sem / n, "backup") for n in sorted(known) if (backup / n).is_dir()]
    for m in moves:
        if m.dst.exists():
            raise MigrationError(f"היעד כבר קיים, לא נוגעים: {m.dst}")
        snap = snapshot(m.src)
        m.files, m.size = len(snap), sum(snap.values())
    return moves, skipped


def year_range(period: str, text: str | None) -> tuple[str, str] | None:
    """השנים שנפתחות מראש: מה שביקשו (`<ראשונה>..<אחרונה>`), `none` בלי, ובברירת מחדל שנה לפני התקופה ועד ארבע אחריה."""
    if text and text.strip().lower() == "none":
        return None
    if text:
        first, _, last = text.partition("..")
        if not last:
            raise MigrationError('--years הוא <ראשונה>..<אחרונה>, למשל "2025-2026..2030-2031", או none')
        from moodle import new_folders
        try:
            first, last = new_folders.check_year(first.strip()), new_folders.check_year(last.strip())
        except new_folders.NewFolderError as e:
            raise MigrationError(f"--years: {e}") from None
        if int(last[:4]) < int(first[:4]) or int(last[:4]) - int(first[:4]) > 20:
            raise MigrationError("--years: מהשנה הראשונה לאחרונה, עד 21 שנים.")
        return first, last
    start = int(parse_period(period)[0][:4])
    return f"{start - 1}-{start}", f"{start + 4}-{start + 5}"


def _rewrite_manifests(course_dir: Path, old_course: str, new_prefix: str) -> int:
    """A grading skill package says which assignment it is for ("Linear Algebra/Assignment 1 - Vectors")."""
    changed = 0
    for mf in sorted((course_dir / paths.GRADING_SKILLS).glob(f"*/{MANIFEST}")):
        try:
            m = json.loads(mf.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        where = m.get("assignment")
        if isinstance(m, dict) and isinstance(where, str) and where.startswith(old_course + "/"):
            m["assignment"] = f"{new_prefix}/{where}"
            tmp = mf.with_name(mf.name + ".tmp")
            tmp.write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            os.replace(tmp, mf)
            changed += 1
    return changed


def apply(data: Path, moves: list[Move], period: str, *, data_too: bool = True, log=print) -> list[str]:
    """Does the moves. Returns what it did, for the log file. Stops before the first move on a lock."""
    year, sem = parse_period(period)
    data = Path(data)
    if data_too and (busy := running(data)):
        raise MigrationError("אי אפשר להעביר כשרצה משיכה, העלאה או בדיקה: " + ", ".join(busy))
    before_assignments = len(_assignments(data)) if data_too else 0
    done = []
    for m in moves:
        before = snapshot(m.src)
        m.dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(m.src, m.dst)
        after = snapshot(m.dst)
        if after != before:
            os.replace(m.dst, m.src)  # put it back: nothing changed
            raise MigrationError(f"אחרי ההעברה של {m.src.name} הקבצים לא זהים ({len(before)} לפני, {len(after)} אחרי). "
                                 "החזרתי את התיקייה למקומה ולא נגעתי בשאר.")
        line = f"{m.kind}: {m.src} -> {m.dst}  ({len(after)} קבצים)"
        done.append(line)
        log(line)
        if m.kind == "course":
            n = _rewrite_manifests(m.dst, m.src.name, f"{year}/{sem}")
            if n:
                log(f"   עדכנתי {n} חבילות סקיל")
    if data_too:
        after_assignments = len(_assignments(data))
        if after_assignments != before_assignments:
            raise MigrationError(f"מספר המטלות השתנה: {before_assignments} לפני, {after_assignments} אחרי")
        done.append(f"{after_assignments} מטלות נמצאות במבנה החדש")
        log(done[-1])
    return done


def _assignments(data: Path) -> list[Path]:
    """The assignments before (old layout) or after (new layout): the folders with a details file, both layouts."""
    old = [p.parent for p in data.glob(f"*/*/{paths.INFO}") if not paths.YEAR_FOLDER.fullmatch(p.parent.parent.name)
           and p.parent.parent.name != paths.STATISTICS]
    return old + paths.assignment_dirs(data)


def write_log(data: Path, lines: list[str]) -> Path:
    """A record in the data folder of what moved (folder names only, nothing about a student)."""
    path = Path(data) / f"Migration to periods {datetime.now():%Y-%m-%d %H-%M}.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m tools.migrate_to_periods", description=__doc__.split("\n\n")[0])
    p.add_argument("--period", required=True, help='<שנה>/<סמסטר> שאליו עוברות המטלות הקיימות, למשל "2026-2027/A"')
    p.add_argument("--data", help="תיקיית הנתונים (ברירת מחדל: זו שהמערכת משתמשת בה במחשב הזה)")
    p.add_argument("--work", help="Moodle originals של המחשב הזה (ברירת מחדל: ASSIGNMENT_WORK)")
    p.add_argument("--work-only", action="store_true", help="רק התיקיות המקומיות של המחשב הזה, לא תיקיית הנתונים המשותפת")
    p.add_argument("--years", help="שנים לפתוח מראש, כל אחת עם A, B, C: <ראשונה>..<אחרונה>, למשל 2025-2026..2030-2031. "
                                   "ברירת מחדל: שנה לפני התקופה ועד ארבע אחריה. none = לא לפתוח")
    p.add_argument("--apply", action="store_true", help="מבצע. בלי זה רק מראה מה יזוז")
    args = p.parse_args(argv)
    try:
        if args.data:
            data = Path(args.data)
        else:
            from moodle import shared_folder
            shared_folder.use_for_commands()
            data = paths.data_dir()
        work = Path(args.work) if args.work else paths.work_dir()
        moves, skipped = plan(data, args.period, work if args.work_only else None, data_too=not args.work_only)
        years = None if args.work_only else year_range(args.period, args.years)
        print(f"תיקיית הנתונים: {data}" + (f"\nהתיקייה המקומית: {work}" if args.work_only else ""))
        if not args.apply:
            for m in moves:
                print(f"  {m.kind}: {m.src}\n      -> {m.dst}   ({m.files} קבצים, {m.size / 1e6:.1f} MB)")
            if years:
                print(f"  שנים שייפתחו מראש (כל אחת עם A, B, C): {years[0]} עד {years[1]}")
        if skipped:
            print("נשארות במקומן (לא קורסים): " + ", ".join(skipped))
        if not moves and not years:
            print("אין מה להעביר.")
            return 0
        if not args.apply:
            print("\nזו ריצת ניסיון, שום דבר לא זז. להעברה אמיתית: אותה פקודה עם --apply")
            return 0
        done = apply(data, moves, args.period, data_too=not args.work_only) if moves else []
        if years:
            from moodle import new_folders
            opened = new_folders.open_years(data, *years)
            done.append(f"נפתחו {len(opened)} תקופות מראש ({years[0]} עד {years[1]})")
            print(done[-1])
        if not args.work_only:
            print(f"נכתב: {write_log(data, done)}")
        return 0
    except MigrationError as e:
        print(f"נעצר: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
