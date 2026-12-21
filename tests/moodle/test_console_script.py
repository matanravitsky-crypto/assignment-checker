"""The pull script a person pastes into the browser console (moodle/console_script.py)."""

import csv
import json
import shutil
import subprocess
from datetime import datetime

import pytest

from moodle import console_script, ingest, paths

NODE = shutil.which("node")

# A page that is not Moodle: the script must stop at once, in Hebrew, and download nothing
FAKE_PAGE = """
const said = [];
const box = { style: {}, set textContent(t) { said.push(t); } };
globalThis.window = globalThis;
globalThis.location = { pathname: "/moodle/my/", search: "" };
globalThis.document = { title: "x", getElementById: () => null, createElement: () => box,
                        body: { appendChild() {} } };
globalThis.fetch = () => { throw new Error("the script asked Moodle for something"); };
const log = console.log; console.log = () => {};
%s
setTimeout(() => log(JSON.stringify(said)), 50);
"""


def assignment(tmp_path, monkeypatch, mid="3438636"):
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path / "data"))
    target = tmp_path / "data" / "Linear Algebra" / "Assignment 0"
    target.mkdir(parents=True)
    (target / paths.INFO).write_text(json.dumps({"id": mid}), encoding="utf-8")
    return target


def pulled(target, when, partial=""):
    with open(target / paths.PULL_LOG, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, ["pulled_at", "partial"])
        if f.tell() == 0:
            writer.writeheader()
        writer.writerow({"pulled_at": when, "partial": partial})
    (target / paths.KEY).write_text("number,participant_id,original_folder\n0001,11,a_11_assignsubmission_file\n",
                                    encoding="utf-8")


def test_the_script_is_for_this_assignment_and_whole():
    text = console_script.build("3438636", since=1_700_000_000_000, limit=25)
    assert 'const ID = "3438636";' in text
    assert 'Number("1700000000000")' in text and 'Number("25")' in text
    assert not [p for p in ("__ASSIGNMENT_ID__", "__SINCE__", "__LIMIT__", "__PARTS_SCRIPT__") if p in text]
    assert not [line for line in text.split("\n") if line.lstrip().startswith("//")]
    assert text.count("action: \"gradingbatchoperation\"") == 1


def test_an_id_that_is_not_a_number_is_refused():
    with pytest.raises(ValueError):
        console_script.build('1"; alert(1); "')


@pytest.mark.skipif(not NODE, reason="needs Node")
def test_it_is_javascript_and_stops_in_hebrew_on_another_page(tmp_path):
    text = console_script.build("3438636")
    script = tmp_path / "pull.js"
    script.write_text(text, encoding="utf-8")
    assert subprocess.run([NODE, "--check", str(script)], capture_output=True).returncode == 0
    page = tmp_path / "page.js"
    page.write_text(FAKE_PAGE % text, encoding="utf-8")
    out = subprocess.run([NODE, str(page)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    said = json.loads(out.stdout)
    assert said[0] == "קורא את טבלת ההגשות..."
    assert "זה לא עמוד ההגשות של המטלה הזו" in said[-1]


def test_a_first_pull_asks_for_everyone(tmp_path, monkeypatch):
    assignment(tmp_path, monkeypatch)
    assert console_script.since_ms("3438636") == 0
    assert console_script.since_ms("999") == 0  # no folder yet


def test_a_later_pull_asks_from_an_hour_before_the_last_complete_one(tmp_path, monkeypatch):
    target = assignment(tmp_path, monkeypatch)
    pulled(target, "2026-12-01T10:00:00")
    pulled(target, "2026-12-05T10:00:00", partial="25")  # cut to 25 students: not "everyone is here"
    assert ingest.pulls(target, complete_only=True) == ["2026-12-01T10:00:00"]
    expected = int((datetime(2026, 12, 1, 9, 0).timestamp()) * 1000)
    assert console_script.since_ms("3438636") == expected


def test_the_file_is_not_one_that_ingest_takes(tmp_path):
    path = console_script.save("3438636", console_script.build("3438636"), tmp_path)
    assert path.read_text(encoding="utf-8").startswith("(() => {")
    with pytest.raises(FileNotFoundError):
        ingest.find_downloads("3438636", tmp_path)


def test_the_steps_name_the_page_and_the_next_command(tmp_path):
    text = console_script.steps("3438636", 0, 0, tmp_path / "x.txt", copied=True)
    assert "view.php?id=3438636&action=grading" in text
    assert "F12" in text and "allow pasting" in text
    assert "python -m moodle ingest 3438636" in text
    assert "את כל ההגשות" in text


# ---------- the upload script (moodle/console_upload.js) ----------
HOME = "http://127.0.0.1:8765/api/upload/script"


def test_the_upload_script_is_for_this_assignment_and_this_run():
    text = console_script.build_upload("3438636", HOME, "t" * 32)
    assert 'const ID = "3438636", HOME = "%s", TOKEN = "%s";' % (HOME, "t" * 32) in text
    assert not [p for p in ("__ASSIGNMENT_ID__", "__HOME__", "__TOKEN__") if p in text]
    assert not [line for line in text.split("\n") if line.lstrip().startswith("//")]
    assert "moodle.bgu.ac.il" not in text  # it works in the page it is pasted into, and names no other site


@pytest.mark.parametrize("bad", [
    ('1"; alert(1); "', HOME, "t" * 32),
    ("3438636", "https://example.com/api/upload/script", "t" * 32),  # the ZIPs come only from this computer
    ("3438636", HOME + '";alert(1);"', "t" * 32),
    ("3438636", HOME, 'x"; alert(1); "'),
])
def test_an_upload_script_with_anything_odd_in_it_is_refused(bad):
    with pytest.raises(ValueError):
        console_script.build_upload(*bad)


@pytest.mark.skipif(not NODE, reason="needs Node")
def test_the_upload_script_is_javascript_and_stops_in_hebrew_on_another_page(tmp_path):
    text = console_script.build_upload("3438636", HOME, "t" * 32)
    script = tmp_path / "upload.js"
    script.write_text(text, encoding="utf-8")
    assert subprocess.run([NODE, "--check", str(script)], capture_output=True).returncode == 0
    page = tmp_path / "page.js"
    page.write_text(FAKE_PAGE % text, encoding="utf-8")
    out = subprocess.run([NODE, str(page)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    said = json.loads(out.stdout)
    assert len(said) == 1 and "זה לא עמוד ההגשות של המטלה הזו" in said[0] and "שום דבר לא עלה" in said[0]
