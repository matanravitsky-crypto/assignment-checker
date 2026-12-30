"""A fake `grading.claude_jobs.run_role` for the rubric part's tests: it never runs Claude Code. It answers by role and
schema, and records every call (the role, model, effort, tools, the names of its inputs, the prompt).

The role is found the way a reader of the prompt would: the chair by the MERGE schema, the new grader by NEW_GRADER, every
other role by its block of `references/roles.md` in the prompt; a grader's number (`grader-2`) by the group of the sample
whose pages it was given (`build.groups` on the sample's manifest next to the pages).
"""
from __future__ import annotations

import copy
import json
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from rubric import build, schemas, skill

TEXT_ROLES = ("solutions", "solver", "student", "lecturer", "ta", "grader")


@dataclass
class Call:
    role: str
    model: str
    effort: str | None
    tools: str
    input_names: list[str]
    prompt: str
    inputs: list[Path] = field(repr=False, default_factory=list)


def _blocks() -> dict[str, str]:
    r = skill.roles()
    r["solutions"] = r["solutions"].replace(skill.SOLUTIONS_WRITE, skill.SOLUTIONS_RETURN, 1)
    return {name: r[name] for name in TEXT_ROLES}


def _grader_number(inputs: list[Path]) -> int | None:
    """The k of `grader-k`: the group of the sample whose pages are among the inputs."""
    pages = [p for p in inputs if p.suffix == ".jpg" and p.parent.name == "pages"]
    if not pages:
        return None
    manifest = json.loads((pages[0].parent.parent / "manifest.json").read_text(encoding="utf-8"))
    numbers = {p.name.split("_")[0] for p in pages}
    for k, group in enumerate(build.groups(manifest), 1):
        if numbers <= set(group):
            return k
    return None


def role_of(prompt: str, schema: dict, inputs: list[Path], blocks: dict[str, str]) -> str:
    if schema == schemas.MERGE:
        return "merge"
    if schema == schemas.NEW_GRADER:
        return "new-grader"
    if schema == schemas.CALIBRATION:
        return "calibration"
    if schema == schemas.ROUND:
        return "round"
    if schema == schemas.QUESTIONS:
        return "questions"
    if schema == schemas.IMPORT:
        return "import"
    for name, block in blocks.items():
        if block in prompt:
            if name == "grader":
                k = _grader_number(inputs)
                return f"grader-{k}" if k else "grader-?"
            return name
    return "?"


