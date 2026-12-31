"""How many works Moodle has (moodle/moodle_count.py), and the pasted script that counts, waits for the person's choice and
pulls (moodle/console_count.js), run in Node on a made-up grading page (moodle_page.js) and taken in by the real code."""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from moodle import console_script, ingest, moodle_count, paths
from tests.layout import PERIOD

NODE = shutil.which("node")
MID, SITE, TOKEN = "9990001", "http://127.0.0.1:8765", "t" * 32
MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]


@pytest.fixture
def target(tmp_path, monkeypatch):
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("ASSIGNMENT_WORK", str(tmp_path / "work"))
    d = tmp_path / "data" / PERIOD / "Test Course" / "Assignment 0"
    d.mkdir(parents=True)
    (d / paths.INFO).write_text(json.dumps({"id": MID}), encoding="utf-8")
    return d


def log(target: Path, at: str, students: int, parts="1", partial=""):
    path = target / paths.PULL_LOG
    new = not path.exists()
    with open(path, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
        w = csv.DictWriter(f, ingest.PULL_LOG_FIELDS)
        if new:
            w.writeheader()
        w.writerow({"pulled_at": at, "by": "x", "students": students, "new": students, "files": students, "parts": parts, "partial": partial})


def check(target: Path, at: str, **more):
    (target / paths.PULL_CHECK).write_text(json.dumps({"checked_at": at, "ok": True, **more}), encoding="utf-8")


# ---------- what is kept, and what the site shows ----------
def test_nobody_counted_and_no_pull_says_nothing(target):
    assert moodle_count.view(target) is None and moodle_count.taken(target) == {}


def test_a_count_is_kept_and_shown(target):
    moodle_count.counted(target, 120, 98, 30)
    v = moodle_count.view(target)
    assert (v["submitted"], v["waiting"]) == (98, 30) and v["at"][:10] == datetime.now().date().isoformat()


@pytest.mark.parametrize("bad", [(10, 11, 0), (10, 5, 11), (10, -1, 0), (10, "5", 0), (10, 5, None), (True, 1, 0), (10, 5.0, 0)])
def test_numbers_that_are_not_a_count_are_refused(target, bad):
    with pytest.raises(ValueError):
        moodle_count.counted(target, *bad)
    assert not (target / paths.MOODLE_COUNT).exists()


def test_pulls_from_before_the_count_say_what_they_showed(target):
    at = "2026-12-28T09:06:24"
    log(target, at, 1054, parts="30")
    assert moodle_count.view(target) is None                                  # no check: a person's ZIPs, or a script's?
    check(target, at, moodle_students=1191, with_date_no_file=2)              # by the script, not cut: all Moodle had
    assert moodle_count.view(target) == {"submitted": 1056, "waiting": 0, "at": at}
    check(target, at, moodle_students=0, expected=1060)                       # by hand, and the person read "submitted: 1060"
    assert moodle_count.view(target) == {"submitted": 1060, "waiting": 6, "at": at}
    check(target, at, moodle_students=0, expected=None)                       # by hand, nobody said
    assert moodle_count.view(target) is None
    log(target, "2026-12-29T00:06:00", 1054, parts="0")                       # the script asked what changed: nothing
    assert moodle_count.view(target) == {"submitted": 1054, "waiting": 0, "at": "2026-12-29T00:06:00"}


def test_a_pull_cut_to_a_number_does_not_say_how_many_there_are(target):
    at = "2026-12-28T07:25:55"
    log(target, at, 200, partial="200")
    check(target, at, moodle_students=1122)
    assert moodle_count.view(target) is None


def test_an_older_system_that_pulled_after_the_count_leaves_what_waits_unknown(target):
    moodle_count.counted(target, 120, 98, 98)
    log(target, (datetime.now() + timedelta(hours=1)).isoformat(timespec="seconds"), 50, partial="50")
    v = moodle_count.view(target)
    assert v["submitted"] == 98 and v["waiting"] is None


def test_a_list_from_an_older_script_writes_nothing(target):
    moodle_count.pulled(target, {"users": 5, "files": []})
    assert not (target / paths.MOODLE_COUNT).exists()


def test_who_was_taken_is_kept_by_the_last_time_only(target):
    moodle_count.pulled(target, {"users": 9, "submitted": 6, "available": 6, "limit": 2, "taken": ["1", "2"], "read_at": 1_000_000_000_000})
    moodle_count.pulled(target, {"users": 9, "submitted": 6, "available": 4, "limit": 2, "rest": True, "taken": ["2", "3"], "read_at": 1_000_000_500_000})
    assert moodle_count.taken(target) == {1_000_000_000_000: [1], 1_000_000_500_000: [2, 3]}
    assert moodle_count.view(target)["waiting"] == 2
    moodle_count.pulled(target, {"users": 9, "submitted": 6, "available": 9, "taken": [str(i) for i in range(9)], "read_at": 1_000_001_000_000})
    assert list(moodle_count.taken(target)) == [1_000_001_000_000]             # everyone was asked for: the old ones are not needed


# ---------- the script ----------
def test_a_count_that_cannot_be_written_does_not_fail_a_pull_that_ended(target, monkeypatch, capsys):
    def held_open(*a, **k):
        raise PermissionError("Access is denied")
    monkeypatch.setattr(moodle_count.atomic, "write_json_atomic", held_open)
    moodle_count.pulled(target, {"users": 5, "submitted": 4, "available": 4, "read_at": 1_790_000_000_000, "taken": ["11", "12"], "limit": 2})
    assert paths.MOODLE_COUNT in capsys.readouterr().err and moodle_count.view(target) is None


def test_the_counting_script_holds_the_whole_pull():
    text = console_script.build_count(MID, [SITE], TOKEN, since=5, have={7: [1, 2]})
    assert not [p for p in ("__PULL__", "__ORIGINS__", "__TOKEN__", "__PARTS_SCRIPT__", "__ASSIGNMENT_ID__", "__SINCE__", "__LIMIT__", "__HAVE__") if p in text]
    assert '{"7":[1,2]}' in text and 'Number("5")' in text and "moodle.bgu.ac.il" not in text
    assert not [line for line in text.split("\n") if line.lstrip().startswith("//")]


@pytest.mark.parametrize("bad", [(MID, [], TOKEN), (MID, ['https://x.com";alert(1);"'], TOKEN), (MID, [SITE], 'x"; alert(1); "'), ('1"', [SITE], TOKEN)])
def test_a_counting_script_with_anything_odd_in_it_is_refused(bad):
    with pytest.raises(ValueError):
        console_script.build_count(*bad)


class Page:
    """Moodle's grading page with 7 students, 5 of whom submitted, and a person at the site who says how many to take."""

    def __init__(self, tmp_path: Path, target: Path):
        self.tmp, self.target = tmp_path, target
        self.downloads = tmp_path / "Downloads"
        self.downloads.mkdir()
        old = datetime.now() - timedelta(days=2)
        self.students = [{"user": str(100 + i), "participant": str(5000 + i), "when": "-" if i in (2, 5) else self.words(old)} for i in range(7)]

    @staticmethod
    def words(d: datetime) -> str:
        return f"יום, {d.day} {MONTHS[d.month - 1]} {d.year}, {d.hour % 12 or 12}:{d.minute:02} {'PM' if d.hour >= 12 else 'AM'}"

    def paste(self, choose, count=True, limit=0, **more) -> dict:
        since, have = console_script.since_ms(MID), moodle_count.taken(self.target)
        text = console_script.build_count(MID, [SITE], TOKEN, since, have) if count else console_script.build(MID, since, limit, have)
        job = self.tmp / "job.json"
        job.write_text(json.dumps({"script": text, "id": MID, "students": self.students, "perPage": 3, "choose": choose, "out": str(self.downloads), **more}), encoding="utf-8")
        out = subprocess.run([NODE, str(Path(__file__).with_name("moodle_page.js")), str(job)], capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)

    def take_in(self) -> int:
        """What the server does with the parts; how many works are in the folder after it."""
        rows = ingest.ingest(MID, ingest.find_download(MID, self.downloads))
        return len({r["number"] for r in rows})


@pytest.fixture
def page(tmp_path, target):
    if not NODE:
        pytest.skip("needs Node")
    try:
        ingest.seven_zip()
    except FileNotFoundError:
        pytest.skip("7-Zip is not installed")
    return Page(tmp_path, target)


def test_count_choose_and_pull_with_one_paste_then_the_rest(page):
    got = page.paste(choose=2)
    assert got["told"] == [{"bodekCount": TOKEN, "users": 7, "submitted": 5, "waiting": 5}, {"bodekTaking": TOKEN}]
    assert got["asked"] == [["100", "101"]]                                    # the first two who submitted, once
    assert any("במודל 5 הגשות, ומהן 5 עוד לא נמשכו" in t for t in got["said"])
    assert "לחזור לאתר" in got["said"][-1] and "Claude" not in got["said"][-1]
    assert page.take_in() == 2
    assert (v := moodle_count.view(page.target))["submitted"] == 5 and v["waiting"] == 3
    # 2 more: the next two, not the same ones again
    got = page.paste(choose=2)
    assert got["told"][0]["waiting"] == 3 and got["asked"] == [["103", "104"]]
    assert page.take_in() == 4 and moodle_count.view(page.target)["waiting"] == 1
    # "all": the one that is left
    got = page.paste(choose=0)
    assert got["asked"] == [["106"]] and page.take_in() == 5
    assert moodle_count.view(page.target)["waiting"] == 0
    # and then nothing: it says so and downloads nothing
    got = page.paste(choose=0)
    assert got["told"] == [{"bodekCount": TOKEN, "users": 7, "submitted": 5, "waiting": 0}] and got["asked"] == []
    assert "כבר נמשך" in got["said"][-1]


def test_a_student_who_submitted_again_waits_again(page):
    page.paste(choose=0)
    assert page.take_in() == 5
    page.students[1]["when"] = page.words(datetime.now() + timedelta(minutes=30))
    page.students[2]["when"] = page.words(datetime.now() + timedelta(minutes=30))   # submitted for the first time
    got = page.paste(choose=0)
    assert got["told"][0] == {"bodekCount": TOKEN, "users": 7, "submitted": 6, "waiting": 2} and got["asked"] == [["101", "102"]]
    assert page.take_in() == 6 and moodle_count.view(page.target)["submitted"] == 6


def test_a_pull_with_a_number_and_no_count_also_goes_on_from_where_the_last_one_stopped(page):
    assert page.paste(choose=None, count=False, limit=2)["asked"] == [["100", "101"]]
    assert page.take_in() == 2
    got = page.paste(choose=None, count=False, limit=2)
    assert got["asked"] == [["103", "104"]] and got["told"] == []
    assert page.take_in() == 4 and moodle_count.view(page.target)["waiting"] == 1


def test_nobody_answers_or_no_site_tab_and_nothing_is_downloaded(page):
    got = page.paste(choose=None)
    assert "15 דקות" in got["said"][-1] and got["asked"] == []
    got = page.paste(choose=2, opener=False)
    assert "הלשונית של האתר לא נמצאה" in got["said"][-1] and got["asked"] == [] and got["told"] == []
    assert list(page.downloads.iterdir()) == []
