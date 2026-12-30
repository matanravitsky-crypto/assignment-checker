"""הערה על הערה: אדם מסביר למערכת למה הערה שלה לא טובה (או מה היא פספסה), וההסבר הופך להצעה לכלל של הקורס (מתן, 2026-12-30).

**קובץ אחד לכל כותב**, כמו `remarks` ו-`claims`: `<הקורס>/Learned rule proposals/Notes/<claims.file_name(מי)>.json`,
`{"notes": [...]}`. כל אחד כותב רק את שלו, והקוראים ממזגים. התיקייה נפרדת מקובצי ה"טופל" שלידה (`learned._mark`), כי מערכת
ישנה כותבת אותם מחדש בלי מה שהיא לא מכירה.

הסבר: `{"id", "at", "by", "from": שם המטלה, "q": תווית השאלה, "note": ההערה של המערכת, "why": ההסבר, "missed"?: true, "rule"?: נוסח}`.
`missed`: ההערה היא של האדם, והמערכת לא כתבה אותה. `rule` הוא הנוסח הכללי ש-Claude הציע (`set_rule`; dashboard/new_teach.py), ובלעדיו
נוסח ההצעה הוא ההסבר עצמו. כל טקסט עובר `privacy.scrub` עם השמות של העבודה; מספר העבודה משמש רק לזה ולא נשמר.

`learned.proposals` קוראת מכאן, ומנהל הקורס מקבל או דוחה כמו כל הצעה אחרת.
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from grading import grade
from moodle import atomic, claims, course_settings, paths

from . import privacy
from .remarks import MAX_TEXT, Rejected

FOLDER = "Notes"                                # בתוך `paths.LEARNED_PROPOSALS`
MAX_NOTE = 1000
_NUMBER = re.compile(r"\d{1,6}")


def folder(course_dir: Path) -> Path:
    return Path(course_dir) / paths.LEARNED_PROPOSALS / FOLDER


def _notes(path: Path) -> list[dict]:
    data = atomic.read_json(path, None)
    found = data.get("notes") if isinstance(data, dict) else None
    return [n for n in found if isinstance(n, dict) and n.get("id") and n.get("why")] if isinstance(found, list) else []


def read(course_dir: Path) -> list[dict]:
    """ההסברים של כל הכותבים, לפי הזמן. קובץ שבור או באמצע סנכרון מדולג עד שהוא שלם."""
    base = folder(course_dir)
    every = [n for path in (sorted(base.glob("*.json")) if base.is_dir() else []) for n in _notes(path)]
    return sorted(every, key=lambda n: (str(n.get("at", "")), str(n["id"])))


def _mine(course_dir: Path, who: str) -> Path:
    return folder(course_dir) / f"{claims.file_name(who)}.json"


def _lock(path: Path):
    return atomic.process_lock("taught:" + str(path))


def _whole(path: Path) -> list[dict]:
    """מה שבקובץ שלי, לפני כתיבה עליו. קובץ שקיים ולא נקרא הוא שגיאה: כתיבה הייתה מוחקת את מה שבו."""
    if path.is_file() and not isinstance(atomic.read_json(path, None), dict):
        raise ValueError(f"הקובץ {path.name} קיים ולא נקרא עכשיו. אולי OneDrive עוד מסנכרן אותו: חכו לסנכרון ונסו שוב")
    return _notes(path)


def add(a_dir: Path, who: str, why: str, *, note: str = "", number: str | None = None, q: str | None = None, missed: bool = False) -> dict:
    """רושמת הסבר בקובץ של `who` ומחזירה אותו. אותו הסבר על אותה הערה נרשם פעם אחת (שליחה חוזרת אחרי תשובה שאבדה).
    `remarks.Rejected` כשהתוכן עצמו לא תקין (ריק, ארוך, מספר לא תקין), `ValueError` כשהקובץ שלי לא נקרא: שום דבר לא נכתב."""
    a_dir = Path(a_dir)
    for value, what, most in ((why, "ההסבר", MAX_TEXT), (note, "ההערה", MAX_NOTE), (q or "", "השאלה", 100)):
        if not isinstance(value, str) or len(value.strip()) > most:
            raise Rejected(f"{what}: טקסט של עד {most} תווים")
    if number and not (isinstance(number, str) and _NUMBER.fullmatch(number)):
        raise Rejected("מספר העבודה הוא ספרות בלבד")
    names = grade.student_names(a_dir).get(number, []) if number else []
    clean = lambda text: " ".join(privacy.scrub(text or "", names).split())
    item = {"from": a_dir.name, "q": clean(q), "note": clean(note), "why": clean(why)}
    if not item["why"]:
        raise Rejected("חסר הסבר")
    if missed:
        item["missed"] = True
    path = _mine(a_dir.parent, who)
    with _lock(path):
        mine = _whole(path)
        same = next((n for n in mine if all(n.get(k) == item.get(k) for k in ("from", "q", "note", "why"))), None)
        if same:
            return same
        n = 1 + max([int(m.group(1)) for x in mine if (m := re.search(r"-(\d+)$", str(x["id"])))] or [0])
        item = {"id": f"{path.stem}-{n}", "at": datetime.now().isoformat(timespec="seconds"), "by": who, **item}
        atomic.write_json_atomic(path, {"notes": [*mine, item]})
    return item


def set_rule(course_dir: Path, who: str, id: str, rule: str) -> bool:
    """הנוסח הכללי של ההסבר `id` שלי. False כשאין כזה, או שהנוסח ריק או ארוך מכלל של הקורס: ההסבר נשאר הנוסח."""
    path, rule = _mine(course_dir, who), " ".join(str(rule or "").split())
    if not rule or len(rule) > course_settings.MAX_LEARNED_TEXT:
        return False
    with _lock(path):
        mine = _whole(path)
        found = next((n for n in mine if n["id"] == id), None)
        if found is None:
            return False
        found["rule"] = rule
        atomic.write_json_atomic(path, {"notes": mine})
    return True


def proposals(course_dir: Path) -> list[dict]:
    """ההסברים כהצעות לכללים (הצורה של `learned.proposals`): הנוסח הוא זה ש-Claude הציע, ובלעדיו ההסבר, עד האורך של כלל."""
    return [{"id": f"note:{n['id']}", "kind": "note", "from": str(n.get("from") or ""), "label": str(n.get("q") or ""),
             "by": str(n.get("by") or ""), "note": str(n.get("note") or ""), "why": n["why"], **({"missed": True} if n.get("missed") else {}),
             "text": str(n.get("rule") or n["why"])[:course_settings.MAX_LEARNED_TEXT]} for n in read(course_dir)]
