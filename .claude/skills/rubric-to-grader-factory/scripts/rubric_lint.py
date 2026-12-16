"""The long rubric: what in it is easy to miss, where it leaves a gap, and which of its rows a round never used.
No Claude, no cost, no import of the system (stage B, 2026-12-07).

    python rubric_lint.py lint <assignment folder> [--out <draft folder>]
    python rubric_lint.py coverage <assignment folder> <round folder>

`lint` reads `פדגוגי/Rubric.md` (and `Assignment details.json` for the sections) and reports:
  - its size, and whether it is long (the grader reads it whole in one request: a long one is where details slip)
  - per section: its rows, and the ones easy to miss: rows of 0 points, fixed notes («...»), rows that deduct only
    the first time, exceptions ("חריג", "למעט", "אלא אם")
  - gaps: a section with points and no rows; and the recurring questions of the course, each either decided by the
    rubric, decided by the team (`references/course-decisions.md`), or open: a question for the team
It writes `<draft>/<name>-checklist.md`: the easy-to-miss items per section, short. It goes to every judge, and, on
the user's yes, into the rubric's `הערות לבדיקה.md` so the grader gets the same list.

`coverage` reads every `runs/NNNN/out/*graded*.json` of a round and lists, per section, the rows the grader used and
the rows it never used. An easy-to-miss row never used in a whole round is a question for the judges: was it really
never there, or missed every time (LA1, 2026-11-27: the 0-point rows were missed in 4 of 5 works).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ID = r"(?:\d+[א-ת]?\.\d+[א-ת]?|[A-Z]\.\d+)"
ROW = re.compile(rf"^\|\s*[`*]*({ID})[`*]*\s*\|")
RULE = re.compile(rf"\[({ID})\]")
POINTS = re.compile(r"^(?!0\d{3}$)[−\-–]?\s*\d+(?:\.\d+)?$")  # "0160" in a cell is a work, not points
FIRST_TIME = re.compile(r"בפעם הראשונה|מונה לכל המטלה")
EXCEPTION = re.compile(r"חריג|למעט|אלא אם")
FIXED = re.compile(r"«[^»]+»")
LONG_CHARS = 30_000       # about 10K tokens of Hebrew: past this the grader reads a long rubric
LONG_ROWS = 100

# The course's recurring questions (the team, 7.12.2026). `ask` fires when the rubric uses the topic; `decided` when
# the rubric itself answers it. When neither the rubric nor the team's decisions answer, it is a question for the team.
QUESTIONS = [
    {"id": "row_op_notation", "topic": re.compile(r"R\d|דירוג|שורה"), "decided": re.compile(r"R\d\s*[-+].{0,12}=\s*R\d|במקום\s*→|סימון"),
     "team": "= במקום → בדירוג: הערת נוסח בלבד",
     "ask": "סימון = במקום → בפעולת שורה: הורדה, או הערת נוסח בלבד?"},
    {"id": "det_direct", "topic": re.compile(r"דטרמיננט|det", re.I), "decided": re.compile(r"ישיר|בלי שלבי|ללא שלבי|סרוס"),
     "team": "דטרמיננטה 3×3 ישירה: נכונה מלא, שגויה בלי דרך מלוא החישוב",
     "ask": "דטרמיננטה בחישוב ישיר בלי שלבים: כמה מקבלים על תוצאה נכונה, וכמה יורד על שגויה?"},
    {"id": "unreadable", "topic": re.compile(r"."), "decided": re.compile(r"לא קריא|קריאות"),
     "team": "לא קריא: 0 לסעיף עם הערה, לא לבודק",
     "ask": "סעיף לא קריא: 0 עם הערה, או בדיקה ידנית?"},
    {"id": "typed", "topic": re.compile(r"."), "decided": re.compile(r"מוקלד|מודפס|הוקלד"),
     "team": "פתרון שהסטודנט הקליד בעצמו: נבדק כרגיל; רק פתרון שלא כתב: 0",  # the team, 3.12, confirmed 7.12
     "ask": "פתרון שהסטודנט הקליד בעצמו: נבדק כרגיל, או 0?"},
    {"id": "first_time_order", "topic": FIRST_TIME, "decided": re.compile(r"סדר העמודים|סדר השאלות"),
     "team": "\"בפעם הראשונה\" נספר לפי סדר העמודים בקובץ (הוכרע בהגשה 5, 7.12)",
     "ask": "\"בפעם הראשונה\": לפי סדר העמודים בקובץ או לפי סדר השאלות?"},
    {"id": "question_copy", "topic": re.compile(r"."), "decided": re.compile(r"נוסח השאלה|צילום השאלה"),
     "team": "העתקה או צילום של נוסח השאלה: תקין",
     "ask": "צילום של נוסח השאלה מהחוברת: תקין?"},
]


def sections(folder: Path) -> list[dict]:
    f = folder / "Assignment details.json"
    if not f.is_file():
        return []
    d = json.loads(f.read_text(encoding="utf-8"))
    return list((d.get("rubric") or {}).get("questions") or [])


def rubric_text(folder: Path) -> str:
    for name in ("Rubric.md",):
        f = folder / "פדגוגי" / name
        if f.is_file():
            return f.read_text(encoding="utf-8")
    raise SystemExit(f"no פדגוגי/Rubric.md in {folder}")


def parse_rows(text: str) -> list[dict]:
    """Every row with an id: from a table ("| 9א.1 | ... | −2 |") or a rule line ("**[H.11] ...**")."""
    rows: list[dict] = []
    seen: set[str] = set()
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        m = ROW.match(s)
        if m:
            cells = [c.strip().strip("`*").strip() for c in s.strip("|").split("|")]
            points = next((c for c in cells[1:] if POINTS.match(c)), None)
            rows.append(_row(m.group(1), s, n, points))
            seen.add(m.group(1))
            continue
        r = RULE.search(s)
        if r and r.group(1) not in seen:
            rows.append(_row(r.group(1), s, n, None))
            seen.add(r.group(1))
    return rows


def _row(rid: str, line: str, n: int, points: str | None) -> dict:
    value = None
    if points is not None:
        value = abs(float(points.replace("−", "-").replace("–", "-").replace(" ", "")))
    general = bool(re.match(r"^[A-Z]\.", rid))
    miss = []
    if value == 0 or "הערה בלבד" in line or "0 נק" in line:
        miss.append("0 נקודות")
    if FIXED.search(line):
        miss.append("הערה קבועה")
    if FIRST_TIME.search(line):
        miss.append("רק בפעם הראשונה")
    if EXCEPTION.search(line):
        miss.append("חריג")
    return {"id": rid, "line": n, "section": None if general else rid.split(".")[0], "general": general,
            "points": value, "easy_to_miss": miss, "text": re.sub(r"\s+", " ", line)[:160]}


def _norm(label: str) -> str:
    return re.sub(r"[\s'\"״׳()]", "", label)


AMBIGUOUS = re.compile(r"היחידה|האפס|הזהות")
WORK_NO = re.compile(r"(?<!\d)0\d{3}(?!\d)")
DEDUCT = re.compile(r"[−\-–]\s?\d+(?:\.\d+)?")
CAP = re.compile(r"עד\s*[−\-–]?\s*(\d+(?:\.\d+)?)")


def contradictions(text: str, rows: list[dict], secs: list[dict], notes: str = "") -> list[dict]:
    """The mechanical half of hw5's scan (7.12: 20 contradictions in a rubric already calibrated, 3 of them changing
    points for dozens of works). Each is a question for the team, never fixed here.
    - missing_ref: a row id named in the text that is no row ("כמו 15.25")
    - same_work_two_rows: one work number among the examples of two rows of a section that deduct differently
    - menu_row: a row whose deduction is several numbers ("−4 דירוג −1 זיהוי −2 תשובה"): the grader picks
    - notes_points_differ: `Grading notes.md` names a row with a deduction other than the row's
    - ambiguous_note: a fixed note with "היחידה", "האפס", "הזהות" (hw5 6א.2: "A=O (היחידה)" read as the identity)
    - caps_over_section: the caps ("עד N") of a section's rows add up to more than the section's points"""
    found: list[dict] = []
    ids = {r["id"]: r for r in rows}
    lines = text.splitlines()
    prefixes = {i.split(".")[0] for i in ids}
    # an id defined in running text ("14 (טבלת אישורים): 14.15 פעולה בלי... 14.19 כתיב...", hw5) is not dangling
    defined = set(re.findall(rf"(?:^|[:;.)\]*—]\s*)({ID})\s+[א-ת]", text, flags=re.M))
    for n, line in enumerate(lines, 1):
        for m in re.finditer(rf"(?<![\w.\-−–]){ID}(?![\w.])", line):
            rid = m.group(0)
            if rid in ids or rid in defined:
                continue
            day = re.fullmatch(r"(\d{1,2})\.(1[0-2]|0?[1-9])", rid)
            if day and int(day.group(1)) <= 31 and not re.search(r"(?:כמו|ראה|ראו|שורה|שורות)\s*$", line[:m.start()]):
                continue  # a date: "הוכרע 4.12", "(1.12)"
            # "1.5" may be points: a plain number counts as a reference only after a pointing word or when its
            # section exists ("כמו 15.25" in hw5, where section 15 has no row 25)
            plain = re.fullmatch(r"\d+\.\d+", rid)
            pointed = re.search(r"(?:כמו|ראה|ראו|שורה|שורות|לפי|במקום|ב-)\s*$", line[:m.start()])
            if not plain or pointed or rid.split(".")[0] in prefixes:
                found.append({"kind": "missing_ref", "line": n, "what": f"{rid} מוזכר ואין שורה כזו"})
    by_sec: dict[str, list[dict]] = {}
    for r in rows:
        if r["section"]:
            by_sec.setdefault(r["section"], []).append(r)
    for sec, rs in by_sec.items():
        seen: dict[str, dict] = {}
        for r in rs:
            for w in set(WORK_NO.findall(lines[r["line"] - 1])):
                o = seen.get(w)
                if o and o["points"] is not None and r["points"] is not None and o["points"] != r["points"]:
                    found.append({"kind": "same_work_two_rows", "line": r["line"],
                                  "what": f"עבודה {w} בדוגמאות של {o['id']} (−{o['points']:g}) ושל {r['id']} (−{r['points']:g})"})
                seen.setdefault(w, r)
        sec_points = next((float(q.get("points") or q.get("of") or 0) for q in secs
                           if _norm(str(q.get("label", ""))) == _norm(sec)), 0)
        caps = sum(float(c) for r in rs for c in CAP.findall(lines[r["line"] - 1])[:1])
        if sec_points and caps > sec_points:
            found.append({"kind": "caps_over_section", "line": rs[0]["line"],
                          "what": f"סעיף {sec}: סכום התקרות {caps:g} מעל ניקוד הסעיף {sec_points:g}"})
    for r in rows:
        line = lines[r["line"] - 1]
        cells = [c for c in line.strip().strip("|").split("|")[1:]]
        if r["points"] is None and ROW.match(line.strip()) and any(len(DEDUCT.findall(c)) >= 2 for c in cells):
            found.append({"kind": "menu_row", "line": r["line"], "what": f"{r['id']}: כמה ניכויים בשורה אחת, הבודק בוחר"})
        for note in FIXED.findall(line):
            if AMBIGUOUS.search(note):
                found.append({"kind": "ambiguous_note", "line": r["line"],
                              "what": f"{r['id']}: {note[:60]} (\"היחידה\"/\"האפס\" ליד מטריצה נקרא לשני הצדדים)"})
    for n, line in enumerate(notes.splitlines(), 1):
        named = [i for i in re.findall(rf"(?<![\w.]){ID}(?![\w.])", line) if i in ids]
        nums = DEDUCT.findall(line)
        if len(named) == 1 and len(nums) == 1 and ids[named[0]]["points"] is not None:
            v = abs(float(nums[0].replace("−", "-").replace("–", "-").replace(" ", "")))
            if v != ids[named[0]]["points"]:
                found.append({"kind": "notes_points_differ", "line": n,
                              "what": f"בדגשים {named[0]} עם {nums[0]}, ובמחוון −{ids[named[0]]['points']:g}"})
    return found


def lint(folder: Path) -> dict:
    text = rubric_text(folder)
    rows = parse_rows(text)
    secs = sections(folder)
    by_section: dict[str, list[dict]] = {}
    for r in rows:
        if r["section"]:
            by_section.setdefault(r["section"], []).append(r)
    labels = [str(q.get("label", "")) for q in secs]
    no_rows = [lab for lab in labels if not any(_norm(lab) == _norm(s) or _norm(s).startswith(_norm(lab))
                                                for s in by_section)]
    team = (Path(__file__).resolve().parents[1] / "references" / "course-decisions.md")
    team_text = team.read_text(encoding="utf-8") if team.is_file() else ""
    questions = []
    for q in QUESTIONS:
        if not q["topic"].search(text):
            continue
        if q["decided"].search(text):
            state, why = "rubric", "המחוון מכריע"
        elif q["team"] and team_text:  # the team's decisions file goes with every new rubric
            state, why = "team", q["team"]
        else:
            state, why = "open", q["ask"]
        questions.append({"id": q["id"], "state": state, "what": why})
    long_ = len(text) > LONG_CHARS or len(rows) > LONG_ROWS
    return {"chars": len(text), "rows": len(rows), "general_rows": sum(1 for r in rows if r["general"]),
            "sections": len(labels), "long": long_, "sections_without_rows": no_rows,
            "easy_to_miss": [r for r in rows if r["easy_to_miss"]],
            "by_section": {s: [r["id"] for r in rs] for s, rs in by_section.items()},
            "questions": questions,
            "contradictions": contradictions(text, rows, secs, _notes_text(folder))}


def _notes_text(folder: Path) -> str:
    for name in ("Grading notes.md", "הערות לבדיקה.md"):
        f = folder / "פדגוגי" / name
        if f.is_file():
            return f.read_text(encoding="utf-8")
    return ""


def checklist(report: dict, name: str) -> str:
    """The short list the judges get, and the grader on the user's yes: only what is easy to miss, per section."""
    out = [f"# לא לפספס: {name}", "",
           "בכל סעיף, לפני שמחזירים תשובה, בודקים את השורות האלה. הן כתובות במחוון, כאן רק מרוכזות.", ""]
    by: dict[str, list[dict]] = {}
    for r in report["easy_to_miss"]:
        by.setdefault(r["section"] or "כללי", []).append(r)
    for sec in sorted(by, key=lambda s: (s == "כללי", s)):
        out.append(f"## {sec}")
        for r in by[sec]:
            out.append(f"- {r['id']} ({', '.join(r['easy_to_miss'])})")
        out.append("")
    return "\n".join(out)


