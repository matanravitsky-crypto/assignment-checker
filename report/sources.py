"""מאיפה הדוח לוקח את מה שאין בסטטיסטיקה: נוסח השאלה והפתרון של המרצה, ושמות הטעויות עם הסוג שלהן.

המקור הקבוע של השאלות והפתרונות: גיליונות התרגילים של המרצה, `For bot/NN-*-sheet.tex` (ובתת-תיקייה `new/`), לצד תיקיית
הנתונים בוואן דרייב של המרצה. שאלה וסעיפיה, ולכל אחד הפתרון המלא (`tex.py`). איזה גיליון ואיזו שאלה: מ-`Assignment details.json`
של המטלה (`questions`: שם הגיליון ומספרי השאלות), ושם הגיליון מותאם לכותרת בראש הקובץ ("גיליון תרגילים 01: קבוצות").
אילו סעיפים: אלה שבסטטיסטיקה (כלומר במחוון של המטלה). בלי גיליון: הכותרת והתשובה מ-`rubric.json`
(`פדגוגי/Working notes/rubric.json`, שממנו rubric-builder בונה את המחוון).
"""
from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

from moodle import paths

from . import tex as _tex

TITLE_MATCH = 0.9   # שם המטלה מול שם הגיליון: רק הבדל של כתיב
MATCH = 0.7   # דמיון מינימלי בין שם הגיליון במטלה לכותרת בקובץ ("וגאומטריה" מול "וגיאומטריה")


def rubric_path(assignment_dir: Path) -> Path:
    return Path(assignment_dir) / paths.PEDAGOGY[1] / paths.RUBRIC_NOTES / paths.RUBRIC_JSON


