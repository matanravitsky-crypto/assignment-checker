"""הערות על המחוון: מבדיקה (עריכת ציון שסומנה "זו הערה למחוון"), מעבודות לדוגמה, או שנכתבו במסך המחוון (item 17, Ruling R6).

**קובץ אחד לכל כותב** (כמו `moodle/claims.py`): `פדגוגי/Working notes/Rubric remarks/<claims.file_name(מי)>.json`,
`{"remarks": [...], "handled": {id: מספר סבב}, "handled_at": {id: מתי}, "reopened": {id: מתי}}`. כל אחד כותב רק את הקובץ
שלו, כך ש-OneDrive אף פעם לא ממזג שתי גרסאות של קובץ; הקוראים ממזגים את כל הקבצים. "טופלה" נרשמת בקובץ של **המטפל** (מי
שכינס את הסבב), לא בקובץ של הכותב.

**פתיחה מחדש** (Ruling F3-discard-remarks): זריקת טיוטה מחזירה את ההערות שסבבים שלה טיפלו בהן (`rubric/rounds.discard`).
היא נרשמת ב-`reopened` בקובץ של **מי שזורק** (`reopen`), אף פעם לא בקובץ של אדם אחר. מה שקובע הוא **האירוע האחרון של כל
הערה בכל הקבצים** (`read`): "טופלה" (`handled_at`) או "נפתחה מחדש" (`reopened`), לפי הזמן; בזמן שווה הפתיחה מחדש קובעת.
"טופלה" מקובץ מלפני הכלל (בלי `handled_at`) ישנה מכל פתיחה מחדש. אישור טיוטה לא פותח מחדש כלום.

הערה: `{"id", "at", "by", "text", "number"?, "q"?, "letter"?, "source": "review" | "sample" | "rubric"}`. הטקסט עד
`MAX_TEXT` תווים ועובר `privacy.scrub` עם השמות של העבודה שההערה עליה (הטבלה של המפתח), מיילים ומספרי זהות (Ruling C5).

הוספת הערה כותבת רק את הקובץ של הכותב (מחוץ ל-`Draft/`) ולכן בלי נעילת הטיוטה: רק `Conflict` מסרבת. סימון "טופלה" תחת `draft.writing`: `Busy` (מי ומאז מתי) כשמחשב אחר מחזיק נעילה טרייה, `Conflict` כש-OneDrive השאיר עותק מתנגש
(של הקבצים של המחוון או של תיקיית ההערות עצמה). קריאה לא נועלת.
"""
from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timedelta
from pathlib import Path

from grading import grade
from moodle import atomic, claims

from . import draft, privacy

FOLDER = "Rubric remarks"                       # בתוך `Working notes`
SOURCES = ("review", "sample", "rubric")
MAX_TEXT = 1000
REMOVED = 0                                     # "סבב" של הערה שאדם הסיר (הסבבים מתחילים ב-1)
_NUMBER = re.compile(r"\d{1,6}")                # מספר עבודה, לא מספר זהות (8 ספרות ויותר נמחקים בכל טקסט)
_LABEL_MAX = 100


class Rejected(ValueError):
    """A remark whose own content is refused (empty after the scrub, too long, a bad question, number or source): resending the same
    text can never work. The server answers it with `kind: "content"`; an unreadable remarks file is a plain ValueError (may pass)."""


def folder(a_dir: Path) -> Path:
    return draft.notes_dir(Path(a_dir)) / FOLDER


_MAPS = ("handled", "handled_at", "reopened")   # {id: ...} of a writer's file
_last_stamp = ""
_stamp_guard = threading.Lock()


def _stamp() -> str:
    """The time of a handled or reopened event, to the microsecond and never earlier than the last one of this process: a reopen right
    after a handled mark (or the other way) is always the later event."""
    global _last_stamp
    with _stamp_guard:
        now = datetime.now()
        if _last_stamp and now.isoformat(timespec="microseconds") <= _last_stamp:
            now = datetime.fromisoformat(_last_stamp) + timedelta(microseconds=1)
        _last_stamp = now.isoformat(timespec="microseconds")
        return _last_stamp


