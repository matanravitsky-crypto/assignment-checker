"""הטיוטה של המחוון, הנעילה שלה והגנה על עותקים מתנגשים של OneDrive.

המחוון המאושר יושב ב-`פדגוגי/` (`Rubric.md`, `Rubric.pdf`, `Working notes/rubric.json`...) ובדיקה שולחת ל-Claude רק את
הקבצים שבראש `פדגוגי/`. הטיוטה היא עותק עבודה ב-`פדגוגי/Working notes/Draft/`: שום דבר ממנה לא נשלח לבדיקה עד
שהמסירה מחליפה בה את המאושר.

**נעילה**: ריצת מחוון אחת בכל פעם לכל מטלה, בכל המחשבים: `Working notes/Rubric run in progress.txt`, כמו בסקיל
rubric-builder ("<שם> (<מחשב>) <שעה>", צעיר מ-24 שעות = ריצה) וכמו `moodle/lock.py` ("<משתמש> (<מחשב>) pid=N").
`holding` לוקחת אותה לכל ריצה (עבודת רקע), `writing` היא כל כתיבה לקבצי המחוון: היא נעצרת (`Busy`) כשמחשב אחר מחזיק
נעילה טרייה או כשחוט אחר במחשב הזה מחזיק אותה, ונעצרת (`Conflict`) כש-OneDrive השאיר עותק מתנגש, ואז כותבים בנעילה של
התהליך (`atomic.process_lock`) כדי ששני חוטים לא יכתבו יחד.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from moodle import atomic, lock, paths

LOCK_MINUTES = 24 * 60            # הכלל של הסקיל: נעילה צעירה מ-24 שעות היא ריצה
STATE = "State.json"              # בתיקיית הטיוטה: באיזה שלב היא, מי פתח אותה ומה נבנה ממנה
DELIVERED = "- נמסר"              # בתחילת שורה ביומן השינויים: מסירה (rubric/deliver.py)
APPROVED = "approved"             # ושורת אישור: "מאושר", או כמו ש-actions.rubric_file_state מכיר
AGENTS = "Agents"
SOURCE = "Source"                 # בתיקיית הטיוטה: הקובץ המקורי של מחוון מיובא (rubric/importing.py)
EARLIER = "Earlier drafts"        # ב-`Working notes`: טיוטה שהוזזה הצידה (`set_aside`), תיקייה לכל אחת לפי הזמן
FINDINGS = "findings.md"
SOLUTIONS = "Solutions.md"
METHODS = "Solution methods.md"

# עותק מתנגש של OneDrive: "<שם>-<מחשב>.<סיומת>" כשה"<שם>.<סיומת>" קיים בתיקייה. עותק משלנו של הכלל שב-
# datastore/doctor.py (datastore מעל החלק הזה ואסור לייבא ממנו); tests/integration/test_rubric_conflicts.py משווה ביניהם
_CONFLICT = re.compile(r"^(?P<base>.+?)-(?P<pc>[A-Za-z0-9][A-Za-z0-9_]{1,30}(?:-[A-Za-z0-9_]{1,30})*)(?P<ext>\.[A-Za-z0-9]{1,8})$")
# הסוף של טקסט נעילה שהסקיל כתב: תאריך ו/או שעה אחרי "<שם> (<מחשב>)"
_DATE = r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}[./]\d{2,4})"
_TIME = r"\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"
_TIME_SUFFIX = re.compile(rf"\s+(?:{_DATE}(?:[ T]{_TIME})?|{_TIME})\s*$")

_guard = threading.Lock()
_HELD: dict[str, int] = {}                 # תיקיית מטלה -> החוט במחשב הזה שמחזיק את הנעילה
_inside = threading.local()                # כתיבות מקוננות של אותו חוט (writing בתוך writing)


class Busy(Exception):
    """ריצת מחוון אחרת מחזיקה את המטלה: `who` ("שם (מחשב)", בלי pid ובלי שעה) ו-`since` (מתי התעדכנה הנעילה)."""

    def __init__(self, who: str, since: datetime):
        super().__init__(f"ריצת מחוון של {who} מחזיקה את המטלה מאז {since:%H:%M}")
        self.who = who
        self.since = since


class Conflict(Exception):
    """OneDrive השאיר עותק מתנגש בתיקיית המחוון: `names` שמות הקבצים. אדם ממזג ומוחק אותם לפני שכותבים."""

    def __init__(self, names: list[str]):
        super().__init__("עותק מתנגש של OneDrive בתיקיית המחוון: " + ", ".join(names))
        self.names = names


def pedagogy_dir(a_dir: Path) -> Path:
    for name in paths.PEDAGOGY:
        if (a_dir / name).is_dir():
            return a_dir / name
    return a_dir / paths.PEDAGOGY[1]


def notes_dir(a_dir: Path) -> Path:
    return pedagogy_dir(a_dir) / paths.RUBRIC_NOTES


def draft_dir(a_dir: Path) -> Path:
    return notes_dir(a_dir) / paths.RUBRIC_DRAFT


def _key(a_dir: Path) -> str:
    return str(Path(a_dir).resolve())


def _who(text: str) -> str:
    """מי מחזיק, בלי שעה בסוף (הסקיל כותב אותה)."""
    return _TIME_SUFFIX.sub("", text).strip() or lock.SOMEONE_ELSE


def busy(a_dir: Path) -> tuple[str, datetime] | None:
    """(מי, מאז מתי) כשנעילה טרייה של מחשב או תהליך אחר מחזיקה את המטלה, אחרת None."""
    held = lock.holder(notes_dir(a_dir) / paths.RUBRIC_LOCK, LOCK_MINUTES)
    return (_who(held[0]), held[1]) if held else None


@contextmanager
def holding(a_dir: Path):
    """ריצה של מחוון (עבודת רקע) מחזיקה את המטלה: לוקחת את קובץ הנעילה, ובסוף מוחקת אותו גם כשהריצה נכשלה. נותנת את
    נתיב הנעילה (ל-`keep`). `Busy` כשמישהו אחר מחזיק, או חוט אחר במחשב הזה. אותו חוט שמבקש שוב מקבל את אותה נעילה."""
    key, me = _key(a_dir), threading.get_ident()
    folder = notes_dir(a_dir)
    with _guard:
        owner = _HELD.get(key)
        if owner is not None and owner != me:
            raise Busy(lock.me(), datetime.now())
        nested = owner == me
        _HELD[key] = me
    if nested:
        yield folder / paths.RUBRIC_LOCK
        return
    try:
        folder.mkdir(parents=True, exist_ok=True)
        try:
            taken = lock.take(folder, paths.RUBRIC_LOCK, LOCK_MINUTES)
        except lock.Locked as e:
            raise Busy(_who(e.who), e.since) from e
        try:
            yield taken
        finally:
            try:
                taken.unlink()
            except OSError:
                pass
    finally:
        with _guard:
            _HELD.pop(key, None)


def keep(lock_path: Path) -> None:
    """ריצה ארוכה מרעננת את הנעילה שלה, כדי שלא תיחשב תקועה."""
    lock.refresh(lock_path)


def conflict_copies(folder: Path) -> list[str]:
    """שמות הקבצים בתיקייה שהם עותק מתנגש של OneDrive ("<שם>-<מחשב>.<סיומת>" כשה"<שם>.<סיומת>" קיים)."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    names = {p.name for p in folder.iterdir()}
    out = []
    for p in sorted(folder.iterdir(), key=lambda x: x.name):
        m = _CONFLICT.match(p.name) if p.is_file() else None
        if m and (m.group("base") + m.group("ext")) in names:
            out.append(p.name)
    return out


