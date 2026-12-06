"""איחוד של ניסוחים של אותה הערה בטבלת "טעויות נפוצות" של כל סעיף, ב-Claude, רק כשהוא בטוח (אריאל, 2026-12-06).

האיחוד של `model.unit_mistakes` הוא לפי דמיון בין מחרוזות, ולכן הערות שאומרות אותו דבר במילים אחרות נשארות שורות נפרדות
והרשימה ארוכה. כאן Claude רואה את שורות כל סעיף (ניסוח ואחוז, בלי עבודות ובלי תלמידים) ומחזיר קבוצות של שורות שהן
**בוודאות** אותה הערה. ספק = נשארות נפרדות. אחרי Claude הקוד בודק כל קבוצה שוב ושובר אותה כשחבר בה הפוך בשלילה
("כתב X" מול "לא כתב X"), כיוון הפוך של יחס ("A⊆B" מול "B⊆A") או ניכוי שונה.

    Assignment 0 - .../Reports/Mistake merges.json
      {"units": {"<מזהה סעיף>": {"sig": "<חתימה של השורות שנשלחו>", "groups": [["<key>", "<key>"], ...]}}, "saved_at"}

התשובה נשמרת לפי חתימת השורות של הסעיף: אותן שורות = אותה תשובה, בלי קריאה חדשה ל-Claude, והדוח יוצא אותו דבר בכל הפקה ואצל
כל אחד בצוות. הדוח לא נופל כש-Claude לא זמין: אז נשאר האיחוד הרגיל.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from moodle import paths

from . import model as _m
from . import suggest as _suggest

MIN_COUNT = 2           # שורה של עבודה אחת לא תעלה את הסעיף מעל הסף, ואין טעם לשלוח אותה
MAX_ROWS_PER_UNIT = 40  # הנפוצות ביותר
MAX_ROWS_PER_CALL = 200
WORKERS = 4

SCHEMA = {
    "type": "object",
    "properties": {"groups": {"type": "array", "items": {"type": "object", "properties": {
        "ids": {"type": "array", "items": {"type": "string"}, "minItems": 2}},
        "required": ["ids"], "additionalProperties": False}}},
    "required": ["groups"], "additionalProperties": False,
}

RULES = """אתה עוזר לצמצם רשימה של "טעויות נפוצות" בדוח לסגל ההוראה (אלגברה ליניארית ומתמטיקה דיסקרטית).
לכל סעיף יש שורות: כל שורה היא הערה שהבודק כתב לתלמידים, עם אחוז העבודות שקיבלו אותה. לפעמים אותה הערה כתובה בכמה
ניסוחים שונים, והרשימה ארוכה בלי צורך. החזר קבוצות של שורות (ids) **מאותו סעיף** שהן **בוודאות אותה הערה**: אותה טעות בדיוק,
שהמרצה היה מתקן בדיוק באותו אופן. הקוד יחבר את האחוזים שלהן.
כללים:
- רק כשאתה בטוח. כשיש ספק, אל תאחד: שורה שנשארת לבדה טובה מאיחוד שגוי.
- היזהר מניסוחי שלילה. "כתב X" ו"לא כתב X" הן הפכים ולא אותה הערה. "חסר X" ו"כתב בלי X" הן אותה הערה. "לא הוכיח A⊆B" ו"לא הוכיח B⊆A"
  הן שתי הערות שונות. טעות והיעדרה (למשל "הגיע לסתירה" מול "לא הגיע לסתירה") לא מתאחדות לעולם.
- אל תאחד שורות שמצביעות על שלב אחר בפתרון, על נוסחה אחרת, או על סוג אחר של טעות, גם אם המילים דומות. אל תאחד לפי נושא כללי
  ("טעויות חשבון"): רק אותה הערה.
- שורה שמתארת פעולה או מקרה מסוים שהשורה השנייה לא מזכירה (למשל "כולל מחיקת שורת אפסים כדי להשוות גדלים", או "החלוקה רק בתווית ולא בוצעה")
  נשארת נפרדת, גם אם הנושא זהה. תוספת שרק מפרטת או מדייקת את אותה טעות ("שמנומקת ונכונה", "מ-A ל-B") לא מפרידה.
