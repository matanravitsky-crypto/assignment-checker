"""הצעות לכללים של הקורס (item 23): מה שהצוות החליט שוב ושוב הופך להצעה, ורק מנהל הקורס הופך הצעה לכלל.

שלושה מקורות, בכל מטלות הקורס (`<year>/<semester>/<course>/<assignment>`):
- הסבר של אדם למה הערה של המערכת לא טובה, או מה היא פספסה (`taught`): הצעה מהסבר אחד, בנוסח כללי ש-Claude הציע;
- דילמה שהוכרעה "לכל הקורס" (`dilemmas`, `decision.scope == "course"`): הטקסט שהוכרע הוא נוסח ההצעה. כיול ש"נדחה" (`CALIBRATION_DECLINED`)
  הוא רישום בלבד גם כשסומן לכל הקורס: הוא לא כלל. תשובה לשאלה של כיול (ניקוד) שסומנה לכל הקורס היא הצעה, כמו כל החלטה לכל הקורס;
- עריכות ציון (`grade_edit` ביומן הפעילות של המטלה) שהורידו, או העלו, את הניקוד של אותה שאלה: `REPEATS` עבודות או יותר, באותו
  כיוון, באותה מטלה. עבודה שנערכה כמה פעמים נספרת פעם אחת. הכיוון ושם השאלה באים מהניקוד שנרשם בעריכה (`points_from`, `points_to`,
  לפי סדר השאלות), והשם מהשאלות של המטלה (`edit.question_points`; בלי פרטי מטלה: "שאלה N").

הצעה: `{"id", "kind": "dilemma"|"edits"|"note", "text", "from": שם המטלה, "count"?, "label"?, "direction"?: "down"|"up", "reasons"?}`.
ההצעה נושאת שם מטלה, תווית שאלה, ספירה וסיבות (עד 5 שונות) בלבד, כל טקסט אחרי `privacy.scrub` עם השמות של אותה מטלה (גם אם
`edit_grade` כבר מחק אותם: מפתח הסטודנטים נקרא רק כשיש טקסט להציג). אף מספר עבודה לא יוצא מכאן.

"טופל" נשמר ב-`<הקורס>/Learned rule proposals/<שם>.json` `{"done": [id...]}`, קובץ לכל כותב שכותב רק את שלו (כמו `claims`); מי
שרואה הצעות קורא את האיחוד של כל הקבצים. הצעה נעלמת כשהיא טופלה, וכשהטקסט שלה כבר כלל של הקורס.

`proposals` קוראת בלבד (רצה ב-GET): עבור על `dilemmas` של כל מטלה ועל `grade_edit` של כל מטלה, פעם אחת כל אחד, ואת
הגדרות הקורס; בלי קריאה של פתקי בדיקה, עבודות או PDF. `accept` שומרת את הגדרות הקורס הנוכחיות עם הכלל החדש
(`course_settings.save`, שמסרב לטקסט ארוך מ-`MAX_LEARNED_TEXT` ולרשימה ארוכה מ-`MAX_LEARNED`) ורק אחר כך רושמת "טופל" בקובץ של המאשרת.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from activity_log import read as read_log
from grading import grade
from moodle import atomic, claims, course_settings, paths

from . import dilemmas, edit, privacy, taught

REPEATS = 3                 # works edited in one direction on one question, in one assignment, before the team's habit is a proposal
MAX_REASONS = 5
NOT_PROPOSED = "ההצעה הזו כבר טופלה, או שהיא כבר לא קיימת"
NO_TEXT = "צריך לכתוב את הכלל"
UNFINISHED = "הנוסח עוד לא גמור: צריך להשלים את הכלל אחרי ״הכלל:״"
NOT_TAKEN = "הכלל לא נכנס לתוקף: מישהו אחר שמר הגדרות לקורס אחרי השמירה הזו, ושמירתו גוברת. ההצעה נשארה, אפשר לנסות שוב"


class NotTaken(Exception):
    """The settings were saved but another person's file is newer, so they are the ones in force: the rule is not (409)."""


def _assignments(course_dir: Path) -> list[Path]:
    return sorted(p.parent for p in Path(course_dir).glob(f"*/{paths.INFO}"))


def _numbers(text) -> list[float] | None:
    try:
        return [float(x) for x in str(text).split(";")] if text not in (None, "") else None
    except ValueError:
        return None


def _labels(a_dir: Path, count: int) -> list[str]:
    try:
        labels = list(edit.question_points(a_dir))
    except (ValueError, OSError):     # no usable details now (or the file is mid-sync): the numbered fallback; the proposal's id never depends on it
        labels = []
    return [labels[i] if i < len(labels) else f"שאלה {i + 1}" for i in range(count)]


def _names(a_dir: Path) -> list[str]:
    return [n for names in grade.student_names(a_dir).values() for n in names]


def _reasons(a_dir: Path, found: list[str]) -> list[str]:
    """Up to MAX_REASONS distinct reasons, oldest first, scrubbed with this assignment's own names."""
    if not found:
        return []
    names, out = _names(a_dir), []
    for why in found:
        clean = " ".join(privacy.scrub(why, names).split())
        if clean and clean not in out:
            out.append(clean)
    return out[:MAX_REASONS]