def _read_file(path: Path) -> dict:
    """קובץ של כותב: {"remarks": [...], "handled": {...}, "handled_at": {...}, "reopened": {...}}. קובץ שקיים ולא נקרא הוא
    שגיאה (כתיבה עליו הייתה מוחקת הערות)."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise ValueError(f"קובץ ההערות {path.name} קיים ולא נקרא עכשיו ({type(e).__name__}). אולי OneDrive עוד מסנכרן אותו: "
                         "חכו לסנכרון ונסו שוב") from e
    if (not isinstance(raw, dict) or not isinstance(raw.get("remarks", []), list)
            or not all(isinstance(raw.get(key, {}), dict) for key in _MAPS)):
        raise ValueError(f"קובץ ההערות {path.name} אינו בפורמט הנכון: מישהו צריך לבדוק אותו")
    return {"remarks": [r for r in raw.get("remarks", []) if isinstance(r, dict)], **{key: dict(raw.get(key, {})) for key in _MAPS}}


def _files(a_dir: Path) -> list[Path]:
    base = folder(a_dir)
    return sorted(base.glob("*.json"), key=lambda p: p.name) if base.is_dir() else []


def _file_lock(a_dir: Path):
    """The process lock around read-modify-write of a writer's file (add and mark_handled may write the same file from two threads)."""
    return atomic.process_lock("remarks:" + str(folder(a_dir).resolve()))


def _mine(a_dir: Path, who: str) -> tuple[Path, dict]:
    path = folder(a_dir) / f"{claims.file_name(who)}.json"
    return path, (_read_file(path) if path.is_file() else {"remarks": [], **{key: {} for key in _MAPS}})


def read(a_dir: Path) -> tuple[list[dict], dict]:
    """(כל ההערות של כל הכותבים לפי הזמן, מה שטופל: id -> מספר סבב), ממוזג מכל הקבצים. הערה טופלה כשהאירוע האחרון שלה בכל
    הקבצים הוא "טופלה" (ולא "נפתחה מחדש"; בזמן שווה הפתיחה קובעת, ו"טופלה" בלי זמן ישנה מכולם); כמה "טופלה" באותו זמן: הסבב
    הראשון. `ValueError` בעברית כשקובץ לא נקרא."""
    remarks: list[dict] = []
    latest: dict = {}                   # id -> (when, 0 handled | 1 reopened, round)
    for path in _files(Path(a_dir)):
        got = _read_file(path)
        remarks += got["remarks"]
        events = [(id, str(got["handled_at"].get(id) or ""), 0, n) for id, n in got["handled"].items()]
        events += [(id, str(at or ""), 1, None) for id, at in got["reopened"].items()]
        for id, at, kind, n in events:
            old = latest.get(id)
            if old is None or (at, kind) > old[:2]:
                latest[id] = (at, kind, n)
            elif (at, kind) == old[:2] and kind == 0 and isinstance(n, int) and isinstance(old[2], int):
                latest[id] = (at, kind, min(old[2], n))
    remarks.sort(key=lambda r: (str(r.get("at", "")), str(r.get("id", ""))))
    return remarks, {id: n for id, (_, kind, n) in latest.items() if kind == 0}


def open_remarks(a_dir: Path) -> list[dict]:
    """ההערות שעוד לא טופלו בסבב, מכל הכותבים, לפי הזמן."""
    remarks, handled = read(a_dir)
    return [r for r in remarks if r.get("id") not in handled]


def _label(value, what: str, names) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str) or len(value.strip()) > _LABEL_MAX:
        raise Rejected(f"{what} של ההערה אינו טקסט קצר")
    return privacy.scrub(value.strip(), names) or None