- אל תאחד שורות עם ניכוי (deduction) שונה.
- שורה בקבוצה אחת בלבד. קבוצה היא לפחות שתי שורות. שורות שלא מתאחדות עם אף אחת לא מופיעות בתשובה.
- אל תוסיף מספרים, שמות או טקסט: מזהים בדיוק כפי שקיבלת.
החזר רק את התוצאה המובנית."""


def file_for(assignment_dir: Path) -> Path:
    return Path(assignment_dir) / paths.REPORTS / paths.REPORT_MERGES


def _read_raw(assignment_dir: Path) -> dict:
    try:
        data = json.loads(file_for(assignment_dir).read_text(encoding="utf-8"))
        return data["units"] if isinstance(data["units"], dict) else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def read(assignment_dir: Path) -> dict[str, list[list[str]]]:
    """מזהה סעיף -> קבוצות האיחוד השמורות שלו (רשימות של `key`), ריק כשאין."""
    try:
        return {u: [list(g) for g in e["groups"]] for u, e in _read_raw(assignment_dir).items()}
    except (KeyError, TypeError, AttributeError):
        return {}


def _save(assignment_dir: Path, units: dict) -> None:
    path = file_for(assignment_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"units": units, "saved_at": datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(tmp, path)


def _sig(keys: list[str]) -> str:
    return hashlib.sha256(json.dumps(sorted(keys), ensure_ascii=False).encode()).hexdigest()[:16]


def candidates(stats: dict, blocks: list[dict]) -> dict[str, list[dict]]:
    """מזהה סעיף -> השורות ששווה לשלוח (לפי הנפוצות, לפחות MIN_COUNT עבודות), רק בסעיף שיש בו לפחות שתיים."""
    out: dict[str, list[dict]] = {}
    for q in _m.group_units(stats.get("per_question") or [], blocks):
        for u in q["units"]:
            rows = [r for r in _m.unit_mistakes(u["qs"], u["block"], u["letters"])["rows"] if r["count"] >= MIN_COUNT]
            rows.sort(key=lambda r: (-r["count"], r["key"]))
            if len(rows) >= 2:
                out[u["id"]] = rows[:MAX_ROWS_PER_UNIT]
    return out


def _compatible(a: dict, b: dict) -> bool:
    """אחרי Claude: שני ניסוחים שמסמנים הפך (שלילה בצד אחד בלבד, יחס בכיוון הפוך או ניכוי שונה) לא מתאחדים."""
    ta, tb = a["key"], b["key"]
    if bool(_m._negations(ta)) != bool(_m._negations(tb)):
        return False
    ra, rb = _m._relations(ta), _m._relations(tb)
    if ra and rb and not ra & rb:
        return False
    da, db = a.get("deduction"), b.get("deduction")
    return da is None or db is None or da == db


def checked(groups: list[list[dict]]) -> list[list[dict]]:
    """קבוצות אחרי הבדיקה: חברים שלא תואמים לראשון בקבוצה יוצאים ממנה, וקבוצה של אחד נופלת."""
    out = []
    for g in groups:
        ok = [g[0]] + [r for r in g[1:] if _compatible(g[0], r)]
        if len(ok) >= 2:
            out.append(ok)
    return out


def _prompt(batch: dict[str, list[dict]]) -> tuple[str, dict[str, dict]]:
    lookup: dict[str, dict] = {}
    units = []
    for ui, (uid, rows) in enumerate(batch.items(), 1):
        shown = []
        for ri, r in enumerate(rows, 1):
            lookup[f"{ui}.{ri}"] = {"unit": uid, **r}
            shown.append({"id": f"{ui}.{ri}", "text": r["text"], "pct": r["pct"], "deduction": r["deduction"],
                          "other_wordings": [t for t in r["wordings"] if t != r["text"]][:3]})
        units.append({"section": ui, "rows": shown})
    return RULES + "\n\nהסעיפים:\n" + json.dumps(units, ensure_ascii=False, indent=1), lookup


def ask(batch: dict[str, list[dict]], ask_claude=None) -> dict[str, list[list[str]]]:
    """קריאה אחת ל-Claude על כמה סעיפים. מחזירה מזהה סעיף -> קבוצות של `key`, אחרי הבדיקה בקוד.
    `ask_claude(text) -> {"groups": [{"ids": [...]}]}`; ברירת המחדל: Claude Code. `RuntimeError` כשלא הצליח."""
    text, lookup = _prompt(batch)
    answer = (ask_claude or (lambda t: _suggest.ask_claude(t, schema=SCHEMA)))(text)
    used: set[str] = set()
    per_unit: dict[str, list[list[dict]]] = {}
    for g in answer.get("groups") or []:
        ids = [i for i in dict.fromkeys(g.get("ids") or []) if i in lookup and i not in used]
        if len(ids) < 2 or len({lookup[i]["unit"] for i in ids}) != 1:   # קבוצה שחוצה סעיפים נזרקת כולה
            continue
        used.update(ids)
        per_unit.setdefault(lookup[ids[0]]["unit"], []).append([lookup[i] for i in ids])
    return {uid: [[r["key"] for r in g] for g in checked(groups)] for uid, groups in per_unit.items()}


def _batches(todo: dict[str, list[dict]]) -> list[dict[str, list[dict]]]:
    out, cur, size = [], {}, 0
    for uid, rows in todo.items():
        if cur and size + len(rows) > MAX_ROWS_PER_CALL:
            out.append(cur)
            cur, size = {}, 0
        cur[uid] = rows
        size += len(rows)
    if cur:
        out.append(cur)
    return out


def ensure(assignment_dir: Path, stats: dict, blocks: list[dict], ask_claude=None) -> dict[str, list[list[str]]]:
    """האיחודים של המטלה: מה ששמור, ולסעיפים שהשורות שלהם השתנו (או חדשים) קריאה ל-Claude ושמירה. סעיף שהקריאה עליו נכשלה
    נשאר בלי איחוד של Claude (האיחוד הרגיל חל) ולא נשמר, כדי שהפקה הבאה תנסה שוב. לא מרים שגיאה."""
    a = Path(assignment_dir)
    try:
        cands = candidates(stats, blocks)
    except Exception:  # noqa: BLE001
        return read(a)
    saved = _read_raw(a)
    todo = {uid: rows for uid, rows in cands.items() if (saved.get(uid) or {}).get("sig") != _sig([r["key"] for r in rows])}
    if todo:
        def one(batch):
            try:
                return batch, ask(batch, ask_claude)
            except Exception as e:  # noqa: BLE001  # Claude לא מותקן, לא מחובר, או נכשל: הדוח ממשיך באיחוד הרגיל
                logging.getLogger(__name__).warning("איחוד הערות ב-Claude נכשל: %s: %s", type(e).__name__, e)
                return batch, None
        with ThreadPoolExecutor(WORKERS) as pool:
            results = list(pool.map(one, _batches(todo)))
        for batch, got in results:
            if got is None:
                continue
            for uid, rows in batch.items():
                saved[uid] = {"sig": _sig([r["key"] for r in rows]), "groups": got.get(uid, [])}
        if any(got is not None for _, got in results):
            _save(a, saved)
    return {uid: [list(g) for g in e.get("groups") or []] for uid, e in saved.items() if uid in cands}
