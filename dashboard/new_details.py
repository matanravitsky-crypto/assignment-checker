"""The details of one assignment, from /new (#details; A5 and B4): its questions, the rules for handing in, the max
grade and the points per question. They go into the assignment's Assignment details.json, which grading reads
(grading.load_context), so every write goes through `save`, and `save` refuses in this order:

1. a grading run of this assignment on this computer (409), before anything else is looked at;
2. a details file that cannot be read as a JSON object (409): never replaced by a fresh one, which would drop its id;
3. the input (400): the bounds of each field below, one number of points per question, and points only where nothing
   else holds them (below). When something else holds them and the details also have rubric.questions of their own,
   the questions (labels) change there, not here. A question that writing the points would drop, while it carries
   criteria or deductions, is refused rather than erased;
4. works already graded (409): their questions (labels) never change; points or the max grade change only when the
   request names the exact count of graded works (`ack`). Nothing is regraded here;
5. points or a max grade that this request changes, so that the details' own points add up to another number than
   the max grade (409): grading then scales every grade (earned / sum × max, grading.compute_grade), so the request
   says yes to it (`sumAck`). Sending the same points or max grade again does not ask again; with a key it is not
   asked (the key's points count);
6. moodle.schema.check_details on the new details (400);
7. one atomic write.
A refusal raises Refused and writes nothing.

Where grading takes the points (grading.load_context), and what `points[i].from` in the view says:
- "key": the lecturer's official key, for every question it has points for;
- "rubric": the details' own rubric.questions, when they have any (before the folder). These are what `save` writes;
- "table": with none of their own, the rubric in the assignment's פדגוגי folder (the rubric-builder's Rubric.md, its
  Working notes/rubric.json before Rubric.md is rendered, or any points table grading finds there);
- "": no points yet.
The rows of a rubric are per section ("8א", "8ב"; every assignment of the team, and what an approval on the site writes) while
the questions here are numbers ("דף וקטורים 8"): a question shows the sum of its sections, with them in `parts`. Details with no
`questions` at all (the ones the rubric-builder skill wrote) show the questions of their rows.
Points are written here only when there is no key and the פדגוגי folder holds none (`key` and `pedagogyRubric` in the
view): with any rubric in the folder (Rubric.md / מחוון.md, or Working notes/rubric.json), whether or not the details
have rubric.questions of their own, since grading sends the folder's rubric to Claude as text next to the details'
numbers, and two numbers for one question must not differ. They change in the rubric (or the key) itself.

Never written here: id, name, course, title, due, moodle_grade, grading_options, official_key_points and the top-level
notes. A text `rubric` moves into rubric.notes when points are written. Written: the keys in WRITES.
"""
from __future__ import annotations

import copy
import json
import math
import re
from datetime import datetime
from http import HTTPStatus
from pathlib import Path

from grading import grade as grading
from moodle import atomic, paths, schema

BAD, CONFLICT = HTTPStatus.BAD_REQUEST, HTTPStatus.CONFLICT

MAX_QUESTIONS = 40          # items of `questions` (one sheet each)
MAX_NUMBERS = 40            # question numbers in one item
MAX_NUMBER = 999
MAX_SHEET = 60              # characters of a sheet's name, after strip
MAX_RULES = 30
MAX_RULE = 500              # characters of one rule, after strip
GRADE_RANGE = (1, 1000)
POINTS_RANGE = (0.5, 1000)  # and a multiple of 0.5
FIELDS = ("questions", "rules", "maxGrade", "points")
WRITES = ("questions", "submission_rules", "max_grade", "rubric", "points_confirmed", "details_by", "details_at")
RUBRIC_STEMS = ("rubric", "מחוון")  # the file grading sends first from פדגוגי (grading.pedagogy_files)

RUNNING = ("בדיקה של המטלה הזאת רצה עכשיו. משנים את פרטי המטלה אחרי שהיא נגמרת (או עוצרים אותה), "
           "כדי שכל העבודות ייבדקו לפי אותם פרטים.")
