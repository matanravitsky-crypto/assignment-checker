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

from . import model as _m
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
                "name": {"type": "string"}, "themes": {"type": "array", "items": {"type": "string"}, "minItems": 1},
                "unsure": {"type": "boolean"}},
                "required": ["name", "themes", "unsure"], "additionalProperties": False}},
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
  האיחוד של התלמידים שלהם, וחישוב המספר הוא של המערכת. לכל שורה: name (שם קצר וברור לטעות), themes (מזהי הנושאים שבתוכה, לפחות אחד)
  ו-unsure: true רק כששורה מאחדת כמה נושאים ואתה לא בטוח שהם באמת אותה טעות (אדם יאשר או ידחה את האיחוד). כשהאיחוד ברור, או
  כשיש בשורה נושא אחד, unsure הוא false. אל תסמן unsure כדי "להיות בטוח": רק איחוד שיש לך ספק אמיתי בו.
- less: מזהי נושאים שאינם בעיה מרכזית אבל כדאי להזכיר כ"טעויות נוספות, פחות נפוצות".
- skip: נושאים שלא נכנסים לדוח.
כללים:
- שפה אנושית, פשוטה, בלי סגנון צ'אט. כל טענה בשורה נפרדת: ב-lead ובהמלצה לא מצופפים כמה טענות במשפט אחד.
- המלצה לשיעור: שורה עד שתיים, פעולה מוחשית אחת שהמרצה עושה בכיתה (למשל השוואה על הלוח, תבנית קבועה, פתרון כפול, הרגל של בדיקה),
  קשורה ישירות לטעות של אותה בעיה. בלי עצות כלליות כמו "לתרגל יותר". אם אין לך מידע לפעולה מוחשית, השאר את ההמלצה ריקה.
- טעויות רדודות של ביצוע חד-פעמי, כמו טעות בחלוקה ב-2 או סימן שגוי בהעברת אגף, לא נכנסות לבעיות מרכזיות (skip או less). זה כל מה שנכלל
  בכלל הזה: טעויות חשבון אחרות שחוזרות אצל הרבה תלמידים הן בעיה מרכזית אחת (למשל "טעויות חשבון במרוכבים"), עם המלצה כמו להציב את
  התשובה חזרה במשוואה.
- נושאים מאותו סוג, גם בניסוחים שונים או בסעיפים שונים (למשל כל הדרכים לכתוב לא נכון את צורת קבוצת הפתרונות, או כל טעויות החשבון),
  נכנסים לאותה בעיה. אל תשאיר אותם כשורות נפרדות בטעויות הפחות נפוצות. טעות בנושא של הדף עצמו היא בעיה מרכזית.
- ב"קבוצות נושאים מאותו סוג" שבסוף הרשימה יש קבוצות שמצטברות לאחוז גבוה. כל קבוצה כזו חייבת להיות בעיה מרכזית, או חלק מבעיה מרכזית.
- לא להוסיף שום מספר, אחוז, שם של תלמיד או טענה שהנתונים לא מראים. לא לדבר על נקודות, ניקוד או הורדות.
- איחוד נושאים לשורה אחת רק כשהם באמת אותה טעות. אל תאחד טעות עם ההפך שלה (למשל "כתב X" עם "לא כתב X"), ואל תאחד טעויות שהמרצה
  יתקן בשני אופנים שונים בכיתה. כשיש ספק אמיתי, אחד ובכל זאת סמן unsure=true, כדי שאדם יחליט.
