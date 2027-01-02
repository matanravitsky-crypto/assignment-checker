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
from datetime import datetime
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import activity_log
from grading import grade
from moodle import atomic, paths, schema

from . import draft, skill

CHANGELOG = "changelog"                    # המפתח של יומן השינויים; יעדו `Working notes/Rubric PDF changelog.md`
AGENTS = "Agents/"                         # מפתח של דוח סוכן: `Agents/<שם>.md`
IMPORTED = "Imported/"                     # מפתח של הקובץ המקורי של מחוון מיובא: `Imported/<שם>` (ל-`Working notes/Imported/`)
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
        super().__init__(f"המכוון משנה את הניקוד ({'; '.join(changed)}), ו-{count} עבודות כבר נבדקו (או נבדקות) לפי הניקוד "
                         f"הקודם. לאשר: מספר העבודות הוא {count}")
        self.count, self.now, self.new = count, now, new


class PartlyDelivered(NotDelivered):
    """כתיבה נכשלה באמצע המסירה (קובץ נעול, דיסק): `written` מה שכבר נכתב ו-`not_written` מה שלא. מריצים שוב: הריצה
    החוזרת מגיעה לאותו מצב (הדבר היחיד שיכול להיווסף הוא עותק ארכיון נוסף)."""

    def __init__(self, written: list[str], not_written: list[str], cause: Exception):
        super().__init__(("נמסר בחלקו" if written else "לא נמסר") + f": {cause}. נכתבו: {', '.join(written) or '—'}. "
                         f"לא נכתבו: {', '.join(not_written)}. לסגור את מה שפותח את הקבצים ולהריץ שוב")
        self.written, self.not_written, self.cause = written, not_written, cause


