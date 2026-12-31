"""עלות הבדיקה, מתוך `Grading usage*.jsonl` שכל ריצה של Claude Code כותבת בתיקייה המשותפת (`grading/claude_cli.py`).

מספרים בלבד: ריצות, טוקנים ועלות. העלות היא שווה ערך ל-API, לא חיוב: הבדיקה רצה במנוי של הצוות.
לכל מחשב יש קובץ משלו (`paths.usage_log`). קוראים גם את הקובץ שהיה משותף לכולם ואת העותקים שהסנכרון עשה ממנו, וכל שורה
נספרת פעם אחת גם אם היא בכמה עותקים. קובץ שלא השתנה לא נקרא שוב, גם לא אחרי הפעלה מחדש (`rows`).
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path

from moodle import paths

SAVE_EVERY_S = 600       # what was read is kept on this computer's disk at most this often
_lock = threading.Lock()
_read: dict[str, dict] = {}                 # per folder: {"files": {name: [size, mtime_ns]}, "lines": {line: None}, "saved": when}


def _num(x) -> float:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else 0.0


def _is_rubric(row: dict) -> bool:
    """A run of the rubric engine ("rubric", "rubric-round"...): not a graded work."""
    return str(row.get("purpose") or "").startswith("rubric")


def _kept_file(root: Path) -> Path:
    """Local only, in the work folder: lines of tokens and cost, with no names."""
    return paths.work_dir() / paths.USAGE_CACHE / f"{hashlib.sha1(str(root).encode('utf-8', 'surrogatepass')).hexdigest()}.json"


def _kept(root: Path) -> dict:
    try:
        got = json.loads(_kept_file(root).read_text(encoding="utf-8"))
        return {"files": {str(k): list(v) for k, v in got["files"].items()}, "lines": dict.fromkeys(got["lines"]), "saved": time.monotonic()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"files": {}, "lines": {}, "saved": None}


def _keep(root: Path, got: dict) -> None:
    try:
        f = _kept_file(root)
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f"{f.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"files": got["files"], "lines": list(got["lines"])}), encoding="utf-8")
        os.replace(tmp, f)
        got["saved"] = time.monotonic()
    except OSError:
        pass  # not kept: the next start reads the files again


def rows(root: Path) -> list[dict]:
    """Every run in the folder's logs, each once. Only a file that is new or grew is read; a file that is gone or
    shorter takes its lines with it (everything is read again), so the numbers are always those of the folder."""
    root = Path(root)
    with _lock:
        got = _read.get(str(root)) or _kept(root)
        now = {}
        for f in sorted(root.glob(paths.USAGE_LOGS)):
            try:
                st = f.stat()
            except OSError:
                continue
            now[f.name] = [st.st_size, st.st_mtime_ns]
        if any(name not in now or now[name][0] < sig[0] for name, sig in got["files"].items()):
            got = {"files": {}, "lines": {}, "saved": got["saved"]}
        changed = False
        for name, sig in now.items():
            if got["files"].get(name) == sig:
                continue
            try:
                text = (root / name).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            got["lines"].update(dict.fromkeys(line.strip() for line in text.splitlines()))
            got["files"][name] = sig
            changed = True
        _read[str(root)] = got
        if changed and (got["saved"] is None or time.monotonic() - got["saved"] > SAVE_EVERY_S):
            _keep(root, got)
        lines = list(got["lines"])
    out = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def summary(root: Path) -> dict | None:
    """הסיכום לאתר, או None כשעוד לא נכתבה אף ריצה. ריצות של בניית מחוון לא נספרות בבדיקה: הן לבד, ב-`rubric` (רק כשיש כאלה)."""
    every = rows(root)
    if not every:
        return None
    built = [r for r in every if _is_rubric(r)]
    rubric = {"rubric": {"runs": len(built), "costUsd": round(sum(_num(r.get("cost_usd")) for r in built), 2)}} if built else {}
    graded = [r for r in every if not _is_rubric(r)]
    cost = sum(_num(r.get("cost_usd")) for r in graded)
    read = sum(_num(r.get("cache_read")) for r in graded)
    fresh = sum(_num(r.get("input")) + _num(r.get("cache_write")) for r in graded)
    models: dict[str, dict] = {}
    for r in graded:
        m = models.setdefault(str(r.get("model") or "?"), {"runs": 0, "costUsd": 0.0})
        m["runs"] += 1
        m["costUsd"] += _num(r.get("cost_usd"))
    for m in models.values():
        m["costUsd"] = round(m["costUsd"], 2)
    times = sorted(str(r["at"]) for r in graded if r.get("at"))
    return {"runs": len(graded), "costUsd": round(cost, 2), "avgUsd": round(cost / len(graded), 3) if graded else 0.0,
            "cacheReadShare": round(read / (read + fresh), 2) if read + fresh else None,
            "models": models, "since": times[0] if times else None, "last": times[-1] if times else None, **rubric}


def average(root: Path, purpose: str, model: str | None = None) -> float | None:
    """What one Claude run of this `purpose` ("grade", "rubric"...) cost on average, from the same log and the same de-duplication
    as summary(); None when no run of it has a cost. `model`: only the runs of that model (the default, None, counts every model). The price of one work, shown before a yes (item 21)."""
    costs = [float(r["cost_usd"]) for r in rows(root)
             if r.get("purpose") == purpose and (model is None or r.get("model") == model)
             and isinstance(r.get("cost_usd"), (int, float)) and not isinstance(r.get("cost_usd"), bool)]
    return round(sum(costs) / len(costs), 4) if costs else None
