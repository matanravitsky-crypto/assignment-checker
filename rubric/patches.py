"""תיקונים בטיוטה של המחוון: `apply_patches.py` של הסקיל על עותק זמני, כתיבה חזרה רק בהצלחה, ובנייה מחדש (item 16).

תיקון הוא `{"q", "letter", "action": "add" | "reword" | "note", ...}` בדיוק כמו שהסקריפט של הסקיל מכיר, ועוד אחד של האתר:
`points` (`desc` = הניסוח המדויק של שורת הורדה קיימת, `regular`, `strict`), שמשנה כמה השורה הזו מורידה (`_repoint`, לפני הסקריפט; המאמת
של הסקיל רץ גם עליו). ניקוד של סעיף או של שאלה אף פעם לא משתנה בתיקון. `apply_to_draft` לוקחת את `rubric.json` של הטיוטה תחת `draft.writing`, מריצה עליו את הסקריפט בתיקייה זמנית
מחוץ ל-OneDrive, וכותבת את התוצאה חזרה רק כשכל התיקונים נקלטו והמאמת עבר: תיקון שלא מתאים (שורה שאין כזו, סעיף שאין)
לא משנה כלום. אחרי כתיבה מוצלחת ה-`rendered_from` נמחק באותה כתיבה, ו-`edit._render` (אותו זרם בנייה של עורך הטבלה: בונה מחוץ
לנעילה וכותב את התוצאה רק אם `rubric.json` עדיין זה שנבנה) בונה את ה-PDF מחדש, כך ש-`rendered_from` אף פעם לא נשאר מצביע על
טבלה ישנה.
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Callable

from moodle import atomic, paths

from . import draft, edit, skill

ACTIONS = {"add": ("desc", "type", "regular", "strict"), "reword": ("old_desc", "desc"), "note": ("note",),
           "points": ("desc", "regular", "strict")}
WHOLE = "הורדה במכוון היא מספר שלם של נקודות"
SCRIPT = "apply_patches"                      # scripts/apply_patches.py של הסקיל


class PatchFailed(Exception):
    """התיקון לא נקלט: הטקסט הוא מה שהסקריפט של הסקיל אמר (בעברית). שום דבר בטיוטה לא השתנה."""


def _checked(items: list[dict]) -> list[dict]:
    """כל תיקון הוא אובייקט עם q, letter ו-action מוכר ושדות הפעולה שלו, אחרת PatchFailed (בלי להריץ כלום)."""
    if not isinstance(items, list) or not items:
        raise PatchFailed("אין תיקונים להחיל")
    for p in items:
        if not isinstance(p, dict):
            raise PatchFailed("תיקון לא תקין: צריך אובייקט")
        need = ("q", "letter", "action") + ACTIONS.get(p.get("action"), ("action",))
        missing = [k for k in need if not str(p.get(k, "")).strip()]
        if p.get("action") not in ACTIONS:
            raise PatchFailed(f"תיקון לא תקין: action לא מוכר {p.get('action')!r} ({', '.join(ACTIONS)})")
        if missing:
            raise PatchFailed(f"תיקון לא תקין: חסר {', '.join(missing)}")
    return [{**p, "note": _sentence(p["note"])} if p["action"] == "note" else p for p in items]


def _sentence(text: str) -> str:
    """הערה מסתיימת בסימן פיסוק: הסקריפט מוסיף אותה אחרי ההערה שכבר בסעיף, ושתי הכרעות ברצף נקראות כמשפט אחד."""
    text = str(text).strip()
    return text if text[-1] in ".!?:;" else text + "."


def _sections(r: dict, p: dict) -> list[dict]:
    """הסעיפים של `r` שהתיקון `p` מדבר עליהם (אחד, או אף אחד: אז הסקריפט אומר מה חסר)."""
    q, letter = (str(p.get(k, "")).strip() for k in ("q", "letter"))
    return [s for question in r.get("questions") or [] if str(question.get("n", "")).strip() == q
            for s in question.get("sections") or [] if str(s.get("letter", "")).strip() == letter]


def row(r: dict, p: dict) -> dict:
    """שורת ההורדה של המחוון `r` שהתיקון `p` (action "points") מדבר עליה: אותה שאלה, אותו סעיף ואותו ניסוח בדיוק. `PatchFailed` כשאין."""
    q, letter, desc = (str(p.get(k, "")).strip() for k in ("q", "letter", "desc"))
    for s in _sections(r, p):
        for e in s.get("errors") or []:
            if str(e.get("desc", "")).strip() == desc:
                return e
    raise PatchFailed(f"{q} {letter}: לא נמצאה שורת הורדה עם הניסוח המדויק '{desc[:50]}'")


def _repoint(r: dict, p: dict) -> str:
    e = row(r, p)
    was, e["regular"], e["strict"] = e.get("regular"), str(p["regular"]).strip(), str(p["strict"]).strip()
    return f"± {p['q']} {p['letter']}: {e['desc'][:50]}: {was} → {e['regular']} (מחמיר {e['strict']})"


def _run(rubric_bytes: bytes, items: list[dict]) -> tuple[dict, list[str]]:
    """מריץ את הסקריפט על עותק זמני של `rubric.json`: (המחוון אחרי התיקונים, שורות הסקריפט). `PatchFailed` כשהוא נכשל."""
    scratch = Path(tempfile.mkdtemp(prefix="rubric-patch-"))
    try:
        src, patches = scratch / paths.RUBRIC_JSON, scratch / "patches.json"
        src.write_bytes(rubric_bytes)
        lines = []
        if any(p["action"] in ("points", "note") for p in items):
            r = json.loads(rubric_bytes.decode("utf-8-sig"))
            lines = [_repoint(r, p) for p in items if p["action"] == "points"]
            for s in [s for p in items if p["action"] == "note" for s in _sections(r, p)]:
                if str(s.get("note") or "").strip():
                    s["note"] = _sentence(s["note"])          # the new note comes right after this one
            src.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        patches.write_text(json.dumps([p for p in items if p["action"] != "points"], ensure_ascii=False), encoding="utf-8")
        done = skill.run_script(SCRIPT, str(src), str(patches), timeout=120)
        out = [l for l in done.stdout.splitlines() if l.strip()]
        if done.returncode:
            text = done.stderr.strip() or "\n".join(out)
            if "הבדיקה" in text and out:                        # the validator's own lines (stdout) say what is wrong
                text += "\n" + "\n".join(l for l in out if l[:2] not in ("+ ", "= ", "~ ", "* "))
            raise PatchFailed(text.strip() or "התיקונים לא נקלטו")
        return json.loads(src.read_text(encoding="utf-8-sig")), lines + [l for l in out if l[:2] in ("+ ", "= ", "~ ", "* ")]     # the script's own lines, not the validator's "OK"
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def refused(r: dict, items: list[dict]) -> dict[int, str]:
    """{מספר התיקון ב-`items`: למה, במילים} של תיקונים שלא ייקלטו במחוון `r`: ה-`apply` של הסקריפט והמאמת של הסקיל, בתהליך הזה
    ועל עותק (שום דבר לא נכתב). כל תיקון לבד, כי אדם יכול לסמן רק חלק; תקלה שהייתה בטבלה עוד לפני התיקון לא נזקפת לו."""
    if not items:
        return {}
    apply, problems = skill.load(SCRIPT).apply, skill.load("validate_rubric").problems
    before, out = set(problems(r)), {}
    for i, p in enumerate(items):
        t = json.loads(json.dumps(r))
        try:
            if p["action"] == "points":
                _repoint(t, p)
            else:
                apply(t, [p])
            why = next((x for x in problems(t) if x not in before), "")
        except PatchFailed as e:
            why = str(e)
        except SystemExit as e:                                  # the script says what is missing this way
            why = str(e.code)
        if why:
            half = any(re.search(r"\d[.,]\d", str(p.get(k, ""))) for k in ("regular", "strict"))
            out[i] = WHOLE if half else why
    return out


def _log(a_dir: Path, line: str) -> None:
    log = draft.draft_dir(a_dir) / paths.RUBRIC_LOG
    text = log.read_text(encoding="utf-8-sig") if log.is_file() else ""
    atomic.write_atomic(log, text.rstrip("\n") + ("\n" if text.strip() else "") + line + "\n")


def drop_note(a_dir: Path, q: str, letter: str, note: str, *, by: str) -> bool:
    """Takes a sentence that a `note` patch wrote out of the section's note (a person answered otherwise than the default). False when it
    is not there any more: the table was edited since, and it stays as the person left it."""
    a_dir, note, dropped = Path(a_dir), _sentence(note), False
    with draft.writing(a_dir):
        r = draft.read_rubric(a_dir) or {}
        for s in _sections(r, {"q": q, "letter": letter}):
            before = str(s.get("note") or "")
            if note in before:
                s["note"], dropped = re.sub(r"  +", " ", before.replace(note, "", 1)).strip(), True
        if dropped:
            draft.save_rubric(a_dir, r)
            draft.write_state(a_dir, rendered_from=None, edited_by=by, edited_at=datetime.now().isoformat(timespec="seconds"))
    return dropped


def apply_to_draft(a_dir: Path, items: list[dict], *, by: str, line: str = "", then: Callable[[], None] | None = None,
                   check: Callable[[], None] | None = None, build: bool = True) -> list[str]:
    """מחילה את התיקונים על `rubric.json` של הטיוטה, בונה את ה-PDF מחדש ורושמת שורה ביומן השינויים של הטיוטה (`line`, או
    שורה כללית). מחזירה את שורות הסקריפט (ושורה אחרונה כשהבנייה נכשלה: התיקון נשאר, וה-State אומר שה-PDF לא ממנו).
    `PatchFailed` כשתיקון לא נקלט, `ValueError` כשאין טיוטה או אין בה `rubric.json`, `draft.Busy` / `draft.Conflict`
    כשמישהו אחר מחזיק את הטיוטה: בכל אלה שום דבר לא נכתב. `then` (אופציונלי) רצה בתוך אותה כתיבה, מיד אחרי שהטבלה נשמרה
    (גם כשאין מה לשמור): כך רישום שתלוי בתיקון נכתב באותה כתיבה קצרה, ורק הבנייה נשארת מחוץ לנעילה. `check` (אופציונלי) רצה
    בתוך אותה כתיבה לפני שמשהו נקרא או נכתב: מה שנבדק בה לא משתנה עד ש-`then` רושם (שתי קבלות של אותו תיקון, משתי לשוניות:
    השנייה נדחית שם, `rounds.accept`); חריגה שלה עוצרת לפני כל כתיבה. `build=False`: ה-PDF לא נבנה עכשיו (כמה הכרעות ברצף),
    וה-State אומר שהוא לא מהטבלה; `edit.render_if_stale` בונה אותו פעם אחת אחר כך."""
    a_dir = Path(a_dir)
    items = _checked(items)
    with draft.writing(a_dir):
        if draft.read_state(a_dir) is None:
            raise ValueError(edit.NO_DRAFT)
        if check is not None:
            check()
        file = draft.draft_dir(a_dir) / paths.RUBRIC_JSON
        if not file.is_file():
            raise ValueError("בטיוטה אין rubric.json לתקן")
        before = file.read_bytes()
        after, lines = _run(before, items)
        if after == json.loads(before.decode("utf-8-sig")):
            if then is not None:
                then()
            return lines                                         # every row was there already: nothing to write or build
        sha = draft.save_rubric(a_dir, after)
        draft.write_state(a_dir, rendered_from=None, edited_by=by,   # in the same lock: a half-patched draft is never "rendered"
                          edited_at=datetime.now().isoformat(timespec="seconds"))
        _log(a_dir, line or f"- דילמות: {len(items)} תיקונים בטיוטה ({by}, {datetime.now():%Y-%m-%d})")
        if then is not None:
            then()
    if not build:
        return lines
    built = edit._render(a_dir, after, sha, by)
    if not built["rendered"]:
        lines.append(f"ה-PDF לא נבנה: {built['error']}")
    return lines