@contextmanager
def writing(a_dir: Path):
    """כל כתיבה לקבצי המחוון עוברת כאן. `Busy` כשמחשב אחר מחזיק נעילה טרייה או חוט אחר כאן מחזיק אותה, `Conflict`
    כשיש עותק מתנגש ב-`Working notes` או ב-`Draft`; אחרת כותבים בנעילת התהליך. אותו חוט יכול להקנן."""
    key, me = _key(a_dir), threading.get_ident()
    depth = getattr(_inside, "depth", None)
    if depth is None:
        depth = _inside.depth = {}
    if depth.get(key):
        depth[key] += 1
        try:
            yield
        finally:
            depth[key] -= 1
        return
    with _guard:
        owner = _HELD.get(key)
    if owner is not None and owner != me:
        raise Busy(lock.me(), datetime.now())
    other = busy(a_dir)
    if other:
        raise Busy(*other)
    copies = sorted(set(conflict_copies(notes_dir(a_dir)) + conflict_copies(draft_dir(a_dir))))
    if copies:
        raise Conflict(copies)
    try:
        with atomic.process_lock(str(notes_dir(a_dir).resolve())):
            depth[key] = 1
            try:
                yield
            finally:
                depth.pop(key, None)
    except atomic.LockTimeout as e:
        raise Busy(lock.me(), datetime.now()) from e