- נושא שמופיע בשתי קבוצות אסור. כל מזהה בדיוק כפי שקיבלת.
החזר רק את התוצאה המובנית."""


FAMILY_MIN_PCT = 15    # קבוצת נושאים מאותו סוג שמצטברת לאחוז הזה חייבת להיות בעיה מרכזית


def _kind(t: dict) -> str:
    """סוג הנושא: שתי המילים הראשונות של הניסוח הנפוץ בו ("טעות חשבון", "שגיאת צורה")."""
    text = max(t["variants"], key=lambda v: v["students"])["text"]
    words = _m._head(text).split()[:2]
    return " ".join(words) if len(words) == 2 and all(len(w) >= 3 and w not in _m._FILLER for w in words) else ""   # "כתב את" לא סוג


def families(sm: dict) -> list[dict]:
    """קבוצות של לפחות שני נושאים שמתחילים באותן שתי מילים ומצטברות ל-FAMILY_MIN_PCT ומעלה:
    `[{"kind", "ids", "pct"}]`, מהגדולה לקטנה. אותו תלמיד נספר פעם אחת. נושאים מתחת ל-PROMPT_MIN_PCT לא נספרים (Claude לא רואה אותם)."""
    groups: dict[str, list[dict]] = {}
    for t in sm["themes"]:
        if t["pct"] >= PROMPT_MIN_PCT and t["variants"] and (kind := _kind(t)):
            groups.setdefault(kind, []).append(t)
    out = []
    for kind, ts in groups.items():
        students = set().union(*(t["students"] for t in ts))
        pct = _s._pct(len(students), sm["graded"])
        if len(ts) >= 2 and pct >= FAMILY_MIN_PCT:
            out.append({"kind": kind, "ids": [t["id"] for t in ts], "pct": pct})
    return sorted(out, key=lambda f: -f["pct"])


def prompt(sm: dict) -> str:
    rows = [{"id": t["id"], "name": t["name"], "pct": t["pct"], "example": t["example"],
             "wordings": [v["text"] for v in t["variants"]]} for t in sm["themes"] if t["pct"] >= PROMPT_MIN_PCT][:MAX_THEMES]
    shown = {r["id"] for r in rows}
    fams = [{"kind": f["kind"], "themes": [i for i in f["ids"] if i in shown], "pct_of_students": f["pct"]} for f in families(sm)]
    return (RULES + "\n\nהנושאים:\n" + json.dumps(rows, ensure_ascii=False, indent=1)
            + ("\n\nקבוצות נושאים מאותו סוג (כל אחת חייבת להיות בעיה מרכזית או חלק ממנה):\n" + json.dumps(fams, ensure_ascii=False, indent=1) if fams else ""))


def ask_claude(text: str, run=subprocess.run, schema: dict | None = None, model: str | None = None,
               budget_usd: float | None = None, timeout_s: float | None = None, prefix: str = "report-suggest-") -> dict:
    """קריאה אחת ל-Claude Code בלי כלים, בתיקייה זמנית ריקה. מרים RuntimeError עם הודעה בעברית כשלא הצליחה.
    זו גם הקריאה של חלקים אחרים (`report.ask_claude`, למשל dashboard/new_understand.py), כדי שהדגלים שנועלים את Claude
    יהיו כתובים במקום אחד. בלי model / budget_usd / timeout_s / prefix: בדיוק כמו בדוח (REPORT_MODEL, BUDGET_USD, TIMEOUT_S)."""
    claude = claude_code.find_claude()
    if not claude:
        raise RuntimeError(claude_code.NOT_INSTALLED)
    budget = BUDGET_USD if budget_usd is None else budget_usd
    timeout = TIMEOUT_S if timeout_s is None else timeout_s
    folder = Path(tempfile.mkdtemp(prefix=prefix)).absolute()
    try:
        cmd = [claude, "-p", "--no-chrome", "--no-session-persistence", "--setting-sources", "project", "--strict-mcp-config",
               "--tools", "", "--output-format", "json", "--max-budget-usd", str(budget),
               "--json-schema", json.dumps(schema or SCHEMA, separators=(",", ":")),
               "--model", model or settings.get("REPORT_MODEL", DEFAULT_MODEL)]
        try:
            proc = run(cmd, input=text, capture_output=True, text=True, encoding="utf-8", timeout=timeout, cwd=folder)
        except Exception as e:
            raise RuntimeError(claude_code.failure_message(e, timeout)) from e
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    answer, problem = claude_code.read_run(proc)
    if answer is None:
        raise RuntimeError(problem)
    return answer


def to_edits(answer: dict, sm: dict, keep: dict | None = None, maybe: list | None = None) -> dict:
    """התשובה של Claude כעריכות של הטיוטה (`summary.clean`). מזהה שלא ברשימה נזרק, ונושא שמופיע פעמיים נשאר במקום הראשון.
    `keep`: עריכות קיימות של אדם (שם נושא, פתיחה) נשמרות מעל ההצעה.
    `maybe`: איחוד ש-Claude לא בטוח בו (`unsure`) לא נשמר; הוא נוסף לרשימה הזאת כ-`{"head", "members"}` כדי שאדם יאשר או ידחה."""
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
            if b.get("unsure") and len(members) > 1 and maybe is not None:
                maybe.append({"head": head, "members": members[1:]})
                continue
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


def ensure_families(edits: dict, sm: dict) -> dict:
    """רשת ביטחון: קבוצת נושאים גדולה מאותו סוג (`families`) ש-Claude השאיר מחוץ לבעיות המרכזיות נכנסת לבעיה מרכזית אחת, בלי תלות
    ב-Claude: הנושא הגדול בה הוא הראש, והשאר מאוחדים אליו. בעיה חדשה מקבלת את המקום הפנוי הבא (עד PROBLEMS_MAX); אם אין, נשארת
    ב"פחות נפוצות" אבל כשורה אחת."""
    themes = edits.get("themes") or {}
    by_id = {t["id"]: t for t in sm["themes"]}
    taken = {int(e["place"][1:]) for e in themes.values() if str(e.get("place", "")).startswith("p")}

    def central(i: str) -> bool:
        e = themes.get(i) or {}
        return str(e.get("place", "")).startswith("p") or bool(e.get("into") and str((themes.get(e["into"]) or {}).get("place", "")).startswith("p"))

    for f in families(sm):
        if any(central(i) for i in f["ids"]):
            continue
        ids = sorted(f["ids"], key=lambda i: -by_id[i]["count"])
        free = next((k for k in range(1, _s.PROBLEMS_MAX + 1) if k not in taken), None)
        head = ids[0]
        themes[head] = {**{k: v for k, v in (themes.get(head) or {}).items() if k != "into"}, "place": f"p{free}" if free else "less"}
        for i in ids[1:]:
            themes[i] = {"into": head}
        if free:
            taken.add(free)
    return _s.clean({**edits, "themes": themes})


def suggest(assignment_dir: Path, sm: dict, by: str = "", ask=None, maybe: list | None = None) -> dict:
    """מבקש הצעה, שומר אותה כעריכות ומחזיר אותן. `ask(text) -> dict` להחלפה בבדיקות. `maybe`: ראו `to_edits`."""
    answer = (ask or ask_claude)(prompt(sm))
    edits = ensure_families(to_edits(answer, sm, _s.read_edits(assignment_dir), maybe), sm)
    return _s.save_edits(assignment_dir, edits, by)
