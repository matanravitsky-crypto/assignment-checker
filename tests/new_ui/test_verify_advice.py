"""NM.verifyAdvice (website/new/model/upload.js) reads "הציגה רק N מתוך M" out of the text of moodle_verify.summary, so the
server's wording and the advice are pinned together here: the real summary of a partial report goes through Node."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from moodle import moodle_verify

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="needs Node.js")

ROOT = Path(__file__).resolve().parents[2]

_JS = """
import * as NM from "./website/new/model/index.js";
const message = process.argv[1];
process.stdout.write(JSON.stringify({ advice: NM.verifyAdvice({ phase: "verify", message }) }));
"""


def _report(moodle_rows: int, worksheet_rows: int, not_seen: list[str]) -> dict:
    files = {k: [] for k in ("ok", "missing", "different", "not_in_moodle", "not_seen", "unread")}
    files["not_seen"] = not_seen
    grades = {k: [] for k in ("ok", "different", "empty", "not_in_moodle")}
    return {"files": files, "grades": grades, "submissions": None, "wrong_student": [], "sent_files": len(not_seen),
            "sent_grades": 0, "moodle_rows": moodle_rows, "rows_not_tied": 0, "worksheet_rows": worksheet_rows,
            "table_view": "דורשים ציון"}


def _advice(message: str) -> str:
    import json
    r = subprocess.run([NODE, "--input-type=module", "-e", _JS, message], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", timeout=60, check=False)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["advice"]


def test_the_real_summary_of_a_partial_table_gives_the_advice_with_8_and_1000():
    message = moodle_verify.summary(_report(8, 1000, ["0001", "0002"]))
    assert "הציגה רק 8 מתוך 1000" in message  # the server's side of the pin
    advice = _advice(message)
    assert "8 מתוך 1000" in advice and "הסינון" in advice and "שוב" in advice


def test_a_full_table_gives_no_advice():
    message = moodle_verify.summary(_report(1000, 1000, []))
    assert _advice(message) == ""