UNREADABLE = (f"את {paths.INFO} של המטלה אי אפשר לקרוא, ולכן לא שמרתי כלום: קובץ חדש היה מוחק את מה שבו. "
              "קודם מתקנים את הקובץ.")
KEY_POINTS = "למטלה יש מכוון מהמרצה: הניקוד נלקח ממנו"
TABLE_POINTS = "במטלה יש מכוון: הניקוד נלקח ממנו; משנים אותו שם"
SECTIONS_IN_KEY = "הסעיפים מוגדרים גם במכוון המרצה; משנים אותם שם"
SECTIONS_IN_RUBRIC = "הסעיפים מוגדרים גם במכוון של המטלה; משנים אותם שם"
DROPS_CONTENT = "לסעיפים האלה יש במכוון קריטריונים והורדות שיימחקו: {labels}"
POINTS_NEEDED = "השאלות השתנו, ובמכוון שבפרטי המטלה יש ניקוד לכל סעיף: שולחים גם ניקוד לסעיפים החדשים."
NO_LABELS = "אין במטלה שאלות: קודם מגדירים אותן, ואז ניקוד לכל סעיף."
ODD_RUBRIC = "המכוון בפרטי המטלה אינו אובייקט ואינו טקסט, ולכן לא כתבתי עליו ניקוד."
NOTHING = "לא נשלח שום שינוי."
LABELS_GRADED = ("כבר נבדקו {n} עבודות לפי הסעיפים האלה, ולכן השאלות לא משתנות. "
                 "שום עבודה לא נבדקת מחדש מעצמה.")
NEEDS_ACK = ("כבר נבדקו {n} עבודות לפי הניקוד והציון המרבי הנוכחיים ({k} מהן אושרו). עבודות שאושרו נשארות כמו שהן, "
             "ועבודה שלא אושרה מקבלת את החדשים רק אם בודקים אותה שוב: שום עבודה לא נבדקת מחדש מעצמה. "
             "כדי לשמור, מאשרים שידוע שנבדקו {n} עבודות.")
NEEDS_SUM_ACK = ("סכום הנקודות ({total:g}) שונה מהציון המקסימלי ({top:g}): הציון יחושב באופן יחסי — "
                 "הנקודות שהתקבלו חלקי {total:g}, כפול {top:g}. לאשר?")


class Refused(Exception):
    """A save that is not done: `text` for the person, the HTTP `status`, and `extra` keys for the answer."""

    def __init__(self, text: str, status: HTTPStatus, extra: dict | None = None):
        super().__init__(text)
        self.text, self.status, self.extra = text, status, dict(extra or {})


# ---------- what the details hold, read as grading reads them ----------
def _plain(x):
    """A number as the screen shows it: 20 rather than 20.0."""
    return int(x) if isinstance(x, float) and x.is_integer() else x


def _labels(d: dict) -> list[str]:
    """The labels grading gives the questions ("דף קבוצות 11"); [] when `questions` is not a list of them."""
    try:
        return grading.question_labels(d) if isinstance(d.get("questions"), list) else []
    except (TypeError, AttributeError):
        return []


def _max_grade(d: dict) -> float:
    """The max grade as grading reads it: 100 when there is none."""
    return grading.to_points(d.get("max_grade"), 100) or 100


def _own_questions(d: dict) -> list[dict] | None:
    """The details' own rubric.questions; None when they have none (grading.load_context's test: then grading takes
    the rubric in פדגוגי)."""
    rubric = d.get("rubric")
    if not (isinstance(rubric, dict) and rubric.get("questions")):
        return None
    qs = rubric["questions"]
    return [q for q in qs if isinstance(q, dict)] if isinstance(qs, list) else []


