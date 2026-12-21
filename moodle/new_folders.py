"""פתיחת קורס חדש (וביחד איתו השנה, הסמסטרים ותיקיות המטלות) בתיקייה המשותפת.

כל השמות נוצרים כאן ובמקום אחד, כדי שיצאו אותו דבר בכל שנה ובכל סמסטר ולא תהיה טעות הקלדה:
- שנה: `2027-2028`, ובתוכה תמיד שלושת הסמסטרים A, B, C.
- קורס: שם באנגלית (אותיות, מספרים, רווחים ומקף), ושמו בעברית לתצוגה באתר ב-`Course details.json`.
  קורס שכבר קיים בשנה אחרת חייב להיכתב באותו שם בדיוק.
- מטלה: `Assignment N` בלבד, כל אחת עם `Assignment details.json` (בלי מזהה מודל: המשיכה הראשונה מוסיפה אותו)
  ועם תיקיות העבודה שלה.
אפשר להגדיל את מספר המטלות של קורס קיים, אף פעם להקטין: שום דבר לא נמחק.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from . import atomic, guide, paths

MAX_ASSIGNMENTS = 15
ASSIGNMENT_NAME = re.compile(r"Assignment (\d+)(?: - |$)")
COURSE_NAME = re.compile(r"[A-Za-z][A-Za-z0-9 \-]{1,58}[A-Za-z0-9]")
TITLE_BAD = re.compile(r'[\\/:*?<>|\x00-\x1f]')   # gershayim (חדו"א) is allowed: the title is shown, never a folder name


class NewFolderError(ValueError):
    """בקשה שאפשר לתקן: ההודעה אומרת איך."""


def clean_course_name(name) -> str:
    text = " ".join(str(name or "").split())
    if not COURSE_NAME.fullmatch(text):
        raise NewFolderError("שם הקורס (באנגלית) הוא אותיות באנגלית, מספרים, רווחים ומקף, למשל Calculus 1.")
    return text


def clean_title(title) -> str:
    text = " ".join(str(title or "").split())
    if not text:
        return ""
    if len(text) > 60 or TITLE_BAD.search(text):
        raise NewFolderError("השם בעברית הוא עד 60 תווים, בלי / \\ : * ? < > |")
    return text


def years(root: Path) -> list[str]:
    root = Path(root)
    return sorted(p.name for p in root.iterdir() if p.is_dir() and paths.YEAR_FOLDER.fullmatch(p.name)) if root.is_dir() else []


def check_year(year) -> str:
    year = str(year or "")
    if not paths.YEAR_FOLDER.fullmatch(year) or int(year[5:]) != int(year[:4]) + 1:
        raise NewFolderError("שנה נכתבת כך: 2027-2028 (השנה השנייה היא הבאה אחרי הראשונה).")
    return year


def next_year(root: Path, today: date | None = None) -> str:
    """השנה שאחרי האחרונה שיש. כשאין אף שנה: שנת הלימודים הנוכחית (מתחילה באוקטובר)."""
    have = years(root)
    if have:
        start = int(have[-1][:4]) + 1
    else:
        today = today or date.today()
        start = today.year if today.month >= 8 else today.year - 1
    return f"{start}-{start + 1}"


def open_years(root: Path, first, last) -> list[str]:
    """פותח מראש שנים (כל אחת עם A, B, C): כך הבוררים באתר תמיד יש מה לבחור בהם. מחזיר את התקופות שנפתחו עכשיו."""
    first, last = check_year(first), check_year(last)
    a, b = int(first[:4]), int(last[:4])
    if b < a or b - a > 20:
        raise NewFolderError("טווח השנים הוא מהשנה הראשונה לאחרונה, עד 21 שנים.")
    made = []
    for y in range(a, b + 1):
        for s in paths.SEMESTERS:
            folder = Path(root) / f"{y}-{y + 1}" / s
            if not folder.is_dir():
                folder.mkdir(parents=True)
                made.append(f"{y}-{y + 1}/{s}")
    return made


def _courses_by_period(root: Path) -> list[tuple[Path, Path]]:
    return [(period, c) for period in paths.period_dirs(root) for c in sorted(period.iterdir())
            if c.is_dir() and not c.name.startswith(".")]


def numbers(course_dir: Path) -> list[int]:
    """מספרי המטלות שיש בקורס (תיקיות Assignment N עם קובץ פרטים), מהקטן לגדול."""
    out = []
    for p in course_dir.iterdir() if course_dir.is_dir() else []:
        m = ASSIGNMENT_NAME.match(p.name)
        if m and p.is_dir() and (p / paths.INFO).exists():
            out.append(int(m.group(1)))
    return sorted(set(out))


def hebrew_title(course_dir: Path) -> str:
    """השם בעברית שנשמר לקורס: בקובץ הקורס, ובקורסים ישנים בפרטי המטלה הראשונה שיש לה שם כזה. ריק אם אין."""
    try:
        info = json.loads((course_dir / paths.COURSE_INFO).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        info = None
    if isinstance(info, dict) and str(info.get("title") or "").strip():
        return str(info["title"]).strip()
    for p in sorted(course_dir.iterdir()) if course_dir.is_dir() else []:
        d = paths.read_info_or_none(p) if p.is_dir() and (p / paths.INFO).exists() else None
        if d and str(d.get("course_title") or "").strip():
            return str(d["course_title"]).strip()
    return ""


def options(root: Path, fallback_titles: dict[str, str] | None = None, today: date | None = None) -> dict:
    """מה הטופס "הוספה" באתר מציג: השנים שיש, השנה הבאה, והקורסים שכבר קיימים (בכל השנים) עם שמם בעברית
    וכמה מטלות יש לכל אחד בכל תקופה."""
    root = Path(root)
    fallback_titles = fallback_titles or {}
    known: dict[str, dict] = {}
    for period, course_dir in _courses_by_period(root):
        row = known.setdefault(course_dir.name, {"name": course_dir.name, "title": "", "counts": {}})
        row["title"] = row["title"] or hebrew_title(course_dir) or fallback_titles.get(course_dir.name, "")
        row["counts"][f"{period.parent.name}/{period.name}"] = len(numbers(course_dir))
    return {
        "years": years(root), "nextYear": next_year(root, today), "maxAssignments": MAX_ASSIGNMENTS,
        "semesters": [{"id": s, "title": paths.SEMESTER_NAMES[s]} for s in paths.SEMESTERS],
        "courses": sorted(known.values(), key=lambda c: c["name"].lower()),
    }


def add_course(root: Path, year, semester, name, title, count, start=None,
               fallback_titles: dict[str, str] | None = None) -> dict:
    """פותח קורס בשנה ובסמסטר (ואת השנה עם שלושת הסמסטרים, אם עוד אין), עם `count` מטלות בסך הכול.

    בקורס שכבר קיים באותה תקופה רק מוסיפים את המטלות החסרות: `count` הוא הסך הכול ואפשר רק להגדיל.
    `start` (0 או 1) נקבע בפתיחה של קורס חדש, ואחר כך המספור ממשיך מהמספר הגבוה ביותר שיש."""
    root = Path(root)
    year = check_year(year)
    if semester not in paths.SEMESTERS:
        raise NewFolderError("סמסטר הוא A, B או C.")
    name = clean_course_name(name)
    try:
        count = int(count)
    except (TypeError, ValueError):
        raise NewFolderError("מספר המטלות הצפוי הוא מספר.") from None
    if not 1 <= count <= MAX_ASSIGNMENTS:
        raise NewFolderError(f"מספר המטלות הצפוי הוא בין 1 ל-{MAX_ASSIGNMENTS}.")
    if not root.is_dir():
        raise NewFolderError("תיקיית הנתונים לא נמצאה.")

    others = {c.name for _, c in _courses_by_period(root)}
    twin = next((o for o in others if o != name and o.lower() == name.lower()), None)
    if twin:
        raise NewFolderError(f"הקורס כבר קיים בשם \"{twin}\". כותבים אותו באותו שם בדיוק, כדי שיהיה אותו קורס בכל השנים.")
    period = root / year / semester
    course_dir = period / name
    is_new = not course_dir.is_dir()

    known_title = next((hebrew_title(c) for _, c in _courses_by_period(root) if c.name == name and hebrew_title(c)), "") \
        or (fallback_titles or {}).get(name, "")
    title = known_title or clean_title(title)  # קורס שכבר יש לו שם בעברית בשנה אחרת: תמיד אותו שם
    if is_new and not title:
        raise NewFolderError("חסר שם הקורס בעברית: הוא מוצג באתר.")
    if title and not known_title:
        owner = next((c.name for _, c in _courses_by_period(root) if c.name != name and (
            hebrew_title(c) or (fallback_titles or {}).get(c.name, "")) == title), None)
        if owner:
            raise NewFolderError(f"השם בעברית \"{title}\" כבר שייך לקורס {owner}. בוחרים אותו מהרשימה במקום לכתוב אותו שוב.")

    have = numbers(course_dir)
    if have and count <= len(have):
        raise NewFolderError(f"בקורס כבר יש {len(have)} מטלות. אפשר רק להגדיל את המספר.")
    if have:
        first = have[-1] + 1
    else:
        if start not in (0, 1, "0", "1"):
            raise NewFolderError("צריך לבחור אם המטלות מתחילות ב-0 או ב-1.")
        first = int(start)
    wanted = [first + i for i in range(count - len(have))]

    created_year = not (root / year).is_dir()
    for s in paths.SEMESTERS:
        (root / year / s).mkdir(parents=True, exist_ok=True)
    course_dir.mkdir(exist_ok=True)
    if is_new:
        atomic.write_json_atomic(course_dir / paths.COURSE_INFO, {"title": title, "name": name})
    made = []
    for n in wanted:
        folder = course_dir / f"Assignment {n}"
        folder.mkdir(exist_ok=True)
        if not (folder / paths.INFO).exists():
            atomic.write_json_atomic(folder / paths.INFO, {"course": name, "name": folder.name})
        (folder / paths.TO_GRADE).mkdir(exist_ok=True)
        made.append(folder.name)
    guide.write_guides(root)
    _verify(root, year, course_dir, name, title if is_new else "", made)
    return {"course": paths.course_id(course_dir), "createdYear": created_year, "createdCourse": is_new,
            "created": made, "count": len(have) + len(made)}


def _verify(root: Path, year: str, course_dir: Path, name: str, title: str, made: list[str]) -> None:
    """קוראים מחדש מהדיסק את מה שנוצר ובודקים שהכול שם. ככה אנחנו לא סומכים על כך שהכתיבה הצליחה: חסר משהו = הודעה."""
    missing = [f"{year}/{s}" for s in paths.SEMESTERS if not (Path(root) / year / s).is_dir()]
    if title:
        try:
            info = json.loads((course_dir / paths.COURSE_INFO).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            info = {}
        if info.get("title") != title or info.get("name") != name:
            missing.append(f"{course_dir.name}/{paths.COURSE_INFO}")
    for folder_name in made:
        folder = course_dir / folder_name
        details = paths.read_info_or_none(folder) if (folder / paths.INFO).is_file() else None
        if not details or details.get("name") != folder_name or details.get("course") != name:
            missing.append(f"{folder_name}/{paths.INFO}")
        missing += [f"{folder_name}/{sub}" for sub in (paths.TO_GRADE, paths.MARKED, paths.UPLOAD) if not (folder / sub).is_dir()]
        if not (folder / paths.README).is_file():
            missing.append(f"{folder_name}/{paths.README}")
    if missing:
        raise RuntimeError("הקורס נפתח חלקית, חסר: " + ", ".join(missing))
