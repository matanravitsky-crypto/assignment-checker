"""הסכמות של התשובות של תפקידי הבנייה (`claude -p --json-schema`): מה כל תפקיד מחזיר במקום לכתוב קובץ.

`TEXT`: דוח של תפקיד (הקובץ שהסקיל היה כותב, כטקסט). `RUBRIC`: `rubric.json` עם כל שדה של `references/format.md`.
`IMPORT`: מחוון קיים שתומלל מילה במילה (`importing.py`): ה-Markdown שלו, הניקוד של כל שאלה, כל `[?]` והסך. `MERGE`: היו"ר מחזיר את המחוון, את הממצאים (`errors-summary.md`), את דרכי הפתרון (`Solution methods.md`) ואת השאלות שרק אדם יכול להכריע. `NEW_GRADER`: הבודק
החדש מחזיר כל ניחוש שלו (עבודה, שאלה, סעיף, מה ניחש, וההכרעות שאפשר לבחור) ואת התיקונים שהוא מציע. השדות החובה הם מה שהמאמת של הסקיל דורש
(`scripts/validate_rubric.py`); שדות הרשות של format.md (`example`, `solution`, `note`, `count`, `alt_methods`, `american`)
נשארים רשות.
"""
from __future__ import annotations

# the error types of references/format.md and scripts/validate_rubric.py (TYPES); tests/rubric/test_build.py compares them
ERROR_TYPES = ["הבנה", "חוסר", "חישוב", "סימון", "נימוק חסר"]

_STR = {"type": "string"}
_INT = {"type": "integer"}


def _object(properties: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": properties,
            "required": list(properties) if required is None else required, "additionalProperties": False}


def _list(items: dict) -> dict:
    return {"type": "array", "items": items}


TEXT = _object({"text": _STR})

_STEP = _object({"desc": _STR, "points": _INT})
_ERROR = _object({"desc": _STR, "type": {"type": "string", "enum": ERROR_TYPES}, "regular": _STR, "strict": _STR,
                  "example": _STR}, ["desc", "type", "regular", "strict"])
_ALT_METHOD = _object({"name": _STR, "steps": _list(_STEP)})
_SECTION = _object({"letter": _STR, "points": _INT, "count": _INT, "title": _STR, "answer": _STR, "solution": _STR,
                    "note": _STR, "steps": _list(_STEP), "errors": _list(_ERROR), "alt_methods": _list(_ALT_METHOD)},
                   ["letter", "points", "title", "answer", "steps", "errors"])
_QUESTION = _object({"n": _STR, "points": _INT, "sections": _list(_SECTION)})
_AMERICAN = _object({"n": _STR, "answer": _STR, "points": _INT, "reason": _STR}, ["n", "answer", "points"])
_RULE = _object({"label": _STR, "text": _STR})

RUBRIC = _object({"course": _STR, "code": _STR, "term": _STR, "date": _STR, "lecturer": _STR, "ta": _STR,
                  "max_grade": _INT, "general_rules": _list(_RULE), "questions": _list(_QUESTION),
                  "american": _list(_AMERICAN)},
                 ["course", "code", "term", "date", "lecturer", "ta", "general_rules", "questions"])

_QUESTION = {"q": _STR, "letter": _STR, "text": _STR, "options": _list(_STR)}      # a question for a person, with ready decisions

MERGE = _object({"rubric": RUBRIC, "findings": _STR, "methods": _STR, "questions": _list(_object(_QUESTION))})

NEW_GRADER = _object({"guesses": _list(_object({"number": _STR, **_QUESTION})),
                      "fixes": _list(_object(_QUESTION))})

# "עוד 10 שאלות" (rubric/questions.py)
QUESTIONS = {**_object({"questions": _list(_object(_QUESTION))}), "description": "more questions for the teaching team"}

# a patch of a remark round: the shapes of scripts/apply_patches.py (rubric/patches.py ACTIONS); the fields of one action are the
# ones it needs, so only q, letter and action are required here and `patches.apply_to_draft` checks the rest
def _patch(*actions: str) -> dict:
    return _object({"q": _STR, "letter": _STR, "action": {"type": "string", "enum": list(actions)}, "desc": _STR,
                    "type": {"type": "string", "enum": ERROR_TYPES}, "regular": _STR, "strict": _STR, "old_desc": _STR,
                    "note": _STR}, ["q", "letter", "action"])


_PATCH = _patch("add", "reword", "note")

# what a remark round returns (SKILL.md Step 6): the five voices as text, the patches a person ticks, and the questions that are
# not patches. `points` (a remark round only) changes what one existing row deducts, never the points of a section or a question:
# those change only in the table editor
ROUND = _object({"voices": _STR, "patches": _list(_patch("add", "reword", "note", "points")), "questions": _list(_STR)})

# what the calibration round returns (SKILL.md Step 7): the same three parts as a remark round (voices, the patches a person ticks,
# the questions that are not patches); its own object (the description says which round it is) so a reader of the prompt and a test
# double can tell the two apart
CALIBRATION = {**_object({"voices": _STR, "patches": _list(_PATCH), "questions": _list(_STR)}),
               "description": "the calibration round of SKILL.md Step 7"}


# an existing rubric transcribed word for word (references/brief-rubric-from-pdf.md): the whole Rubric.md, the points table as
# {label, points} in the rubric's own wording of the labels, every `[?]` it wrote, and the total the rubric states. Python writes the
# files and runs the lint (rubric/importing.py)
_NUMBER = {"type": "number"}
IMPORT = _object({"markdown": _STR, "points": _list(_object({"label": _STR, "points": _NUMBER})), "unsure": _list(_STR),
                  "total": _NUMBER})
