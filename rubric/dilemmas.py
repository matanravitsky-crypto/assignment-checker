"""דילמות: שאלות שבנייה (או אדם) מעלים על המחוון, מוכרעות לתוך הטיוטה או מוצעות לכל הקורס (item 16, Ruling R5).

קובץ אחד, `פדגוגי/Working notes/Dilemmas.json` (`paths.DILEMMAS`), מספרים בלבד: בלי שמות, מספרי זהות או מיילים בטקסט
(ה-`by` של הכרעה הוא שם הבודק, כמו בשאר `Working notes`). הוא נכתב רק תחת `draft.writing`: `Busy` (עם מי ומאז מתי) כשמחשב
אחר מחזיק נעילה טרייה, `Conflict` כש-OneDrive השאיר עותק מתנגש שלו. קריאה לא נועלת. ריצת בנייה (`draft.holding`) מוסיפה
דילמות מהחוט שלה דרך `add`: ההחזקות הן לחוט, ולכן הכתיבה שלה לא נעצרת בנעילה שהחוט עצמו לקח.

פריט: `{"id", "source", "q", "section": {"q", "letter"} | None, "seen", "text", "options", "patch", "decision", "applied"}`, ו-`work` (מספר
העבודה שבה השאלה עלתה) כשיודעים;
`decision` הוא None או `{"text", "scope", "by", "at"}` (ו-`default: true` כשאף אחד לא ענה). `section.q` הוא ה-`n` של שאלה ב-`rubric.json` (אותו מפתח של
`apply_patches.py`), והתווית של הבדיקה לאותה שאלה נקבעת רק במיפוי של `deliver.label_matches`.

**לאן הכרעה הולכת** (`decide`): `section` בטיוטה שיש בה `rubric.json` = תיקון `note` בסעיף (`patches.apply_to_draft`), או
התיקון של הפריט עצמו כשההכרעה היא האפשרות הראשונה שלו; `assignment`, או טיוטה בלי `rubric.json` (מיובאת) = שורה
ב-`הערות לבדיקה.md` של הטיוטה; `course` = נשמר בפריט בלבד, שום דבר בטיוטה לא משתנה (הצעה למנהל הקורס). תשובה חדשה
לשאלה שכבר נענתה מחליפה את הקודמת: מה שהיא כתבה יוצא מהטיוטה (`_reopen`). רק הכרעה שהחילה תיקון בטבלה לא נערכת כאן, אלא בעורך הטבלה;
`remove` מוחקת רק את הרישום.
**מה הבודק קורא** (`rule_text`): הכרעה מוכנה של היו"ר או של הבודק החדש היא הוראה שלמה ונכתבת כמו שהיא. כל תשובה אחרת ("לא", "להוריד 1")
לא מובנת לבד, ולכן נכתבת אחרי השאלה שלה.
**שאלה שלא ענו עליה** (`settle`, כשעוברים הלאה מהשאלות): האפשרות הראשונה היא ברירת המחדל. של היו"ר היא מה שהמחוון כבר עושה, ולכן היא רק
נרשמת; של הבודק החדש היא מה שהוא היה עושה, ולכן היא נכתבת לטיוטה כמו הכרעה. ההכרעה מסומנת `default`.
**כיול** (`source == "calibration"`, Ruling T15-decline): "לא" (האפשרות האחרונה של פריט עם תיקון) ותשובה לשאלה בלי תיקון (ניקוד) רק נרשמות
בפריט (`applied`), בכל היקף: בלי תיקון, בלי הערה בסעיף ובלי שורה בהערות לבדיקה. מקורות אחרים נשארים כמו שהיו.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from moodle import atomic, paths

from . import deliver, draft, edit, patches

SOURCES = ("chair", "new-grader", "lint", "import", "calibration", "sample", "manual")
WHOLE_OPTIONS = ("chair", "new-grader")            # their ready decisions are whole instructions (rule_text)
SCOPES = ("section", "assignment", "course")
_PERSONAL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+|\d{8,}")     # an email, or a run of digits as long as an ID number
IN_DRAFT = "ההכרעה כבר נכנסה לטיוטה: את הטבלה עורכים בעורך הטבלה (מחיקה כאן מוחקת רק את הרישום)"
NO_SECTION = "לשאלה הזו אין סעיף: התשובה היא על כל המטלה או על הקורס"
PERSONAL = "בטקסט יש כתובת מייל או מספר זהות: במכוון כותבים מספרים בלבד, בלי פרטים של אדם"


def _file(a_dir: Path) -> Path:
    return draft.notes_dir(a_dir) / paths.DILEMMAS


def _load(a_dir: Path) -> tuple[list[dict], int]:
    """(הפריטים, המספר הבא). קובץ שקיים ולא נקרא הוא שגיאה ולא "אין דילמות": כתיבה עליו הייתה מוחקת אותן."""
    path = _file(a_dir)
    if not path.exists():
        return [], 1
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise ValueError(f"{paths.DILEMMAS} קיים ולא נקרא עכשיו ({type(e).__name__}). אולי OneDrive עוד מסנכרן אותו: "
                         "חכו לסנכרון ונסו שוב") from e
    items = raw.get("items") if isinstance(raw, dict) else raw
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise ValueError(f"{paths.DILEMMAS} אינו רשימת שאלות: מישהו צריך לבדוק את הקובץ")
    ids = [int(m.group(1)) for i in items if (m := re.fullmatch(r"d(\d+)", str(i.get("id", ""))))]
    nxt = raw.get("next") if isinstance(raw, dict) else None
    return items, max([nxt if isinstance(nxt, int) else 1, *(n + 1 for n in ids)])


def _save(a_dir: Path, items: list[dict], nxt: int) -> None:
    atomic.write_json_atomic(_file(a_dir), {"next": nxt, "items": items})


def read(a_dir: Path) -> list[dict]:
    """כל הדילמות של המטלה (רשימה ריקה כשאין קובץ). `ValueError` בעברית כשהקובץ קיים ולא נקרא."""
    return _load(Path(a_dir))[0]


def counts(items: list[dict]) -> dict:
    """{"open", "decided"}: מה שהמסך והשער של האישור מציגים."""
    decided = sum(1 for i in items if i.get("decision"))
    return {"open": len(items) - decided, "decided": decided}


def _text(value, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"חסר {what}")
    if _PERSONAL.search(value):
        raise ValueError(PERSONAL)
    return value.strip()


def _new(raw: dict) -> dict:
    if not isinstance(raw, dict) or raw.get("source") not in SOURCES:
        raise ValueError("מקור הדילמה לא מוכר: " + ", ".join(SOURCES))
    section = raw.get("section")
    if section is not None:
        if not isinstance(section, dict) or not str(section.get("q", "")).strip() or not str(section.get("letter", "")).strip():
            raise ValueError("סעיף של דילמה הוא {q, letter}")
        section = {"q": str(section["q"]).strip(), "letter": str(section["letter"]).strip()}
    options = raw.get("options") or []
    if not isinstance(options, list):
        raise ValueError("האפשרויות הן רשימה")
    patch = raw.get("patch")
    if patch is not None and not isinstance(patch, dict):
        raise ValueError("תיקון של דילמה הוא אובייקט")
    seen = raw.get("seen") or 0
    if isinstance(seen, bool) or not isinstance(seen, int) or seen < 0:
        raise ValueError("מספר העבודות ש(ראו את הדילמה) הוא מספר שלם")
    if section is None and isinstance(patch, dict) and str(patch.get("q", "")).strip() and str(patch.get("letter", "")).strip():
        section = {"q": str(patch["q"]).strip(), "letter": str(patch["letter"]).strip()}     # Ruling T7-m1: its own patch is reachable as a section
    item = {"source": raw["source"], "q": str(raw.get("q") or (section or {}).get("q") or "").strip(), "section": section,
            "seen": seen, "text": _text(raw.get("text"), "נוסח הדילמה"),
            "options": [_text(o, "אפשרות") for o in options], "patch": patch, "decision": None, "applied": ""}
    if raw.get("by"):
        item["by"] = str(raw["by"])
    if re.fullmatch(r"\d{1,6}", str(raw.get("work") or "")):
        item["work"] = str(raw["work"])
    return item


def add(a_dir: Path, items: list[dict]) -> list[dict]:
    """מוסיפה דילמות (`d1, d2...`) ומחזירה את אלה שנוספו. אותו מקור ואותו נוסח לא נוספים פעמיים. כתיבה תחת `draft.writing`,
    ולכן גם מחוט של ריצה שמחזיקה את הטיוטה (`draft.holding`)."""
    a_dir = Path(a_dir)
    fresh = [_new(i) for i in items]
    with draft.writing(a_dir):
        have, nxt = _load(a_dir)
        added: list[dict] = []
        for item in fresh:
            if any(h.get("source") == item["source"] and h.get("text") == item["text"] for h in have + added):
                continue
            added.append({"id": f"d{nxt}", **item})
            nxt += 1
        if added:
            _save(a_dir, have + added, nxt)
        return added


def add_manual(a_dir: Path, q: str, text: str, by: str) -> dict:
    """"דילמה משלי": שאלה של אדם על שאלה במחוון. אותו נוסח פעמיים מחזיר את הקיימת."""
    item = {"source": "manual", "q": q, "text": text, "by": by}
    got = add(a_dir, [item])
    if got:
        return got[0]
    mine = _new(item)
    return next(i for i in read(a_dir) if i["source"] == "manual" and i["text"] == mine["text"])


def remove(a_dir: Path, id: str) -> None:
    """מוחקת את הרישום של דילמה (לא מבטלת מה שההכרעה שינתה בטיוטה). `ValueError` כשאין כזו."""
    a_dir = Path(a_dir)
    with draft.writing(a_dir):
        have, nxt = _load(a_dir)
        kept = [i for i in have if i.get("id") != id]
        if len(kept) == len(have):
            raise ValueError(f"אין דילמה {id}")
        _save(a_dir, kept, nxt)


def rule_text(item: dict, answer: str) -> str:
    """The decision as the rubric (and so the grader) reads it: a ready decision of the chair or the new grader stands on its own; any other
    answer, a person's own words or a "כן" / "לא", comes after the question it answers."""
    question = str(item.get("text") or "").strip()
    alone = item.get("source") in WHOLE_OPTIONS and answer in (item.get("options") or [])
    return answer if alone or not question else f"{question} — הוכרע: {answer}"


