"""הקבצים של הסקיל rubric-builder, נקראים בזמן ריצה: ההוראות של התפקידים, פסקה מ-SKILL.md והסקריפטים.

המערכת לא מעתיקה את הנוסח של הסקיל אלא קוראת אותו מהקובץ שלו (`references/roles.md`), כך שמה שהצוות משפר בסקיל מגיע
לריצה בלי קוד חדש. `roles()` חותך את הקובץ לפי הכותרות שלו; `role_prompt` מחליף בטקסט כמה שורות שמיועדות לשיחה ("כתוב
קובץ", "הקבצים בתיקייה") בשורות של ריצה שמחזירה תשובה. כל החלפה היא עוגן: אם הנוסח המדויק לא נמצא (מישהו שינה את
הסקיל) עולה `SkillChanged` ולא ריצה על הוראות שבורות בשקט. לא כותבים שום דבר בתיקיית הסקיל.
"""
from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

from grading import claude_cli

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / ".claude" / "skills" / "rubric-builder"
FACTORY = REPO / ".claude" / "skills" / "rubric-to-grader-factory"

WRITE_LINE = "Write exactly one file with Write: <file>."
RETURN_LINE = "Do not write any file. Return the whole file as `text`."
INPUTS_LINE = "Inputs: <paths>."
INPUTS_NOW = "Inputs: the files listed in the message."
TOOLS_LINE = "Use only Read and Glob, only inside the inputs folder."
TOOLS_NOW = "Use only Read, only on the files listed."
SOLUTIONS_WRITE = "Write <work>\\inputs\\Solutions.md:"
SOLUTIONS_RETURN = "Return as `text`:"

PREFIX_HEADING = "## Prefix (all roles)"
ROLE_HEADING = re.compile(r"^## \d+\. (?P<file>[A-Za-z][\w-]*)\.md\b")
ROLE_KEYS = ("solutions", "solver", "student", "lecturer", "grader", "ta", "new-grader")


class SkillChanged(RuntimeError):
    """הסקיל rubric-builder השתנה באופן שהמערכת לא מכירה (חסר נוסח, כותרת או קובץ). ההודעה בעברית ואומרת מה חסר."""


def _swap(text: str, old: str, new: str, where: str) -> str:
    if old not in text:
        raise SkillChanged(f'הסקיל rubric-builder השתנה: ב-{where} חסר הנוסח "{old}", שהמערכת מחליפה בו')
    return text.replace(old, new, 1)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except OSError as e:
        raise SkillChanged(f"הסקיל rubric-builder השתנה: הקובץ {path} לא נקרא ({type(e).__name__})") from e


def _fenced_blocks(text: str) -> dict[str, str]:
    """כותרת "## ..." -> הבלוק הראשון בגדר ``` שאחריה."""
    out: dict[str, str] = {}
    heading, buf = None, None
    for line in text.splitlines():
        if line.startswith("```"):
            if buf is None:
                buf = []
            else:
                if heading is not None and heading not in out:
                    out[heading] = "\n".join(buf)
                buf = None
        elif buf is not None:
            buf.append(line)
        elif line.startswith("## "):
            heading = line
    return out


def roles() -> dict[str, str]:
    """{prefix, solutions, solver, student, lecturer, grader, ta, new-grader} -> הנוסח שלהם ב-references/roles.md.
    ב-prefix שורת "כתוב קובץ" כבר הוחלפה בשורת ההחזרה (RETURN_LINE)."""
    path = SKILL / "references" / "roles.md"
    found: dict[str, str] = {}
    for heading, block in _fenced_blocks(_read(path)).items():
        if heading.startswith(PREFIX_HEADING):
            found["prefix"] = block
            continue
        m = ROLE_HEADING.match(heading)
        if m:
            found[m.group("file").lower()] = block
    missing = [k for k in ("prefix", *ROLE_KEYS) if k not in found]
    if missing:
        raise SkillChanged(f"הסקיל rubric-builder השתנה: ב-references/roles.md חסרים התפקידים {', '.join(missing)}")
    found["prefix"] = _swap(found["prefix"], WRITE_LINE, RETURN_LINE, "references/roles.md (prefix)")
    return {k: found[k] for k in ("prefix", *ROLE_KEYS)}