def read_rubric(assignment_dir: Path) -> dict | None:
    """`rubric.json` של המטלה, או None כשאין אותו או שהוא פגום (הדוח נבנה גם בלעדיו, בלי תשובות)."""
    try:
        data = json.loads(rubric_path(assignment_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _list(v) -> list:
    """רשימה, או רשימה ריקה כשבקובץ (שאדם ערך) יש שם משהו אחר."""
    return v if isinstance(v, list) else []


_MD_ROW = re.compile(r"^\|\s*(\d+)([א-ת]?)\.[0-9א-ת]+\s*\|(.*)\|\s*$")          # | 9א.1 | טעות | ניכוי | נוסח |
_MD_POINTS = re.compile(r"^\|\s*(\d+)\s*\|[^|]*\|\s*\d+\s*\|\s*([^|]+?)\s*\|\s*$")   # | 16 | שם | 15 | א 5 · ב 5 |  /  | 6 | שם | 27 | א–ט, 3 כל אחד |
_MD_NOISE = re.compile(r"\((?:~?\d+/\d+|0\d{3}(?:[,\s]+0\d{3})*|ד\d+[^)]*|[A-Z]\.\d+[^)]*|שונה[^)]*)\)")


def _md_desc(cell: str) -> str:
    """תיאור שורת טעות כפי שהוא בטבלה, בלי הפניות פנימיות: מספרי הגשות, "(21/30)", "(ד2)", גרשיים אחוריים."""
    return re.sub(r"\s+", " ", _MD_NOISE.sub("", cell.replace("`", ""))).strip(" .,;")


def _md_letters(cell: str) -> list[str]:
    """אותיות הסעיפים מתא הניקוד: "א 5 · ב 5 · ג 5" או טווח, "א–ט, 3 כל אחד"."""
    rng = re.match(r"^([א-ת])\s*[–-]\s*([א-ת])", cell.strip())
    if rng:
        a, b = ord(rng.group(1)), ord(rng.group(2))
        return [chr(c) for c in range(a, b + 1)] if a <= b else []
    return re.findall(r"([א-ת])\s*[\d.]+", cell)


_ROW_ID = re.compile(r"^[0-9A-Za-zא-ת]+(?:\.[0-9A-Za-zא-ת]+)+$")   # "6א.1", "7.3", "H.11"


def report_texts(assignment_dir: Path, marks: bool = False) -> dict[str, str]:
    """מזהה שורה במחוון -> הטקסט הקצר שלה לדוח, מהעמודה "לדוח" בטבלאות הטעויות של `פדגוגי/Rubric.md` (הצוות, 2026-12-18).
    העמודה מזוהה לפי שם הכותרת, ובטבלה שבה היא אחרונה: התא שלה הוא מה שאחרי ה-`|` האחרון, כך ש-`|` בתוך נוסחה בתא אחר לא משבש אותה.
    בלי קובץ, בלי עמודה כזו (מחוון ישן) או עם תא ריק: אין ערך, והדוח מציג את הניסוח של היום. מזהה שחוזר: הראשון.
    `marks`: משאיר את הגרשיים האחוריים שסביב נוסחאות (האתר מציג לפיהם כל נוסחה משמאל לימין)."""
    path = Path(assignment_dir) / paths.PEDAGOGY[1] / "Rubric.md"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    out: dict[str, str] = {}
    active = False
    for line in lines:
        line = line.strip()
        if not (line.startswith("|") and line.endswith("|")):
            active = False
            continue
        cells = line[1:-1].split("|")
        if cells[0].strip() == "מזהה":
            active = cells[-1].strip() == "לדוח"
            continue
        if not active or len(cells) < 2:
            continue
        rid = cells[0].strip().replace("`", "").replace("**", "")
        cell = cells[-1].replace("**", "")
        text = re.sub(r"\s+", " ", cell if marks else cell.replace("`", "")).strip()
        if _ROW_ID.match(rid) and text:
            out.setdefault(rid, text)
    return out


def blocks_from_rubric_md(assignment_dir: Path) -> list[dict]:
    """בלוקים מ-`פדגוגי/Rubric.md` כשאין `rubric.json` (מחוון שנבנה בלי rubric-builder): שורות הטעות של כל סעיף, מהטבלאות
    שבהן המזהה הוא "<שאלה><סעיף>.<מספר>" (9א.1). שורה בלי אות סעיף (16.1) חלה על כל סעיפי השאלה, והסעיפים נלקחים
    מטבלת הניקוד ("א 5 · ב 5"). אותן שורות לא נכנסות פעמיים. בלי קובץ או בלי שורות כאלה: רשימה ריקה."""
    path = Path(assignment_dir) / paths.PEDAGOGY[1] / "Rubric.md"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    letters: dict[str, list[str]] = {}
    own: dict[tuple[str, str], list[dict]] = {}
    whole: dict[str, list[dict]] = {}
    for line in lines:
        pts = _MD_POINTS.match(line)
        if pts:
            got = _md_letters(pts.group(2))
            if got:
                letters[pts.group(1)] = got
                continue
        row = _MD_ROW.match(line)
        if not row:
            continue
        cells = [c.strip() for c in row.group(3).split("|")]
        desc = _md_desc(cells[0]) if cells else ""
        if not desc:
            continue
        err = {"desc": desc, "type": ""}
        target = own.setdefault((row.group(1), row.group(2)), []) if row.group(2) else whole.setdefault(row.group(1), [])
        if err not in target:
            target.append(err)
    out: list[dict] = []
    for q in sorted({k[0] for k in own} | set(whole) | set(letters), key=int):
        ls = list(dict.fromkeys(letters.get(q, []) + [k[1] for k in own if k[0] == q]))
        for letter in ls:
            errs = [*own.get((q, letter), []), *whole.get(q, [])]
            out.append({"question": q, "letters": [letter], "labels": [f"{q}{letter}"], "title": "", "answer": "", "solution": "",
                        "errors": list({e["desc"]: e for e in errs}.values())})
    return out


def blocks(assignment_dir: Path) -> list[dict]:
    """בלוקי המחוון: בלוק לכל `section` ב-rubric.json. `letter` יכול להכיל כמה סעיפים זהים ("א, ב, ד, ה", `count`),
    ואז הבלוק אחד והסעיפים בו חולקים תשובה. כל בלוק:
    `{"question", "letters", "labels", "title", "answer", "solution", "errors": [{"desc", "type"}]}`.
    התווית היא שם השאלה ואות הסעיף ("קבוצות 11" + "א" = "קבוצות 11א"), כמו התוויות בציונים ובסטטיסטיקה."""
    rubric = read_rubric(assignment_dir)
    out: list[dict] = []
    for q in _list((rubric or {}).get("questions") if isinstance(rubric, dict) else None):
        if not isinstance(q, dict):
            continue
        name = str(q.get("n") or "").strip()
        for s in _list(q.get("sections")):
            if not isinstance(s, dict):
                continue
            letters = [x.strip() for x in str(s.get("letter") or "").split(",") if x.strip()]
            out.append({
                "question": name, "letters": letters, "labels": [f"{name}{x}" for x in letters],
                "title": str(s.get("title") or "").strip(), "answer": str(s.get("answer") or "").strip(),
                "solution": str(s.get("solution") or "").strip(),
                "errors": [{"desc": str(e.get("desc") or "").strip(), "type": str(e.get("type") or "").strip()}
                           for e in _list(s.get("errors")) if isinstance(e, dict) and e.get("desc")],
            })
    return out or blocks_from_rubric_md(assignment_dir)   # מחוון בלי rubric.json (הגשה 3 והלאה): שורות הטעות מ-Rubric.md


def question_text(assignment_dir: Path, block: dict) -> str:
    """כשאין גיליון של המרצה: כותרת הסעיף במחוון (תיאור קצר, לא הנוסח המלא)."""
    return block.get("title") or ""


def solution_text(assignment_dir: Path, block: dict) -> tuple[str, str]:
    """כשאין גיליון של המרצה: (התשובה הסופית, קווי הפתרון) מהמחוון. קווי הפתרון הם שורות מתמטיקה (LaTeX) או ריק."""
    return block.get("answer") or "", block.get("solution") or ""


# ---------- גיליונות התרגילים של המרצה ----------
def sheets_dir(assignment_dir: Path) -> Path:
    """`For bot`, לצד תיקיית הנתונים (`Exercise Checking System`) בוואן דרייב של המרצה."""
    return paths.root_of(assignment_dir).parent / paths.FOR_BOT


def find_sheets(folder: Path) -> list[tuple[int, str, Path]]:
    """`[(מספר גיליון, שם, נתיב)]` לכל `*-sheet.tex` בתיקייה ובתת-תיקיות. אותו מספר בכמה מקומות: העדכני."""
    best: dict[int, tuple[float, int, str, Path]] = {}
    for p in sorted(Path(folder).rglob("*-sheet.tex")) if Path(folder).is_dir() else []:
        try:
            head = p.read_text(encoding="utf-8", errors="replace")[:2000]  # קובץ בקידוד אחר לא מפיל את כל השאר
            mtime = p.stat().st_mtime
        except OSError:
            continue
        found = _tex.sheet_title(head)
        if found and (found[0] not in best or mtime > best[found[0]][0]):
            best[found[0]] = (mtime, found[0], found[1], p)
    return [(n, title, p) for _, n, title, p in sorted(best.values(), key=lambda t: t[1])]


def _norm(name: str) -> str:
    """שם גיליון להשוואה: בלי "דף ", בלי LaTeX וסימני פיסוק ורווחים."""
    s = re.sub(r"^דף\s+", "", name.strip())
    s = re.sub(r"\$?\\mathbb\{R\}\^2\$?", "ℝ²", s)
    s = re.sub(r"\$?\\mathbb\{R\}\^3\$?", "ℝ³", s)
    s = s.replace("$", "")
    return re.sub(r"[\s,.:;\-–()]+", "", s)


@lru_cache(maxsize=32)
def _parsed(path: str, mtime: float) -> dict:
    return _tex.parse_sheet(Path(path).read_text(encoding="utf-8", errors="replace"))


def _by_title(title: str, sheets: list[tuple[int, str, Path]]) -> Path | None:
    """הגיליון ששמו הוא שם המטלה ("הגשה 4 - מטריצות הפיכות" -> "מטריצות הפיכות"; "... חלק ב" נשאר אותו גיליון)."""
    want = _norm(re.sub(r"^\s*הגשה\s*\d+", "", title or ""))
    if not want or not sheets:
        return None
    # אותו שם, או אותו שם ואחריו "חלק ב". שם שרק מכיל את שם הגיליון ("קבוצות ויחסים" מול "קבוצות", של קורס אחר)
    # או רק דומה לו ("מטריצות הפיכות" מול "מטריצות מיוחדות") אינו אותו גיליון
    def score(t: str) -> float:
        n = _norm(t)
        return 1.0 if n and re.fullmatch(re.escape(n) + r"(?:חלק[א-ת])?", want) else SequenceMatcher(None, want, n).ratio()

    best, path = max(((score(t), p) for _, t, p in sheets), key=lambda x: x[0])
    return path if best >= TITLE_MATCH else None


def _expected(info: dict) -> tuple[int, list[int]] | None:
    """(מספר הגיליון, מספרי השאלות) מ-`expected_sheet` ("דף 4: מערכות משוואות לינאריות, שאלות 9, 10, 13"), או None.
    בלי מספרי שאלות: כל שאלות הגיליון."""
    text = str(info.get("expected_sheet") or "")
    m = re.search(r"דף\s+(\d+)", text)
    if not m:
        return None
    tail = text.split("שאלות", 1)[1] if "שאלות" in text else ""
    return int(m.group(1)), [int(n) for n in re.findall(r"\d+", tail)]


def sheet_lookup(assignment_dir: Path, by_title: bool = False):
    """פונקציה `lookup(שם שאלה)` -> `{"text", "solutions", "parts"}` מגיליון התרגילים של המרצה, או None כשאין
    (אין `For bot`, אין לשאלה גיליון במטלה, או הגיליון לא נמצא). שם השאלה נגמר במספר שלה ("קבוצות 11")."""
    a = Path(assignment_dir)
    info = paths.read_info(a)
    info = info if isinstance(info, dict) else {}
    wanted = [(str(q.get("sheet") or ""), [int(n) for n in _list(q.get("numbers")) if str(n).isdigit()])
              for q in _list(info.get("questions")) if isinstance(q, dict)]
    sheets = find_sheets(sheets_dir(a))
    by_no = {n: (t, p) for n, t, p in sheets}
    expected = _expected(info) if not wanted else None   # מטלה בלי `questions`: הגיליון והשאלות מ-`expected_sheet`
    # by_title (הבדיקה הידנית): מטלה שבפרטים שלה לא רשום איזה גיליון ואילו שאלות - הגיליון לפי שם המטלה
    titled = _by_title(str(info.get("title") or ""), sheets) if by_title and not wanted else None

    def lookup(qname: str) -> dict | None:
        m = re.search(r"(\d+)\s*$", qname)
        if not m or not sheets:
            return None
        num = int(m.group(1))
        if expected and expected[0] in by_no and (not expected[1] or num in expected[1]):
            path = by_no[expected[0]][1]
            try:
                return _parsed(str(path), path.stat().st_mtime).get(num)
            except OSError:
                return None
        if titled:
            try:
                return _parsed(str(titled), titled.stat().st_mtime).get(num)
            except OSError:
                return None
        cands = [name for name, nums in wanted if num in nums]
        if len(cands) > 1:   # אותו מספר שאלה בשני גיליונות: לפי המילה הראשונה בשם השאלה
            word = (qname[:m.start()].split() or [""])[0]
            cands = [c for c in cands if word and word in c] or cands[:1]
        if not cands:
            return None
        want = _norm(cands[0])
        score, path = max(((SequenceMatcher(None, want, _norm(t)).ratio(), p) for _, t, p in sheets), key=lambda x: x[0])
        if score < MATCH:
            return None
        try:
            return _parsed(str(path), path.stat().st_mtime).get(num)
        except OSError:
            return None

    return lookup
