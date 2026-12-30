"""Who went over which submission, so the team sees what was already looked at.

Every person has one file in the assignment's "Who reviewed what" folder, "<name>.json", and only that person writes it:
    {"0001": "2026-12-21T10:00:00", ...}        number -> when they marked it as gone over
One writer per file means OneDrive never has two versions of a file to merge; everyone reads all the files
(the same way as claims.py). Numbers only, never names of students.

A mark counts for the grade the person saw: when Claude graded the work again after it (its unapproved row has a later
`graded_at`), nobody went over the new grade yet, so read_all and mine leave the mark out until someone marks it again.
A row a person saved in the review is approved, and their own edit never takes their mark away.

The sections of a work are marked the same way, one by one, before the whole work is ("Sections/<name>.json" in that
folder, which an older system does not read):
    {"0001": {"2א": "2026-12-31T10:00:00", ...}, ...}         number -> section -> when I went over it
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


def _sections_path(a_dir: Path, who: str) -> Path:
    return _folder(a_dir) / paths.REVIEWED_SECTIONS / f"{claims.file_name(who)}.json"


def _read_sections(path: Path) -> dict[str, dict[str, str]]:
    data = atomic.read_json(path, {})
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: not a JSON object")
    return {str(n): {str(label): str(at) for label, at in marks.items()}
            for n, marks in data.items() if str(n).isdigit() and isinstance(marks, dict)}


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


def my_sections(a_dir: Path, who: str) -> dict[str, list[str]]:
    """number -> the sections of it I went over, as the work is graded now."""
    try:
        own = _read_sections(_sections_path(a_dir, who))
    except (OSError, ValueError):
        return {}
    graded = _graded(a_dir)
    out = {n: [label for label, at in marks.items() if _counts(n, at, graded)] for n, marks in own.items()}
    return {n: labels for n, labels in out.items() if labels}


def set_sections(a_dir: Path, who: str, number: str, labels: list[str], seen: bool) -> None:
    """Mark sections of one work as gone over by me (seen=True) or take the marks back."""
    if not isinstance(number, str) or not number.isdigit():
        raise ValueError(f"מספר עבודה לא תקין: {number!r}")
    path = _sections_path(a_dir, who)
    with atomic.process_lock(str(path)):    # two quick clicks are two requests at once
        own = _read_sections(path) if path.exists() else {}   # a file that can't be read raises: a broken read never wipes my marks
        now, graded = datetime.now().isoformat(timespec="seconds"), _graded(a_dir)
        marks = {label: at for label, at in own.get(number, {}).items() if _counts(number, at, graded)}
        new = {**{label: now for label in labels}, **marks} if seen else {label: at for label, at in marks.items() if label not in labels}
        if new != own.get(number, {}):
            own = {**own, number: new} if new else {n: m for n, m in own.items() if n != number}
            atomic.write_json_atomic(path, dict(sorted(own.items())), indent=1)
