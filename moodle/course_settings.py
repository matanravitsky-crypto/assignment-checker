"""The course's settings, saved from the new interface: the grading level, what to ignore, what goes to Moodle,
what the team taught the grader, and free text. Who reads what:
- grading (grading/course_rules.py) reads the level, ignore, learned and free text;
- grades.course_policy reads the Moodle mode (mode() below) for "share": the policy by what was handed in, which grading
  then writes as course_grade, like LA Assignment 0;
- grades.to_moodle uses moodle_grade() below for "fixed" and "table", on the rubric's grade of each row;
- "none" ("רק הערות, בלי ציון"): no grade goes to Moodle (grades.to_moodle blanks every row, except the 100 or 0 of grades.HAND_IN) and the marked PDF
  shows no grade and no points (grading reads feedback_only() below at the start of a run). The team still sees the
  grades on the site and in the statistics.

Every person who saves has one file in the course's "Course settings" folder, "<name>.json", written only by them
(the same way as claims.py), and it holds the whole settings plus "at" and "by". Everyone reads all the files and the
newest one by "at" wins, laid over DEFAULT key by key (the nested dicts "ignore", "moodle" and "free"; lists replace whole).
"""

import copy
import math
from datetime import datetime, timezone
from pathlib import Path

from . import atomic, claims, paths

DEFAULT = {"level": "normal", "ignore": {"calc": False, "copy": False},
           "moodle": {"mode": "grade", "fixed": None, "table": []},
           "learned": [], "free": {"text": ""}}
LEVELS = ("lenient", "normal", "strict")
MODES = ("grade", "fixed", "share", "table", "none")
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


def stored(course_dir: Path) -> dict:
    """The newest saved settings exactly as the file holds them (without "at" and "by"), or {} when nothing was saved: read()
    without the code's DEFAULT laid under it. The fingerprint of the grading material (grade.context_fingerprint) hashes this, so
    a setting that a later version of the code adds does not change it."""
    folder = Path(course_dir) / paths.COURSE_SETTINGS
    newest = None
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        data = atomic.read_json(path, None)
        if not isinstance(data, dict):
            continue
        key = (_when(data.get("at")), path.stem)
        if newest is None or key > newest[0]:
            newest = (key, data)
    return {k: v for k, v in (newest[1] if newest else {}).items() if k not in ("at", "by")}


def _num(v) -> bool:
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


def mode(settings) -> str | None:
    """The Moodle mode of a settings dict (read(), or an assignment's frozen copy), or None when it has none or is not
    a dict. The one place that parses it: an unknown value is returned as it is, and every caller treats it as "grade"."""
    m = settings.get("moodle") if isinstance(settings, dict) else None
    return m.get("mode") if isinstance(m, dict) else None


def moodle_grade(settings: dict, grade: float) -> float | None:
    """What Moodle gets for a work graded `grade`, by the course's setting (settings["moodle"]): "grade" the grade itself;
    "fixed" the fixed number for any grade above 0, else 0; "table" the "to" of the row with the largest "from" not above
    the grade (the grade itself when no row fits); "share" None (the grade is by what was handed in, not computed here);
    "none" None (no grade goes to Moodle at all).
    read() does not validate a file, so a bad one is tolerated: an unknown mode, or a fixed value that is not a number,
    is "grade", and a table row that is not a dict with a numeric from and to is skipped."""
    m = settings.get("moodle") if isinstance(settings, dict) else None
    m = m if isinstance(m, dict) else {}
    mode = m.get("mode")
    if mode in ("share", "none"):
        return None
    if mode == "fixed" and _num(m.get("fixed")):
        return m["fixed"] if grade > 0 else 0
    if mode == "table" and isinstance(m.get("table"), list):
        rows = sorted((r["from"], r["to"]) for r in m["table"]
                      if isinstance(r, dict) and _num(r.get("from")) and _num(r.get("to")))
        fits = [to for frm, to in rows if frm <= grade]
        if fits:
            return fits[-1]
    return grade


def feedback_only(settings) -> bool:
    """True only when the course's Moodle mode is exactly "none": the students get the marked work with its comments,
    with no grade and no points, and no grade goes to Moodle. Anything else, a broken file included, is False."""
    return mode(settings) == "none"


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
