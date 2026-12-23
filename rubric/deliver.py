"""מסירת מחוון: פונקציה אחת לסקיל rubric-builder (`python -m rubric deliver`) ולאתר (אישור הטיוטה).

מה שנכתב ב-`פדגוגי/` הוא בדיוק מה שהבדיקה קוראת (`grading.grade.pedagogy_files`, `load_context`): בראש התיקייה רק קובצי
`.md` (כולם נשלחים ל-Claude עם כל הגשה), ו-`Working notes/` (`rubric.json`, `findings.md`, דוחות הסוכנים, יומן
השינויים) הבדיקה לא קוראת.

הסדר ב-`deliver`: בדיקה מקדימה (עותק מתנגש של OneDrive, בדיקה שרצה, ריצת מחוון של אחר, הניקוד היום והניקוד אחרי
המסירה) → מי שחוסם עוצר → שינוי ניקוד אחרי שעבודות כבר נבדקו עוצר עד שאדם אישר את מספרן (`PointsChange`) → בדיקות על
התיקייה כמו שתהיה (`staging`, תיקייה זמנית מחוץ ל-OneDrive) → ארכיון → העתקות אטומיות. שום דבר לא נכתב לפני שכל
הבדיקות עברו.
"""
from __future__ import annotations

import re
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import activity_log
from grading import grade
from moodle import atomic, paths

from . import draft, skill

CHANGELOG = "changelog"                    # המפתח של יומן השינויים; יעדו `Working notes/Rubric PDF changelog.md`
AGENTS = "Agents/"                         # מפתח של דוח סוכן: `Agents/<שם>.md`
RULES = "Manual review rules.md"
# מפתח -> שם הקובץ בראש `פדגוגי/` (נשלחים לבדיקה: .md; Rubric.pdf לאנשים) ו-> שם הקובץ ב-`Working notes/`
TOP = ("Rubric.md", "Rubric.pdf", "Solutions.md", "Solution methods.md", paths.GRADING_NOTES_MD)
NOTES = {paths.RUBRIC_JSON: paths.RUBRIC_JSON, "findings.md": draft.FINDINGS, CHANGELOG: paths.RUBRIC_LOG}
_VERSION = re.compile(r"(?<![A-Za-z0-9])v(\d+)(?![A-Za-z0-9])")


class NotDelivered(Exception):
    """המחוון לא נמסר ושום דבר לא נכתב. ההודעה בעברית אומרת למה ומה לתקן."""


class PointsChange(NotDelivered):
    """המסירה משנה את הניקוד לשאלה. `count` כמה עבודות כבר נבדקו (אדם צריך לאשר בדיוק את המספר הזה), `now` ו-`new` הניקוד
    לכל שאלה היום ואחרי המסירה."""

    def __init__(self, count: int, now: dict[str, float], new: dict[str, float]):
        changed = [f"{label}: {_fmt(now[label])} ← {_fmt(new[label])}" for label in now if new.get(label) != now[label]]
        super().__init__(f"המחוון משנה את הניקוד ({'; '.join(changed)}), ו-{count} עבודות כבר נבדקו (או נבדקות) לפי הניקוד "
                         f"הקודם. לאשר: מספר העבודות הוא {count}")
        self.count, self.now, self.new = count, now, new


@dataclass
class Check:
    """מה שיודעים לפני שכותבים: מה חוסם, והניקוד לשאלה היום ואחרי המסירה."""
    conflicts: list[str] = field(default_factory=list)   # עותקים מתנגשים של OneDrive בתיקיית המחוון
    grading: list[str] = field(default_factory=list)     # בדיקה שרצה, או ריצת מחוון של אחר
    points_now: dict[str, float] = field(default_factory=dict)
    points_new: dict[str, float] = field(default_factory=dict)
    graded: int = 0                                      # כמה עבודות כבר יש להן ציון

    @property
    def blocking(self) -> str | None:
        if self.conflicts:
            return ("OneDrive השאיר עותק מתנגש בתיקיית המחוון (" + ", ".join(self.conflicts)
                    + "): אדם ממזג ומוחק אותו, ואז מוסרים")
        if self.grading:
            return "; ".join(self.grading)
        return None

    @property
    def changes_points(self) -> bool:
        """הניקוד של שאלה שכבר היה לה ניקוד משתנה. שאלה בלי ניקוד (מחוון ראשון) אינה שינוי: אין עבודה שנבדקה לפיו."""
        return any(p and self.points_new.get(label, p) != p for label, p in self.points_now.items())