def _own_points(d: dict) -> dict[str, float] | None:
    """label → points of the details' own rubric.questions, labelled as grading labels them; None when there are none."""
    qs = _own_questions(d)
    if qs is None:
        return None
    out: dict[str, float] = {}
    for i, q in enumerate(qs, start=1):
        out.setdefault(str(q.get("label") or f"שאלה {i}"), grading.to_points(q.get("points")))
    return out


_SECTION = re.compile(r"^(.*?\d+)\s*[א-ת]$")            # "8א" -> "8"
_QUESTION = re.compile(r"^(?:(.*\S)\s+)?(\d+)$")         # "דף קבוצות 11" -> ("דף קבוצות", 11); "8" -> (None, 8)


def _question_of(row: str) -> str:
    m = _SECTION.match(row)
    return m.group(1) if m else row


def _by_question(own: dict[str, float], labels: list[str]) -> dict[str, list[dict]]:
    """label of a question -> the rows of rubric.questions that are its sections ("8א" of "דף וקטורים 8"), in their order. A row
    two questions could own ("8א" with a question 8 in two sheets) belongs to none."""
    out: dict[str, list[dict]] = {}
    for row, p in own.items():
        base = _question_of(row)
        mine = [row] if row in labels else [l for l in labels if l == base or l.endswith(f" {base}")]
        if len(mine) == 1:
            out.setdefault(mine[0], []).append({"label": row, "points": p})
    return out


def _questions_of_rows(own: dict[str, float]) -> list[dict]:
    """The questions of details that have rows and no `questions`: [{sheet, numbers}]; [] when a row's name is not a number."""
    out: list[dict] = []
    for base in dict.fromkeys(_question_of(row) for row in own):
        m = _QUESTION.match(base)
        if not m:
            return []
        sheet, n = m.group(1) or "", int(m.group(2))
        if not out or out[-1]["sheet"] != sheet:
            out.append({"sheet": sheet, "numbers": []})
        out[-1]["numbers"].append(n)
    return out


def _pedagogy_rubric(a_dir: Path) -> bool:
    """The assignment's פדגוגי folder (either spelling, paths.PEDAGOGY) has a rubric: the file grading sends first
    (Rubric.md or מחוון.md, any case, .md or .txt) or the committee's Working notes/rubric.json, which rubric-builder
    renders Rubric.md from."""
    for name in paths.PEDAGOGY:
        folder = a_dir / name
        if not folder.is_dir():
            continue
        if (folder / paths.RUBRIC_NOTES / paths.RUBRIC_JSON).is_file():
            return True
        if any(p.is_file() and p.suffix.lower() in (".md", ".txt") and p.stem.lower() in RUBRIC_STEMS
               for p in folder.iterdir()):
            return True
    return False


def _grading_points(a_dir: Path) -> dict[str, float] | None:
    """label → the points grading gives each question now (grading.load_context: the key, else the details' rubric,
    else the table in פדגוגי). None when the details' grading_options are broken (grading refuses them too)."""
    try:
        return {q.label: q.points for q in grading.load_context(a_dir, send_solution=False).questions}
    except grading.GradingError:
        return None


def _folder(a_dir: Path, d: dict, key_points: dict) -> tuple[bool, dict[str, float]]:
    """(the פדגוגי folder holds the points, so they are not written here; label → grading's points from the folder,
    when the details have no rubric.questions of their own). It holds them when it has a rubric (_pedagogy_rubric),
    whatever the details hold; or, with no rubric.questions in the details, when grading finds points there for a
    question the key has none for. When grading cannot be asked (broken grading_options) it holds them, with no points
    known: points are not written blind."""
    own = _own_questions(d) is not None
    now = {} if own else _grading_points(a_dir)
    if now is None:
        return True, {}
    return _pedagogy_rubric(a_dir) or any(v for label, v in now.items() if label not in key_points), now