def _heading(a_dir: Path, item: dict) -> str:
    """איך הבדיקה מכירה את השאלה: התווית (או התוויות) של הבדיקה לפי המיפוי היחיד (`deliver.label_matches`), כשיש טיוטה עם
    `rubric.json` ופרטי מטלה; אחרת ה-`q` של הדילמה כמו שהוא."""
    q = (item.get("section") or {}).get("q") or item.get("q") or ""
    r = draft.read_rubric(a_dir)
    try:
        labels = list(edit.question_points(a_dir))
    except ValueError:
        return q
    for entry in (r or {}).get("questions") or []:
        if isinstance(entry, dict) and str(entry.get("n", "")).strip() == q:
            got = deliver.label_matches(entry, labels)
            letter = (item.get("section") or {}).get("letter")
            if letter and any(m["letter"] for m in got):
                got = [m for m in got if m["letter"] == letter]
            names = list(dict.fromkeys(m["label"] for m in got))
            return ", ".join(names) or q
    return q


def _grader_line(a_dir: Path, item: dict, text: str, scope: str) -> str:
    where = _heading(a_dir, item)
    if scope == "section" and (item.get("section") or {}).get("letter"):
        where = f"{where} סעיף {item['section']['letter']}".strip()
    return f"- {where}: {text}" if where else f"- {text}"