def _from_edits(a_dir: Path) -> list[dict]:
    """[{"label", "direction", "count", "reasons"}] of this assignment: the works whose edit moved a question's points one way,
    REPEATS or more. A work counts once in a question and direction, however many times it was edited."""
    groups: dict[tuple[int, str], dict[str, str]] = {}      # (question index, direction) -> {work number: reason}
    for event in read_log(a_dir, "grade_edit"):
        before, after, number = _numbers(event.get("points_from")), _numbers(event.get("points_to")), event.get("number")
        if before is None or after is None or len(before) != len(after) or not isinstance(number, str):
            continue
        for i, (b, a) in enumerate(zip(before, after)):
            if a != b:
                works = groups.setdefault((i, "down" if a < b else "up"), {})
                why = str(event.get("reason") or "").strip()
                works[number] = why or works.get(number, "")
    wanted = {key: works for key, works in groups.items() if len(works) >= REPEATS}
    if not wanted:
        return []
    labels = _labels(a_dir, max(i for i, _ in wanted) + 1)
    return [{"index": i, "label": labels[i], "direction": direction, "count": len(works), "reasons": _reasons(a_dir, list(works.values()))}
            for (i, direction), works in sorted(wanted.items())]


STUB_END = "הכלל:"          # the stub of an edits proposal ends here: a text that still ends at it was not completed


def _edits_text(label: str, direction: str, count: int) -> str:
    return f"{label}: בודקים {'הורידו' if direction == 'down' else 'העלו'} נקודות בשאלה הזו שוב ושוב ({count} עבודות). {STUB_END} "


def _dilemma_text(question: str, decision: str) -> str:
    """A rule that stands alone: the question the team faced and what it decided (a decision is often only an option's words, "לקבל")."""
    if not question:
        return decision
    room = course_settings.MAX_LEARNED_TEXT - len(decision) - 3
    return f"{question[:max(room, 0)]} — {decision}" if room > 0 else decision


def _all(course_dir: Path) -> list[dict]:
    out: list[dict] = []
    for a_dir in _assignments(course_dir):
        try:
            items = dilemmas.read(a_dir)
        except ValueError:      # a Dilemmas.json nobody can read now: the other source still shows
            items = []
        for item in items:
            decision = item.get("decision") or {}
            if decision.get("scope") != "course" or item.get("applied") == dilemmas.CALIBRATION_DECLINED:
                continue
            names = _names(a_dir)
            clean = lambda value: " ".join(privacy.scrub(str(value or ""), names).split())
            question = clean(item.get("text"))
            out.append({"id": f"dilemma:{a_dir.name}:{item.get('id')}", "kind": "dilemma", "from": a_dir.name,
                        "label": clean(item.get("q")), "question": question, "text": _dilemma_text(question, clean(decision.get("text")))})
        for e in _from_edits(a_dir):
            out.append({"id": f"edits:{a_dir.name}:{e['index']}:{e['direction']}", "kind": "edits",       # by the question's position: a read error of the details never changes it
                        "text": _edits_text(e["label"], e["direction"], e["count"]), "from": a_dir.name,
                        **{k: v for k, v in e.items() if k != "index"}})
    return taught.proposals(course_dir) + out


def _done(course_dir: Path) -> set[str]:
    """The union of every writer's "done" ids. A file that is broken or half-synced is skipped until it is whole."""
    folder = Path(course_dir) / paths.LEARNED_PROPOSALS
    done: set[str] = set()
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        data = atomic.read_json(path, None)
        if isinstance(data, dict) and isinstance(data.get("done"), list):
            done |= {x for x in data["done"] if isinstance(x, str)}
    return done


def proposals(course_dir: Path) -> list[dict]:
    """The proposals waiting for a course manager: not handled by anyone, and not already a rule of the course. Reads only."""
    course_dir = Path(course_dir)
    done = _done(course_dir)
    have = {" ".join(str(x.get("text", "")).split()) for x in course_settings.read(course_dir)["learned"] if isinstance(x, dict)}
    return [p for p in _all(course_dir) if p["id"] not in done and " ".join(p["text"].split()) not in have]


def _mark(course_dir: Path, who: str, id: str) -> None:
    """`id` in MY file only, whole and atomic."""
    path = Path(course_dir) / paths.LEARNED_PROPOSALS / f"{claims.file_name(who)}.json"
    mine = atomic.read_json(path, None)
    ids = [x for x in (mine or {}).get("done", []) if isinstance(x, str)] if isinstance(mine, dict) else []
    if id not in ids:
        atomic.write_json_atomic(path, {"done": [*ids, id]})


def _check(course_dir: Path, id) -> dict:
    found = next((p for p in proposals(course_dir) if p["id"] == id), None)
    if found is None:
        raise ValueError(NOT_PROPOSED)
    return found


def accept(course_dir: Path, id: str, text: str, who: str) -> dict:
    """The proposal `id` becomes a rule of the course with `text` (the manager's wording): the current course settings plus
    {"text", "at", "by"}, saved as `who`'s settings file. Returns the new settings. `ValueError` in Hebrew for an empty text,
    a proposal that is not waiting, and what `course_settings.save` refuses (a text or a list past its limit); then nothing is
    written, the proposal still waits."""
    course_dir = Path(course_dir)
    text = text.strip() if isinstance(text, str) else ""
    if not text:
        raise ValueError(NO_TEXT)
    _check(course_dir, id)
    if text.rstrip().endswith(STUB_END):
        raise ValueError(UNFINISHED)
    now = course_settings.read(course_dir)
    settings = {k: v for k, v in now.items() if k not in ("at", "by")}
    item = {"text": text, "at": datetime.now().astimezone().isoformat(timespec="seconds"), "by": who}
    settings["learned"] = [*settings["learned"], item]
    saved = course_settings.save(course_dir, who, settings)
    if item not in saved["learned"]:     # read() gives the newest file by "at": another computer's later save is the one in force
        raise NotTaken(NOT_TAKEN)
    _mark(course_dir, who, id)
    return saved


def dismiss(course_dir: Path, id: str, who: str) -> None:
    """"לא עכשיו": the proposal is gone for everyone (my own file). An id that is not waiting writes nothing."""
    course_dir = Path(course_dir)
    if any(p["id"] == id for p in proposals(course_dir)):
        _mark(course_dir, who, id)
