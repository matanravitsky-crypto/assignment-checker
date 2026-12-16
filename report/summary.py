"""החלק הפותח של הדוח: "מה למדנו", בשני עמודים (אריאל ושותפתה, 2026-12-03). נושאים שחוצים סעיפים, באחוזי תלמידים.

הטעויות נרשמות כטקסט חופשי (מאות ניסוחים למטלה). כאן הן מקובצות **אוטומטית** לנושאים, בלי אדם ובלי Claude:
- ניסוח זהה לשורה של המחוון, או דומה לו מספיק, שייך לשורה הזאת (אותו כלל כמו `model.rubric_row`);
- שני ניסוחים חופשיים דומים הם נושא אחד (`model._same`), **אבל לא כשאחד מהם שלילה של השני** ("לא כתב סוגרי קבוצה" מול "כתב
  סוגרי קבוצה") או כשכיוון היחס הפוך ("A⊆B" מול "B⊆A").
האחוז הוא חלק מהתלמידים הבדוקים שעשו את הטעות לפחות פעם אחת, בכל סעיף; תלמיד נספר פעם אחת בכל נושא, ולכן האחוזים לא מסתכמים
ל-100. אותו אחוז בגרף ובטקסט: הוא נגזר פעם אחת מאותה קבוצה של תלמידים.

הטיוטה היא ברירת מחדל שמישה בלי עריכה (הנושאים הגדולים ביותר כבעיות מרכזיות, הבאים אחריהם כ"פחות נפוצות"). אדם יכול לשנות רק את
מה שנראה לו לא נכון (`Reports/Summary edits.json`): שם נושא, באיזו בעיה הוא יושב או שהוא מוסתר, כותרת ופסקת פתיחה לבעיה, והמלצה
לשיעור. את המספרים לא עורכים ביד: הם נגזרים מההגדרה, והיא מוצגת ליד כל נושא (`how`).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from difflib import SequenceMatcher
from datetime import datetime
from pathlib import Path

from moodle import paths

from . import model as _m

CHART_MIN_PCT = 9            # נושא מופיע בגרף מאחוז זה
CHART_MAX = 14
PROBLEM_MIN_PCT = 14         # נושא הופך בעצמו לבעיה מרכזית מאחוז זה
PROBLEMS_MAX = 6
LESS_MAX = 8                 # "טעויות נוספות, פחות נפוצות"
MIN_PCT = 1                  # מתחת לזה (או פחות משתי עבודות) הנושא לא מוצג בכלל
MIN_COUNT = 2
EXAMPLES = 3
MAX_TEXT = 600
PLACE = re.compile(r"^(?:p[1-9]|less|hidden)$")


def _pct(part: int, whole: int) -> int:
    return min(100, int(100 * part / whole + 0.5)) if whole else 0


def compatible(a: str, b: str) -> bool:
    """שני ניסוחים יכולים להיות אותו נושא: אותן מילות שלילה, ובלי יחס הכלה או שייכות בכיוון הפוך."""
    if _m._negations(a) != _m._negations(b):
        return False
    ra, rb = _m._relations(a), _m._relations(b)
    return not ra or not rb or bool(ra & rb)


def _same(a: str, b: str) -> bool:
    return compatible(a, b) and _m._same(a, b)


def cluster(tags: dict[str, dict[int, set[str]]], canon: list[str]) -> list[dict]:
    """הניסוחים (`tags`: ניסוח → סעיף → תלמידים) מקובצים לנושאים: `[{"rep", "canon", "students", "by", "variants"}]`
    (`by`: אינדקס סעיף → תלמידים, `variants`: ניסוח → תלמידים). הסדר: מהנפוץ לנדיר, כך שנציג הנושא הוא הניסוח הנפוץ."""
    canon = [c for c in dict.fromkeys(canon) if not _m.MISSING_SECTION.match(c)]
    canon_words = {c: _m._words(c) for c in canon}
    reps: list[str] = []
    index: dict[str, list[int]] = {}            # מילת תוכן → אילו נציגים מכילים אותה (כדי לא להשוות כל זוג)
    heads: dict[str, int] = {}                  # פתיחת ניסוח → נציג
    is_canon: list[bool] = []

    def add(text: str, canonical: bool) -> int:
        reps.append(text)
        is_canon.append(canonical)
        i = len(reps) - 1
        heads.setdefault(_m._head(text), i)
        for w in _m._words(text):
            index.setdefault(w, []).append(i)
        return i

    def find(text: str, only_canon: bool = False) -> int | None:
        h = heads.get(_m._head(text))
        if h is not None and (not only_canon or is_canon[h]) and compatible(text, reps[h]):
            return h
        seen: set[int] = set()
        for w in _m._words(text):
            for i in index.get(w, ()):
                if i in seen or (only_canon and not is_canon[i]):
                    continue
                seen.add(i)
                if _same(text, reps[i]):
                    return i
        return None

    for c in canon:                              # שורות המחוון קודם: הן העוגנים, ושתי שורות שהן אותה טעות מתאחדות
        if find(c, True) is None:
            add(c, True)
    members: dict[int, dict] = {}
    order = sorted(tags, key=lambda t: (-len(set().union(*tags[t].values())), t))
    for text in order:
        if _m.MISSING_SECTION.match(text):
            continue
        i = find(text)
        if i is None and text not in canon:
            row = _m.rubric_row(text, canon_words, {}, None)
            i = find(row, True) if row else None
        if i is None:
            i = add(text, False)
        m = members.setdefault(i, {"students": set(), "by": {}, "variants": {}})
        for sec, ns in tags[text].items():
            m["by"].setdefault(sec, set()).update(ns)
            m["students"] |= ns
            m["variants"].setdefault(text, set()).update(ns)
    out = []
    for i, m in members.items():
        best = max(m["variants"], key=lambda t: (len(m["variants"][t]), len(t)))
        out.append({"rep": reps[i] if is_canon[i] else best, "canon": is_canon[i], **m})
    return out


NAME_MAX = 70


def _clip(text: str) -> str:
    """עד NAME_MAX תווים, בגבול מילה, בלי לחתוך נוסחה באמצע."""
    if len(text) <= NAME_MAX:
        return text
    cut = text[:NAME_MAX].rsplit(" ", 1)[0]
    while cut.count("$") % 2:
        cut = cut.rsplit(" ", 1)[0] if " " in cut else cut.rstrip("$")
    return cut


_TOKEN = r"\d{1,2}[א-ת](?![א-ת\w])"                       # "4ב": שאלה וסעיף
_PLACES = rf"{_TOKEN}(?:\s*[/,]\s*{_TOKEN})*"                # "4ב/4ד"
_LEADING = re.compile(rf"^\s*{_PLACES}\s*[:,]\s*")           # "4ב/4ד: אין תשובה ..."
_PAREN = re.compile(rf"\s*\(\s*{_PLACES}\s*\)")             # "... בלי נימוק (4ב/4ד)"


def strip_places(text: str) -> str:
    """בלי ציון מקום שהבודק כתב בתחילת הניסוח או בסוגריים של מקום בלבד ("4ב/4ד: ...", "... (4ב/4ד)"): הסעיפים של ההערה כבר כתובים
    לידה בסוגריים מרובעים (`where`), ולא רוצים אותם פעמיים (אריאל, 2026-12-09). אזכור באמצע משפט ("לא נדרש ב-2ב") נשאר."""
    return _PAREN.sub("", _LEADING.sub("", text)).strip()


def _name(text: str) -> str:
    """שם קצר לנושא: הפתיחה של הניסוח (עד הפסיק, הנקודתיים או ה"כמו"), אלא אם זה חותך נוסחה. פתיחה קצרה מדי ("שגיאת צורה",
    "טעות חשבון אחת") לא מספרת מה הטעות, ולכן נשאר איתה גם מה שבא אחריה, עד הפסיק או הנקודתיים הבאים."""
    base = strip_places(_m._display(text))
    short = _m._CUT.sub("", base).strip()
    if len(short) < 6 or short.count("$") % 2:
        return base
    if len(short) < _m.HEAD_MIN:
        rest = re.sub(r"^\s*(?:[,:]\s*)?(?:כמו|למשל)?\s*", "", base[len(short):])
        more = _m._CUT.sub("", rest).strip()
        if more.count("$") % 2:      # החיתוך עצר בתוך נוסחה: לוקחים את ההמשך כמו שהוא
            more = rest.strip()
        if more:
            return _clip(f"{short}: {more}")
    return short


_SCORING = re.compile(rf"הערה|ניכוי|הורדה|נקודות|{_m._RID}|[−-]\s?\d+(?:\.\d+)?\s*$|…$")   # הוראות ניקוד של המחוון ("בלי הערה", "−1", "לפי 8.5") או ניסוח שנחתך: לא דוגמה לסגל


def _example(variants: dict[str, set[str]]) -> str:
    """דוגמה מתוך הניסוחים עצמם: מה שאחרי "כמו" / "למשל", בניסוח הנפוץ ביותר שיש בו דוגמה. ריק כשאין.
    לא מה שאחרי נקודתיים (אריאל, 2026-12-13, הגשה 5): בניסוח של שורה במחוון הנקודתיים פותחות הסבר לבודק ("כשאין בדיקה: הורדה אחת…",
    "9.3: ..." שחוזר על שם הנושא), ובדוח הוא נראה כהערות מאחורי הקלעים. הוראות ניקוד ו-ניסוח שנחתך אינם דוגמה."""
    for t in sorted(variants, key=lambda t: (-len(variants[t]), t)):
        body = _m._RULE_PREFIX.sub("", _m._drop_internal(_m.plain(t)), count=1)
        m = re.search(r"(?:\sכמו\s|\sלמשל\s)(.+)$", body, re.S)
        ex = re.sub(r"\s*:\s*הערה\b.*$", "", m.group(1), flags=re.S).strip() if m else ""   # "הערה בלבד" היא הערת הבודק, לא הדוגמה
        ex = strip_places(ex)
        if ex and not ex.startswith("הערה") and len(ex) <= 120 and not _SCORING.search(ex):
            return ex
    return ""


def repeats(name: str, example: str) -> bool:
    """הדוגמה חוזרת על שם הנושא (אותה פתיחה, או הפתיחה של אחד מוכלת בשנייה): לא מציגים אותה, כדי שלא ייראה "שם: אותו שם בניסוח אחר"."""
    a, b = _m._head(name), _m._head(example)
    if not a or not b:
        return False
    short, long_ = sorted((a, b), key=len)
    return a == b or (len(short) >= 6 and (short in long_ or SequenceMatcher(None, a, b).ratio() >= 0.7))


def how(theme: dict, labels: list[str]) -> str:
    """איך המספר נספר: ההגדרה שמוצגת ליד כל נושא בטיוטה (לא נכנסת לדוח עצמו)."""
    secs = [labels[i] for i in sorted(theme["by"]) if i < len(labels)]
    shown = ", ".join(secs[:6]) + (f" ועוד {len(secs) - 6}" if len(secs) > 6 else "")
    return f'תלמידים שעשו לפחות אחת מ-{len(theme["variants"])} הטעויות האלה באחד הסעיפים ({shown}); כל תלמיד נספר פעם אחת'


def themes(data: dict, canon: list[str], merges: dict[str, str] | None = None) -> list[dict]:
    """הנושאים של המטלה, מהנפוץ לנדיר: `{"id", "name", "count", "pct", "students", "how", "example", "variants", "canon", "merged"}`.
    `merges` {נושא: נושא-ראשי}: נושאים שאדם או Claude איחדו לשורה אחת (אותה טעות בניסוחים שונים). התלמידים של השורה הם האיחוד
    שלהם, כל תלמיד פעם אחת. נושא ראשי שהוא עצמו מאוחד לאחר לא מקבל כלום (אין שרשראות)."""
    n = data["graded"]
    clusters: dict[str, dict] = {}
    for t in cluster(data["tags"], canon):
        count = len(t["students"])
        if count < MIN_COUNT or _pct(count, n) < MIN_PCT:
            continue
        t["id"] = hashlib.sha1(t["rep"].encode()).hexdigest()[:8]
        t["merged"] = []
        clusters[t["id"]] = t
    merges = merges or {}
    for member, head in merges.items():
        if member in clusters and head in clusters and member != head and head not in merges:
            m, h = clusters.pop(member), clusters[head]
            h["merged"].append({"id": m["id"], "name": _name(m["rep"]), "pct": _pct(len(m["students"]), n)})
            h["students"] = h["students"] | m["students"]
            for sec, ns in m["by"].items():
                h["by"].setdefault(sec, set()).update(ns)
            for text, ns in m["variants"].items():
                h["variants"].setdefault(text, set()).update(ns)
            h["canon"] = h["canon"] or m["canon"]
    out = []
    for t in clusters.values():
        count = len(t["students"])
        top = sorted(t["variants"], key=lambda x: (-len(t["variants"][x]), x))[:EXAMPLES]
        name, example = _name(t["rep"]), _example(t["variants"])
        out.append({"id": t["id"], "name": name, "count": count,
                    "pct": _pct(count, n), "students": t["students"], "by": t["by"],
                    "how": how(t, data["labels"]), "example": "" if repeats(name, example) else example,   # אחרי הורדת המקום הדוגמה יכולה להיות השם עצמו
                    "variants": [{"text": _m._display(x), "students": len(t["variants"][x])} for x in top],
                    "n_variants": len(t["variants"]), "canon": t["canon"], "merged": t["merged"]})
    out.sort(key=lambda t: (-t["count"], t["name"]))
    return out


# ---------------------------------------------------------------- edits (Reports/Summary edits.json)

def file_for(assignment_dir: Path) -> Path:
    return Path(assignment_dir) / paths.REPORTS / paths.REPORT_SUMMARY


def _text(v, limit=MAX_TEXT) -> str | None:
    return v.strip()[:limit] if isinstance(v, str) and v.strip() else None


def clean(raw) -> dict:
    """רק עריכות תקפות: `headline`, `intro`, `themes` {מזהה: {"name", "place"}}, `problems` {"p1": {"title", "lead", "recommendation"}}."""
    raw = raw if isinstance(raw, dict) else {}
    out: dict = {"themes": {}, "problems": {}}
    for k in ("headline", "intro"):
        if (t := _text(raw.get(k))):
            out[k] = t
    for tid, e in (raw.get("themes") or {}).items() if isinstance(raw.get("themes"), dict) else []:
        if isinstance(tid, str) and isinstance(e, dict):
            entry = {}
            if (t := _text(e.get("name"), 200)):
                entry["name"] = t
            if isinstance(e.get("place"), str) and PLACE.match(e["place"]):
                entry["place"] = e["place"]
            if isinstance(e.get("into"), str) and re.fullmatch(r"[0-9a-f]{8}", e["into"]) and e["into"] != tid:
                entry["into"] = e["into"]       # "מאוחד לשורה של הנושא הזה": אותה טעות בניסוח אחר
            if entry:
                out["themes"][tid] = entry
    for pid, e in (raw.get("problems") or {}).items() if isinstance(raw.get("problems"), dict) else []:
        if isinstance(pid, str) and PLACE.match(pid) and pid[0] == "p" and isinstance(e, dict):
            entry = {k: t for k in ("title", "lead", "recommendation") if (t := _text(e.get(k)))}
            if entry:
                out["problems"][pid] = entry
    return out


def read_edits(assignment_dir: Path) -> dict:
    try:
        return clean(json.loads(file_for(assignment_dir).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return clean({})


def save_edits(assignment_dir: Path, raw, by: str = "") -> dict:
    """שומר עריכות (אחרי ניקוי) דרך קובץ זמני. ריק מוחק את הקובץ."""
    e = clean(raw)
    path = file_for(assignment_dir)
    if not (e["themes"] or e["problems"] or "headline" in e or "intro" in e):
        try:
            path.unlink()
        except OSError:
            pass
        return e
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({**e, "saved_by": by, "saved_at": datetime.now().isoformat(timespec="seconds")},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    return e


# ---------------------------------------------------------------- the part itself

def canon_of(st: dict, blocks: list[dict]) -> list[str]:
    """שורות המחוון שהבודק יכול היה להשתמש בהן: הניסוחים של המחוון שנספרו בסטטיסטיקה, ושורות הטעויות של הבלוקים."""
    out = [m["text"] for q in st.get("per_question") or [] for m in q.get("mistakes") or [] if m.get("in_rubric")]
    out += [e["desc"] for b in blocks for e in b.get("errors") or [] if e.get("desc")]
    return out


WHERE_MIN_PCT = 0            # בלי סף: כל הערה מקבלת את הסעיפים שלה (אריאל, 2026-12-09; עד 5% נבדק ונדחה כי חלק מההערות נשארו בלי סעיפים)
WHERE_MAX = 3                # ולכל היותר כמה סעיפים, אלה עם האחוז הגבוה ביותר


def where(theme: dict, labels: list[str], denoms: dict[str, int], n: int) -> list[dict]:
    """באילו סעיפים הנושא הופיע הכי הרבה: `[{"label", "pct"}]` בסדר הסעיפים. האחוז הוא מהנבדקים באותו סעיף. בנושא מאוחד
    `by` כבר מאחד את כל הניסוחים שאוחדו, ולכן הסעיפים שייכים לשורה המאוחדת."""
    rows = []
    for i, ns in theme["by"].items():
        if i < len(labels):
            p = _pct(len(ns), denoms.get(labels[i]) or n)
            if p >= WHERE_MIN_PCT:
                rows.append((p, i))
    top = sorted(rows, key=lambda r: (-r[0], r[1]))[:WHERE_MAX]
    return [{"label": labels[i], "pct": p} for p, i in sorted(top, key=lambda r: r[1])]


def build(st: dict, data: dict, blocks: list[dict], edits: dict | None = None) -> dict:
    """הדוח הפותח כמודל (בלי HTML): כותרת, גרף, בעיות מרכזיות ופחות נפוצות (בלי "שאלות פתוחות": הוסרו, אריאל 2026-12-03). `edits` = `read_edits`.
    ברירת המחדל שמישה בלי עריכה. הנושאים עצמם (`themes`) נשארים כולם, גם המוסתרים, כדי שהטיוטה תציג אותם."""
    edits = edits or clean({})
    n = data["graded"]
    merges = {tid: e["into"] for tid, e in edits["themes"].items() if e.get("into")}
    ths = themes(data, canon_of(st, blocks), merges)
    denoms = {str(q.get("label")): q["graded"] for q in st.get("per_question") or [] if q.get("graded")}
    for t in ths:
        t["where"] = where(t, data["labels"], denoms, n)
    for i, t in enumerate(ths):
        e = edits["themes"].get(t["id"]) or {}
        default = (f"p{i + 1}" if i < PROBLEMS_MAX and t["pct"] >= PROBLEM_MIN_PCT
                   else "less" if i < PROBLEMS_MAX + LESS_MAX else "hidden")
        t["auto_place"], t["auto_name"] = default, t["name"]
        t["place"] = e.get("place") or default
        t["name"] = e.get("name") or t["name"]
        if t["example"] and repeats(t["name"], t["example"]):   # השם שהצוות כתב עשוי לחזור על הדוגמה
            t["example"] = ""
    # בעיות: כל מי ששובץ ל-pN; אחוז הבעיה הוא איחוד התלמידים של נושאיה
    problems = []
    for pid in sorted({t["place"] for t in ths if t["place"].startswith("p")}):
        members = [t for t in ths if t["place"] == pid]
        e = edits["problems"].get(pid) or {}
        students = set().union(*(t["students"] for t in members))
        problems.append({"id": pid, "auto_title": members[0]["name"], "title": e.get("title") or members[0]["name"], "count": len(students), "pct": _pct(len(students), n),
                         "lead": e.get("lead", ""), "recommendation": e.get("recommendation", ""), "themes": members})
    problems.sort(key=lambda p: (-p["pct"], p["id"]))
    chart = [t for t in ths if t["place"] != "hidden" and t["pct"] >= CHART_MIN_PCT][:CHART_MAX]
    less = [t for t in ths if t["place"] == "less"]
    top = problems[0] if problems else (ths[0] if ths else None)   # הבעיה הנפוצה ביותר (איחוד נושאים), אחרת הנושא
    headline_auto = (f'הטעות הנפוצה ביותר: {top.get("title") or top["name"]}, {top["pct"]}% מהסטודנטים ({top["count"]}).' if top else "")
    headline = edits.get("headline") or headline_auto
    pairs = (st.get("copying") or {}).get("pairs")
    return {"headline": headline, "headline_auto": headline_auto, "intro": edits.get("intro", ""), "themes": ths, "chart": chart, "problems": problems,
            "less": less, "copying_pairs": pairs or 0, "graded": n}


def view(sm: dict) -> dict:
    """מה שהטיוטה בחלון "הפקת דוח" מציגה: בלי קבוצות התלמידים (בזיכרון בלבד)."""
    slim = lambda t: {k: v for k, v in t.items() if k not in ("students", "by")}  # noqa: E731
    return {"headline": sm["headline"], "headline_auto": sm["headline_auto"], "intro": sm["intro"], "graded": sm["graded"], "themes": [slim(t) for t in sm["themes"]],
            "problems": [{k: v for k, v in p.items() if k != "themes"} | {"themes": [t["id"] for t in p["themes"]]} for p in sm["problems"]],
            "chart": [t["id"] for t in sm["chart"]]}
