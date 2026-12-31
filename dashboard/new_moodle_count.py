"""POST /api/new/moodle-count: how many works Moodle has, read there by a person's own browser (moodle/moodle_count.py).

    {course, assignment, script: true, origin, moodleId?}  -> {id, url, script, token}   the script to paste (moodle/console_count.js)
    {course, assignment, count: {users, submitted, waiting}} -> {moodle}                 what the script told the page, kept

`origin` is the address of the page that asks: the script in Moodle's page answers only it. The numbers reach this server
from the site's own page, signed in as whoever may pull; nothing here opens Moodle."""
from __future__ import annotations

import re
import secrets
from http import HTTPStatus
from pathlib import Path

from moodle import console_script, moodle_count

from . import actions
from .new_requests import OK, UNPROCESSABLE, assignment_dir, err

LOCAL = re.compile(r"http://(localhost|127\.0\.0\.1)(:\d{2,5})?")


def _script(root: Path, body: dict, a_dir: Path) -> tuple[dict, HTTPStatus]:
    from .web_server import SITE_ORIGINS   # web_server imports new_api, which imports this
    origin = body.get("origin")
    if not isinstance(origin, str) or (origin not in SITE_ORIGINS and not LOCAL.fullmatch(origin)):
        return err("כתובת האתר לא מוכרת")
    given = str(body.get("moodleId") or "")
    if given and not given.isdigit():
        return err("מספר המטלה במודל לא תקין")
    a = actions.find_assignment(root, body["course"], body["assignment"])
    if not given and not a.details().get("id"):
        return err("קודם מדביקים את הקישור למטלה במודל", UNPROCESSABLE)
    source = given or actions._pull_from(a)
    token = secrets.token_urlsafe(24)
    since = 0 if given else console_script.since_ms(str(a.details()["id"]))
    text = console_script.build_count(source, [origin], token, since, moodle_count.taken(a_dir))
    return {"id": source, "url": console_script.grading_url(source), "script": text, "token": token}, OK


def post(root: Path, body: dict) -> tuple[dict, HTTPStatus]:
    a_dir = assignment_dir(root, body.get("course"), body.get("assignment"))
    if body.get("script") is True:
        return _script(root, body, a_dir)
    count = body.get("count")
    if not isinstance(count, dict):
        return err("חסרים המספרים ממודל")
    known = bool(actions.find_assignment(root, body["course"], body["assignment"]).details().get("id"))
    # an assignment that was never pulled has only the link the person typed, and it may be the wrong one: shown, not kept
    return {"moodle": moodle_count.counted(a_dir, count.get("users"), count.get("submitted"), count.get("waiting"), keep=known)}, OK