def read_state(a_dir: Path) -> dict | None:
    """מצב הטיוטה (`Draft/State.json`), או None כשאין קובץ כזה. קובץ שקיים ולא נקרא עכשיו (OneDrive מחליף אותו,
    JSON שבור) הוא שגיאה, לא "אין טיוטה": ValueError בעברית."""
    path = draft_dir(a_dir) / STATE
    if not path.exists():
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise ValueError(f"{STATE} בתיקיית הטיוטה קיים ולא נקרא עכשיו ({type(e).__name__}). אולי OneDrive עוד מסנכרן אותו: "
                         "חכו לסנכרון ונסו שוב, ואם זה נשאר, מישהו צריך לבדוק את הקובץ או לזרוק את הטיוטה") from e
    if not isinstance(state, dict):
        raise ValueError(f"{STATE} בתיקיית הטיוטה אינו אובייקט JSON. מישהו צריך לבדוק את הקובץ או לזרוק את הטיוטה")
    return state


def approved_after_delivery(a_dir: Path) -> bool | None:
    """האם המחוון שנמסר אחרון מאושר. מאושר = יש שורת אישור (`- מאושר (<מי>, <תאריך>)`) אחרי שורת "נמסר" האחרונה, או ששורת ה-"- "
    האחרונה שממש לפני שורת "נמסר" האחרונה היא שורת אישור (התוכן שנמסר הוא התוכן המאושר: הסקיל בצ'אט כותב "מאושר" ואז
    מוסר בדיוק אותו, ו-`deliver` מוסיף "- נמסר" אחריו; כל שינוי, בכל אחת מהדרכים, כותב שורה ליומן, ולכן שינוי אחרי אישור שובר
    את הצמידות). כל מסירה כותבת `- נמסר (<מי>, <תאריך>)` (rubric/deliver.py). None כשאין ביומן אף שורת "נמסר" (או אין יומן):
    אז המצב הוא מה ש-actions.rubric_file_state אומר."""
    log = notes_dir(a_dir) / paths.RUBRIC_LOG
    try:
        lines = [l for l in log.read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.startswith("- ")]
    except OSError:
        return None
    delivered = [i for i, l in enumerate(lines) if l.startswith(DELIVERED)]
    if not delivered:
        return None

    def approval(line: str) -> bool:
        return APPROVED in line.lower() or "מאושר" in line
    last = delivered[-1]
    return any(approval(l) for l in lines[last + 1:]) or (last > 0 and approval(lines[last - 1]))


def write_state(a_dir: Path, **fields) -> dict:
    """מוסיף שדות למצב הטיוטה (ויוצר אותו), ומחזיר את המצב השלם."""
    with writing(a_dir):
        state = read_state(a_dir) or {}
        state.update(fields)
        atomic.write_json_atomic(draft_dir(a_dir) / STATE, state)
        return state


def read_rubric(a_dir: Path) -> dict | None:
    """`rubric.json` של הטיוטה, או None."""
    r = atomic.read_json(draft_dir(a_dir) / paths.RUBRIC_JSON)
    return r if isinstance(r, dict) else None


def rubric_sha(a_dir: Path) -> str | None:
    """sha256 של הבייטים של `rubric.json` בטיוטה, או None."""
    try:
        return hashlib.sha256((draft_dir(a_dir) / paths.RUBRIC_JSON).read_bytes()).hexdigest()
    except OSError:
        return None


# Ruling F2-render-hash: State.json records the sha256 of the rendered files the draft holds (`rendered_hashes`), so a computer
# whose OneDrive brought State.json and rubric.json but not yet the newer Rubric.md / Rubric.pdf does not deliver the older ones
RENDERED_FILES = {"rendered_md": paths.RUBRIC_MD, "rendered_pdf": paths.RUBRIC_PDF}
_UNREADABLE = "unreadable"                  # never a sha256: a file that is there but cannot be read now matches nothing


def _file_sha(path: Path) -> str | None:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except FileNotFoundError:
        return None
    except OSError:
        return _UNREADABLE


def rendered_hashes(a_dir: Path) -> dict:
    """{"rendered_md": sha256 | None, "rendered_pdf": sha256 | None} of the draft's Rubric.md and Rubric.pdf as they are now on
    this disk (None = no such file). Written into State.json by whoever writes them (`edit._render`, `build`, `open_draft`,
    `importing`), inside the same `writing`."""
    return {key: _file_sha(draft_dir(a_dir) / name) for key, name in RENDERED_FILES.items()}


def rendered_files_match(a_dir: Path, state: dict | None) -> bool:
    """True when every hash State.json recorded (`RENDERED_FILES`) is the file on this disk now. A State.json from before the
    hashes (no such key) has nothing to compare: True, today's rule."""
    state = state or {}
    return all(state[key] == _file_sha(draft_dir(a_dir) / name) for key, name in RENDERED_FILES.items() if key in state)


