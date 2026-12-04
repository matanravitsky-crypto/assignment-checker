"""הצעת טיוטה לחלק הפותח של הדוח, בקריאה אחת ל-Claude Code (במנוי של מי שלוחץ, בלי מפתח API).

הקיבוץ האוטומטי (`summary.themes`) מזהה ניסוחים דומים, אבל לא יודע ששני נושאים הם אותה בעיה ("כתב את הנקודה בלי סוגרי קבוצה"
ו"כתב זוג בסוגריים עגולים בלבד"). Claude מקבל את רשימת הנושאים (שם, אחוז, דוגמה: לא עבודות ולא תלמידים) ומחזיר: אילו נושאים הם
בעיה מרכזית אחת, כותרת, ו"המלצה לשיעור" לכל בעיה. ההצעה נשמרת כעריכות (`Summary edits.json`) שאדם עובר עליהן ומאשר או משנה
לפני ההפקה. המספרים נשארים מחושבים מהנתונים: Claude לא נותן אף מספר.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from moodle import claude_code, settings

from . import summary as _s

TIMEOUT_S = 300
BUDGET_USD = 1.0
PROMPT_MIN_PCT = 2     # Claude מקבל כל נושא מאחוז זה (אריאל, 2026-12-03); קטנים ממנו נשארים בדוח כמו שהם
MAX_THEMES = 150       # תקרת ביטחון לאורך הבקשה
DEFAULT_MODEL = "claude-sonnet-5-5"

SCHEMA = {
    "type": "object",
    "properties": {
        "problems": {"type": "array", "maxItems": _s.PROBLEMS_MAX, "items": {"type": "object", "properties": {
            "title": {"type": "string"},
            "bullets": {"type": "array", "minItems": 1, "items": {"type": "object", "properties": {
                "name": {"type": "string"}, "themes": {"type": "array", "items": {"type": "string"}, "minItems": 1}},
                "required": ["name", "themes"], "additionalProperties": False}},
            "lead": {"type": "string"}, "recommendation": {"type": "string"}},
            "required": ["title", "bullets", "recommendation"], "additionalProperties": False}},
        "less": {"type": "array", "items": {"type": "string"}},
        "skip": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["problems", "less", "skip"], "additionalProperties": False,
}

RULES = """אתה עוזר לכתוב עמוד פתיחה בדוח לסגל ההוראה (מרצים ומתרגלים) על מטלה באלגברה ליניארית או במתמטיקה דיסקרטית.
מקבלים רשימת נושאים: כל נושא הוא טעות שתלמידים עשו, כבר מקובצת מניסוחים דומים, עם אחוז התלמידים שעשו אותה. החזר:
- problems: עד 6 "בעיות מרכזיות". בעיה היא קבוצה של טעויות קרובות במהותן. לכל בעיה: title (כותרת קצרה בעברית פשוטה), lead (משפט אחד,
  או ריק), recommendation (המלצה לשיעור), ו-bullets: השורות של הבעיה. **שורה (bullet) היא טעות אחת**, ומה שבתוכה הוא כמה נושאים
  מהרשימה שהם אותה טעות בניסוחים שונים (למשל "כתב את הנקודה בלי סוגרי קבוצה" ו"כתב זוג בסוגריים עגולים בלבד"). המספר של השורה יהיה
  האיחוד של התלמידים שלהם, וחישוב המספר הוא של המערכת. לכל שורה: name (שם קצר וברור לטעות) ו-themes (מזהי הנושאים שבתוכה, לפחות אחד).
- less: מזהי נושאים שאינם בעיה מרכזית אבל כדאי להזכיר כ"טעויות נוספות, פחות נפוצות".
- skip: נושאים שלא נכנסים לדוח.
כללים:
- שפה אנושית, פשוטה, בלי סגנון צ'אט. כל טענה בשורה נפרדת: ב-lead ובהמלצה לא מצופפים כמה טענות במשפט אחד.
- המלצה לשיעור: שורה עד שתיים, פעולה מוחשית אחת שהמרצה עושה בכיתה (למשל השוואה על הלוח, תבנית קבועה, פתרון כפול, הרגל של בדיקה),
  קשורה ישירות לטעות של אותה בעיה. בלי עצות כלליות כמו "לתרגל יותר". אם אין לך מידע לפעולה מוחשית, השאר את ההמלצה ריקה.
- בלי טעויות רדודות של ביצוע (טעות חשבון, סימן שגוי, חלוקה, העתקה שגויה) אלא אם הן מצביעות על אי-הבנה של מושג או של צורת כתיבה:
  נושא כזה עובר ל-skip או ל-less. מתמקדים בטעויות של הבנה ושל כתיבה מתמטית.
