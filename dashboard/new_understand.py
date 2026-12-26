"""POST /api/new/course-settings/understand: "Claude, מה הבנת?" on the course's free text ("במילים שלי", Task 6c).

This computer's Claude Code reads the text the person wrote (saved or not) and says, line by line, what each line is:
- "rule" (כלל לבדיקה): an instruction for the grader that has no place on the settings page; it stays in the text;
- "setting" (הגדרה): one of the page's own settings (KNOWN) with one of its values, shown as "setting → value", which the
  person may apply to the form ("להחיל") and then save as always;
- "question" (לא ברור): a question, or something unclear, with a short note saying what.

Nothing is saved by asking, and nothing is read from the course: Claude gets only the prompt (new_understand.md), the list
of KNOWN settings with their values, and the text. It runs through report.ask_claude, the report's own locked-down call
(one `claude -p` with no tools, `--tools ""`, in an empty temp folder, `--strict-mcp-config`, `--no-session-persistence`,
`--setting-sources project`), with this part's schema, a small budget, its time and Sonnet: the flags live in one place. Its answer is checked here: a setting that is not exactly a KNOWN key with one
of its values (the points or the rubric never are) comes back as a question, so the page can never set anything else.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import report
from moodle import claude_code, course_settings

PROMPT_FILE = Path(__file__).with_name("new_understand.md")
MODEL = "claude-sonnet-5-5"
TIMEOUT_S = 180
BUDGET_USD = 0.5
MAX_TEXT = course_settings.MAX_FREE_TEXT
MAX_ITEMS = 100
MAX_LINE, MAX_NOTE = 1000, 300

YES_NO = {True: "כן", False: "לא"}
# The settings Claude may name, each with the values course_settings.save takes, and the words the page shows for them
# (website/new/screens/course-settings/form.js). The Moodle mode alone, never its fixed number or table: those are typed on the page
KNOWN: dict[str, tuple[str, dict]] = {
    "level": ("רמת הבדיקה", {"lenient": "מקלה", "normal": "רגילה", "strict": "מחמירה"}),
    "ignore.calc": ("להתעלם מטעויות חישוב", YES_NO),
    "ignore.copy": ("להתעלם מטעות בהעתקת השאלה", YES_NO),
    "moodle.mode": ("מה הסטודנטים מקבלים", {"grade": "הציון של הבדיקה", "fixed": "ציון קבוע לכל הגשה שהציון שלה לא 0",
                                            "share": "לפי החלק שהוגש", "table": "טבלת המרה",
                                            "none": "רק הערות, בלי ציון"}),
}
assert set(KNOWN["level"][1]) == set(course_settings.LEVELS) and set(KNOWN["moodle.mode"][1]) == set(course_settings.MODES)

KINDS = ("rule", "setting", "question")
EMPTY = "כתבו קודם משהו במלל החופשי, ואז Claude יקרא אותו."
UNCLEAR = "לא ברור מה הכוונה בשורה הזו. כדאי לכתוב אותה במפורש."
NOT_A_SETTING = "Claude חשב שזו הגדרה, אבל אין בדף הגדרה כזו או ערך כזה. הבודק יקבל את השורה כמו שהיא."

SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "maxItems": MAX_ITEMS, "items": {"type": "object", "properties": {
        "line": {"type": "string"}, "kind": {"type": "string", "enum": list(KINDS)},
        "key": {"type": "string"}, "value": {"type": "string"}, "note": {"type": "string"}},
        "required": ["line", "kind"], "additionalProperties": False}}},
    "required": ["items"], "additionalProperties": False,
}


def too_long(text: str) -> str:
    return f"המלל החופשי ארוך מדי: {len(text)} תווים, עד {MAX_TEXT}."


def prompt(text: str) -> str:
    """What Claude gets on stdin: the instructions, the settings it may name, and the text. Nothing else."""
    known = [{"key": key, "label": label, "values": [{"value": json.dumps(v) if isinstance(v, bool) else v, "label": name}
                                                       for v, name in values.items()]}
             for key, (label, values) in KNOWN.items()]
    return (PROMPT_FILE.read_text(encoding="utf-8").strip()
            + "\n\nההגדרות שאפשר לקבוע בדף (key, value):\n" + json.dumps(known, ensure_ascii=False, indent=1)
            + "\n\nהטקסט של הצוות:\n<<<\n" + text + "\n>>>\n")


def ask(text: str, run=None) -> dict:
    """One run of Claude Code with no tools, in an empty temp folder (report.ask_claude): its structured answer.
    RuntimeError in Hebrew when it is not installed, not signed in, or did not answer."""
    return report.ask_claude(text, run=run or subprocess.run,   # looked up now: a test's (or test server's) run is used
                             schema=SCHEMA, model=MODEL, budget_usd=BUDGET_USD, timeout_s=TIMEOUT_S, prefix="understand-")


def _value(key: str, raw):
    """The value of a KNOWN key as save takes it, or None when it is not one of its values."""
    values = KNOWN[key][1]
    if values is YES_NO:
        raw = {"true": True, "false": False}.get(raw.strip().lower()) if isinstance(raw, str) else raw
        return raw if isinstance(raw, bool) else None
    return raw if isinstance(raw, str) and raw in values else None


def items(answer) -> list[dict]:
    """Claude's answer as the page gets it: [{line, kind, setting?, note?}], at most MAX_ITEMS. A line with no text, or
    an item that is not an object, is left out; anything that is not a rule, a known setting or a question is a question
    with a note. RuntimeError (claude_code.UNEXPECTED) for an answer with no list of items."""
    found = answer.get("items") if isinstance(answer, dict) else None
    if not isinstance(found, list):
        raise RuntimeError(claude_code.UNEXPECTED)
    out = []
    for it in found:
        if len(out) >= MAX_ITEMS:
            break
        if not isinstance(it, dict) or not isinstance(it.get("line"), str) or not it["line"].strip():
            continue
        line = it["line"].strip()[:MAX_LINE]
        note = it.get("note").strip()[:MAX_NOTE] if isinstance(it.get("note"), str) else ""
        kind = it.get("kind")
        if kind == "setting":
            key = it.get("key")
            value = _value(key, it.get("value")) if isinstance(key, str) and key in KNOWN else None
            if value is None:
                out.append({"line": line, "kind": "question", "note": NOT_A_SETTING})
                continue
            label, names = KNOWN[key]
            out.append({"line": line, "kind": "setting",
                        "setting": {"key": key, "value": value, "label": label, "valueLabel": names[value]},
                        **({"note": note} if note else {})})
        elif kind == "rule":
            out.append({"line": line, "kind": "rule", **({"note": note} if note else {})})
        else:
            out.append({"line": line, "kind": "question", "note": note if kind == "question" and note else UNCLEAR})
    return out


def understand(text: str, run=None) -> list[dict]:
    return items(ask(prompt(text), run))