# ---------- הקבצים ----------
def from_work(work: Path) -> dict[str, Path]:
    """הקבצים של ריצת הסקיל: `<work>/rubric.json`, `Rubric.md`, `rubric.pdf`, `inputs/Solutions.md`, `Solution methods.md`,
    `agents/errors-summary.md` (= הממצאים), `CHANGELOG.md` ו-`agents/*.md` (בלי קבצי הכיול). רק מה שקיים."""
    work = Path(work)
    found = {"rubric.json": work / "rubric.json", "Rubric.md": work / "Rubric.md", "Rubric.pdf": work / "rubric.pdf",
             "Solutions.md": work / "inputs" / "Solutions.md", "Solution methods.md": work / "Solution methods.md",
             "findings.md": work / "agents" / "errors-summary.md", CHANGELOG: work / "CHANGELOG.md"}
    out = {key: p for key, p in found.items() if p.is_file()}
    agents = work / "agents"
    for p in sorted(agents.glob("*.md")) if agents.is_dir() else []:
        if p.is_file() and p.name != "errors-summary.md" and not p.name.lower().startswith("calibration"):
            out[AGENTS + p.name] = p
    return out


def from_draft(draft_folder: Path) -> dict[str, Path]:
    """הקבצים של הטיוטה (`Working notes/Draft/`): היא משתמשת בשמות היעד, ויומן השינויים שלה הוא `Rubric PDF changelog.md`.
    גם `הערות לבדיקה.md` (הערות לבוט, בראש `פדגוגי/`). רק מה שקיים."""
    d = Path(draft_folder)
    out = {key: d / key for key in ("rubric.json", "Rubric.md", "Rubric.pdf", "Solutions.md", "Solution methods.md",
                                    "findings.md", paths.GRADING_NOTES_MD) if (d / key).is_file()}
    if (d / paths.RUBRIC_LOG).is_file():
        out[CHANGELOG] = d / paths.RUBRIC_LOG
    agents = d / draft.AGENTS
    for p in sorted(agents.glob("*.md")) if agents.is_dir() else []:
        if p.is_file():
            out[AGENTS + p.name] = p
    return out


def _normalize(files: dict[str, Path]) -> dict[str, Path]:
    """רק קבצים שמוסרים: מפתח לא מוכר או קובץ שחסר = NotDelivered. מה שאינו דוח markdown בין הסוכנים לא נמסר."""
    out: dict[str, Path] = {}
    for key, src in files.items():
        if key.startswith(AGENTS):
            name = key[len(AGENTS):]
            if not name or "/" in name or "\\" in name or name in (".", ".."):
                raise NotDelivered(f"שם קובץ לא מוכר במסירה: {key}")
            if not name.lower().endswith(".md"):
                continue                                  # רק דוחות markdown הולכים ל-Agents
        elif key not in TOP and key not in NOTES:
            raise NotDelivered(f"שם קובץ לא מוכר במסירה: {key}")
        if not Path(src).is_file():
            raise NotDelivered(f"הקובץ של {key} חסר: {src}")
        out[key] = Path(src)
    return out


def _dest(a_dir: Path, key: str) -> Path:
    if key in TOP:
        return draft.pedagogy_dir(a_dir) / key
    if key in NOTES:
        return draft.notes_dir(a_dir) / NOTES[key]
    return draft.notes_dir(a_dir) / draft.AGENTS / key[len(AGENTS):]


def _label(a_dir: Path, path: Path) -> str:
    """השם של קובץ יעד לדוח: יחסית לתיקייה הפדגוגית ("Rubric.md", "Working notes/rubric.json")."""
    return path.relative_to(draft.pedagogy_dir(a_dir)).as_posix()


def _rendered_from_json(path: Path) -> bool:
    """`Rubric.md` נוצר ב-rubric.json: הסקיל כותב זאת בחמש השורות הראשונות שלו."""
    head = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()[:5]
    return any(paths.RUBRIC_JSON in line for line in head)


# ---------- ניקוד ----------
def _num(value) -> float:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return 0.0
    return x if x == x and abs(x) != float("inf") else 0.0


