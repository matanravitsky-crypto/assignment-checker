"""Who went over which submission, so the team sees what was already looked at.

Every person has one file in the assignment's "Who reviewed what" folder, "<name>.json", and only that person writes it:
    {"0001": "2026-12-21T10:00:00", ...}        number -> when they marked it as gone over
One writer per file means OneDrive never has two versions of a file to merge; everyone reads all the files
(the same way as claims.py). Numbers only, never names of students.
"""

from datetime import datetime
from pathlib import Path

from . import atomic, claims, paths


def _folder(a_dir: Path) -> Path:
    return Path(a_dir) / paths.REVIEWED


def _path(a_dir: Path, who: str) -> Path:
    return _folder(a_dir) / f"{claims.file_name(who)}.json"


def _read(path: Path) -> dict[str, str]:
    data = atomic.read_json(path, {})
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: not a JSON object")
    return {str(n): str(at) for n, at in data.items() if str(n).isdigit()}


def read_all(a_dir: Path) -> dict[str, list[str]]:
    """number -> sorted names of everyone who went over it. A broken or half-synced file is skipped."""
    out: dict[str, set[str]] = {}
    folder = _folder(a_dir)
    if not folder.is_dir():
        return {}
    for path in sorted(folder.glob("*.json")):
        try:
            numbers = _read(path)
        except (OSError, ValueError):
            continue
        for n in numbers:
            out.setdefault(n, set()).add(path.stem)
    return {n: sorted(names) for n, names in sorted(out.items())}


def mine(a_dir: Path, who: str) -> set[str]:
    try:
        return set(_read(_path(a_dir, who)))
    except (OSError, ValueError):
        return set()


def set_seen(a_dir: Path, who: str, numbers: list[str], seen: bool) -> set[str]:
    """Mark the numbers as gone over by me (seen=True) or take the mark back. Returns my numbers afterwards."""
    for n in numbers:
        if not isinstance(n, str) or not n.isdigit():
            raise ValueError(f"מספר עבודה לא תקין: {n!r}")
    path = _path(a_dir, who)
    own = _read(path) if path.exists() else {}  # a file that can't be read raises: a broken read never wipes my marks
    now = datetime.now().isoformat(timespec="seconds")
    new = {**{n: now for n in numbers if seen}, **own} if seen else {n: at for n, at in own.items() if n not in numbers}
    if new != own or not path.exists():
        atomic.write_json_atomic(path, dict(sorted(new.items())), indent=1)
    return set(new)