def coverage(folder: Path, rnd: Path) -> dict:
    rows = parse_rows(rubric_text(folder))
    used: dict[str, int] = {}
    works = 0
    for f in sorted(Path(rnd).glob("runs/*/out/*graded*.json")):
        works += 1
        w = json.loads(f.read_text(encoding="utf-8"))
        ids: set[str] = set()
        for q in w.get("questions") or []:
            for tag in q.get("mistakes") or []:
                m = re.match(rf"^({ID})", str(tag))
                if m:
                    ids.add(m.group(1))
        for m in w.get("marks") or []:
            if m.get("row"):
                ids.add(str(m["row"]))
        for i in ids:
            used[i] = used.get(i, 0) + 1
    never = [r for r in rows if r["id"] not in used]
    return {"works": works, "rows": len(rows), "used": dict(sorted(used.items(), key=lambda kv: -kv[1])),
            "never_used": [r["id"] for r in never],
            "easy_to_miss_never_used": [{"id": r["id"], "why": r["easy_to_miss"]} for r in never if r["easy_to_miss"]]}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="rubric_lint.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    li = sub.add_parser("lint")
    li.add_argument("folder", type=Path)
    li.add_argument("--out", type=Path, help="the draft folder for <name>-checklist.md")
    li.add_argument("--name", default=None)
    co = sub.add_parser("coverage")
    co.add_argument("folder", type=Path)
    co.add_argument("round", type=Path)
    a = p.parse_args(argv)
    if a.cmd == "lint":
        rep = lint(a.folder)
        name = a.name or a.folder.name
        print(f"מחוון: {rep['chars']:,} תווים, {rep['rows']} שורות ({rep['general_rows']} כלליות), {rep['sections']} סעיפים"
              + (" - ארוך" if rep["long"] else ""))
        print(f"קל לפספס: {len(rep['easy_to_miss'])} שורות")
        if rep["sections_without_rows"]:
            print("סעיפים בלי שורות טעות: " + ", ".join(rep["sections_without_rows"]))
        for q in rep["questions"]:
            print({"rubric": "מוכרע במחוון", "team": "מוכרע בהכרעות הצוות", "open": "שאלה לצוות"}[q["state"]] + f": {q['what']}")
        if a.out:
            a.out.mkdir(parents=True, exist_ok=True)
            (a.out / f"{name}-checklist.md").write_text(checklist(rep, name), encoding="utf-8")
            (a.out / f"{name}-lint.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        return 1 if rep["sections_without_rows"] or any(q["state"] == "open" for q in rep["questions"]) else 0
    rep = coverage(a.folder, a.round)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