def _note_line(a_dir: Path, line: str) -> None:
    """שורה בסוף `הערות לבדיקה.md` של הטיוטה (נוצר אם אין)."""
    file = draft.draft_dir(a_dir) / paths.GRADING_NOTES_MD
    text = file.read_text(encoding="utf-8-sig") if file.is_file() else "# הערות לבדיקה\n"
    atomic.write_atomic(file, text.rstrip("\n") + "\n" + line + "\n")


def _record(a_dir: Path, id: str, decision: dict, applied: str, line: str | None) -> dict:
    """כותבת את ההכרעה בפריט (ושורת הערה לבודק עם יומן, כשיש), הכול בכתיבה אחת."""
    with draft.writing(a_dir):
        return _record_locked(a_dir, id, decision, applied, line)


def _record_locked(a_dir: Path, id: str, decision: dict, applied: str, line: str | None) -> dict:
    """`_record` בלי הנעילה: הקורא כבר בתוך `draft.writing` (`patches.apply_to_draft(then=...)`)."""
    have, nxt = _load(a_dir)
    item = next((i for i in have if i.get("id") == id), None)
    if item is None:
        raise ValueError(f"אין דילמה {id}")
    if line is not None:
        _note_line(a_dir, line)
        patches._log(a_dir, f"- דילמה {id}: שורה בהערות לבדיקה ({decision['by']}, {decision['at'][:10]})")
    item["decision"], item["applied"] = decision, applied
    _save(a_dir, have, nxt)
    return item