def save_rubric(a_dir: Path, r: dict) -> str:
    """שומר את `rubric.json` של הטיוטה ומחזיר את ה-sha256 של מה שנכתב (מה שנבנה ממנו יודע ממה נבנה)."""
    raw = (json.dumps(r, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    with writing(a_dir):
        atomic.write_atomic(draft_dir(a_dir) / paths.RUBRIC_JSON, raw)
    return hashlib.sha256(raw).hexdigest()


def _copy(src: Path, dst: Path) -> None:
    atomic.write_atomic(dst, src.read_bytes())


def open_draft(a_dir: Path, by: str) -> dict:
    """פותח טיוטה שמתחילה מהמחוון המאושר: `rubric.json`, `findings.md`, יומן השינויים, דוחות הסוכנים והקבצים
    שבראש `פדגוגי/`. טיוטה שכבר פתוחה נשארת כמו שהיא ומוחזר המצב שלה. `rendered_from` הוא ה-sha של `rubric.json` כשה-
    `Rubric.md` שבראש `פדגוגי/` נוצר ממנו (הוא אומר זאת בחמש השורות הראשונות), אחרת None; `rendered_md`/`rendered_pdf`
    הם ה-sha256 של הקבצים שהועתקו (`rendered_hashes`)."""
    notes, pedagogy = notes_dir(a_dir), pedagogy_dir(a_dir)
    with writing(a_dir):
        existing = read_state(a_dir)
        if existing is not None:
            return existing
        approved = atomic.read_json(notes / paths.RUBRIC_JSON)
        if not isinstance(approved, dict):
            raise ValueError("אין מחוון מאושר (Working notes/rubric.json) שאפשר לפתוח ממנו טיוטה")
        if draft_dir(a_dir).exists():
            # קבצים בלי State.json: אולי OneDrive עוד מביא טיוטה שמחשב אחר פתח, אולי פתיחה שנקטעה. לא מוחקים כאן אף פעם:
            # מחיקה היא `discard`, פעולה מפורשת של אדם
            raise ValueError(f"בתיקיית הטיוטה יש קבצים בלי {STATE} — אולי OneDrive עוד מביא אותה. "
                             "חכו לסנכרון, או זרקו את הטיוטה")
        sha = save_rubric(a_dir, approved)
        for name in (FINDINGS, paths.RUBRIC_LOG):
            if (notes / name).is_file():
                _copy(notes / name, draft_dir(a_dir) / name)
        for p in sorted((notes / AGENTS).glob("*.md")) if (notes / AGENTS).is_dir() else []:
            _copy(p, draft_dir(a_dir) / AGENTS / p.name)
        for name in (paths.RUBRIC_MD, paths.RUBRIC_PDF, SOLUTIONS, METHODS, paths.GRADING_NOTES_MD):
            if (pedagogy / name).is_file():
                _copy(pedagogy / name, draft_dir(a_dir) / name)
        top = pedagogy / paths.RUBRIC_MD
        head = top.read_text(encoding="utf-8-sig", errors="replace").splitlines()[:5] if top.is_file() else []
        from_json = any(paths.RUBRIC_JSON in line for line in head)
        return write_state(a_dir, kind="reopened", step="approve", by=by,
                           opened_at=datetime.now().isoformat(timespec="seconds"), rendered_from=sha if from_json else None,
                           **rendered_hashes(a_dir))


def set_aside(a_dir: Path) -> Path:
    """מזיז את הטיוטה (התיקייה `Draft` כולה) אל `Working notes/Earlier drafts/<YYYY-MM-DD HH-MM>/` ומחזיר את התיקייה החדשה;
    כשכבר יש כזו באותה דקה, מוסיף " (2)". הטיוטה לא נמחקת: אדם יכול להחזיר אותה. `ValueError` כשאין טיוטה."""
    with writing(a_dir):
        source = draft_dir(a_dir)
        if not source.is_dir():
            raise ValueError("אין טיוטה להזיז הצידה")
        base = notes_dir(a_dir) / EARLIER
        stamp = f"{datetime.now():%Y-%m-%d %H-%M}"
        target, n = base / stamp, 1
        while target.exists():
            n += 1
            target = base / f"{stamp} ({n})"
        base.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(target))
        return target


def discard(a_dir: Path) -> None:
    """זורק את הטיוטה (התיקייה `Draft` כולה). המאושר לא נוגעים בו."""
    with writing(a_dir):
        if draft_dir(a_dir).exists():
            shutil.rmtree(draft_dir(a_dir))
