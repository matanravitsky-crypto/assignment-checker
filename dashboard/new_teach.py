"""POST /api/new/rubric/note-why: a person explains why a note of the system is not good, and the system learns from it.

The explanation (rubric/taught.py) is saved at once and is already a proposal for a rule of the course: a course manager
accepts it in the course settings, and every grading after that reads it (grading/course_rules.py). Next, in the
background, this computer's Claude words it as a general rule (new_teach.md), so that what was said about one work holds
for all of them. The wording only replaces the text the manager is offered: with no Claude, or when it fails, the text
stays the explanation itself, and nothing is lost.

Claude gets only the prompt, the question's label, the note and the explanation, after the scrub: never a work, its number
or a name. It runs through report.ask_claude, locked down like new_understand.py.
"""
from __future__ import annotations

import subprocess
import threading
from pathlib import Path

import report
from moodle import claude_code, course_settings
from rubric import taught

PROMPT_FILE = Path(__file__).with_name("new_teach.md")
MODEL = "claude-sonnet-5-5"
TIMEOUT_S = 180
BUDGET_USD = 0.5
SCHEMA = {"type": "object", "properties": {"rule": {"type": "string", "maxLength": course_settings.MAX_LEARNED_TEXT}},
          "required": ["rule"], "additionalProperties": False}


def prompt(item: dict) -> str:
    """What Claude gets on stdin: the instructions, and the one explanation."""
    where = " · ".join(x for x in (str(item.get("from") or ""), str(item.get("q") or "")) if x)
    note = "ההערה שאדם הוסיף, כי המערכת פספסה" if item.get("missed") else "ההערה שהמערכת כתבה"
    return (PROMPT_FILE.read_text(encoding="utf-8").strip()
            + f"\n\n<<<\nמטלה וסעיף: {where}\n{note}: {item.get('note') or '(בלי טקסט)'}\nההסבר של הבודק: {item['why']}\n>>>\n")


def ask(text: str, run=None) -> dict:
    return report.ask_claude(text, run=run or subprocess.run, schema=SCHEMA, model=MODEL, budget_usd=BUDGET_USD,
                             timeout_s=TIMEOUT_S, prefix="teach-")


def word(course_dir: Path, who: str, item: dict) -> bool:
    """The explanation as a general rule, saved next to it. False when it stays as the person wrote it."""
    try:
        answer = ask(prompt(item))
        rule = answer.get("rule") if isinstance(answer, dict) else None
        return isinstance(rule, str) and taught.set_rule(course_dir, who, item["id"], rule)
    except (RuntimeError, ValueError, OSError):      # no Claude, no answer, or the file is not readable now: the explanation stands
        return False


def teach(a_dir: Path, who: str, why: str, **about) -> dict:
    """Saves the explanation and starts its wording. The answer does not wait for Claude."""
    item = taught.add(a_dir, who, why, **about)
    if not item.get("rule") and claude_code.find_claude():
        threading.Thread(target=word, args=(Path(a_dir).parent, who, item), daemon=True).start()
    return item