def role_prompt(role: str, *, lines: int, points: str) -> str:
    """ההוראות המלאות של תפקיד לריצה שמחזירה טקסט: prefix + התפקיד, עם הקבצים מההודעה, <N> ו-<points per section>."""
    r = roles()
    if role not in ROLE_KEYS:
        raise ValueError(f"תפקיד לא מוכר: {role}")
    where = "references/roles.md"
    prefix = _swap(r["prefix"], INPUTS_LINE, INPUTS_NOW, f"{where} (prefix)")
    prefix = _swap(prefix, TOOLS_LINE, TOOLS_NOW, f"{where} (prefix)")
    prefix = _swap(prefix, "<N>", str(lines), f"{where} (prefix)")
    prefix = _swap(prefix, "<points per section>", str(points), f"{where} (prefix)")
    block = r[role]
    if role == "solutions":
        block = _swap(block, SOLUTIONS_WRITE, SOLUTIONS_RETURN, f"{where} (solutions)")
    return prefix + "\n\n" + block


def section(path: Path, heading: str) -> str:
    """הפסקה של הכותרת הראשונה שמתחילה ב-`heading` (למשל "## Step 6"), עד הכותרת הבאה באותה רמה או גבוהה ממנה.
    כותרות בתוך בלוק קוד לא נחשבות."""
    level = len(heading) - len(heading.lstrip("#"))
    taken: list[str] = []
    fenced = False
    inside = False
    for line in _read(Path(path)).splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and line.startswith("#"):
            this = len(line) - len(line.lstrip("#"))
            if inside and this <= level:
                break
            if not inside and line.startswith(heading):
                inside = True
        if inside:
            taken.append(line)
    if not inside:
        raise SkillChanged(f"הסקיל rubric-builder השתנה: ב-{Path(path).name} אין כותרת שמתחילה ב-{heading!r}")
    return "\n".join(taken).rstrip() + "\n"


def script(name: str) -> Path:
    """הנתיב של scripts/<name>.py בסקיל, ואם אין כזה שם, בסקריפטים של מפעל הסקילים (rubric-to-grader-factory:
    `rubric_lint`, שבודק מחוון ארוך לפני ייבוא)."""
    for folder in (SKILL, FACTORY):
        path = folder / "scripts" / f"{name}.py"
        if path.is_file():
            return path
    raise SkillChanged(f"הסקיל rubric-builder השתנה: אין scripts/{name}.py")


def load(name: str) -> ModuleType:
    """מייבא את scripts/<name>.py כמודול (בלי להריץ את ה-main שלו), למשל `load("validate_rubric").problems(r)`.
    סקריפט שמייבא סקריפט אחר מאותה תיקייה מוצא אותו."""
    path = script(name)
    spec = importlib.util.spec_from_file_location(f"rubric_skill_{name}", path)
    module = importlib.util.module_from_spec(spec)
    folder = str(path.parent)
    sys.path.insert(0, folder)
    try:
        spec.loader.exec_module(module)
    finally:
        try:
            sys.path.remove(folder)
        except ValueError:
            pass
    return module


def run_script(name: str, *args: str, env: dict | None = None, timeout: float = 600) -> subprocess.CompletedProcess:
    """מריץ את scripts/<name>.py בפייתון הזה, פלט כטקסט. מוגבל בזמן, וכשהזמן עבר נהרג עם כל מה שהפעיל
    (`grading.claude_cli.run_bounded`). קוד יציאה שונה מ-0 לא זורק: הקורא בודק את `returncode`."""
    full_env = {**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})}
    return claude_cli.run_bounded([sys.executable, str(script(name)), *args], capture_output=True, timeout=timeout,
                                  env=full_env, encoding="utf-8", errors="replace")
