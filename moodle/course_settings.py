"""The course's settings, saved from the new interface: the grading level, what to ignore, what goes to Moodle,
what the team taught the grader, and free text. Stored and shown only: grading does not read them yet.

Every person who saves has one file in the course's "Course settings" folder, "<name>.json", written only by them
(the same way as claims.py), and it holds the whole settings plus "at" and "by". Everyone reads all the files and the
newest one by "at" wins, laid over DEFAULT key by key (the nested dicts "ignore", "moodle" and "free"; lists replace whole).
"""

import copy
from datetime import datetime, timezone
from pathlib import Path

from . import atomic, claims, paths

DEFAULT = {"level": "normal", "ignore": {"calc": False, "copy": False},
           "moodle": {"mode": "grade", "fixed": None, "table": []},
           "learned": [], "free": {"text": ""}}
LEVELS = ("lenient", "normal", "strict")
MODES = ("grade", "fixed", "share", "table")
_NESTED = ("ignore", "moodle", "free")
MAX_LEARNED, MAX_LEARNED_TEXT, MAX_FREE_TEXT = 200, 500, 5000


def _path(course_dir: Path, who: str) -> Path:
    return Path(course_dir) / paths.COURSE_SETTINGS / f"{claims.file_name(who)}.json"


def _overlay(base: dict, top: dict) -> dict:
    """base with top's values laid over it; the nested dicts key by key, everything else whole. top's unknown keys are ignored."""
    out = copy.deepcopy(base)
    for key in base:
        if key not in top:
            continue
        if key in _NESTED and isinstance(top[key], dict):
            out[key] = {**out[key], **{k: copy.deepcopy(v) for k, v in top[key].items() if k in out[key]}}
        else:
            out[key] = copy.deepcopy(top[key])
    return out


_OLDEST = datetime.min.replace(tzinfo=timezone.utc)


def _when(at) -> datetime:
    """"at" as an aware time, to compare. Naive = local time. Unparseable = the oldest, so a bad file never wins or raises."""
    try:
        return datetime.fromisoformat(str(at)).astimezone()
    except (ValueError, TypeError, OverflowError, OSError):
        return _OLDEST


def read(course_dir: Path) -> dict:
    """DEFAULT with the newest saved settings over it, plus "at" and "by" (None when nothing was saved)."""
    folder = Path(course_dir) / paths.COURSE_SETTINGS
    newest = None
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        data = atomic.read_json(path, None)
        if not isinstance(data, dict):  # broken or half-synced: skip it until it is whole
            continue
        key = (_when(data.get("at")), path.stem)
        if newest is None or key > newest[0]:
            newest = (key, data)
    if newest is None:
        return {**copy.deepcopy(DEFAULT), "at": None, "by": None}
    data = newest[1]
    return {**_overlay(DEFAULT, data), "at": data.get("at") or None, "by": data.get("by") or None}


def _number(v, what: str) -> None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 100:
        raise ValueError(f"{what}: צריך להיות מספר בין 0 ל-100")


def _validate(s: dict) -> dict:
    if s["level"] not in LEVELS:
        raise ValueError("רמת הבדיקה לא תקינה: " + " / ".join(LEVELS))
    for k, v in s["ignore"].items():
        if not isinstance(v, bool):
            raise ValueError(f"ההגדרה ״התעלמות״ ({k}) צריכה להיות כן או לא")
    m = s["moodle"]
    if m["mode"] not in MODES:
        raise ValueError("מצב ההעלאה למודל לא תקין: " + " / ".join(MODES))
    if m["fixed"] is not None:
        _number(m["fixed"], "הציון הקבוע")
    if not isinstance(m["table"], list):
        raise ValueError("טבלת ההמרה צריכה להיות רשימה")
    rows = []
    for row in m["table"]:
        if not isinstance(row, dict) or set(row) != {"from", "to"}:
            raise ValueError("כל שורה בטבלת ההמרה צריכה להכיל ״from״ ו-״to״ בלבד")
        _number(row["from"], "ציון בטבלה (from)")
        _number(row["to"], "ציון בטבלה (to)")
        rows.append({"from": row["from"], "to": row["to"]})
    m["table"] = sorted(rows, key=lambda r: (r["from"], r["to"]))
    if not isinstance(s["learned"], list):
        raise ValueError("רשימת מה שנלמד צריכה להיות רשימה")
    if len(s["learned"]) > MAX_LEARNED:
        raise ValueError(f"יש יותר מדי פריטים ברשימת מה שנלמד (עד {MAX_LEARNED})")
    for item in s["learned"]:
        if (not isinstance(item, dict) or set(item) != {"text", "at", "by"}
                or not all(isinstance(item[k], str) for k in item)):
            raise ValueError("כל פריט ב״מה שנלמד״ צריך להכיל טקסט, זמן ושם, ובלבד")
        if len(item["text"]) > MAX_LEARNED_TEXT:
            raise ValueError(f"פריט ב״מה שנלמד״ ארוך מדי (עד {MAX_LEARNED_TEXT} תווים)")
    if not isinstance(s["free"]["text"], str) or len(s["free"]["text"]) > MAX_FREE_TEXT:
        raise ValueError(f"הטקסט החופשי חייב להיות טקסט של עד {MAX_FREE_TEXT} תווים")
    return s


def save(course_dir: Path, who: str, settings: dict) -> dict:
    """Validate the whole settings (keys left out come from DEFAULT) and write them as my file. Returns read()."""
    if not isinstance(settings, dict):
        raise ValueError("ההגדרות צריכות להיות אובייקט")
    extra = set(settings) - set(DEFAULT) - {"at", "by"}  # "at" and "by" come back with read(): they are replaced
    if extra:
        raise ValueError("הגדרות לא מוכרות: " + ", ".join(sorted(map(str, extra))))
    for key in _NESTED:
        if key in settings:
            if not isinstance(settings[key], dict):
                raise ValueError(f"ההגדרה ״{key}״ צריכה להיות אובייקט")
            unknown = set(settings[key]) - set(DEFAULT[key])
            if unknown:
                raise ValueError(f"ערכים לא מוכרים ב״{key}״: " + ", ".join(sorted(map(str, unknown))))
    full = _validate(_overlay(DEFAULT, settings))
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    atomic.write_json_atomic(_path(course_dir, who), {**full, "at": now, "by": who}, indent=1)
    return read(course_dir)