@dataclass
class Check:
    """מה שיודעים לפני שכותבים: מה חוסם, והניקוד לשאלה היום ואחרי המסירה."""
    conflicts: list[str] = field(default_factory=list)   # עותקים מתנגשים של OneDrive בתיקיית המחוון
    grading: list[str] = field(default_factory=list)     # בדיקה שרצה, או ריצת מחוון של אחר
    points_now: dict[str, float] = field(default_factory=dict)
    points_new: dict[str, float] = field(default_factory=dict)
    graded: int = 0                                      # כמה עבודות כבר יש להן ציון
    rows: list[dict] | None = None                       # השאלות לפי סעיף, כמו שייכתבו בפרטי המטלה (`section_rows`)

    @property
    def blocking(self) -> str | None:
        if self.conflicts:
            return ("OneDrive השאיר עותק מתנגש בתיקיית המכוון (" + ", ".join(self.conflicts)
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
    source = d / draft.SOURCE
    for p in sorted(source.iterdir()) if source.is_dir() else []:          # the file a rubric was imported from (rubric/importing.py)
        if p.is_file():
            out[IMPORTED + p.name] = p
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
        elif key.startswith(IMPORTED):
            name = key[len(IMPORTED):]
            if not name or "/" in name or "\\" in name or name in (".", ".."):
                raise NotDelivered(f"שם קובץ לא מוכר במסירה: {key}")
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
    if key.startswith(IMPORTED):
        return draft.notes_dir(a_dir) / "Imported" / key[len(IMPORTED):]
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


def _letters(section: dict) -> list[str]:
    return [x.strip() for x in str(section.get("letter") or "").split(",") if x.strip()]


def _tail(full: str, label: str) -> bool:
    """`label` הוא סוף `full` אחרי רווח: "8א" של "וקטורים 8א", "8" של "וקטורים 8" (Ruling L1b: התוויות של המטלות
    האמיתיות הן "<מספר><אות>" בלי שם הדף, והמאמת של הסקיל דורש `n` = "<שם> <מספר>")."""
    return 0 < len(label) < len(full) and full.endswith(label) and full[-len(label) - 1].isspace()


def _matches(q: dict, labels: list[str]) -> tuple[list[dict], bool]:
    """המיפוי היחיד של שאלה `q` של rubric.json לתוויות הבדיקה: `([{"label", "points", "section", "letter"}], full)`.
    `section` הוא המקום של הסעיף ב-`q["sections"]` ו-`letter` אות הסעיף שהתווית שלה (None ו-"" ברמת השאלה); `full` אומר
    שהתוויות נמצאו בשמן המלא (הכלל של היום) ולא בסופן. הסדר: (1) סעיף, בשם המלא: תווית ששווה ל-`n` ואות הסעיף בלי רווח
    ("וקטורים 8" + "א"); (2) שאלה, בשם המלא: תווית שסופה `n` אחרי רווח או בתחילתה; (3) סעיף, בסוף: תווית שהיא סוף
    "`n` + אות" אחרי רווח ("8א"); (4) שאלה, בסוף: תווית שהיא סוף `n` אחרי רווח ("8"). הראשון שמוצא משהו קובע, ולכן שאלה
    שנמצאה היום בשמה המלא מקבלת בדיוק את מה שקיבלה (Ruling L1b)."""
    n = str(q.get("n", "")).strip()
    if not n:
        return [], True
    sections = [(j, s) for j, s in enumerate(q.get("sections") or []) if isinstance(s, dict)]

    def per_section(same) -> list[dict]:
        found: list[dict] = []
        for j, sec in sections:
            letters = _letters(sec)
            each = _num(sec.get("points")) * (int(_num(sec.get("count"))) or 1) / (len(letters) if len(letters) > 1 else 1)
            for letter in letters:
                for label in labels:
                    if same(f"{n}{letter}", label) and all(m["label"] != label for m in found):
                        found.append({"label": label, "points": _clean(each), "section": j, "letter": letter})
        return found

    def per_question(same) -> list[dict]:
        return [{"label": label, "points": _clean(_question_points(q)), "section": None, "letter": ""}
                for label in labels if same(label)]

    whole = re.compile(r"(^|\s)" + re.escape(n) + "$")
    for found, full in ((lambda: per_section(lambda name, label: label == name), True),
                        (lambda: per_question(lambda label: whole.search(label)), True),
                        (lambda: per_section(_tail), False),
                        (lambda: per_question(lambda label: _tail(n, label)), False)):
        got = found()
        if got:
            return got, full
    return [], True


def label_matches(q: dict, labels: list[str]) -> list[dict]:
    """התוויות של הבדיקה ששאלה `q` של rubric.json קובעת, כל אחת עם הניקוד שלה והסעיף שלה:
    `[{"label", "points", "section", "letter"}]` (`section` = המקום ב-`q["sections"]`, `letter` = אות הסעיף; None ו-""
    ברמת השאלה). המיפוי היחיד; ראו `question_labels`."""
    return _matches(q, labels)[0]


def question_labels(q: dict, labels: list[str]) -> dict[str, float]:
    """אילו תוויות של הבדיקה שייכות לשאלה `q` של rubric.json, ומה הניקוד של כל אחת (המיפוי היחיד, ברמת הסעיף או השאלה):
    (א) ברמת הסעיף: תווית ששווה ל-`n` ואות הסעיף בלי רווח ("9" + "א" = "9א", כמו ש-`report.model.group_units` מתאימה),
        וניקודה הוא ניקוד הסעיף כפול `count` (ברירת מחדל 1; בסעיף שאותיותיו כמה, "א, ב", הניקוד לכל אות הוא `count` חלקי
        מספר האותיות: סעיף שנספר פעמיים באות אחת לכל אחת ניקודו כניקוד הסעיף). שאלה משתמשת בכך כשסעיף שלה מתאים לתווית.
    (ב) ברמת השאלה, אחרת: תווית שסוף שמה הוא `n` אחרי רווח או בתחילתה (הכלל של `pedagogy_points`), וניקודה סכום הסעיפים
        (או `points` של שאלה בלי סעיפים, אמריקאית).
    ובשאלה ששתי אלה לא מצאו לה כלום (Ruling L1b, תוויות בלי שם הדף): אותו דבר לפי הסוף, (א) תווית שהיא סוף "`n` + אות"
    אחרי רווח ("8א" של "וקטורים 8" + "א"), ואחריה (ב) תווית שהיא סוף `n` אחרי רווח ("8")."""
    return {m["label"]: m["points"] for m in _matches(q, labels)[0]}


def rubric_points(r: dict, labels: list[str]) -> dict[str, float]:
    """הניקוד לכל תווית של הבדיקה לפי rubric.json, לפי `question_labels` (ברמת הסעיף או השאלה). תווית שכמה שאלות מתאימות
    לה מקבלת את הראשונה שמצאה אותה בשמה המלא, ואם אין כזו את הראשונה שמצאה אותה בסופה (כך מה שנמצא היום לא משתנה;
    `edit.check_table` חוסמת טבלה שבה שתי שאלות מתאימות לאותה תווית)."""
    entries = [q for key in ("questions", "american") for q in (r.get(key) or []) if isinstance(q, dict)]
    found = [_matches(q, labels) for q in entries]
    out: dict[str, float] = {}
    for want in (True, False):
        for got, full in found:
            if full is want:
                for m in got:
                    out.setdefault(m["label"], m["points"])
    return out


_LETTER = re.compile(r"[א-ת]$")            # אות סעיף שהדוח והסטטיסטיקה מזהים בסוף תווית ("8א")


def section_rows(a_dir: Path, r: dict | None) -> list[dict] | None:
    """השורות של `rubric.questions` בפרטי המטלה כשכל סעיף של `r` הוא שורה משלו ("8" של 15 נקודות -> "8א" 7, "8ב" 8), או None
    כשאין מה לחלק. כך הציון, ההערות, הסטטיסטיקה והדוח הם לפי סעיף, כמו בכל המטלות של הצוות: מי שממלא את פרטי המטלה באתר
    יודע רק את מספרי השאלות, והסעיפים והניקוד שלהם נקבעים במחוון (Matan's end-to-end run, 2026-12-25).
    רק כשעוד לא נבדקה אף עבודה (הציונים וההערות רשומים לפי התוויות). שאלה נשארת כמו שהיא כשיש בשורה שלה יותר מתווית וניקוד
    (מחוון שנכתב ביד), כשהמכוון הרשמי נותן לה ניקוד, כשיש לה סעיף אחד, או כשסעיפיה לא מתחלקים לניקוד שהבדיקה נותנת (חצאים).
    סעיפים שהשתנו מאז המסירה הקודמת מוחלפים."""
    if r is None or grade.read_grades(a_dir):
        return None
    details = grade.read_details(a_dir)
    rubric = details.get("rubric")
    own = [q for q in rubric.get("questions") or [] if isinstance(q, dict)] if isinstance(rubric, dict) else []
    rows = ([{**q, "label": str(q.get("label") or f"שאלה {i}")} for i, q in enumerate(own, start=1)]
            or [{"label": label} for label in grade.question_labels(details)])
    if len({q["label"] for q in rows}) != len(rows):
        return None
    key = grade.official_key(a_dir)
    labels = [q["label"] for q in rows]
    out, changed = list(rows), False
    for q in [q for q in r.get("questions") or [] if isinstance(q, dict)]:
        letters = [x for s in q.get("sections") or [] if isinstance(s, dict) for x in _letters(s)]
        got = label_matches(q, labels)
        mine = {m["label"] for m in got}
        bases = {m["label"][:len(m["label"]) - len(m["letter"])] for m in got}
        if len(letters) < 2 or len(set(letters)) != len(letters) or not all(_LETTER.fullmatch(x) for x in letters) or len(bases) != 1:
            continue
        if any(set(row) - {"label", "points"} or (key and key.points.get(row["label"])) for row in rows if row["label"] in mine):
            continue
        new = [bases.copy().pop() + x for x in letters]
        parts = label_matches(q, new)
        if set(new) == mine or [m["label"] for m in parts] != new or any(m["points"] <= 0 or m["points"] * 2 % 1 for m in parts):
            continue
        at = next(i for i, row in enumerate(out) if row["label"] in mine)
        out = [row for row in out[:at]] + [{"label": m["label"], "points": m["points"]} for m in parts] + [
            row for row in out[at:] if row["label"] not in mine]
        changed = True
    if not changed:
        return None
    found = rubric_points(r, [row["label"] for row in out])
    if any(row["label"] not in found and not _num(row.get("points")) for row in out):
        return None                                              # שאלה בלי ניקוד בשום מקום: המסירה תגיד את זה לפי השאלות
    for row in out:
        if row["label"] in found:
            row["points"] = _clean(found[row["label"]])
    return out


WHOLE = "כל המטלה"                          # התווית היחידה של מטלה שאין לה שאלות בפרטים (grade.load_context)


def assignment_labels(a_dir: Path) -> list[str]:
    """תוויות השאלות שבפרטי המטלה (`rubric.questions`, ובלעדיהן `questions`); ריקה כשעוד לא הוגדרו שאלות."""
    details = grade.read_details(a_dir) or {}
    rubric = details.get("rubric")
    own = [q for q in rubric.get("questions") or [] if isinstance(q, dict)] if isinstance(rubric, dict) else []
    return [str(q.get("label") or f"שאלה {i}") for i, q in enumerate(own, start=1)] or grade.question_labels(details)


def first_rows(a_dir: Path, r: dict) -> list[dict] | None:
    """השורות של `rubric.questions` כשבפרטי המטלה עוד אין ניקוד משלהם, לפי הניקוד `r` של מחוון מיובא (או של טבלה, `new_rows`): לשאלות שהוגדרו שם, או,
    כשלא הוגדרו שאלות, כל שאלה וסעיף של המחוון ("8א", "8ב", "16"; כך כתובות מטלות 1-6 של הצוות). None כשיש כבר ניקוד בפרטים
    או במכוון, כשנבדקו עבודות, או כשהניקוד לא שלם או לא בחצאים."""
    rubric = (grade.read_details(a_dir) or {}).get("rubric")
    key = grade.official_key(a_dir)
    if (isinstance(rubric, dict) and rubric.get("questions")) or (key and key.points) or grade.read_grades(a_dir):
        return None
    labels = assignment_labels(a_dir)
    if labels:
        found = rubric_points(r, labels)
        rows = [{"label": label, "points": _clean(found.get(label, 0))} for label in labels]
    else:
        rows = [{"label": f"{q['n']}{letter}", "points": _clean(_num(part.get("points")))}
                for q in r.get("questions") or [] for part in (q.get("sections") or [q]) for letter in (_letters(part) or [""])]
    whole = rows and len({row["label"] for row in rows}) == len(rows) and all(row["label"] for row in rows)
    return rows if whole and all(row["points"] > 0 and row["points"] * 2 % 1 == 0 for row in rows) else None


def new_rows(a_dir: Path, rubric: dict | None, points: dict | None) -> list[dict] | None:
    """השאלות והניקוד שהמסירה תכתוב בפרטי המטלה, או None כשהשאלות שם נשארות כמו שהן: לפי הסעיפים של rubric.json, או של
    `points` (הניקוד של מחוון מיובא, `importing.as_rubric`), שגם ממלא פרטים שעוד אין בהם ניקוד. מטלה שאין בפרטים שלה שאלות
    מקבלת את השאלות והניקוד של הטבלה (Matan, 2027-01-02: בונים מכוון גם בלי למלא פרטים)."""
    if rubric is not None and not assignment_labels(a_dir):
        return first_rows(a_dir, rubric)
    if rubric is not None or points is None:
        return section_rows(a_dir, rubric)
    return section_rows(a_dir, points) or first_rows(a_dir, points)


def _read_rubric(files: dict[str, Path]) -> dict | None:
    if paths.RUBRIC_JSON not in files:
        return None
    r = atomic.read_json(files[paths.RUBRIC_JSON])
    if not isinstance(r, dict) or not isinstance(r.get("questions"), list):
        raise NotDelivered("rubric.json לא נקרא כמכוון (אין בו רשימת questions)")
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


def _build(a_dir: Path, files: dict[str, Path], staging: Path, grading_now: bool, by_section: bool = False,
           points: dict | None = None) -> Check:
    check = Check()
    check.conflicts = sorted(set(draft.conflict_copies(draft.pedagogy_dir(a_dir)) + draft.conflict_copies(draft.notes_dir(a_dir))
                                 + draft.conflict_copies(draft.draft_dir(a_dir))))
    check.grading = [f"בדיקה רצה על המטלה ({p.name}): מחכים שתסתיים לפני שמחליפים את המכוון"
                     for p in sorted(Path(a_dir).glob("Grading part * in progress.txt"))]
    if grading_now:
        check.grading.append("בדיקה של המטלה רצה עכשיו במחשב הזה: מחכים שתסתיים לפני שמחליפים את המכוון")
    other = draft.busy(a_dir)
    if other:
        check.grading.append(f"ריצת מכוון של {other[0]} מחזיקה את המטלה מאז {other[1]:%H:%M}")
    ctx = grade.load_context(a_dir, send_solution=False)           # מה שהבדיקה משתמשת בו עכשיו
    check.points_now = {q.label: _clean(q.points) for q in ctx.questions}
    labels = list(check.points_now)
    rubric = _read_rubric(files)
    if rubric is not None:
        found = rubric_points(rubric, labels)
    else:                                                          # בלי rubric.json: הטבלה שבקובצי ה-.md שיהיו
        found = grade.pedagogy_points(grade.pedagogy_text(grade.pedagogy_files(a_dir, folder=staging)), labels)
        found.update(rubric_points(points, labels) if points else {})
    check.points_new = {label: _clean(found.get(label, check.points_now[label])) for label in labels}
    check.graded = len(grade.read_grades(a_dir))
    check.rows = new_rows(a_dir, rubric, points) if by_section else None
    if check.rows and not assignment_labels(a_dir):                # שאלות ראשונות, מהמחוון המיובא: אין ניקוד קודם להשוות אליו
        check.points_now = {}
        check.points_new = {row["label"]: row["points"] for row in check.rows}
    return check


def precheck(a_dir: Path, files: dict[str, Path], *, grading_now: bool = False, points: dict | None = None) -> Check:
    """מה חוסם מסירה ומה קורה לניקוד, בלי לכתוב כלום. `grading_now`: האתר יודע שבדיקה רצה עכשיו. `points`: ראו `deliver`."""
    files = _normalize(files)
    try:
        with _staging(a_dir, files) as st:
            return _build(a_dir, files, st, grading_now, points is not None, points)
    except grade.GradingError as e:
        raise NotDelivered(str(e)) from e


# ---------- בדיקות על מה שיהיה ----------
def _official_key_decides(a_dir: Path, check: Check) -> None:
    """המכוון הרשמי קובע את הניקוד של שאלה שיש לה ניקוד בו: מחוון שמשנה אותו לא נמסר (ואין טעם לשאול על עבודות שנבדקו)."""
    key = grade.official_key(a_dir)
    clash = [label for label, p in check.points_new.items()
             if key and key.points.get(label) and p != check.points_now[label]]
    if clash:
        raise NotDelivered(f"מכוון המרצה קובע את הניקוד של {', '.join(clash)}; משנים קודם את מכוון המרצה")


def _check_the_result(a_dir: Path, files: dict[str, Path], staging: Path, check: Check) -> None:
    unset = [label for label, p in check.points_new.items() if not p]
    if unset:
        raise NotDelivered(f"אחרי המסירה אין ניקוד ל{', '.join(unset)}: הבדיקה לא תוכל לתת ציונים")
    details = grade.read_details(a_dir)
    if not check.rows and (not isinstance(details.get("rubric"), dict) or not details["rubric"].get("questions")):
        ctx = grade.load_context(a_dir, send_solution=False, pedagogy_dir=staging)
        if ctx.no_rubric:
            raise NotDelivered(ctx.no_rubric)
    rubric = _read_rubric(files)
    staged = staging / "Rubric.md"                                 # מה שהבדיקה תקרא: החדש, ואם לא נמסר, הקיים
    if rubric is not None and staged.is_file():
        expected = rubric_points(rubric, list(check.points_new))
        table = grade.pedagogy_points(staged.read_text(encoding="utf-8-sig"), list(check.points_new))
        if check.rows:
            expected.update({row["label"]: row["points"] for row in check.rows})
            table.update(grade.pedagogy_points(staged.read_text(encoding="utf-8-sig"), [row["label"] for row in check.rows]))
        for label, p in table.items():
            if label in expected and expected[label] != p:
                raise NotDelivered(f"Rubric.md לא נבנה מחדש מ-rubric.json ({label}: {_fmt(p)} מול {_fmt(expected[label])})")


# ---------- הכתיבה ----------
def _next_version(notes: Path) -> int:
    top = 0
    for p in notes.iterdir() if notes.is_dir() else []:
        top = max([top] + [int(m) for m in _VERSION.findall(p.name)])
    return top + 1


def _archive(a_dir: Path, files: dict[str, Path], stale: list[Path] | None = None) -> list[str]:
    """מה שנמסר מחליף ואדם אולי ערך נשמר ב-`Working notes` כ-`<שם> v<N>.<סיומת>`: מחוון מועצה (בלי rubric.json בראשו),
    `Solution methods.md`, `findings.md`, `rubric.json`, רק כשהקובץ שונה ממה שנמסר.
    מסירה של מחוון מיובא (יש בה `Imported/...`) אין בה `rubric.json` ואולי אין בה `Rubric.pdf`: ה-`rubric.json` הקודם וה-`Rubric.pdf`
    שבראש `פדגוגי/` שייכים למחוון הקודם, ולכן נשמרים גם הם (`rubric vN.json`, `Rubric vN.pdf`) ומוכנסים ל-`stale`: `_write`
    מסירה אותם בסוף, אחרי ש-`Rubric.md` החדש נכתב."""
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
    if any(k.startswith(IMPORTED) for k in files):
        for key, existing, name in ((paths.RUBRIC_JSON, notes / paths.RUBRIC_JSON, f"rubric v{n}.json"),
                                    ("Rubric.pdf", ped / "Rubric.pdf", f"Rubric v{n}.pdf")):
            if key not in files and existing.is_file():
                todo.append((existing, name))
                if stale is not None:
                    stale.append(existing)
    out = []
    for src, name in todo:
        atomic.write_atomic(notes / name, src.read_bytes())
        out.append(_label(a_dir, notes / name))
    return out


def _write_details_points(a_dir: Path, check: Check, by: str) -> None:
    """רק ה-`points` של שאלות ששונו ויש להן שורה ב-`rubric.questions` של פרטי המטלה, ו-`points_confirmed` (האישור של אדם
    במסירה); כל שאר המפתחות והשדות כמו שהיו. נעילה אחת עם מסך הפרטים של האתר (`new_details.save`)."""
    path = a_dir / paths.INFO
    differ = {label: p for label, p in check.points_new.items() if p != check.points_now[label]}
    with atomic.process_lock(str(path.resolve())):
        details = grade.read_details(a_dir)
        rubric = details.get("rubric")
        if not isinstance(rubric, dict) or not rubric.get("questions"):
            return
        rows = {}
        for i, q in enumerate((q for q in rubric["questions"] if isinstance(q, dict)), start=1):
            label = str(q.get("label") or f"שאלה {i}")
            if label in differ:
                rows[label] = q
        for label, q in rows.items():
            if _num(q.get("points")) != check.points_now[label]:
                raise NotDelivered(f"הניקוד של {label} ב-{paths.INFO} השתנה בינתיים ({_fmt(_num(q.get('points')))} במקום "
                                   f"{_fmt(check.points_now[label])}): מריצים את המסירה שוב")
        if not rows:
            return
        for label, q in rows.items():
            q["points"] = _clean(differ[label])
        details["points_confirmed"] = {"by": by, "at": datetime.now().isoformat(timespec="seconds")}
        schema.require(schema.check_details(details))
        raw = path.read_bytes()
        atomic.write_json_atomic(path, details, bom=raw.startswith(b"\xef\xbb\xbf"),
                                 indent=2 if b"\n" in raw.strip() else None)


def _write_details_rows(a_dir: Path, r: dict | None, points: dict | None, check: Check, by: str) -> None:
    """`rubric.questions` של פרטי המטלה לפי סעיף (`check.rows`), ו-`points_confirmed`; כל שאר המפתחות כמו שהיו. נעילה אחת עם
    מסך הפרטים של האתר, ומה שהשתנה מאז הבדיקה המקדימה (בפרטים, או עבודה שנבדקה) עוצר."""
    path = a_dir / paths.INFO
    with atomic.process_lock(str(path.resolve())):
        if new_rows(a_dir, r, points) != check.rows:
            raise NotDelivered(f"השאלות ב-{paths.INFO} או הציונים השתנו בינתיים: מאשרים שוב")
        details = grade.read_details(a_dir)
        rubric = details.get("rubric")
        details["rubric"] = {**(rubric if isinstance(rubric, dict) else {"notes": rubric} if isinstance(rubric, str) and rubric else {}),
                             "questions": check.rows}
        details["points_confirmed"] = {"by": by, "at": datetime.now().isoformat(timespec="seconds")}
        schema.require(schema.check_details(details))
        raw = path.read_bytes()
        atomic.write_json_atomic(path, details, bom=raw.startswith(b"\xef\xbb\xbf"),
                                 indent=2 if b"\n" in raw.strip() else None)


def deliver(a_dir: Path, files: dict[str, Path], *, by: str, confirm_points: int | None = None, line: str = "",
            grading_now: bool = False, by_section: bool = False, points: dict | None = None) -> dict:
    """מוסר את הקבצים לתיקייה הפדגוגית של המטלה. `confirm_points`: מספר העבודות שכבר נבדקו, כשאדם אישר שהמחוון משנה את
    הניקוד שלהן (`PointsChange` אומרת את המספר). `line`: שורה שמתווספת ליומן השינויים. `grading_now`: האתר יודע שבדיקה
    רצה עכשיו. `by_section`: השאלות בפרטי המטלה נכתבות לפי הסעיפים של המחוון (`section_rows`; האתר). `points`: הניקוד של מחוון
    מיובא, שאין לו rubric.json (`importing.as_rubric`). מחזיר {"delivered": [...], "archived": [...], "points": {שאלה: ניקוד}}; `NotDelivered` ושום דבר לא נכתב."""
    a_dir = Path(a_dir)
    files = _normalize(files)
    try:
        with _staging(a_dir, files) as st:
            check = _build(a_dir, files, st, grading_now, by_section, points)
            if check.blocking:
                raise NotDelivered(check.blocking)
            _official_key_decides(a_dir, check)
            _check_the_result(a_dir, files, st, check)         # לפני השאלה: אדם לא מאשר מסירה שתידחה
            if check.changes_points and confirm_points != check.graded:
                raise PointsChange(check.graded, check.points_now, check.points_new)
    except grade.GradingError as e:
        raise NotDelivered(str(e)) from e
    try:
        with draft.writing(a_dir):
            return _write(a_dir, files, by=by, line=line, check=check, points=points)
    except (draft.Busy, draft.Conflict) as e:
        raise NotDelivered(str(e)) from e


def _write(a_dir: Path, files: dict[str, Path], *, by: str, line: str, check: Check, points: dict | None = None) -> dict:
    """קודם כל מה שהבדיקה לא קוראת (`Working notes`, הדוחות, Rubric.pdf, יומן השינויים), ואז מה שהיא קוראת בקבוצה צפופה:
    קובצי ה-.md שבראש `פדגוגי/`, הניקוד בפרטי המטלה ו-Rubric.md אחרון. כתיבה שנכשלה באמצע = `PartlyDelivered`."""
    ped, notes = draft.pedagogy_dir(a_dir), draft.notes_dir(a_dir)
    delivered: list[str] = []
    archived: list[str] = []
    steps: list[tuple[str, object]] = []

    def copy(key: str):
        dest = _dest(a_dir, key)
        return _label(a_dir, dest), lambda: atomic.write_atomic(dest, files[key].read_bytes())

    stale: list[Path] = []
    steps.append(("ארכיון", lambda: archived.extend(_archive(a_dir, files, stale))))
    for key in ([paths.RUBRIC_JSON, "findings.md"] + sorted(k for k in files if k.startswith(AGENTS))
                + sorted(k for k in files if k.startswith(IMPORTED)) + ["Rubric.pdf"]):
        if key in files:
            steps.append(copy(key))
    log = notes / paths.RUBRIC_LOG
    def write_log():                           # every delivery says so (draft.approved_after_delivery reads it)
        text = files[CHANGELOG].read_text(encoding="utf-8-sig") if CHANGELOG in files else (
            log.read_text(encoding="utf-8-sig") if log.is_file() else "")
        for added in (f"- נמסר ({by}, {datetime.now():%Y-%m-%d})", line.strip()):   # the delivery first: the caller's line (an approval) follows it
            if added:
                text = text.rstrip("\n") + ("\n" if text.strip() else "") + added + "\n"
        atomic.write_atomic(log, text)
    steps.append((_label(a_dir, log), write_log))
    for key in ("Solutions.md", "Solution methods.md", paths.GRADING_NOTES_MD):   # מכאן: מה שהבדיקה קוראת
        if key in files:
            steps.append(copy(key))
    rules = skill.SKILL / "assets" / "manual-review-rules.md"
    if not (ped / RULES).exists() and rules.is_file():
        steps.append((RULES, lambda: atomic.write_atomic(ped / RULES, rules.read_bytes())))
    differ = [label for label, p in check.points_new.items() if p != check.points_now.get(label, p)]
    if check.rows:
        rubric = _read_rubric(files)
        steps.append((paths.INFO, lambda: _write_details_rows(a_dir, rubric, points, check, by)))
    elif differ:
        steps.append((paths.INFO, lambda: _write_details_points(a_dir, check, by)))
    if "Rubric.md" in files:
        steps.append(copy("Rubric.md"))
    steps.append(("הסרת הישנים", lambda: [p.unlink() for p in stale if p.is_file()]))     # an imported delivery: the previous table and PDF (archived above)
    for i, (name, step) in enumerate(steps):
        try:
            step()
        except (OSError, ValueError, NotDelivered) as e:      # ValueError: schema.Invalid
            rest = [n for n, _ in steps[i:]]
            try:
                activity_log.record(a_dir, "rubric_delivery_failed", by, written=delivered, not_written=rest, error=str(e))
            except OSError:
                pass
            raise PartlyDelivered(delivered, rest, e) from e
        if name not in ("ארכיון", "הסרת הישנים", paths.INFO):
            delivered.append(name)
    details = {"points_from": {label: check.points_now[label] for label in differ},
               "points_to": {label: check.points_new[label] for label in differ}} if differ else {}
    after = {row["label"]: row["points"] for row in check.rows} if check.rows else dict(check.points_new)
    result = {"delivered": delivered, "archived": archived, "points": after}
    try:
        activity_log.record(a_dir, "rubric_delivered", by, points=after, files=delivered,
                            archived=archived, graded=check.graded, **details)
    except OSError:
        result["log_failed"] = True                    # המחוון נמסר; היומן לא נכתב
    return result
