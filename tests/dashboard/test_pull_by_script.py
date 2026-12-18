"""The site's pull with the script a person pastes into Moodle's console: the server gives the script, waits for the
list of parts in Downloads and takes it. Claude opens nothing (actions.pull by_script, pull_script)."""
import threading
import time

import pytest

from dashboard import actions
from moodle import ingest

from tests.dashboard.helpers import COURSE, HW, MID, call

HDR = {"X-Assignment-Checker": "1"}


@pytest.fixture(autouse=True)
def no_claude(monkeypatch):
    monkeypatch.setattr(actions, "_make_downloader", lambda: pytest.fail("a pull by script started Claude"))
    monkeypatch.setattr(actions, "require_moodle", lambda *a, **k: pytest.fail("a pull by script checked Chrome"))


def test_the_site_gets_the_script_and_the_page(root, server):
    st, rep = call(server, "POST", "/api/pull", {"course": COURSE, "assignment": HW, "script": True, "limit": 25}, HDR)
    assert st == 200, rep
    assert rep["id"] == MID and rep["url"].endswith(f"view.php?id={MID}&action=grading")
    assert f'const ID = "{MID}";' in rep["script"] and 'Number("25")' in rep["script"]
    assert call(server, "GET", "/api/pull")[1]["running"] is False  # asking for the script starts nothing


def test_an_empty_slot_gets_the_script_of_the_id_it_was_given(root, server):
    body = {"course": "Discrete Mathematics", "assignment": "Assignment 0", "script": True, "moodleId": "3453769"}
    st, rep = call(server, "POST", "/api/pull", body, HDR)
    assert st == 200 and rep["id"] == "3453769" and rep["since"] == 0
    assert not (root / "Discrete Mathematics" / "Assignment 0").exists()  # the folder comes with the pull itself


def test_the_pull_waits_for_the_list_and_takes_it(root, monkeypatch):
    downloads, seen, phases = ingest.downloads_dir(), [], []
    (downloads / f"x-{MID}.json").write_text("{}", encoding="utf-8")  # an old list, from before this pull: not taken
    old = time.time() - 600
    import os
    os.utime(downloads / f"x-{MID}.json", (old, old))

    def person():  # pastes the script: two parts land, then the list
        time.sleep(0.1)
        phases.append(actions.pull_status()["phase"])
        (downloads / f"y-{MID} part 001 of 002.zip").write_bytes(b"1")
        time.sleep(0.1)
        phases.append(actions.pull_status()["phase"])
        (downloads / f"y-{MID} part 002 of 002.zip").write_bytes(b"2")
        (downloads / f"y-{MID}.json").write_text('{"parts": 2, "files": []}', encoding="utf-8")

    def fake_ingest(assignment_id, zip_path=None, *a, **k):
        seen.append(zip_path)
        return []

    monkeypatch.setattr("moodle.ingest.ingest", fake_ingest)
    threading.Thread(target=person, daemon=True).start()
    actions.pull(root, COURSE, HW, by_script=True)
    assert [p.name for p in seen] == [f"y-{MID}.json"]
    assert phases == ["paste", "parts"]


def test_cancel_ends_the_wait_and_takes_nothing(root, server, monkeypatch):
    monkeypatch.setattr("moodle.ingest.ingest", lambda *a, **k: pytest.fail("a cancelled pull took something"))
    threading.Timer(0.2, lambda: call(server, "POST", "/api/pull", {"cancel": True}, HDR)).start()
    st, rep = call(server, "POST", "/api/pull", {"course": COURSE, "assignment": HW, "byScript": True}, HDR)
    assert st == 422 and "בוטלה" in rep["error"]
    assert not list((root / COURSE / HW).glob("Pull in progress*"))  # the lock is gone


def test_nobody_pasted(root, monkeypatch):
    monkeypatch.setattr(actions, "SCRIPT_PASTE_WAIT_S", 0.05)
    with pytest.raises(actions.UserError, match="שום חלק לא הגיע"):
        actions.pull(root, COURSE, HW, by_script=True)
