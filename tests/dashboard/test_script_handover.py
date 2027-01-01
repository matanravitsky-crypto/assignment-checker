"""The hand-over between the system and the pasted script (dashboard/script_upload.py), without a server. Calculus 7,
2027-01-01: the answer that gave the script ZIP 15 was lost, and the upload then waited for a file nobody had."""
import threading
import time

import pytest

from dashboard import script_upload
from dashboard.script_upload import ScriptDriver


@pytest.fixture
def run(tmp_path):
    """Starts an upload of one ZIP in the background: (the driver, what upload_zip returned)."""
    path = tmp_path / "Graded - part 01.zip"
    path.write_bytes(b"zip")

    def start():
        driver, out = ScriptDriver(1), []
        t = threading.Thread(target=lambda: out.append(driver.upload_zip({"id": "1"}, path, 1, False, "sha")), daemon=True)
        t.start()
        while driver._want is None:
            time.sleep(0.005)
        return driver, out, t
    return start


def test_a_script_that_did_not_get_the_answer_is_given_the_file_again(run):
    driver, out, t = run()
    assert driver.next("a")["state"] == "zip"   # this answer never arrived
    job = driver.next("a")
    assert job["state"] == "zip" and job["name"] == "Graded - part 01.zip"
    assert driver.zip_path(job["name"])
    assert driver.result({"name": job["name"], "status": "imported", "numbers": [1]})
    t.join(5)
    assert out[0].status == "imported" and out[0].imported == 1


def test_a_file_the_script_came_for_is_never_given_again(run):
    driver, _, _ = run()
    name = driver.next("a")["name"]
    assert driver.zip_path(name)
    assert driver.next("a") == {"state": "wait"}


@pytest.mark.parametrize("first,second", [("a", "b"), ("", ""), ("a", "")])
def test_another_script_never_gets_the_same_file(run, first, second):
    driver, _, _ = run()
    assert driver.next(first)["state"] == "zip"
    assert driver.next(second) == {"state": "wait"}


def test_a_file_nobody_came_for_stops_as_one_that_can_go_on(run, monkeypatch):
    monkeypatch.setattr(script_upload, "GONE_S", 0.1)
    driver, out, t = run()
    driver.next("a")
    t.join(5)
    assert out[0].status == "error" and "שום דבר ממנו לא עלה" in out[0].message  # "error" offers "המשך"


def test_the_time_left_follows_the_pace_since_the_paste():
    driver = ScriptDriver(10, 2)
    assert driver.eta(2, 10) is None    # not pasted yet
    driver.index = 3
    driver.next("a")
    assert driver.eta(2, 10) is None    # nothing went up yet
    driver._pace = (time.time() - 60, 2, 0)
    assert 170 <= driver.eta(4, 10) <= 181   # 2 ZIPs in a minute, 6 left


def test_the_check_tells_how_far_it_is():
    driver, out = ScriptDriver(1), []
    t = threading.Thread(target=lambda: out.append(driver.verify()), daemon=True)
    t.start()
    while driver._want is None:
        time.sleep(0.005)
    assert driver.reading() == (None, None)
    driver.progress(10, 100)                 # nobody took the check yet
    assert driver.reading() == (None, None)
    assert driver.next("a")["state"] == "verify"
    driver.progress(50, 200)
    driver._read_at = (time.time() - 60, 50, 200)
    percent, left = driver.reading()
    assert percent == 25 and 175 <= left <= 185
    driver.progress(300, 200)                # nonsense changes nothing
    assert driver.reading()[0] == 25
    assert driver.result({"name": "verify", "status": "verified", "rows": []})
    t.join(5)
    assert out[0]["status"] == "verified"