def _clean(x: float) -> int | float:
    return int(x) if float(x).is_integer() else float(x)


def _fmt(x: float) -> str:
    return str(_clean(x))


def _question_points(q: dict) -> float:
    sections = [s for s in q.get("sections") or [] if isinstance(s, dict)]
    if sections:
        return sum(_num(s.get("points")) * (int(_num(s.get("count"))) or 1) for s in sections)
    return _num(q.get("points"))


def rubric_points(r: dict, labels: list[str]) -> dict[str, float]:
    """הניקוד לשאלה לפי rubric.json: שאלה `n` שייכת לשאלה שסוף שמה הוא `n` (הכלל של `pedagogy_points`), והניקוד שלה הוא
    סכום הסעיפים (ניקוד הסעיף כפול `count`, ברירת מחדל 1). שאלה בלי סעיפים (אמריקאית) מקבלת את `points` שלה."""
    entries = [q for key in ("questions", "american") for q in (r.get(key) or []) if isinstance(q, dict)]
    out: dict[str, float] = {}
    for q in entries:
        n = str(q.get("n", "")).strip()
        for label in labels if n else []:
            if label not in out and re.search(r"(^|\s)" + re.escape(n) + "$", label):
                out[label] = _clean(_question_points(q))
    return out


def _read_rubric(files: dict[str, Path]) -> dict | None:
    if paths.RUBRIC_JSON not in files:
        return None
    r = atomic.read_json(files[paths.RUBRIC_JSON])
    if not isinstance(r, dict) or not isinstance(r.get("questions"), list):
        raise NotDelivered("rubric.json לא נקרא כמחוון (אין בו רשימת questions)")
    return r


# ---------- הבדיקה המקדימה ----------
@contextmanager
def _staging(a_dir: Path, files: dict[str, Path]):
    """תיקייה זמנית מחוץ ל-OneDrive עם קובצי הטקסט שבראש `פדגוגי/` כמו שיהיו אחרי המסירה: מה שיש שם עכשיו, מוחלף
    במה שנמסר (ו-Manual review rules.md כשחסר). את זה הבדיקה תקרא."""
    ped = draft.pedagogy_dir(a_dir)
    with tempfile.TemporaryDirectory(prefix="rubric-deliver-", ignore_cleanup_errors=True) as tmp:
        st = Path(tmp)
        for p in ped.iterdir() if ped.is_dir() else []:
            if p.is_file() and p.suffix.lower() in (".md", ".txt"):
                (st / p.name).write_bytes(p.read_bytes())
        for key in TOP:
            if key in files and key.lower().endswith(".md"):
                (st / key).write_bytes(files[key].read_bytes())
        rules = skill.SKILL / "assets" / "manual-review-rules.md"
        if not (st / RULES).exists() and rules.is_file():
            (st / RULES).write_bytes(rules.read_bytes())
        yield st


def _build(a_dir: Path, files: dict[str, Path], staging: Path, grading_now: bool) -> Check:
    check = Check()
    check.conflicts = sorted(set(draft.conflict_copies(draft.pedagogy_dir(a_dir)) + draft.conflict_copies(draft.notes_dir(a_dir))
                                 + draft.conflict_copies(draft.draft_dir(a_dir))))
    check.grading = [f"בדיקה רצה על המטלה ({p.name}): מחכים שתסתיים לפני שמחליפים את המחוון"
                     for p in sorted(Path(a_dir).glob("Grading part * in progress.txt"))]
    if grading_now:
        check.grading.append("בדיקה של המטלה רצה עכשיו במחשב הזה: מחכים שתסתיים לפני שמחליפים את המחוון")
    other = draft.busy(a_dir)
    if other:
        check.grading.append(f"ריצת מחוון של {other[0]} מחזיקה את המטלה מאז {other[1]:%H:%M}")
    ctx = grade.load_context(a_dir, send_solution=False)           # מה שהבדיקה משתמשת בו עכשיו
    check.points_now = {q.label: _clean(q.points) for q in ctx.questions}
    labels = list(check.points_now)
    rubric = _read_rubric(files)
    if rubric is not None:
        found = rubric_points(rubric, labels)
    else:                                                          # בלי rubric.json: הטבלה שבקובצי ה-.md שיהיו
        found = grade.pedagogy_points(grade.pedagogy_text(grade.pedagogy_files(a_dir, folder=staging)), labels)
    check.points_new = {label: _clean(found.get(label, check.points_now[label])) for label in labels}
    check.graded = len(grade.read_grades(a_dir))
    return check


