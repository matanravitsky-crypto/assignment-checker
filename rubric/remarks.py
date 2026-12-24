"""הערות על המחוון: מבדיקה (עריכת ציון שסומנה "זו הערה למחוון"), מעבודות לדוגמה, או שנכתבו במסך המחוון (item 17, Ruling R6).

**קובץ אחד לכל כותב** (כמו `moodle/claims.py`): `פדגוגי/Working notes/Rubric remarks/<claims.file_name(מי)>.json`,
`{"remarks": [...], "handled": {id: מספר סבב}}`. כל אחד כותב רק את הקובץ שלו, כך ש-OneDrive אף פעם לא ממזג שתי גרסאות של
קובץ; הקוראים ממזגים את כל הקבצים. "טופלה" נרשמת בקובץ של **המטפל** (מי שכינס את הסבב), לא בקובץ של הכותב.

הערה: `{"id", "at", "by", "text", "number"?, "q"?, "letter"?, "source": "review" | "sample" | "rubric"}`. הטקסט עד
`MAX_TEXT` תווים ועובר `privacy.scrub` עם השמות של העבודה שההערה עליה (הטבלה של המפתח), מיילים ומספרי זהות (Ruling C5).

הוספת הערה כותבת רק את הקובץ של הכותב (מחוץ ל-`Draft/`) ולכן בלי נעילת הטיוטה: רק `Conflict` מסרבת. סימון "טופלה" תחת `draft.writing`: `Busy` (מי ומאז מתי) כשמחשב אחר מחזיק נעילה טרייה, `Conflict` כש-OneDrive השאיר עותק מתנגש
(של הקבצים של המחוון או של תיקיית ההערות עצמה). קריאה לא נועלת.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from grading import grade
from moodle import atomic, claims

from . import draft, privacy

FOLDER = "Rubric remarks"                       # בתוך `Working notes`
SOURCES = ("review", "sample", "rubric")
MAX_TEXT = 1000
_NUMBER = re.compile(r"\d{1,6}")                # מספר עבודה, לא מספר זהות (8 ספרות ויותר נמחקים בכל טקסט)
_LABEL_MAX = 100


class Rejected(ValueError):
    """A remark whose own content is refused (empty after the scrub, too long, a bad question, number or source): resending the same
    text can never work. The server answers it with `kind: "content"`; an unreadable remarks file is a plain ValueError (may pass)."""


def folder(a_dir: Path) -> Path:
    return draft.notes_dir(Path(a_dir)) / FOLDER


def _read_file(path: Path) -> dict:
    """קובץ של כותב: {"remarks": [...], "handled": {...}}. קובץ שקיים ולא נקרא הוא שגיאה (כתיבה עליו הייתה מוחקת הערות)."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise ValueError(f"קובץ ההערות {path.name} קיים ולא נקרא עכשיו ({type(e).__name__}). אולי OneDrive עוד מסנכרן אותו: "
                         "חכו לסנכרון ונסו שוב") from e
    if not isinstance(raw, dict) or not isinstance(raw.get("remarks", []), list) or not isinstance(raw.get("handled", {}), dict):
        raise ValueError(f"קובץ ההערות {path.name} אינו בפורמט הנכון: מישהו צריך לבדוק אותו")
    return {"remarks": [r for r in raw.get("remarks", []) if isinstance(r, dict)], "handled": dict(raw.get("handled", {}))}


def _files(a_dir: Path) -> list[Path]:
    base = folder(a_dir)
    return sorted(base.glob("*.json"), key=lambda p: p.name) if base.is_dir() else []


def _file_lock(a_dir: Path):
    """The process lock around read-modify-write of a writer's file (add and mark_handled may write the same file from two threads)."""
    return atomic.process_lock("remarks:" + str(folder(a_dir).resolve()))


def _mine(a_dir: Path, who: str) -> tuple[Path, dict]:
    path = folder(a_dir) / f"{claims.file_name(who)}.json"
    return path, (_read_file(path) if path.is_file() else {"remarks": [], "handled": {}})


def read(a_dir: Path) -> tuple[list[dict], dict]:
    """(כל ההערות של כל הכותבים לפי הזמן, מה שטופל: id -> מספר סבב), ממוזג מכל הקבצים. `ValueError` בעברית כשקובץ לא נקרא."""
    remarks: list[dict] = []
    handled: dict = {}
    for path in _files(Path(a_dir)):
        got = _read_file(path)
        remarks += got["remarks"]
        for id, n in got["handled"].items():
            handled[id] = min(handled[id], n) if id in handled and isinstance(n, int) and isinstance(handled[id], int) else n
    remarks.sort(key=lambda r: (str(r.get("at", "")), str(r.get("id", ""))))
    return remarks, handled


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
        for id in ids:
            mine["handled"][str(id)] = round_no
        atomic.write_json_atomic(path, mine)
