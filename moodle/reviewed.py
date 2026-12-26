"""Who went over which submission, so the team sees what was already looked at.

Every person has one file in the assignment's "Who reviewed what" folder, "<name>.json", and only that person writes it:
    {"0001": "2026-12-21T10:00:00", ...}        number -> when they marked it as gone over
One writer per file means OneDrive never has two versions of a file to merge; everyone reads all the files
(the same way as claims.py). Numbers only, never names of students.

A mark counts for the grade the person saw: when Claude graded the work again after it (its unapproved row has a later
`graded_at`), nobody went over the new grade yet, so read_all and mine leave the mark out until someone marks it again.
A row a person saved in the review is approved, and their own edit never takes their mark away.
"""

from datetime import datetime
from pathlib import Path

from . import atomic, claims, grades, paths


def _folder(a_dir: Path) -> Path:
    return Path(a_dir) / paths.REVIEWED


def _path(a_dir: Path, who: str) -> Path:
    return _folder(a_dir) / f"{claims.file_name(who)}.json"


def _read(path: Path) -> dict[str, str]:
    data = atomic.read_json(path, {})
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: not a JSON object")
    return {str(n): str(at) for n, at in data.items() if str(n).isdigit()}


def _graded(a_dir: Path) -> dict[str, str]:
    """number -> when Claude graded it, for the works whose grade no person saved. Grades that cannot be read now: {}."""
    try:
        rows = grades.read(a_dir)
    except (OSError, ValueError):
        return {}
    return {n: (r.get("graded_at") or "").strip() for n, r in rows.items() if not grades.is_approved(r)}


def _counts(n: str, at: str, graded: dict[str, str]) -> bool:
    return at >= graded.get(grades.number_key(n), "")


def read_all(a_dir: Path) -> dict[str, list[str]]:
    """number -> sorted names of everyone who went over it as it is graded now. A broken or half-synced file is skipped."""
    out: dict[str, set[str]] = {}
    folder = _folder(a_dir)
    if not folder.is_dir():
        return {}
    graded = _graded(a_dir)
    for path in sorted(folder.glob("*.json")):
        try:
            numbers = _read(path)
        except (OSError, ValueError):
            continue
        for n, at in numbers.items():
            if _counts(n, at, graded):
                out.setdefault(n, set()).add(path.stem)
    return {n: sorted(names) for n, names in sorted(out.items())}


def mine(a_dir: Path, who: str) -> set[str]:
    try:
        own = _read(_path(a_dir, who))
    except (OSError, ValueError):
        return set()
    graded = _graded(a_dir)
    return {n for n, at in own.items() if _counts(n, at, graded)}


def set_seen(a_dir: Path, who: str, numbers: list[str], seen: bool) -> set[str]:
    """Mark the numbers as gone over by me (seen=True) or take the mark back. Returns my numbers afterwards."""
    for n in numbers:
        if not isinstance(n, str) or not n.isdigit():
            raise ValueError(f"מספר עבודה לא תקין: {n!r}")
    path = _path(a_dir, who)
    own = _read(path) if path.exists() else {}  # a file that can't be read raises: a broken read never wipes my marks
    if seen:  # a mark that still counts keeps its first time; one from before a new grading gets the time of now
        now, graded = datetime.now().isoformat(timespec="seconds"), _graded(a_dir)
        new = {**own, **{n: now for n in numbers if n not in own or not _counts(n, own[n], graded)}}
    else:
        new = {n: at for n, at in own.items() if n not in numbers}
    if new != own or not path.exists():
        atomic.write_json_atomic(path, dict(sorted(new.items())), indent=1)
    return set(new)