class FakeRoles:
    """`fake(prompt, inputs, schema, model=..., effort=..., tools=...)` like `run_role`.

    - `texts[role]`: the `text` a role answers (default: a short report that names a submission by number)
    - `merges`: the chair's rubrics, one per merge, in order; then `rubric` (the made-up valid one) every time
    - `findings`, `methods`, `questions`: the chair's other fields (no open questions by default); `guesses`, `fixes`: the new grader's (guesses default to two on
      section א of the rubric's first question, from the first work it was given)
    - `imported`: the transcription of an imported rubric (a dict of schemas.IMPORT); by default a points table of the
      rubric's own questions and nothing unsure
    - `round`: the remark round's answer (a dict of schemas.ROUND); by default two `add` patches, one in section א of each of
      the rubric's first two questions, and no questions
    - `calibration`: the calibration round's answer (a dict of schemas.CALIBRATION); by default one `add` patch in section א of
      the rubric's first question and no questions
    - `more`: the answer of "עוד 10 שאלות" (questions of schemas.QUESTIONS); by default none
    - `fail[role] = exc`: that role raises it (every time, until removed)
    - `hook(call)`: runs at every call, before the answer (a test stops the job there, say)
    - `calls`: every `Call`, in the order they came
    """

    def __init__(self, rubric: dict):
        self.rubric = rubric
        self.merges: list[dict] = []
        self.texts: dict[str, str] = {}
        self.findings = "# ממצאים\n- קבוצות 11 א: מחסיר איבר משותף, 3 מתוך 5\n"
        self.methods = "# דרכי פתרון\n- קבוצות 11 א: לפי ההגדרה\n"
        self.questions: list = []
        self.guesses: list[dict] | None = None
        self.fixes: list | None = None
        self.round: dict | None = None
        self.imported: dict | None = None
        self.calibration: dict | None = None
        self.more: list = []
        self.fail: dict[str, Exception] = {}
        self.hook: Callable[[Call], None] | None = None
        self.calls: list[Call] = []
        self._blocks = _blocks()
        self._lock = threading.Lock()

    def roles(self) -> list[str]:
        return [c.role for c in self.calls]

    def __call__(self, prompt: str, inputs: list, schema: dict, *, model: str, effort: str | None = None,
                 tools: str = "Read", **kwargs) -> dict:
        inputs = [Path(p) for p in inputs]
        call = Call(role_of(prompt, schema, inputs, self._blocks), model, effort, tools, [p.name for p in inputs],
                    prompt, inputs)
        with self._lock:
            self.calls.append(call)
        if self.hook is not None:
            self.hook(call)
        if call.role in self.fail:
            raise self.fail[call.role]
        if schema == schemas.MERGE:
            with self._lock:
                r = self.merges.pop(0) if self.merges else self.rubric
            return {"rubric": copy.deepcopy(r), "findings": self.findings, "methods": self.methods,
                    "questions": copy.deepcopy(self.questions)}
        if schema == schemas.QUESTIONS:
            return {"questions": copy.deepcopy(self.more)}
        if schema == schemas.IMPORT:
            if self.imported is not None:
                return copy.deepcopy(self.imported)
            qs = self.rubric["questions"]
            rows = "\n".join(f"| {q['n']} | {q['points']} |" for q in qs)
            return {"markdown": f"# מחוון מיובא\n\n| שאלה | נק' |\n|---|---|\n{rows}\n",
                    "points": [{"label": q["n"], "points": q["points"]} for q in qs], "unsure": [],
                    "total": sum(q["points"] for q in qs)}
        if schema == schemas.CALIBRATION:
            if self.calibration is not None:
                return copy.deepcopy(self.calibration)
            q = self.rubric["questions"][0]["n"]
            return {"voices": "פותר: מסכים. סטודנט: ברור. מרצה: בסדר. מתרגל: שורה חדשה. בודק: נתמך בדוחות.",
                    "patches": [{"q": q, "letter": "א", "action": "add", "desc": "חיתוך ריק בלי נימוק", "type": "נימוק חסר",
                                 "regular": "2", "strict": "3"}], "questions": []}
        if schema == schemas.ROUND:
            if self.round is not None:
                return copy.deepcopy(self.round)
            qs = self.rubric["questions"]
            return {"voices": "פותר: מסכים. סטודנט: ברור. מרצה: בסדר. מתרגל: להוסיף שורה. בודק: נתמך בדוח.",
                    "patches": [{"q": qs[i]["n"], "letter": "א", "action": "add", "desc": f"שורה חדשה {i}", "type": "סימון",
                                 "regular": "2", "strict": "3"} for i in range(min(2, len(qs)))], "questions": []}
        if schema == schemas.NEW_GRADER:
            first = next((p.name.split("_")[0] for p in inputs if p.suffix == ".jpg"), "0001")
            q = self.rubric["questions"][0]["n"]
            guesses = self.guesses if self.guesses is not None else [
                {"number": first, "q": q, "letter": "א", "text": "תשובה נכונה בלי נימוק: לא ברור כמה מורידים",
                 "options": ["תשובה נכונה בלי נימוק: מורידים 2", "תשובה נכונה בלי נימוק: הערה בלבד"]},
                {"number": first, "q": q, "letter": "א", "text": "סימון של חיתוך במקום איחוד: טעות סימון או הבנה?",
                 "options": ["חיתוך במקום איחוד: מורידים 1 (סימון)", "חיתוך במקום איחוד: מורידים 3 (הבנה)", ""]}]
            fixes = self.fixes if self.fixes is not None else [
                {"q": self.rubric["questions"][-1]["n"], "letter": "א", "text": "להוסיף שורת טעות: חיתוך ריק בלי נימוק",
                 "options": ["חיתוך ריק בלי נימוק: מורידים 2 (נימוק חסר)", "חיתוך ריק בלי נימוק: הערה בלבד"]}]
            return {"guesses": copy.deepcopy(guesses), "fixes": copy.deepcopy(fixes)}
        return {"text": self.texts.get(call.role, f"# {call.role}\n- טעות נפוצה בסעיף א (0002)\n")}