def add(a_dir: Path, who: str, text: str, *, number: str | None = None, q: str | None = None, letter: str | None = None,
        source: str = "rubric") -> dict:
    """רושמת הערה בקובץ של `who` ומחזירה אותה. הטקסט (עד `MAX_TEXT` תווים) מנוקה משמות העבודה `number`, ממיילים ומספרי זהות.
    `ValueError` (טקסט ריק או ארוך, מקור או מספר לא תקינים, קובץ שלא נקרא), `draft.Conflict` (עותק מתנגש בתיקיית ההערות): שום דבר לא נכתב. אין `Busy`: לא נעילת הטיוטה."""
    a_dir = Path(a_dir)
    if source not in SOURCES:
        raise Rejected("מקור ההערה לא מוכר: " + ", ".join(SOURCES))
    if not isinstance(who, str) or not who.strip():
        raise Rejected("חסר שם של מי שכותב")
    if not isinstance(text, str) or not text.strip():
        raise Rejected("חסר טקסט להערה")
    if len(text.strip()) > MAX_TEXT:
        raise Rejected(f"ההערה ארוכה מדי: עד {MAX_TEXT} תווים")
    if number is not None and number != "" and not (isinstance(number, str) and _NUMBER.fullmatch(number)):
        raise Rejected("מספר העבודה הוא ספרות בלבד")
    number = number or None
    names = grade.student_names(a_dir).get(number, []) if number else []
    clean = privacy.scrub(text.strip(), names).strip()
    if not clean:
        raise Rejected("אחרי הסרת פרטים של אדם לא נשאר טקסט להערה")
    remark = {"at": datetime.now().isoformat(timespec="seconds"), "by": who.strip(), "text": clean, "source": source}
    for key, value, what in (("number", number, "מספר"), ("q", q, "השאלה"), ("letter", letter, "הסעיף")):
        got = value if key == "number" else _label(value, what, names)
        if got:
            remark[key] = got
    # R6 (T10-remark-lock): only the writer's own file in `Rubric remarks/`, outside `Draft/`, so no draft lock: a build, a round or an
    # approve on any computer never refuses a remark; only a conflict copy in this folder (or an unreadable own file) does
    with _file_lock(a_dir):
        copies = draft.conflict_copies(folder(a_dir))
        if copies:
            raise draft.Conflict(copies)
        path, mine = _mine(a_dir, who)
        n = 1 + max([int(m.group(1)) for r in mine["remarks"] if (m := re.search(r"-(\d+)$", str(r.get("id", ""))))] or [0])
        remark = {"id": f"{claims.file_name(who)}-{n}", **remark}
        mine["remarks"].append(remark)
        atomic.write_json_atomic(path, mine)
    return remark


def mark_handled(a_dir: Path, who: str, ids: list[str], round_no: int) -> None:
    """רושמת בקובץ של המטפל (`who`) שההערות `ids` טופלו בסבב `round_no`: הן יוצאות מ-`open_remarks` אצל כולם. הקובץ של
    הכותב לא נוגע. חייבת לרוץ תחת `draft.writing` (ואם הקורא מחזיק את המטלה, בחוט שלו)."""
    a_dir = Path(a_dir)
    with draft.writing(a_dir), _file_lock(a_dir):
        copies = draft.conflict_copies(folder(a_dir))
        if copies:
            raise draft.Conflict(copies)
        path, mine = _mine(a_dir, who)
        at = _stamp()
        for id in ids:
            mine["handled"][str(id)] = round_no
            mine["handled_at"][str(id)] = at
            mine["reopened"].pop(str(id), None)
        atomic.write_json_atomic(path, mine)


def remove(a_dir: Path, who: str, id: str) -> None:
    """מסירה הערה פתוחה שנכתבה בטעות: "טופלה" בסבב `REMOVED` בקובץ של `who`. מה שנכתב נשאר בקובץ של הכותב, ואף סבב לא פותח
    אותה מחדש. הערה שכבר לא פתוחה (מישהו הקדים) נשארת כמו שהיא. `ValueError` כשאין הערה כזו; `Busy` / `Conflict` כמו `mark_handled`."""
    every, handled = read(a_dir)
    if id not in {r.get("id") for r in every}:
        raise ValueError("אין הערה כזו על המחוון")
    if id not in handled:
        mark_handled(a_dir, who, [id], REMOVED)


def reopen(a_dir: Path, who: str, ids: list[str]) -> None:
    """רושמת בקובץ של `who` (מי שזורק את הטיוטה) שההערות `ids` נפתחו מחדש: הן חוזרות ל-`open_remarks` אצל כולם, גם כשקובץ
    של אדם אחר אומר שטופלו (אירוע מאוחר יותר). קובץ של אדם אחר לא נוגע. תחת `draft.writing` כמו `mark_handled`: `Busy`,
    `Conflict` (עותק מתנגש בתיקיית ההערות) ו-`ValueError` (הקובץ של `who` לא נקרא): שום דבר לא נכתב."""
    a_dir = Path(a_dir)
    ids = [str(i) for i in ids]
    if not ids:
        return
    with draft.writing(a_dir), _file_lock(a_dir):
        copies = draft.conflict_copies(folder(a_dir))
        if copies:
            raise draft.Conflict(copies)
        path, mine = _mine(a_dir, who)
        at = _stamp()
        for id in ids:
            mine["handled"].pop(id, None)
            mine["handled_at"].pop(id, None)
            mine["reopened"][id] = at
        atomic.write_json_atomic(path, mine)