def _points(a_dir: Path, d: dict, labels: list[str]) -> tuple[list[dict], bool, bool]:
    """({label, points, from} per label as the view shows them, whether there is an official key, whether the
    פדגוגי folder holds the points)."""
    key = grading.official_key(a_dir)
    key_points = key.points if key else {}
    own = _own_points(d)
    folder, table = _folder(a_dir, d, key_points)
    rows = _by_question(own or {}, labels)
    out = []
    for label in labels:
        parts = rows.get(label, [])
        if label in key_points:
            p, src = key_points[label], "key"
        elif own is not None:
            p = sum(x["points"] for x in parts)
            p, src = (p, "rubric") if p else (None, "")
        elif folder:
            p, src = table.get(label) or None, "table"
        else:
            p, src = None, ""
        out.append({"label": label, "points": _plain(p), "from": src})
        if src == "rubric" and len(parts) > 1:
            out[-1]["parts"] = [{"label": x["label"], "points": _plain(x["points"])} for x in parts]
    return out, key is not None, folder


def _graded(a_dir: Path) -> tuple[int, int]:
    """(works with a grade, how many of them are approved), from the merged grades (grading.read_grades)."""
    rows = [r for r in grading.read_grades(a_dir).values() if str(r.get("grade") or "").strip()]
    return len(rows), sum(1 for r in rows if grading.is_approved(r))


def view(a_dir: Path) -> dict:
    """What #details shows of the assignment: its questions and their labels, the rules, the max grade, the points
    per label and where grading takes each from, whether there is a key and whether the פדגוגי folder holds the points
    (either one: the points are read-only here), who confirmed the points, and how many works are graded (and
    approved) already."""
    d = grading.read_details(a_dir)
    d = d if isinstance(d, dict) else {}
    qs = d.get("questions") if isinstance(d.get("questions"), list) else []
    qs = qs or _questions_of_rows(_own_points(d) or {})
    labels = _labels({"questions": qs})
    points, key, folder = _points(a_dir, d, labels)
    graded, approved = _graded(a_dir)
    rules = d.get("submission_rules") if isinstance(d.get("submission_rules"), list) else []
    confirmed = d.get("points_confirmed")
    return {"questions": [{"sheet": str(q.get("sheet") or ""),
                           "numbers": q.get("numbers") if isinstance(q.get("numbers"), list) else []}
                          for q in qs if isinstance(q, dict)],
            "labels": labels, "rules": [str(r) for r in rules], "maxGrade": _plain(_max_grade(d)), "points": points,
            "key": key, "pedagogyRubric": folder,
            "pointsConfirmed": {"by": confirmed.get("by"), "at": confirmed.get("at")} if isinstance(confirmed, dict) else None,
            "graded": graded, "approved": approved}


# ---------- the input ----------
def _number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _flag(body: dict, key: str) -> bool:
    v = body.get(key)
    if v is not None and not isinstance(v, bool):
        raise Refused(f"{key} צריך להיות true או false", BAD)
    return v is True


def _ack(body: dict) -> int | None:
    v = body.get("ack")
    if v is not None and (type(v) is not int or v < 0):
        raise Refused("ack צריך להיות מספר העבודות שכבר נבדקו", BAD)
    return v


def _check_questions(raw) -> list[dict]:
    """1 to MAX_QUESTIONS items {sheet, numbers}: a sheet of one line, 1 to MAX_SHEET characters after strip; 1 to
    MAX_NUMBERS distinct whole numbers 1 to MAX_NUMBER (not true/false). Their labels are all different."""
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_QUESTIONS:
        raise Refused(f"צריך בין 1 ל-{MAX_QUESTIONS} דפים של שאלות", BAD)
    out = []
    for i, q in enumerate(raw, start=1):
        if not isinstance(q, dict):
            raise Refused(f"שורה {i} של השאלות לא תקינה", BAD)
        sheet = q["sheet"].strip() if isinstance(q.get("sheet"), str) else ""
        if not sheet or len(sheet) > MAX_SHEET or len(sheet.splitlines()) != 1:
            raise Refused(f"שורה {i} של השאלות: שם הדף צריך להיות שורה אחת של 1 עד {MAX_SHEET} תווים", BAD)
        numbers = q.get("numbers")
        if (not isinstance(numbers, list) or not 1 <= len(numbers) <= MAX_NUMBERS
                or not all(type(n) is int and 1 <= n <= MAX_NUMBER for n in numbers) or len(set(numbers)) != len(numbers)):
            raise Refused(f"{sheet}: צריך בין 1 ל-{MAX_NUMBERS} מספרי שאלות שונים, כל אחד מספר שלם בין 1 ל-{MAX_NUMBER}", BAD)
        out.append({"sheet": sheet, "numbers": numbers})
    seen: set[str] = set()
    for label in grading.question_labels({"questions": out}):
        if label in seen:
            raise Refused(f"סעיף כפול: {label}", BAD)
        seen.add(label)
    return out