CALIBRATION_DECLINED = "נדחה"
CALIBRATION_ANSWERED = "נרשמה התשובה: הניקוד משתנה רק בעורך הטבלה"


AS_IS = "כמו שהמכוון כותב עכשיו"


def _default_scope(item: dict, table: dict | None) -> str:
    return "section" if item.get("section") and table is not None else "assignment"


def settle(a_dir: Path, by: str) -> list[str]:
    """The questions nobody answered get their default, the first ready decision (see the top of the file), all in one short write and with
    no PDF built. Returns their ids. A question with no ready decisions, and one of another source, stays open."""
    a_dir = Path(a_dir)
    with draft.writing(a_dir):
        have, nxt = _load(a_dir)
        waiting = [i for i in have if not i.get("decision") and i.get("source") in WHOLE_OPTIONS and i.get("options")]
        if not waiting or draft.read_state(a_dir) is None:
            return []
        table, at = draft.read_rubric(a_dir), datetime.now().isoformat(timespec="seconds")
        new = [i for i in waiting if i["source"] != "chair"]
        notes = [(i, {"q": i["section"]["q"], "letter": i["section"]["letter"], "action": "note", "note": i["options"][0]})
                 for i in new if _default_scope(i, table) == "section"]
        refused = patches.refused(table, [p for _, p in notes]) if notes else {}
        notes = [n for k, n in enumerate(notes) if k not in refused]          # a section the table does not know: a line for the grader
        inside = {i["id"] for i, _ in notes}

        def record() -> None:
            for i in waiting:
                scope = "section" if i["id"] in inside or (i["source"] == "chair" and i.get("section")) else "assignment"
                i["decision"] = {"text": i["options"][0], "scope": scope, "by": by, "at": at, "default": True}
                i["applied"] = (AS_IS if i["source"] == "chair" else f"הערה בסעיף {i['section']['letter']} של {i['section']['q']}"
                                if i["id"] in inside else "שורה בהערות לבדיקה של הטיוטה")
                if i["source"] != "chair" and i["id"] not in inside:
                    _note_line(a_dir, _grader_line(a_dir, i, i["options"][0], scope))
            _save(a_dir, have, nxt)
        if notes:
            patches.apply_to_draft(a_dir, [p for _, p in notes], by=by, build=False, then=record,
                                   line=f"- {len(notes)} שאלות שלא נענו: ברירת המחדל נכתבה בסעיפים ({by}, {at[:10]})")
        else:
            record()
        return [i["id"] for i in waiting]