def precheck(a_dir: Path, files: dict[str, Path], *, grading_now: bool = False) -> Check:
    """מה חוסם מסירה ומה קורה לניקוד, בלי לכתוב כלום. `grading_now`: האתר יודע שבדיקה רצה עכשיו."""
    files = _normalize(files)
    try:
        with _staging(a_dir, files) as st:
            return _build(a_dir, files, st, grading_now)
    except grade.GradingError as e:
        raise NotDelivered(str(e)) from e


# ---------- בדיקות על מה שיהיה ----------
def _official_key_decides(a_dir: Path, check: Check) -> None:
    """המכוון הרשמי קובע את הניקוד של שאלה שיש לה ניקוד בו: מחוון שמשנה אותו לא נמסר (ואין טעם לשאול על עבודות שנבדקו)."""
    key = grade.official_key(a_dir)
    clash = [label for label, p in check.points_new.items()
             if key and key.points.get(label) and p != check.points_now[label]]
    if clash:
        raise NotDelivered(f"המכוון הרשמי קובע את הניקוד של {', '.join(clash)}; משנים קודם את המכוון")


def _check_the_result(a_dir: Path, files: dict[str, Path], staging: Path, check: Check) -> None:
    unset = [label for label, p in check.points_new.items() if not p]
    if unset:
        raise NotDelivered(f"אחרי המסירה אין ניקוד ל{', '.join(unset)}: הבדיקה לא תוכל לתת ציונים")
    details = grade.read_details(a_dir)
    if not isinstance(details.get("rubric"), dict) or not details["rubric"].get("questions"):
        ctx = grade.load_context(a_dir, send_solution=False, pedagogy_dir=staging)
        if ctx.no_rubric:
            raise NotDelivered(ctx.no_rubric)
    rubric = _read_rubric(files)
    if rubric is not None and "Rubric.md" in files:
        expected = rubric_points(rubric, list(check.points_new))
        table = grade.pedagogy_points(files["Rubric.md"].read_text(encoding="utf-8-sig"), list(check.points_new))
        for label, p in table.items():
            if label in expected and expected[label] != p:
                raise NotDelivered(f"Rubric.md לא נבנה מחדש מ-rubric.json ({label}: {_fmt(p)} מול {_fmt(expected[label])})")


# ---------- הכתיבה ----------
def _next_version(notes: Path) -> int:
    top = 0
    for p in notes.iterdir() if notes.is_dir() else []:
        top = max([top] + [int(m) for m in _VERSION.findall(p.name)])
    return top + 1


def _archive(a_dir: Path, files: dict[str, Path]) -> list[str]:
    """מה שנמסר מחליף ואדם אולי ערך נשמר ב-`Working notes` כ-`<שם> v<N>.<סיומת>`: מחוון מועצה (בלי rubric.json בראשו),
    `Solution methods.md`, `findings.md`, `rubric.json`, רק כשהקובץ שונה ממה שנמסר."""
    ped, notes = draft.pedagogy_dir(a_dir), draft.notes_dir(a_dir)
    n = _next_version(notes)
    todo: list[tuple[Path, str]] = []
    top = ped / "Rubric.md"
    if "Rubric.md" in files and top.is_file() and not _rendered_from_json(top):
        todo.append((top, f"Rubric v{n} (council).md"))
    for key, existing, name in (("Solution methods.md", ped / "Solution methods.md", f"Solution methods v{n}.md"),
                                ("findings.md", notes / draft.FINDINGS, f"findings v{n}.md"),
                                (paths.RUBRIC_JSON, notes / paths.RUBRIC_JSON, f"rubric v{n}.json")):
        if key in files and existing.is_file() and existing.read_bytes() != files[key].read_bytes():
            todo.append((existing, name))
    out = []
    for src, name in todo:
        atomic.write_atomic(notes / name, src.read_bytes())
        out.append(_label(a_dir, notes / name))
    return out