def _check_rules(raw) -> list[str]:
    if not isinstance(raw, list) or len(raw) > MAX_RULES:
        raise Refused(f"אפשר עד {MAX_RULES} כללי הגשה", BAD)
    out = []
    for i, r in enumerate(raw, start=1):
        r = r.strip() if isinstance(r, str) else ""
        if not 1 <= len(r) <= MAX_RULE:
            raise Refused(f"כלל הגשה {i}: צריך טקסט של 1 עד {MAX_RULE} תווים", BAD)
        out.append(r)
    return out


def _check_grade(raw):
    lo, hi = GRADE_RANGE
    if not _number(raw) or not lo <= raw <= hi:
        raise Refused(f"הציון המרבי צריך להיות מספר בין {lo} ל-{hi}", BAD)
    return raw


def _check_points(raw, labels: list[str]) -> list:
    lo, hi = POINTS_RANGE
    if not labels:
        raise Refused(NO_LABELS, BAD)
    if not isinstance(raw, list) or len(raw) != len(labels):
        raise Refused(f"צריך ניקוד אחד לכל סעיף ({len(labels)} סעיפים)", BAD)
    for label, p in zip(labels, raw):
        if not _number(p) or not lo <= p <= hi or not float(p * 2).is_integer():
            raise Refused(f"הניקוד של {label} צריך להיות בין {lo:g} ל-{hi:g}, בקפיצות של חצי נקודה", BAD)
    return raw


def _locked(a_dir: Path, d: dict) -> str | None:
    """What holds the points instead of this screen (see the top of this file): "key", "folder" (the פדגוגי folder),
    or None when they are written here."""
    if grading.official_key(a_dir) is not None:
        return "key"
    return "folder" if _folder(a_dir, d, {})[0] else None


def _with_points(rubric, labels: list[str], points: list) -> dict:
    """The rubric with one question per label, in the labels' order, and its points. A question that was there keeps
    its other keys (criteria, deductions), the rubric keeps its other keys, and a text rubric becomes its notes.
    A question that would be left out (its label is gone, say a sheet renamed) while it carries anything besides its
    label and points is refused (400) rather than erased."""
    if isinstance(rubric, dict):
        out = copy.deepcopy(rubric)
    elif rubric is None or rubric == "":
        out = {}
    elif isinstance(rubric, str):
        out = {"notes": rubric}
    else:
        raise Refused(ODD_RUBRIC, BAD)
    olds = _own_questions({"rubric": out}) or []

    def label_of(i: int, q: dict) -> str:
        return str(q.get("label") or f"שאלה {i}")

    before: dict[str, dict] = {}
    for i, q in enumerate(olds, start=1):
        before.setdefault(label_of(i, q), q)
    kept = {id(before[label]) for label in labels if label in before}
    lost = [label_of(i, q) for i, q in enumerate(olds, start=1) if id(q) not in kept
            and any(v not in (None, "", [], {}) for k, v in q.items() if k not in ("label", "points"))]
    if lost:
        raise Refused(DROPS_CONTENT.format(labels=", ".join(lost)), BAD)
    out["questions"] = [{**before.get(label, {}), "label": label, "points": p} for label, p in zip(labels, points)]
    return out