def _reopen(a_dir: Path, id: str, by: str) -> None:
    """The question is open again, and what its answer wrote comes out of the draft: a person answers otherwise."""
    with draft.writing(a_dir):
        have, nxt = _load(a_dir)
        item = next(i for i in have if i.get("id") == id)
        text, scope, section = rule_text(item, item["decision"]["text"]), item["decision"]["scope"], item.get("section") or {}
        if item.get("applied") != AS_IS and scope != "course":
            patches.drop_note(a_dir, str(section.get("q") or ""), str(section.get("letter") or ""), text, by=by)
            file, line = draft.draft_dir(a_dir) / paths.GRADING_NOTES_MD, _grader_line(a_dir, item, text, scope)
            lines = file.read_text(encoding="utf-8-sig").split("\n") if file.is_file() else []
            if line in lines:
                lines.remove(line)
                atomic.write_atomic(file, "\n".join(lines))
        item["decision"], item["applied"] = None, ""
        _save(a_dir, have, nxt)


def _calibration_record_only(item: dict, text: str) -> str:
    """For a calibration item (Ruling T15-decline): the `applied` line when the decision is only recorded and writes nothing else (no patch,
    no note in a section, no grader line): the decline option of an item with a patch (its last option, "לא"), and any answer to a
    question without a patch (a points question: points change only in the table editor). "" for every other decision and source."""
    if item.get("source") != "calibration":
        return ""
    if not item.get("patch"):
        return CALIBRATION_ANSWERED
    options = item.get("options") or []
    return CALIBRATION_DECLINED if options and text == options[-1] else ""


def decide(a_dir: Path, id: str, text: str, scope: str, by: str, *, build: bool = True) -> dict:
    """מכריעה בדילמה (ראו את ראש הקובץ ללאן ההכרעה הולכת) ומחזירה את הפריט. שום דבר לא נכתב כשמשהו נכשל:
    `ValueError` (דילמה שאין, הכרעה שכבר בטיוטה, אין סעיף, אין טיוטה), `patches.PatchFailed` (התיקון לא נקלט),
    `draft.Busy` / `draft.Conflict`. `build=False`: ה-PDF של הטיוטה לא נבנה עכשיו (`patches.apply_to_draft`)."""
    a_dir = Path(a_dir)
    text = _text(text, "נוסח ההכרעה")
    if scope not in SCOPES:
        raise ValueError("ההיקף לא מוכר: " + ", ".join(SCOPES))
    item = next((i for i in read(a_dir) if i.get("id") == id), None)
    if item is None:
        raise ValueError(f"אין דילמה {id}")
    before = item.get("decision") or {}
    if before.get("scope") in ("section", "assignment") and (item.get("patch") or item.get("source") == "calibration"):
        raise ValueError(IN_DRAFT)
    only = _calibration_record_only(item, text)       # Ruling T15-decline: decided before any scope check, nothing but the record
    if scope == "section" and not item.get("section") and not only:
        raise ValueError(NO_SECTION)
    if scope != "course" and draft.read_state(a_dir) is None:
        raise ValueError(edit.NO_DRAFT)
    if before:
        _reopen(a_dir, id, by)
    decision = {"text": text, "scope": scope, "by": by, "at": datetime.now().isoformat(timespec="seconds")}
    if only:
        return _record(a_dir, id, decision, only, None)
    if scope == "section" and draft.read_rubric(a_dir) is not None:
        sec, options = item["section"], item.get("options") or []
        own = item.get("patch") if item.get("patch") and options and text == options[0] else None
        patch = dict(own) if own else {"q": sec["q"], "letter": sec["letter"], "action": "note", "note": rule_text(item, text)}
        applied = f"{'תיקון' if own else 'הערה'} בסעיף {patch['letter']} של {patch['q']}"
        done: list[dict] = []
        # the record is written inside the patch's own short write: a patched draft never has its dilemma still open
        patches.apply_to_draft(a_dir, [patch], by=by, line=f"- דילמה {id}: {applied} ({by}, {decision['at'][:10]})", build=build,
                               then=lambda: done.append(_record_locked(a_dir, id, decision, applied, None)))
        return done[0]
    if scope == "course":
        return _record(a_dir, id, decision, "נשמר כהצעה לכל הקורס: מנהל הקורס מחליט אם זה כלל", None)
    return _record(a_dir, id, decision, "שורה בהערות לבדיקה של הטיוטה", _grader_line(a_dir, item, rule_text(item, text), scope))