- לא להוסיף שום מספר, אחוז, שם של תלמיד או טענה שהנתונים לא מראים. לא לדבר על נקודות, ניקוד או הורדות.
- איחוד נושאים לשורה אחת רק כשהם באמת אותה טעות. אל תאחד טעות עם ההפך שלה (למשל "כתב X" עם "לא כתב X"), ואל תאחד טעויות שהמרצה
  יתקן בשני אופנים שונים בכיתה. כשיש ספק, השאר בשורות נפרדות.
- נושא שמופיע בשתי קבוצות אסור. כל מזהה בדיוק כפי שקיבלת.
החזר רק את התוצאה המובנית."""


def prompt(sm: dict) -> str:
    rows = [{"id": t["id"], "name": t["name"], "pct": t["pct"], "example": t["example"],
             "wordings": [v["text"] for v in t["variants"]]} for t in sm["themes"] if t["pct"] >= PROMPT_MIN_PCT][:MAX_THEMES]
    return RULES + "\n\nהנושאים:\n" + json.dumps(rows, ensure_ascii=False, indent=1)


def ask_claude(text: str, run=subprocess.run) -> dict:
    """קריאה אחת ל-Claude Code בלי כלים, בתיקייה זמנית ריקה. מרים RuntimeError עם הודעה בעברית כשלא הצליחה."""
    claude = claude_code.find_claude()
    if not claude:
        raise RuntimeError(claude_code.NOT_INSTALLED)
    folder = Path(tempfile.mkdtemp(prefix="report-suggest-")).absolute()
    try:
        cmd = [claude, "-p", "--no-chrome", "--no-session-persistence", "--setting-sources", "project", "--strict-mcp-config",
               "--tools", "", "--output-format", "json", "--max-budget-usd", str(BUDGET_USD),
               "--json-schema", json.dumps(SCHEMA, separators=(",", ":")), "--model", settings.get("REPORT_MODEL", DEFAULT_MODEL)]
        try:
            proc = run(cmd, input=text, capture_output=True, text=True, encoding="utf-8", timeout=TIMEOUT_S, cwd=folder)
        except Exception as e:
            raise RuntimeError(claude_code.failure_message(e, TIMEOUT_S)) from e
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    answer, problem = claude_code.read_run(proc)
    if answer is None:
        raise RuntimeError(problem)
    return answer


def to_edits(answer: dict, sm: dict, keep: dict | None = None) -> dict:
    """התשובה של Claude כעריכות של הטיוטה (`summary.clean`). מזהה שלא ברשימה נזרק, ונושא שמופיע פעמיים נשאר במקום הראשון.
    `keep`: עריכות קיימות של אדם (שם נושא, פתיחה) נשמרות מעל ההצעה."""
    ids = {t["id"] for t in sm["themes"]}
    themes: dict[str, dict] = {}
    problems: dict[str, dict] = {}
    for k, p in enumerate((answer.get("problems") or [])[:_s.PROBLEMS_MAX], 1):
        pid = f"p{k}"
        bullets = p.get("bullets") or [{"themes": [t]} for t in p.get("themes") or []]   # בלי bullets: כל נושא שורה בפני עצמה
        placed = False
        for b in bullets:
            members = [t for t in b.get("themes") or [] if t in ids and t not in themes]
            if not members:
                continue
            head = members[0]
            themes[head] = {"place": pid, **({"name": b["name"]} if b.get("name") else {})}
            for t in members[1:]:
                themes[t] = {"into": head}
            placed = True
        if placed:
            problems[pid] = {x: p.get(x) for x in ("title", "lead", "recommendation") if p.get(x)}
    for t in answer.get("less") or []:
        if t in ids and t not in themes:
            themes[t] = {"place": "less"}
    for t in answer.get("skip") or []:
        if t in ids and t not in themes:
            themes[t] = {"place": "hidden"}
    out = {"themes": themes, "problems": problems}
    for k in ("headline", "intro"):
        if (keep or {}).get(k):
            out[k] = keep[k]
    for tid, e in ((keep or {}).get("themes") or {}).items():   # שם שאדם נתן לנושא נשמר
        if e.get("name") and tid in ids:
            out["themes"].setdefault(tid, {})["name"] = e["name"]
    return _s.clean(out)


def suggest(assignment_dir: Path, sm: dict, by: str = "", ask=None) -> dict:
    """מבקש הצעה, שומר אותה כעריכות ומחזיר אותן. `ask(text) -> dict` להחלפה בבדיקות."""
    answer = (ask or ask_claude)(prompt(sm))
    edits = to_edits(answer, sm, _s.read_edits(assignment_dir))
    return _s.save_edits(assignment_dir, edits, by)