def _read(info: Path) -> dict:
    try:
        d = json.loads(info.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        d = None
    if not isinstance(d, dict):
        raise Refused(UNREADABLE, CONFLICT)
    return d


# ---------- the save ----------
def _changed(a_dir: Path, old: dict, body: dict, by: str) -> dict:
    """The new details: `old` with the request applied, after every guard from 3 on (see the top of this file)."""
    confirm, sum_ack, ack = _flag(body, "confirm"), _flag(body, "sumAck"), _ack(body)
    given = {k: body[k] for k in FIELDS if body.get(k) is not None}  # null is left out, like a missing field
    if not given and not confirm:
        raise Refused(NOTHING, BAD)
    new = copy.deepcopy(old)
    if "questions" in given:
        new["questions"] = _check_questions(given["questions"])
    if "rules" in given:
        new["submission_rules"] = _check_rules(given["rules"])
    if "maxGrade" in given:
        new["max_grade"] = _check_grade(given["maxGrade"])
    labels, old_labels = _labels(new), _labels(old)
    labels_changed, own_before = labels != old_labels, _own_questions(old) is not None
    lock = _locked(a_dir, old) if "points" in given or labels_changed else None
    if labels_changed and own_before and lock:      # the details' questions are the key's or the folder's rubric's too
        raise Refused(SECTIONS_IN_KEY if lock == "key" else SECTIONS_IN_RUBRIC, BAD)
    if "points" in given:
        if lock:
            raise Refused(KEY_POINTS if lock == "key" else TABLE_POINTS, BAD)
        new["rubric"] = _with_points(old.get("rubric"), labels, _check_points(given["points"], labels))
    elif labels_changed and own_before:             # points are written here: the new labels need theirs
        raise Refused(POINTS_NEEDED, BAD)

    points_changed = "points" in given and _own_points(new) != _own_points(old)
    max_changed = "maxGrade" in given and _max_grade(new) != _max_grade(old)
    graded, approved = _graded(a_dir)
    if graded and labels_changed:
        raise Refused(LABELS_GRADED.format(n=graded), CONFLICT)
    if graded and (points_changed or max_changed) and ack != graded:
        raise Refused(NEEDS_ACK.format(n=graded, k=approved), CONFLICT, {"needsAck": graded, "approved": approved})

    # points or a max grade this request changes: grading scales the grade by the sum (with a key, the key's points
    # count, and they are not this screen's to change)
    own = _own_questions(new)
    if own is not None and (points_changed or max_changed) and grading.official_key(a_dir) is None:
        total, top = sum(grading.to_points(q.get("points")) for q in own), _max_grade(new)
        if abs(total - top) > 1e-9 and not sum_ack:
            raise Refused(NEEDS_SUM_ACK.format(total=total, top=top), CONFLICT,
                          {"needsSumAck": True, "sum": _plain(float(total)), "maxGrade": _plain(float(top))})

    now = datetime.now().isoformat(timespec="seconds")
    if confirm:
        new["points_confirmed"] = {"by": by, "at": now}
    elif labels_changed or points_changed:
        new.pop("points_confirmed", None)
    new["details_by"], new["details_at"] = by, now
    try:
        schema.require(schema.check_details(new))
    except schema.Invalid as e:
        raise Refused(f"{paths.INFO} לא נשמר: {e}", BAD) from e
    return new


def save(a_dir: Path, body: dict, by: str, grading_now: bool) -> dict:
    """Applies the request to the assignment's details and writes them once; returns the new `view`. `grading_now`:
    a grading run of this assignment is going on this computer. Raises Refused (nothing written)."""
    if grading_now:
        raise Refused(RUNNING, CONFLICT)
    info = a_dir / paths.INFO
    with atomic.process_lock(str(info.resolve())):  # two saves on this computer never interleave their read and write
        atomic.write_json_atomic(info, _changed(a_dir, _read(info), body, by), indent=2)
    return view(a_dir)
