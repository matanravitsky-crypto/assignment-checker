"""מודל הדוח המקצועי: מה נכנס אליו ובאיזה סדר, בלי HTML ובלי קבצים (הכול מילונים).

מקבל את הסטטיסטיקה של המטלה (`stats.read`: מספרים בלבד, בלי שום פרט מזהה של סטודנט) ואת בלוקי המחוון
(`sources.blocks`), ומחזיר מילון אחד שהתבנית (`render.py`) מציירת. היחידה היא הסעיף. שאלה היא מסגרת וסיכום.
סעיפים זהים שהמחוון כותב בבלוק אחד ("א, ב, ד, ה") מוצגים יחד, עם תשובה אחת.

הכללים (נקבעו עם הצוות המקצועי, 2026-11-27):
- טעות נפוצה מוצגת כשורה רק אם היא ב-3% לפחות מהעבודות (אחרי האיחוד) ובשתי עבודות לפחות (אריאל, 2026-12-06),
  אבל סעיף לא נשאר ריק: מוצגות בו לפחות 3 הטעויות הנפוצות ביותר, כל עוד כל אחת מהן ב-2% לפחות.
- ניסוחים דומים של אותה טעות (Claude מנסח לפעמים בעצמו) מאוחדים לפי דמיון, בלי Claude ובלי טוקנים.
- ואחרי זה איחוד שני: Claude מאחד ניסוחים רק כשהוא בטוח שהם אותה הערה (`merge.py`, נשמר ב-`Reports/Mistake merges.json`),
  ופה מופעל על `groups`. ספק = נשארים נפרדים.
- בלי מספרי הגשה ובלי כמויות של עבודות לכל סעיף: הכמויות רק בעמוד הראשון.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from difflib import SequenceMatcher

from . import tex

MISTAKE_MIN_PCT = 3          # פחות מזה (או פחות משתי עבודות): "טעויות נוספות"
MISTAKE_MIN_COUNT = 2
MISTAKE_FLOOR_PCT = 2        # אבל סעיף מציג לפחות MISTAKE_MIN_SHOWN טעויות נפוצות גם אם הן מתחת ל-MISTAKE_MIN_PCT, מ-2% ומעלה (אריאל, 2026-12-06: "לא ריק")
MISTAKE_MIN_SHOWN = 3
SIMILAR = 0.88               # דמיון בין ניסוחים שנחשב אותה טעות

DEFAULT_OPTIONS = {"summary": True, "detail": True, "cover": True, "toc": True, "question_text": True, "solution": True, "solution_mode": "full", "mistakes": True,
                   "units": None}   # units: מזהי הסעיפים (view), None = כולם
_LABEL = re.compile(r"^(.*?\d+)\s*([א-ת])$")


class NothingToReport(Exception):
    """אין עבודות שנבדקו: אין על מה להפיק דוח."""


def _pct(part: float, whole: float) -> int | None:
    return min(100, int(100 * part / whole + 0.5)) if whole else None


def _norm(text: str) -> str:
    return re.sub(r"[\s\"'`.,:;!?()\[\]{}]+", " ", text).strip()


def _similar(a: str, b: str) -> bool:
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio() >= SIMILAR


_CUT = re.compile(r"\s*(?:[,:]|\(|\sכמו\s|\sלמשל\s).*$", re.S)
_SYMBOLS = {"notin": "∉", "in": "∈", "subseteq": "⊆", "cap": "∩", "cup": "∪", "varnothing": "∅", "neq": "≠", "not": ""}
_MACRO = re.compile(r"\\([a-z]+)(?![a-z])")
MISSING_SECTION = re.compile(r"^ה?סעיף חסר לגמרי")   # "אין עבודה בסעיף": לא טעות שהסגל לומד ממנה, לא מופיע בדוח (אריאל, 2026-12-02)
HEAD_MIN = 14               # פתיחה קצרה מזה ("שגיאת צורה", "טעות חשבון אחת") לא מספיקה כדי לקבוע שתי טעויות הן אחת


def _head(text: str) -> str:
    """פתיחת הניסוח של טעות: עד הפסיק, הנקודתיים, ה"כמו" או הסוגריים הראשונים. מה שאחריהם הוא דוגמה או הערה, והוא
    משתנה מעבודה לעבודה גם כשהטעות אותה טעות ("כתב במילים במקום הקבוצה" מול "כתב במילים במקום הקבוצה, כמו …")."""
    t = _MACRO.sub(lambda m: _SYMBOLS.get(m.group(1), m.group(1)), text)   # "$A\subseteq B$" ו-"A⊆B" הן אותו ניסוח
    t = re.sub(r"[$\\]", "", t)
    return _norm(_CUT.sub("", t))


def _same(a: str, b: str) -> bool:
    """אותה טעות באותו סעיף: אותה פתיחה, או פתיחה שמוכלת בפתיחה של הנוסח השני (כשהיא רוב אורכה), או דמיון גבוה בין הניסוחים."""
    x, y = _head(a), _head(b)
    if min(len(x), len(y)) >= HEAD_MIN:
        short, long_ = sorted((x, y), key=len)
        if x == y or SequenceMatcher(None, x, y).ratio() >= 0.88 or (short in long_ and len(short) >= 0.7 * len(long_)):
            return True
    return _similar(a, b)


_WORD = re.compile(r"[א-ת]+")
_FILLER = {"כתב", "הערה", "בלבד", "כמו", "למשל", "או", "את", "של", "עם", "על", "אחרי", "פעם", "הראשונה", "במטלה", "אחר", "כך",
           "גם", "בלי", "זה", "הוא", "היא", "אך", "ואז", "מקום"}
_NEGATION = {"לא", "בלי", "ללא", "אין"}
RUBRIC_MIN = 0.66            # כמה ממילות התוכן של ניסוח חופשי צריכות להיות בשורה של המחוון כדי לשייך אליה
RUBRIC_MARGIN = 0.25         # והשורה הזאת חייבת להיות טובה בהרבה מהשורה השנייה, אחרת לא משייכים (עדיף שורה נפרדת מטעות שאוחדה)


def _words(text: str) -> set[str]:
    """מילות התוכן של ניסוח טעות (עברית בלבד, בלי נוסחאות), בלי אות היחס בתחילת מילה: "השתמש", "אותה", "אות", "סוגרי" ..."""
    out = set()
    for w in _WORD.findall(text):
        w = w[1:] if len(w) > 3 and w[0] in "הבלוכשמ" else w
        if w not in _FILLER and len(w) > 1:
            out.add(w)
    return out


def _negations(text: str) -> set[str]:
    """מילות שלילה בניסוח, בלי מה שבתוך מירכאות (שם זה ציטוט מהעבודה: "הקבוצה לא מוגדרת")."""
    return set(_WORD.findall(re.sub(r'"[^"]*"', " ", text))) & _NEGATION


_REL = re.compile(r"([A-Za-z])\s*(⊆|⊂|⊇|∈|∉)\s*([A-Za-z])")


def _relations(text: str) -> set[tuple[str, str, str]]:
    """יחסי הכלה/שייכות בניסוח, בלי כיוון מטושטש: "A⊆B" ו-"B⊆A" הם שתי טענות שונות, והמילים העבריות שלידן זהות."""
    t = _MACRO.sub(lambda m: _SYMBOLS.get(m.group(1), m.group(1)), text)
    return {m.groups() for m in _REL.finditer(re.sub(r"[${}\\]", "", t))}


def rubric_row(text: str, rows: dict[str, set[str]], ded: dict[str, float | None], mine: float | None) -> str | None:
    """לאיזו שורה של המחוון (באותו סעיף) שייך ניסוח חופשי של Claude: זו שרוב מילותיו כלולות בה והיא ברורה יותר מהשנייה.
    `rows`: שורה → מילותיה, `ded`: שורה → הניכוי שלה, `mine`: הניכוי של הניסוח (None = לא ידוע). שורה עם ניכוי אחר לא תתאים."""
    mw = _words(text)
    if len(mw) < 2:
        return None
    neg, rel = _negations(text), _relations(text)
    scored = sorted(((len(mw & w) / len(mw), len(mw & w), r) for r, w in rows.items()
                     if (mine is None or ded.get(r) is None or ded[r] == mine)
                     and neg <= _negations(r)                      # "לא הגיע לסתירה" אינו "הגיע לסתירה": שלילה בניסוח חייבת להיות גם בשורה
                     and not (rel and _relations(r) and not rel & _relations(r))),   # "A⊆B" אינו "B⊆A"
                    reverse=True)
    if not scored or scored[0][0] < RUBRIC_MIN or scored[0][1] < 2:
        return None
    if len(scored) > 1 and scored[0][0] - scored[1][0] < RUBRIC_MARGIN:
        return None
    return scored[0][2]


def group_units(per_question: list[dict], blocks: list[dict]) -> list[dict]:
    """השאלות והסעיפים של המטלה, בסדר המחוון: `[{"name", "units": [{"id", "labels", "title", "block", "qs"}]}]`.
    רק מה שבסטטיסטיקה (כלומר מה שהיה להגשה). בלי בלוק במחוון, הסעיף עומד לבדו ובלי תשובה."""
    by_label = {lb: b for b in blocks for lb in b["labels"]}
    questions: dict[str, dict] = {}
    seen: dict[tuple, dict] = {}
    for q in per_question:
        label = str(q.get("label") or "")
        b = by_label.get(label)
        if b:
            qname, key = b["question"], (b["question"], tuple(b["labels"]))
        else:
            m = _LABEL.match(label)
            qname, key = (m.group(1) if m else label), (label,)
        unit = seen.get(key)
        if unit is None:
            unit = seen[key] = {"labels": [], "block": b, "qs": [], "qname": qname}
            questions.setdefault(qname, {"name": qname, "units": []})["units"].append(unit)
        unit["labels"].append(label)
        unit["qs"].append(q)
    for qn in questions.values():
        for unit in qn["units"]:
            rest = [lb[len(unit["qname"]):].strip() if lb.startswith(unit["qname"]) else "" for lb in unit["labels"]]
            if all(rest):   # "קבוצות 11" + "א": סעיף א. תווית בלי אות סעיף (מחוון בלי בלוקים): התווית עצמה היא הכותרת
                letters = rest
                title = f"סעיפים {', '.join(letters)}" if len(letters) > 1 else f"סעיף {letters[0]}"
            else:
                letters, title = list(unit["labels"]), ", ".join(unit["labels"])
                if all(lb.isdigit() for lb in unit["labels"]):   # שאלה בלי סעיפים ("16"): היא כולה היחידה
                    title = "השאלה כולה"
            unit["letters"], unit["title"] = letters, title
            unit["id"] = f"{unit['qname']}|{','.join(unit['labels'])}"
        if qn["name"].isdigit():   # שאלה שהמחוון מכנה במספר בלבד ("8"): "שאלה 8"
            qn["name"] = f"שאלה {qn['name']}"
    return list(questions.values())


def view(stats: dict, blocks: list[dict], edits: dict | None = None, merges: dict | None = None, report_texts: dict[str, str] | None = None) -> list[dict]:
    """מה שחלון "הפקת דוח" מציג לבחירה: שאלות ובתוכן סעיפים, עם מזהים (`DEFAULT_OPTIONS['units']`), ולכל סעיף הטעויות שיוצגו
    בו (`mistakes`: הניסוח המקורי `key`, האחוז, והעריכה השמורה אם יש) כדי שאפשר יהיה לערוך אותן לפני ההפקה."""
    mine = (edits or {}).get("mistakes") or {}
    out = []
    for q in group_units(stats.get("per_question") or [], blocks):
        units = []
        for u in q["units"]:
            saved = mine.get(u["id"]) or {}
            rows = [{"key": r["text"], "pct": r["pct"], "text": (saved.get(r["text"]) or {}).get("text") or r["text"],
                     "hidden": bool((saved.get(r["text"]) or {}).get("hidden"))}
                    for r in unit_mistakes(u["qs"], u["block"], u["letters"], (merges or {}).get(u["id"]), id_texts(stats.get("per_question") or []), report_texts)["shown"]]
            units.append({"id": u["id"], "title": u["title"], "mistakes": rows})
        out.append({"name": q["name"], "units": units})
    return out


def apply_edits(mk: dict, unit_edits: dict | None) -> dict:
    """עריכות הצוות על טעויות סעיף: ניסוח חדש במקום המקורי, או הסתרה. כשהצוות הסתיר את כל הטעויות, `omit`: בדוח אין בכלל
    כותרת "טעויות נפוצות" לסעיף."""
    if not unit_edits or not mk["shown"]:
        return mk
    shown = []
    for r in mk["shown"]:
        e = unit_edits.get(r["text"]) or {}
        if e.get("hidden"):
            continue
        shown.append({**r, "text": e["text"]} if e.get("text") else r)
    return {**mk, "shown": shown, "omit": not shown,
            "show_type": any(r["type"] for r in shown), "show_deduction": any(r["deduction"] for r in shown)}


def _success(qs: list[dict]) -> tuple[float | None, float, int | None]:
    """(ממוצע כולל, ניקוד כולל, אחוז הצלחה) של קבוצת סעיפים: סכום הממוצעים מתוך סכום הניקוד המרבי."""
    pts = sum(q.get("points") or 0 for q in qs)
    means = [q.get("mean") for q in qs if q.get("mean") is not None]
    if not pts or not means:
        return None, pts, None
    mean = sum(means)
    return round(mean, 1), pts, _pct(mean, pts)


_NOTE_ONLY = re.compile(r"\s*(?::\s*(?:כותבים\s+)?הערה\s+(?:בלבד|ולא\s+מורידים(?:\s+נקודות)?)|;\s*אחר\s+כך\s+הערה\s+בלבד)")


_RULE_PREFIX = re.compile(r"^\s*(?:[A-Za-zא-ת]|\d+[א-ת]?)\.\d+[א-ת]?\s*:\s*")   # "H.13:", "ה.13:", "2.4:", "2.30א:", "1א.1:" - מספר השורה במחוון


_PAREN = re.compile(r"\s*\(([^()]*)\)")
_MARKER = re.compile(                                  # סימן ודאי שהסוגריים הם הערה פנימית של הבודק
    r"(?:הוכרע|עודכן|אושר|נוסח)(?:\s+ברוחבית)?\s*\d+\.\d+|אושר שוב|מונה לכל המטלה|מונה נפרד|הערת המרצה|במספור התיקייה"
    r"|~\s*\d+\s*/\s*\d+|הטעות הנפוצה ביותר|הכרעה\s*\d+|#\d+|(?<![A-Za-z])[A-Z]\.\d{1,2}(?!\d)|(?<![א-ת\d])ד\d+[א-ת]?(?![א-ת\d])")
_WORK = re.compile(r"(?<!\d)[01]\d{3}(?!\d)")          # מספר עבודה (0032, 1024)


_RID = r"(?:[A-Za-z]\.\d+[א-ת]?|\d+[א-ת]\.\d+[א-ת]?|\d+\.\d+[א-ת])"   # מספר שורה במחוון: "H.14", "8ג.1", "10.6ב" (לא "1.5": זה מספר)


def _internal(content: str) -> bool:
    """סוגריים שהם הערה פנימית של הבודק ולא תיאור של הטעות: יש בהם סימן ודאי ("הוכרע 3.12", "#18", "G.7", "ד16א"), או שני מספרי
    עבודה ויותר, או מספר עבודה עם הפניה לסעיף ("0664 6ח"), או מספר עבודה לבד או בסופם אחרי פסיק ("1039", "סתירה, 0022").
    "(1.5)", "(2, 3)" ו"(x+1)" הם חלק מהטקסט ונשארים."""
    works = _WORK.findall(content)
    return (bool(_MARKER.search(content)) or bool(re.match(r"\s*[01]\d{3}\s*(?:[:,;]|$|\d*\s+[A-Za-zα-ωא-ת])", content))
            or bool(re.fullmatch(r"\s*כמו\s+\d+\.\d+[א-ת]?(?:\s*/\s*\d+\.\d+[א-ת]?)*\s*", content)) or bool(re.search(r"(?:^|[,;]\s*)\d{1,2}\.(?:11|12)\s*$", content)) or bool(re.fullmatch(rf"\s*{_RID}(?:\s*[,/]\s*{_RID})*\s*", content)) or len(works) >= 2 or (bool(works) and bool(re.search(r"\d\s*[א-ת]", content)))
            or bool(re.fullmatch(r"\s*[01]\d{3}\s*", content)) or bool(re.search(r",\s*[01]\d{3}\s*$", content)))


_REF = re.compile(r"\s*\[מ-?\d+[א-ת]?(?:\s*,\s*מ-?\d+[א-ת]?)*\]|\s*[—–-]\s*בלי הכרעה \d+")   # "[מ-10ה]", "[מ-10ו, מ-10מ]", "— בלי הכרעה 5": הפניה למחוון, לא חלק מהתיאור (ו"(הכרעה 5)" בסוגריים נמחק ב-_MARKER)
_RULE_REFS = re.compile(rf"\s*[,;]?\s*(?:חוץ\s+מ|כמו\s+ב)-?\s*{_RID}(?:\s*(?:,|ו-?|או)\s*{_RID})*")   # "חוץ מ-9.1א ו-9.2א", "כמו ב-10.6ב": שורות של המחוון, לא של הסגל
_PAREN_NESTED = re.compile(r"\s*\(((?:[^()]|\([^()]*\))*)\)")


def _strip_paren(text: str) -> str:
    """סוגריים של הערה פנימית נמחקים, גם כשיש בתוכם סוגריים ("(A=(a b;c d), 0145 8ה)"); סוגריים רגילים נשארים, והערה פנימית שבתוכם נמחקת."""
    def one(m: re.Match) -> str:
        if _internal(m.group(1)):
            return ""
        lead = m.group(0)[:m.group(0).index("(")]
        return f"{lead}({_strip_paren(m.group(1))})"
    return _PAREN_NESTED.sub(one, text)


_LATIN_RULE = re.compile(rf"(?:\s*[,;—–-]\s*|\s+)(?:(?:כמו\s+)?החריג של\s+|לא\s+(?:גם\s+)?)?(?:[A-Z]\.\d{{1,2}}|{_RID})(?![\d])(?:\s*,\s*לא\s+(?:גם\s+)?(?:[A-Z]\.\d{{1,2}}|{_RID}))*")   # "— H.11, לא H.9", "החריג של H.4", "לא גם 6ג.6א"
_WORK_TAIL = re.compile(r"\s*,\s*[01]\d{3}(?=\s*(?:[:.;]|$))")        # ", 1026:" מספר עבודה שהבודק רשם כדוגמה
_SCORE_TAIL = re.compile(r"\s*[:—–]\s*\u200f?[−-]\d+(?:\.\d+)?\b.*$", re.S)   # ": −1 (משפחה) ועוד −1 (תת-שלב חסר)…": הוראת ניקוד לבודק, עד סוף הניסוח


def _drop_internal(text: str) -> str:
    t = _RULE_REFS.sub("", _REF.sub("", _strip_paren(text)))
    t = _LATIN_RULE.sub("", t)
    t = _SCORE_TAIL.sub("", _WORK_TAIL.sub("", t))
    return re.sub(r"\s+([.,;:])", r"\1", t).strip()


_EXAMPLE = re.compile(r"(?<=[.;])\s*(?:לדוגמה|דוגמה|למשל)\s+ב-?\s*\d+[א-ת]?\s*[:,].*$")   # ". דוגמה ב-2ג: טעות אחת 8/10…"


_BRACKET_ID = re.compile(r"^\s*\[[A-Za-zא-ת ]{0,12}\.?\d+(?:\.\d+)?[א-ת]?\]\s*:?\s*")   # "[רוחבית 4.12] ", "[H.11] ": מספר שורה במחוון בסוגריים מרובעים


def plain(text: str) -> str:
    """הניסוח בלי סימוני markdown של המחוון: "**" (הדגשה) נמחק, ומספר שורה בסוגריים מרובעים בתחילת הניסוח ("**[רוחבית 4.12]** הנימוק")
    נמחק כמו מספר השורה ב-`_RULE_PREFIX` (אריאל, 2026-12-13, הגשה 5). הבודק מעתיק שורה של המחוון כמו שהיא."""
    t = (text or "").replace("**", "")
    if _BRACKET_ID.match(t) or t.rstrip().endswith(":") != (text or "").rstrip().endswith(":"):   # רק כשהסימון נמחק: ":" שנשאר בסוף הוא שלו
        t = _BRACKET_ID.sub("", t).rstrip().rstrip(":")
    return re.sub(r"\s+", " ", t).strip()


_COLON = re.compile(r":\s")
_SENTENCE = re.compile(r";\s|(?<=[א-ת\"”)]) / (?=[א-ת\"“(])|(?<=\.)\s(?=[01]\d{3}\b)")   # נקודה-פסיק, " / " בין מילים בעברית (לא "A / B" של נוסחה), הערת עבודה אחרי נקודה
_PERIOD = re.compile(r"\.\s+(?=[א-ת\"“])")                  # נקודה שאחריה רווח ומשפט עברי חדש: לא "2.5", לא "ג.1" ולא נקודה בתוך נוסחה
_LIST_MARK = re.compile(r"(?:^|\s)\d{1,2}$")                   # "1. טענה": מספור, לא סוף משפט
_SECTION_REF = re.compile(r"\s*(?<![\w.\-−])(?:[בלמו]-?)?\d{1,2}[א-ת](?![א-ת\w.])")   # "ב-7ד", "מ-6א", "(8א, 8ה)": הפניה לסעיף, לא חלק מהתיאור
_BRACKET_NOTE = re.compile(r"\s*\[[א-ת ]{1,12}\s*\d+\.\d+\]")      # "[רוחבית 4.12]" באמצע הניסוח
CONDENSE_OVERLAP = 0.5
CONDENSE_MIN = 12


def _balanced(head: str) -> bool:
    return (head.count("(") == head.count(")") and head.count('"') % 2 == 0 and head.count("$") % 2 == 0 and head.count("[") == head.count("]"))


def _quoted_share(text: str) -> float:
    return sum(len(q) for q in re.findall(r'"[^"]*"', text)) / len(text) if text else 0


_POINTS_TAIL = re.compile(r"(?:\s*[:,]\s*\u200f?[−-]?\d+(?:\.\d+)?)?(?:\s*,\s*בלי הערה)?\s*$")   # ": 0", ", 0, בלי הערה": הניקוד שנשאר בסוף


_FORMULA_RUN = re.compile(r'[^=א-ת"“”,;:]*[^=א-ת"“”,;:\s](?:=[^=א-ת"“”,;:]*[^=א-ת"“”,;:\s])+')


def _sides(text: str) -> list[set[str]]:
    """צדדי השוויון של כל נוסחה בטקסט ("det A=det Aᵗ" -> {"det A", "det Aᵗ"}): אותה נוסחה בסדר הפוך היא אותה נוסחה."""
    return [{x.strip() for x in m.group(0).split("=")} for m in _FORMULA_RUN.finditer(text)]


def _repeats_formula(head: str, rest: str) -> bool:
    """הפירוט אחרי הנקודתיים חוזר על הנוסחה שבפתיחה ("חסר det Aᵗ=det A: השוויון det A=det Aᵗ לא מופיע")."""
    rest_sides = _sides(rest)
    return any(h and any(h <= r for r in rest_sides) for h in _sides(head))


def condense(text: str) -> str:
    """שורה במחוון מונה לפעמים כמה צורות של אותה טעות, בשורה אחת ארוכה שחוזרת על עצמה ("נאמר ש… בלי הסיבה. חזרה על הטענה בלבד / נימוק
    מעגלי"). בטבלת הטעויות נשאר התיאור הראשי שלה, בכללים קבועים (אריאל, 2026-12-13):
    1. התיאור נגמר בנקודה-פסיק הראשונה, בנקודה שאחריה משפט עברי חדש (לא "2.5", "ג.1" או נקודה בנוסחה) או ב-" / " הראשון שבין מילים בעברית, מחוץ
       לסוגריים, למירכאות ולנוסחה; מה שאחריהם הוא צורות נוספות והסברים לבודק. בלי "…", בלי הפניות לסעיפים ("ב-7ד") ובלי "[רוחבית 4.12]".
    2. "טעות: פירוט" - הפירוט נחתך כשהוא חוזר על מילות הטעות (חצי ממילות התוכן שלו כבר בפתיחה) או כשהוא בעיקר ציטוטים של חלופות
       אחרי פתיחה שלמה; אחרת הוא התיאור עצמו ונשאר.
    פתיחה קצרה מ-CONDENSE_MIN נשארת שלמה, וניסוח בלי נקודה או נקודתיים לא משתנה."""
    text = re.sub(r"\.\s*:\s+", ". ", text)   # ".: " נשאר אחרי שהערה פנימית בסוגריים נמחקה בין הנקודה לנקודתיים
    cuts = sorted([m for m in _SENTENCE.finditer(text)] + [m for m in _PERIOD.finditer(text) if not _LIST_MARK.search(text[:m.start()])],
                  key=lambda m: m.start())
    for m in cuts:
        if m.start() >= CONDENSE_MIN and _balanced(text[:m.start()]):
            text = text[:m.start()].strip()
            break
    for m in _COLON.finditer(text):
        head, rest = text[:m.start()].strip(), text[m.end():].strip()
        if len(head) < CONDENSE_MIN or not rest or not _balanced(head):
            continue
        hw, rw = _words(head), _words(rest)
        repeats = ((bool(rw) and len(rw & hw) / len(rw) >= CONDENSE_OVERLAP) or _norm(rest).startswith(_norm(head))
                   or SequenceMatcher(None, _head(head), _head(rest)).ratio() >= 0.75 or _repeats_formula(head, rest))   # הפירוט פותח בפתיחה עצמה, או כמעט כמוה
        alternatives = _quoted_share(rest) >= 0.5 and " / " not in head and len(hw) >= 3
        if repeats or alternatives:
            text = head
        break
    cleaned = _tidy(_BRACKET_NOTE.sub("", _SECTION_REF.sub("", text)))
    cut = _POINTS_TAIL.sub("", cleaned)
    return cut if len(cut) >= CONDENSE_MIN else _tidy(text)


def _tidy(text: str) -> str:
    """בלי "…" (הניסוח נחתך בשמירה: אריאל, 2026-12-13), בלי סוגר או מירכאות שנשארו פתוחים בגללו, בלי סוגריים ריקים ופסיקים יתומים."""
    t = re.sub(r"\s*(?:…|\.\.\.)\s*$", "", text.strip())
    while t.count("(") > t.count(")") and "(" in t:
        t = t[:t.rindex("(")].rstrip(" ,;:-—–")
    if t.count('"') % 2:
        t = t[:t.rindex('"')].rstrip(" ,;:-—–")
    t = re.sub(r"\(\s*[,;]?\s*\)", "", t)
    t = re.sub(r"\(\s*[,;]\s*", "(", t)
    t = re.sub(r"\s*[,;]\s*\)", ")", t)
    t = re.sub(r"\s+([,.;:)])", r"\1", t)
    t = re.sub(r"^(?:כמו|ראו)\s*[,;:]\s*", "", t)   # "כמו 10ב; הגורם חסר": אחרי שההפניה לסעיף נמחקת נשאר "כמו;" יתום (אריאל, 2026-12-21)
    return re.sub(r"\s{2,}", " ", t).strip(" ,;:")


def _display(text: str) -> str:
    """הניסוח כפי שמוצג בדוח: בלי "הערה בלבד" ו"כותבים הערה ולא מורידים": שאין ניכוי רואים בעמודת "נקודות שנוכו" (אריאל, 2-12-2026),
    ובלי מספר השורה במחוון בתחילתו ("H.13: כתיב פעולות שורה"): הוא עוזר לבודק ולא לסגל (אריאל, 2026-12-07),
    ובלי הערות פנימיות של הבודק בסוגריים ("הוכרע 3.12", "מונה לכל המטלה", הפניות כמו "G.7" או "ד16א", מספרי עבודות): בדוח רק
    התיאור של הטעות עצמה (אריאל, 2026-12-07).
    בלי משפט הדוגמה שבסוף שורה של המחוון (". דוגמה ב-2ג: טעות אחת שנגררה: 8/10; …"): הוא מסביר לבודק איך לנקד, והתגית של
    הטעות נחתכת באמצעו, כך שבדוח נשאר "8/10…" בלי הקשר (הצוות, 2026-12-10, הגשה 4 שורה 2.4). ההערות עצמן לא משתנות."""
    text = plain(text)
    shown = _NOTE_ONLY.sub("", _drop_internal(_EXAMPLE.sub("", _BRACKET_ID.sub("", _RULE_PREFIX.sub("", text, count=1))))).strip()
    return shown or _NOTE_ONLY.sub("", text).strip() or text


_RULE_ID = re.compile(r"^\s*((?:[A-Za-zא-ת]|\d+[א-ת]?)\.\d+[א-ת]?)(?=\s*(?:[:：]|$))")


def _rule_id(text: str) -> str | None:
    """מזהה שורה במחוון בתחילת הניסוח ("H.13: …", "4א.2: …", "ה.13: …" או המזהה לבד): אותו מזהה בדיוק הוא אותה טעות.
    מזהה עם אות משנה ("2.4א") הוא וריאנט אחר מ-"2.4"."""
    m = _RULE_ID.match(text or "")
    return m.group(1) if m else None


def id_texts(per_question: list[dict]) -> dict[str, str]:
    """מזהה שורה -> הניסוח המלא שלה ("4א.2" -> "4א.2: ניסוח לדוגמה"), מכל השאלות במטלה, כשהוא היחיד שיש לו. לשורה שבה כתוב
    רק המזהה, כשאין לה בסעיף שורה עם טקסט."""
    found: dict[str, dict[str, int]] = {}
    for q in per_question:
        for m in q.get("mistakes") or []:
            rid, text = _rule_id(m["text"]), m["text"]
            if rid and re.split(r"[:：]", text, maxsplit=1)[-1].strip() not in ("", rid) and re.search(r"[:：]", text):
                found.setdefault(rid, {})[text] = found.setdefault(rid, {}).get(text, 0) + (m.get("count") or 0)
    return {rid: max(t, key=lambda x: (t[x], len(x))) for rid, t in found.items() if len(t) == 1}


NOT_A_MISTAKE = re.compile(r"^\s*(?:התקבל במלואו|כלל בדיקה)\s*:")   # עמודת "לדוח": דרך שהתקבלה במלואה, או כלל של הבדיקה: לא טעות של סטודנט


def unit_mistakes(qs: list[dict], block: dict | None, letters: list[str] | None = None, groups: list[list[str]] | None = None,
                  texts_by_id: dict[str, str] | None = None, report_texts: dict[str, str] | None = None) -> dict:
    """הטעויות של יחידה (סעיף או בלוק סעיפים זהים): מאחדות ניסוחים דומים, ומחזירות את מה שעובר את הסף.
    ביחידה של כמה סעיפים (`letters`, באותו סדר כמו `qs`) לכל טעות יש `in_sections`: באילו סעיפים היא קרתה ובכמה אחוז
    מהעבודות של אותו סעיף, כדי שיהיה ברור שהטבלה היא לכל הסעיפים יחד ומה קרה בכל אחד.
    `groups`: קבוצות של `key` (הניסוח לפני האיחוד הזה, כמו ב-`rows`) ש-Claude קבע שהן אותה הערה (`merge.py`): הן מתאחדות לשורה אחת.
    `rows` בתשובה: כל השורות, גם אלה מתחת לסף (`key` שלהן הוא מה ש-`groups` מכיל).
    `report_texts`: מזהה שורה במחוון -> הטקסט הקצר שלה לדוח (`sources.report_texts`, עמודת "לדוח"). שורה שמזהה שלה בטבלה מוצגת בו, במקום הניסוח
    שנכתב לבודק; שורה שהטקסט שלה מתחיל ב"התקבל במלואו:" או ב"כלל בדיקה:" לא נספרת כטעות. בלי מזהה או בלי טקסט: הניסוח של היום."""
    report_texts = report_texts or {}
    types = {e["desc"]: e["type"] for e in (block or {}).get("errors", [])}
    canon = [m["text"] for q in qs for m in q.get("mistakes") or [] if m.get("in_rubric")] + list(types)
    canon = [c for c in dict.fromkeys(canon) if not MISSING_SECTION.match(c)]
    canon_words = {c: _words(c) for c in canon}
    canon_ded: dict[str, float | None] = {}
    for q in qs:
        for m in q.get("mistakes") or []:
            if m["text"] in canon_words and m.get("deduction") is not None:
                canon_ded[m["text"]] = max(canon_ded.get(m["text"]) or 0, m["deduction"])
    reps: list[str] = []          # נציגים של ניסוחים חופשיים שלא במחוון
    by_rule: dict[str, str] = {}  # מזהה שורת מחוון ("H.13", "2.4") -> השורה שאליה נספרה
    merged: dict[str, dict] = {}
    for qi, q in enumerate(qs):
        for m in q.get("mistakes") or []:
            text = m["text"]
            if MISSING_SECTION.match(text):
                continue
            rid = _rule_id(text)
            if rid and NOT_A_MISTAKE.match(report_texts.get(rid, "")):
                continue
            if text in canon:
                key = next(c for c in canon if c == text or _same(text, c))   # גם שני ניסוחים של המחוון שהם אותה טעות
            elif rid and rid in by_rule:
                key = by_rule[rid]   # אותו מזהה שורה במחוון ("H.13" מול "H.13: כתיב פעולות"): אותה טעות
            else:
                key = (next((c for c in canon if _same(text, c)), None)
                       or rubric_row(text, canon_words, canon_ded, m.get("deduction"))   # ניסוח חופשי שמתאר שורה של המחוון באותו סעיף
                       or next((r for r in reps if _same(text, r)), None))
                if key is None:
                    reps.append(text)
                    key = text
            if rid:
                by_rule.setdefault(rid, key)
            row = merged.setdefault(key, {"key": key, "text": key, "count": 0, "deduction": None, "in_rubric": key in canon,
                                          "type": types.get(key, ""), "by": {}, "variants": {}})
            row["variants"][text] = row["variants"].get(text, 0) + (m.get("count") or 0)
            row["count"] += m.get("count") or 0
            row["by"][qi] = row["by"].get(qi, 0) + (m.get("count") or 0)
            if m.get("deduction") is not None:
                row["deduction"] = max(row["deduction"] or 0, m["deduction"])
    for g in groups or []:
        keys = [k for k in g if k in merged]
        for k in keys[1:]:
            head, other = merged[keys[0]], merged.pop(k)
            head["count"] += other["count"]
            head["in_rubric"] = head["in_rubric"] or other["in_rubric"]
            head["type"] = head["type"] or other["type"]
            for t, c in other["variants"].items():
                head["variants"][t] = head["variants"].get(t, 0) + c
            for qi, c in other["by"].items():
                head["by"][qi] = head["by"].get(qi, 0) + c
            if other["deduction"] is not None:
                head["deduction"] = max(head["deduction"] or 0, other["deduction"])
    graded = sum(q.get("graded") or 0 for q in qs)
    rows = []
    for r in merged.values():
        r["pct"] = _pct(r["count"], graded)
        r["lost"] = round(r["count"] * r["deduction"], 1) if r["deduction"] else None
        by = r.pop("by")
        variants = r.pop("variants")
        r["wordings"] = list(variants)   # כל הניסוחים שנספרו בשורה (merge.py שולח אותם ל-Claude)
        r["merged"] = len({_norm(re.sub(r"[${}\\]", "", t)) for t in variants}) > 1   # כמה ניסוחים נספרו יחד (לא רק כתיבה אחרת של הנוסחה)
        pool = [t for t in variants if t in canon] or list(variants)   # מהמחוון נשאר ניסוח שלו; אחרת הניסוח שהכי הרבה עבודות כתבו
        in_canon = [t for t in pool if t in canon]
        best = min(in_canon, key=canon.index) if in_canon else max(pool, key=lambda t: (variants[t], len(t)))   # ניסוח של המחוון: לפי סדר המחוון, לא לפי כמה כתבו אותו, כדי שלא יתחלף בין הפקות (אריאל, 2026-12-13)
        if _rule_id(best) and re.sub(r"[:：\s]+$", "", best).strip() == _rule_id(best):   # שורה של מזהה בלבד ("4א.2"): הניסוח המלא שלו ממקום אחר במטלה, אם יש
            best = (texts_by_id or {}).get(_rule_id(best), best)
        short = next((report_texts[i] for t in [best, *sorted(variants, key=lambda t: -variants[t])] if (i := _rule_id(t)) and i in report_texts), "")
        r["text"] = short or condense(_display(best))
        r["in_sections"] = ([{"letter": letters[i], "pct": _pct(c, qs[i].get("graded") or 0)} for i, c in sorted(by.items()) if c]
                            if letters and len(qs) > 1 and len(letters) == len(qs) else [])
        rows.append(r)
    rows.sort(key=lambda r: (-(r["pct"] or 0), -(r["lost"] or 0), r["text"]))
    eligible = [r for r in rows if (r["pct"] or 0) >= MISTAKE_FLOOR_PCT and r["count"] >= MISTAKE_MIN_COUNT]   # ממוין מהנפוצה, ולכן מי שעבר את הסף הוא תחילת הרשימה
    passed = sum(1 for r in eligible if r["pct"] >= MISTAKE_MIN_PCT)
    shown = eligible[:max(passed, MISTAKE_MIN_SHOWN)]   # סעיף לא נראה ריק: לפחות MISTAKE_MIN_SHOWN הנפוצות, כל עוד הן ב-MISTAKE_FLOOR_PCT לפחות
    return {"shown": shown, "rows": rows, "has_other": len(shown) < len(rows),
            "show_type": any(r["type"] for r in shown), "show_deduction": any(r["deduction"] for r in shown)}


def _date(value) -> str:
    if not value:
        return ""
    try:
        return datetime.fromisoformat(str(value)).strftime("%d/%m/%Y")
    except ValueError:
        return str(value)


def _right(qs: list[dict]) -> tuple[None, None, int | None]:
    """כמו `_success` כשאין ציונים: רק אחוז העבודות שהסעיפים תקינים בהן (הממוצע של הסעיפים)."""
    got = [q["full_marks_pct"] for q in qs if q.get("full_marks_pct") is not None]
    return None, None, round(sum(got) / len(got)) if got else None


def build(stats: dict, blocks: list[dict], options: dict | None = None, *, details: dict | None = None,
          today: date | None = None, texts=None, solutions=None, lookup=None, edits: dict | None = None,
          summary: dict | None = None, merges: dict | None = None, report_texts: dict[str, str] | None = None,
          comments_only: bool = False) -> dict:
    """מודל הדוח. report_texts: `sources.report_texts` (הטקסט הקצר של כל שורת טעות). merges: `merge.read` (מזהה סעיף -> קבוצות איחוד). lookup(שם שאלה) = `sources.sheet_lookup`: הנוסח והפתרון של המרצה מגיליון התרגילים (שאלה וסעיפיה).
    comments_only: קורס של "רק הערות, בלי ציון" (`grades.feedback_only`): הדוח בלי ציון, ממוצע, התפלגות ונקודות, ואחוז ההצלחה
    הוא אחוז העבודות שהסעיף תקין בהן.
    בלעדיו (או כשהגיליון לא נמצא) texts / solutions: הכותרת והתשובה מהמחוון."""
    opts = {**DEFAULT_OPTIONS, **(options or {})}
    counts = stats.get("counts") or {}
    if not counts.get("graded"):
        raise NothingToReport("אין עדיין עבודות שנבדקו במטלה הזו")
    details = details or {}
    chosen = set(opts["units"]) if opts.get("units") is not None else None
    by_id = id_texts(stats.get("per_question") or [])
    questions = []
    for q in group_units(stats.get("per_question") or [], blocks):
        units = []
        sheet = lookup(q["name"]) if lookup else None
        for u in q["units"]:
            if chosen is not None and u["id"] not in chosen:
                continue
            mean, pts, pct = _right(u["qs"]) if comments_only else _success(u["qs"])
            m = (apply_edits(unit_mistakes(u["qs"], u["block"], u["letters"], (merges or {}).get(u["id"]), by_id, report_texts), ((edits or {}).get("mistakes") or {}).get(u["id"]))
                 if opts["mistakes"] else {"shown": [], "has_other": False, "show_type": False, "show_deduction": False})
            if comments_only:
                m = {**m, "show_deduction": False}
            answer, solution = solutions(u["block"]) if (solutions and u["block"] and not sheet) else ("", "")
            final = opts["solution"] and opts["solution_mode"] == "final"   # רק התשובה המסומנת, אם יש
            parts = [{"letter": letter, "text": sheet["parts"][letter]["text"] if opts["question_text"] else "",
                      "solutions": sheet["parts"][letter]["solutions"] if opts["solution"] else [],
                      "final": tex.final_answers(sheet["parts"][letter]["solutions"]) if final else []}
                     for letter in u["letters"] if sheet and letter in sheet["parts"]]
            units.append({
                "id": u["id"], "title": u["title"], "qname": q["name"], "letters": u["letters"], "labels": u["labels"],
                "points_each": u["qs"][0].get("points"), "mean": mean, "points": pts, "success_pct": pct,
                "parts": parts, "solutions": (sheet["solutions"] if sheet and not sheet["parts"] and opts["solution"] else []),
                "final": tex.final_answers(sheet["solutions"]) if final and sheet and not sheet["parts"] else [],
                "text": (texts(u["block"]) if (texts and u["block"] and not sheet) else "") if opts["question_text"] else "",
                "answer": answer if opts["solution"] else "", "solution": solution if opts["solution"] else "",
                "mistakes": m,
            })
        if not units:
            continue
        allq = [x for u in q["units"] if (chosen is None or u["id"] in chosen) for x in u["qs"]]
        mean, pts, pct = _right(allq) if comments_only else _success(allq)
        questions.append({"name": q["name"], "stem": sheet["text"] if sheet and opts["question_text"] else "", "mean": mean, "points": pts, "success_pct": pct, "units": units,
                          "sections": [{"name": letter, "points": x.get("points"), "mean": x.get("mean"),
                                        "success_pct": x.get("full_marks_pct" if comments_only else "success_pct")}
                                       for u in units for letter, x in zip(u["letters"], _qs(q, u["id"]))]})
    if not questions:
        raise NothingToReport("לא נבחר אף סעיף לדוח")
    return {
        "title": str(details.get("title") or stats.get("title") or ""), "course": str(details.get("course_title") or stats.get("course") or ""),
        "due": _date(details.get("due")), "today": (today or date.today()).strftime("%d/%m/%Y"),
        "counts": {"submitted": counts.get("submitted") or 0, "graded": counts.get("graded") or 0,
                   "pending": counts.get("pending") or 0, "needs_review": counts.get("needs_review") or 0,
                   "approved": counts.get("approved") or 0},
        "grade": stats.get("grade") or {}, "max_grade": stats.get("max_grade"), "comments_only": comments_only,
        "summary": summary if opts["summary"] else None, "data_date": _date(stats.get("computed_at")),
        "questions": questions,
        "options": opts,
    }


def _qs(q: dict, unit_id: str) -> list[dict]:
    return next(u["qs"] for u in q["units"] if u["id"] == unit_id)

