"""What the team writes about one assignment on the rubric screen (POST /api/new/rubric/guidance; grading/guidance.py says who reads it).

{text, level, at}: free text (up to guidance.MAX_TEXT), the flexibility in points ("" = as the course), and the `at` the screen had read,
so what someone else saved meanwhile is told and not replaced. It is written into the assignment's details, which every reader has: a
grading run, the sample works, the roles that build the rubric. The assignment's grading skill freezes them, so when one is published and the
rubric is approved it is built again right after the save, as a job the screen follows (`skill`: "building"; "later" when something runs on
the assignment now; "" when there is no skill yet: the approval builds it).

Refused (409, nothing written): while the assignment is being graded, on any computer, so that all its works are graded by the same words;
and when someone saved after the screen read. 400: a text too long, a level that is not one."""
from __future__ import annotations

import json
from datetime import datetime
from http import HTTPStatus
from pathlib import Path

from grading import guidance
from moodle import atomic, paths, schema

from . import new_rubric_jobs, new_rubric_skill
from .new_requests import CONFLICT, OK, err, me

RUNNING = "{why}. שומרים הנחיות אחרי שהיא נגמרת, כדי שכל העבודות ייבדקו לפי אותן מילים."
TAKEN = "{by} שמר/ה הנחיות למטלה בינתיים. מה שכתבת עוד כאן: עברו על מה שנשמר ושמרו שוב."


def view(a_dir: Path) -> dict:
    """{"text", "level", "by", "at", "max"}: what the screen shows. Unreadable details show as nothing written (the save says why)."""
    try:
        details = json.loads((Path(a_dir) / paths.INFO).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        details = None
    return {**guidance.of(details), "max": guidance.MAX_TEXT}


def _checked(body: dict) -> tuple[str, str]:
    text, level = body.get("text"), body.get("level")
    if not isinstance(text, str) or len(text) > guidance.MAX_TEXT:
        raise ValueError(f"ההנחיות הן טקסט של עד {guidance.MAX_TEXT} תווים")
    if level not in guidance.LEVELS:
        raise ValueError("הגמישות בניקוד לא תקינה")
    return text.strip(), level


def save(a_dir: Path, body: dict) -> tuple[dict, HTTPStatus]:
    text, level = _checked(body)
    a_dir, info = Path(a_dir), Path(a_dir) / paths.INFO
    why = new_rubric_skill.grading_runs(a_dir)
    if why:
        return err(RUNNING.format(why=why), CONFLICT)
    with atomic.process_lock(str(info.resolve())):         # the lock of the details screen and of a delivery
        raw = info.read_bytes()
        try:
            details = json.loads(raw.decode("utf-8-sig"))
        except ValueError:
            details = None
        if not isinstance(details, dict):
            return err(f"את {paths.INFO} של המטלה אי אפשר לקרוא עכשיו, ולכן לא נשמר כלום", CONFLICT)
        now = guidance.of(details)
        if (now["text"], now["level"]) == (text, level):
            return {"guidance": view(a_dir), "skill": ""}, OK
        if now["at"] != body.get("at"):
            return err(TAKEN.format(by=now["by"] or "מישהו"), CONFLICT, guidance={**now, "max": guidance.MAX_TEXT})
        details[guidance.KEY] = {"text": text, "level": level, "by": me(), "at": datetime.now().isoformat(timespec="seconds")}
        schema.require(schema.check_details(details))
        atomic.write_json_atomic(info, details, bom=raw.startswith(b"\xef\xbb\xbf"), indent=2 if b"\n" in raw.strip() else None)
    return {"guidance": view(a_dir), "skill": _skill(a_dir)}, OK


def _skill(a_dir: Path) -> str:
    """Builds the assignment's published skill again, so it has the new words: "building", "later" (something runs now) or "" (none)."""
    state = new_rubric_skill.skill_state(a_dir)
    if not (state["published"] and state["canPublish"]):
        return ""
    try:
        _, status = new_rubric_jobs.rebuild_skill(a_dir, {})
    except Exception:       # noqa: BLE001 - the words are saved; the screen shows the skill as behind, with "לבנות שוב"
        return "later"
    return "building" if status < 300 else "later"