def _write_details_points(a_dir: Path, new: dict[str, float]) -> None:
    """רק ה-`points` של שאלות שיש להן שורה ב-`rubric.questions` של פרטי המטלה; כל שאר המפתחות והשדות כמו שהיו."""
    path = a_dir / paths.INFO
    details = grade.read_details(a_dir)
    rubric = details.get("rubric")
    if not isinstance(rubric, dict) or not rubric.get("questions"):
        return
    changed = False
    for i, q in enumerate((q for q in rubric["questions"] if isinstance(q, dict)), start=1):
        label = str(q.get("label") or f"שאלה {i}")
        if label in new and _num(q.get("points")) != new[label]:
            q["points"] = _clean(new[label])
            changed = True
    if changed:
        raw = path.read_bytes()
        atomic.write_json_atomic(path, details, bom=raw.startswith(b"\xef\xbb\xbf"),
                                 indent=2 if b"\n" in raw.strip() else None)


def deliver(a_dir: Path, files: dict[str, Path], *, by: str, confirm_points: int | None = None, line: str = "",
            grading_now: bool = False) -> dict:
    """מוסר את הקבצים לתיקייה הפדגוגית של המטלה. `confirm_points`: מספר העבודות שכבר נבדקו, כשאדם אישר שהמחוון משנה את
    הניקוד שלהן (`PointsChange` אומרת את המספר). `line`: שורה שמתווספת ליומן השינויים. `grading_now`: האתר יודע שבדיקה
    רצה עכשיו. מחזיר {"delivered": [...], "archived": [...], "points": {שאלה: ניקוד}}; `NotDelivered` ושום דבר לא נכתב."""
    a_dir = Path(a_dir)
    files = _normalize(files)
    try:
        with _staging(a_dir, files) as st:
            check = _build(a_dir, files, st, grading_now)
            if check.blocking:
                raise NotDelivered(check.blocking)
            _official_key_decides(a_dir, check)
            if check.changes_points and confirm_points != check.graded:
                raise PointsChange(check.graded, check.points_now, check.points_new)
            _check_the_result(a_dir, files, st, check)
    except grade.GradingError as e:
        raise NotDelivered(str(e)) from e
    try:
        with draft.writing(a_dir):
            return _write(a_dir, files, by=by, line=line, check=check)
    except (draft.Busy, draft.Conflict) as e:
        raise NotDelivered(str(e)) from e


def _write(a_dir: Path, files: dict[str, Path], *, by: str, line: str, check: Check) -> dict:
    ped, notes = draft.pedagogy_dir(a_dir), draft.notes_dir(a_dir)
    archived = _archive(a_dir, files)
    delivered: list[str] = []
    order = [paths.RUBRIC_JSON, "findings.md"] + sorted(k for k in files if k.startswith(AGENTS)) \
        + ["Solutions.md", "Solution methods.md", paths.GRADING_NOTES_MD, "Rubric.pdf", "Rubric.md"]
    for key in order:
        if key in files:
            dest = _dest(a_dir, key)
            atomic.write_atomic(dest, files[key].read_bytes())
            delivered.append(_label(a_dir, dest))
    rules = skill.SKILL / "assets" / "manual-review-rules.md"
    if not (ped / RULES).exists() and rules.is_file():
        atomic.write_atomic(ped / RULES, rules.read_bytes())
        delivered.append(RULES)
    log = notes / paths.RUBRIC_LOG
    if CHANGELOG in files or line.strip():
        text = files[CHANGELOG].read_text(encoding="utf-8-sig") if CHANGELOG in files else (
            log.read_text(encoding="utf-8-sig") if log.is_file() else "")
        if line.strip():
            text = text.rstrip("\n") + ("\n" if text.strip() else "") + line.strip() + "\n"
        atomic.write_atomic(log, text)
        if _label(a_dir, log) not in delivered:
            delivered.append(_label(a_dir, log))
    differ = [label for label, p in check.points_new.items() if p != check.points_now[label]]
    _write_details_points(a_dir, check.points_new)
    details = {"points_from": {label: check.points_now[label] for label in differ},
               "points_to": {label: check.points_new[label] for label in differ}} if differ else {}
    result = {"delivered": delivered, "archived": archived, "points": dict(check.points_new)}
    try:
        activity_log.record(a_dir, "rubric_delivered", by, points=dict(check.points_new), files=delivered,
                            archived=archived, graded=check.graded, **details)
    except OSError:
        result["log_failed"] = True                    # המחוון נמסר; היומן לא נכתב
    return result
