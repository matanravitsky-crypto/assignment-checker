"""בדיקות לאתר המחובר: איתור התיקייה, המצב לאתר, והחיבור לשלבים של moodle/.

את moodle/ עצמו בודקות הבדיקות של אורי (test_*.py בשורש הריפו).
מריצים: python -m pytest
"""
from __future__ import annotations

import json
import subprocess
import zipfile
from urllib.parse import quote

import pytest

from moodle import paths
from dashboard import actions, folder_view, shared_folder
from tests.sample_files import homework_pdf

from tests.dashboard.conftest import FakeDownloader
from tests.dashboard.helpers import COURSE, HDR, HW, MID, NAMES, call, hw, write_key
from tests.layout import DISCRETE_ID, PERIOD

_REAL_POPEN = subprocess.Popen  # before the fixture blocks every process


# ---------- איתור התיקייה ----------
def test_find_root_goes_into_the_team_folder(root):
    assert shared_folder.find_root() == root


def test_find_root_after_sync_button(tmp_path, monkeypatch):
    monkeypatch.delenv("ASSIGNMENT_CHECKER_ROOT", raising=False)
    monkeypatch.setattr(shared_folder, "onedrive_roots", lambda: [])
    monkeypatch.setattr(shared_folder.Path, "home", staticmethod(lambda: tmp_path))
    system = tmp_path / "BGU" / "נדב מאיר - YallaLinearit" / "Exercise Checking System"
    system.mkdir(parents=True)
    assert shared_folder.find_root() == system


def test_without_a_synced_folder_the_local_data_folder_is_used(tmp_path, monkeypatch):
    """חשבון אורח לא יכול לסנכרן את התיקייה של המרצה: האתר עובד מתיקיית הנתונים המקומית."""
    monkeypatch.delenv("ASSIGNMENT_CHECKER_ROOT", raising=False)
    monkeypatch.setattr(shared_folder, "onedrive_roots", lambda: [])
    monkeypatch.setattr(shared_folder.Path, "home", staticmethod(lambda: tmp_path))
    local = tmp_path / "Exercise Checking System"
    monkeypatch.setenv("ASSIGNMENT_DATA", str(local))
    (local / COURSE).mkdir(parents=True)
    with pytest.raises(shared_folder.FolderNotFound):  # תיקייה בלי מטלות: לא נחשבת
        shared_folder.find_root()
    (local / COURSE / HW).mkdir()
    (local / COURSE / HW / paths.INFO).write_text("{}", encoding="utf-8")
    assert shared_folder.find_root() == local
    # תיקייה מסונכרנת, אם יש, קודמת לתיקייה המקומית
    synced = tmp_path / "BGU" / "נדב מאיר - YallaLinearit" / "Exercise Checking System"
    synced.mkdir(parents=True)
    assert shared_folder.find_root() == synced


def test_course_folder_without_team_folder_is_not_used(tmp_path, monkeypatch):
    monkeypatch.delenv("ASSIGNMENT_CHECKER_ROOT", raising=False)
    monkeypatch.setattr(shared_folder, "onedrive_roots", lambda: [])
    monkeypatch.setattr(shared_folder.Path, "home", staticmethod(lambda: tmp_path))
    (tmp_path / "BGU" / "נדב מאיר - YallaLinearit" / "Recordings").mkdir(parents=True)
    with pytest.raises(shared_folder.FolderNotFound) as e:
        shared_folder.find_root()
    assert "Exercise Checking System" in str(e.value)


# ---------- המצב לאתר ----------
def test_state_groups_files_by_number_and_hides_names(root):
    a_dir = root / COURSE / HW
    (a_dir / paths.MARKED / "0001.pdf").write_bytes(b"%PDF")
    with (a_dir / paths.GRADES).open("w", encoding="utf-8", newline="") as fh:
        fh.write("number,grade,feedback\n0003,87,עבודה טובה\n")
    st = actions.state(root)
    assert [c["name"] for c in st["courses"]] == ["מתמטיקה בדידה", "אלגברה לינארית להנדסה"]
    a = next(x for x in st["assignments"] if x["folder"] == HW)
    assert a["title"] == "הגשה 0 - קבוצות ומרוכבים" and a["questions"] == 5 and a["moodleId"] == MID
    assert a["pulledAt"].startswith("2026-10-21T16:28")  # מתוך שם ה-ZIP ששמור בתיקייה
    subs = {s["id"]: s for s in a["subs"]}
    assert list(subs) == ["0001", "0002", "0003"]
    assert [f["name"] for f in subs["0002"]["files"]] == ["0002.pdf", "0002-2.pdf"]
    assert subs["0001"]["status"] == "graded"  # יש עבודה מסומנת
    assert subs["0003"]["status"] == "graded" and subs["0003"]["score"] == 87 and subs["0003"]["feedback"] == "עבודה טובה"
    assert subs["0002"]["status"] == "pulled"
    raw = json.dumps(st, ensure_ascii=False)
    assert not any(name in raw for name in NAMES.values())


def test_folders_that_are_not_courses_stay_out_of_the_picker_only(root):
    """שאריות בדיקה ותיקיות בלי מטלות לא מופיעות בבחירת הקורס, אבל נשארות בדיסק, ו-courses() (שהמשיכה,
    הבדיקה והסנכרון משתמשים בו) עדיין רואה אותן. מזהה הקורס הוא המקום בין כל התיקיות, אז הסתרה לא מזיזה אותו."""
    period = root / PERIOD
    (period / "A leftover (sync test)" / "Linear Algebra").mkdir(parents=True)
    (period / "A leftover (sync test)" / "README.txt").write_text("x", encoding="utf-8")
    (period / "from someone" / "grading skills").mkdir(parents=True)
    (root / "A leftover at the top").mkdir()  # תיקייה בשורש, מחוץ לשנה ולסמסטר: לא קורס בכלל
    st = actions.state(root)
    every = [paths.course_id(p) for p in folder_view.courses(root)]
    assert [c["folder"] for c in st["courses"]] == [DISCRETE_ID, COURSE]
    assert all(c["id"] == f"c{every.index(c['folder'])}" for c in st["courses"])
    assert {"A leftover (sync test)", "from someone"} <= {p.name for p in folder_view.courses(root)}
    assert "A leftover at the top" not in {p.name for p in folder_view.courses(root)}
    assert (period / "A leftover (sync test)" / "README.txt").exists()
    new = period / "Statistics Course"  # קורס אמיתי חדש: יש בו מטלה, ולכן מוצג
    (new / "Assignment 0").mkdir(parents=True)
    (new / "Assignment 0" / paths.INFO).write_text("{}", encoding="utf-8")
    assert f"{PERIOD}/Statistics Course" in {c["folder"] for c in actions.state(root)["courses"]}


def test_a_course_shows_only_the_assignments_it_has(root):
    """כמה מטלות יש בקורס קובע מה שיש בתיקייה, לא מספר קבוע. מטלה שנפתחה מראש ועוד לא נמשכה (בלי מזהה מודל) מסומנת ריקה."""
    st = actions.state(root)
    by_course = {c["folder"]: [a for a in st["assignments"] if a["courseId"] == c["id"]] for c in st["courses"]}
    assert {k: len(v) for k, v in by_course.items()} == {DISCRETE_ID: 0, COURSE: 1}
    la = by_course[COURSE]
    assert la[0]["folder"] == HW and la[0]["moodleId"] == MID and not la[0].get("empty")
    actions.add_course(root, "2026-2027", "A", "Discrete Mathematics", "", 3, start=1)
    dm = [a for a in actions.state(root)["assignments"] if a["courseFolder"] == DISCRETE_ID]
    assert [(a["folder"], a["title"], a["moodleId"], a["empty"]) for a in dm] == [
        (f"Assignment {n}", f"הגשה {n}", None, True) for n in (1, 2, 3)]
    assert len({a["id"] for a in actions.state(root)["assignments"]}) == 4


def test_first_pull_of_an_empty_slot_saves_the_moodle_id(root, monkeypatch):
    seen = {}

    def fake_ingest(assignment_id, zip_path=None, course=None, name=None, **_):
        seen["id"], seen["dir"] = assignment_id, paths.find_assignment(assignment_id)
        return []

    monkeypatch.setattr("moodle.ingest.ingest", fake_ingest)
    actions.pull(root, DISCRETE_ID, "Assignment 2", moodle_id="3500001")
    a_dir = root / DISCRETE_ID / "Assignment 2"
    assert seen == {"id": "3500001", "dir": a_dir}
    info = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    assert info == {"id": "3500001", "course": "Discrete Mathematics", "name": "Assignment 2", "title": "x"}  # הכותרת משם ה-ZIP
    dm = [a for a in actions.state(root)["assignments"] if a["courseFolder"] == DISCRETE_ID]
    assert len(dm) == 1 and dm[0]["moodleId"] == "3500001" and not dm[0].get("empty")
    actions.pull(root, DISCRETE_ID, "Assignment 2", moodle_id="3500001")  # שוב עם אותו מזהה: בסדר


def test_the_first_pull_of_a_folder_the_site_opened_keeps_its_folder(root, monkeypatch):
    """תיקיית מטלה שהכפתור "הוספה" פתח (בלי מזהה מודל) מקבלת את המזהה במשיכה הראשונה, ולא נוצרת תיקייה שנייה."""
    actions.add_course(root, "2026-2027", "A", "Discrete Mathematics", "", 3, start=0)
    monkeypatch.setattr("moodle.ingest.ingest", lambda *a, **k: [])
    actions.pull(root, DISCRETE_ID, "Assignment 1", moodle_id="3500009")
    assert paths.read_info(root / DISCRETE_ID / "Assignment 1")["id"] == "3500009"
    assert sorted(p.name for p in (root / DISCRETE_ID).iterdir() if p.name.startswith("Assignment")) == [
        "Assignment 0", "Assignment 1", "Assignment 2"]


@pytest.mark.parametrize("course, assignment, mid, expect", [
    (DISCRETE_ID, "Assignment 2", "abc", "המספר שאחרי id="),
    (DISCRETE_ID, "Assignment 2", MID, "כבר שייך"),  # המזהה של הגשה 0 באלגברה
    (COURSE, "Assignment 0", "3500001", "כבר יש תיקייה"),
])
def test_empty_slot_pull_is_refused(root, course, assignment, mid, expect):
    with pytest.raises(actions.UserError) as e:
        actions.pull(root, course, assignment, moodle_id=mid)
    assert expect in str(e.value)


@pytest.mark.parametrize("course, assignment", [
    (DISCRETE_ID, "Assignment x"), (DISCRETE_ID, "../x"), (f"{PERIOD}/Physics", "Assignment 1"),
    (DISCRETE_ID, "Assignment 1 - Logic"), ("Discrete Mathematics", "Assignment 1"),  # השם בלי שנה וסמסטר אינו מזהה קורס

])
def test_a_pull_of_a_new_assignment_takes_only_a_proper_name(root, course, assignment):
    with pytest.raises(FileNotFoundError):
        actions.pull(root, course, assignment, moodle_id="3500001")
    assert not (root / course / assignment).exists()


def test_server_opens_a_course_and_the_site_sees_it(root, server):
    st, opts = call(server, "GET", "/api/course/options")
    assert st == 200 and opts["nextYear"] == "2027-2028" and opts["maxAssignments"] == 15
    assert {c["name"] for c in opts["courses"]} == {"Linear Algebra", "Discrete Mathematics"}
    st, rep = call(server, "POST", "/api/course", {"year": "2027-2028", "semester": "A", "name": "Calculus 1",
                                                   "title": "חדוא 1", "count": 3, "start": 1}, HDR)
    assert st == 200 and rep["created"] == ["Assignment 1", "Assignment 2", "Assignment 3"], rep
    state = actions.state(root)
    course = next(c for c in state["courses"] if c["folder"] == "2027-2028/A/Calculus 1")
    assert course["name"] == "חדוא 1" and course["year"] == "2027-2028" and course["semester"] == "A"
    mine = [a for a in state["assignments"] if a["courseId"] == course["id"]]
    assert [a["folder"] for a in mine] == ["Assignment 1", "Assignment 2", "Assignment 3"] and all(a["empty"] for a in mine)
    st, rep = call(server, "POST", "/api/course", {"year": "2027-2028", "semester": "A", "name": "Calculus 1",
                                                   "title": "חדוא 1", "count": 2}, HDR)
    assert st == 422 and "אפשר רק להגדיל" in rep["error"]
    st, rep = call(server, "POST", "/api/course", {"year": "2027-2028", "semester": "A", "name": "חדוא", "count": 2}, HDR)
    assert st == 422 and "אנגלית" in rep["error"]


def test_server_passes_the_moodle_id_of_a_new_slot(root, server, monkeypatch):
    monkeypatch.setattr("moodle.ingest.ingest", lambda *a, **k: [])
    st, rep = call(server, "POST", "/api/pull", {"course": DISCRETE_ID, "assignment": "Assignment 1",
                                                 "moodleId": "3500002"}, HDR)
    assert st == 200, rep
    assert paths.read_info(root / DISCRETE_ID / "Assignment 1")["id"] == "3500002"


# ---------- משיכה: moodle ingest ----------
def test_pull_runs_ingest_with_the_assignment_id(root, monkeypatch):
    seen = {}

    def fake_ingest(assignment_id, zip_path=None, course=None, name=None, **_):
        seen["id"], seen["data"] = assignment_id, paths.data_dir()
        a_dir = paths.find_assignment(assignment_id)
        rows = folder_view.Assignment(a_dir).key_rows()
        (a_dir / paths.TO_GRADE / "0004.pdf").write_bytes(homework_pdf(NAMES["2000"], HW))
        rows.append({"number": "0004", "anon_file": "0004.pdf", "participant_id": "2000",
                     "original_folder": f"{NAMES['2000']}_2000_assignsubmission_file", "original_file": "hw.pdf"})
        write_key(a_dir, rows)
        return rows

    monkeypatch.setattr("moodle.ingest.ingest", fake_ingest)
    copied = []
    monkeypatch.setattr(actions, "start_copying", lambda *a, **k: copied.append(a))
    rep = actions.pull(root, COURSE, HW)
    assert seen == {"id": MID, "data": root}
    assert rep["result"] == {"total": 4, "new": 1, "files": 5}
    assert "1 חדשות" in rep["summary"]
    assert copied == [] and not any("העתקות" in n for n in rep["notes"])  # the copying check no longer starts by itself


def test_pull_time_left_follows_the_pace_of_the_phase():
    assert actions._eta("parts", 1, 15, 0, 0) == 14 * actions.PART_S  # no pace yet: about PART_S a part
    assert actions._eta("parts", 5, 15, 40, 4) == 100  # 4 parts in 40 s → 10 more in 100 s
    assert actions._eta("extract", 50, 100, 30, 50) == 30
    assert actions._eta("extract", 0, 100, 0, 0) is None  # nothing to go by
    assert actions._eta("parts", 3, 0, 20, 2) is None  # total not known
    assert actions._eta("number", 10, 10, 5, 10) == 0
    # waiting for the next part counts down (on 2026-10-23 it went up from 168 to 288 s between two parts)
    assert actions._eta("parts", 5, 15, 40, 4, waiting=6) == 94
    assert actions._eta("parts", 5, 15, 40, 4, waiting=60) == 90  # never below the 9 parts not started yet


def test_pull_time_left_follows_the_pace_of_the_phase():
    assert actions._eta("parts", 1, 15, 0, 0) == 14 * actions.PART_S  # no pace yet: about PART_S a part
    assert actions._eta("parts", 5, 15, 40, 4) == 100  # 4 parts in 40 s → 10 more in 100 s
    assert actions._eta("extract", 50, 100, 30, 50) == 30
    assert actions._eta("extract", 0, 100, 0, 0) is None  # nothing to go by
    assert actions._eta("parts", 3, 0, 20, 2) is None  # total not known
    assert actions._eta("number", 10, 10, 5, 10) == 0


@pytest.mark.parametrize("error, expect", [
    (FileNotFoundError("7-Zip is not installed (winget install 7zip.7zip)"), "7-Zip לא מותקן"),
    (FileNotFoundError(f"No ZIP ending in -{MID}.zip in Downloads"), "תיקיית ההורדות"),
])
def test_pull_errors_are_explained_in_hebrew(root, monkeypatch, error, expect):
    def broken(*args, **kwargs):
        raise error
    monkeypatch.setattr("moodle.ingest.ingest", broken)
    with pytest.raises(actions.UserError) as e:
        actions.pull(root, COURSE, HW)
    assert expect in str(e.value)


# ---------- החזרה: moodle upload ----------
def test_return_runs_upload_and_builds_feedback(root, monkeypatch):
    monkeypatch.setattr("moodle.upload.find_worksheet", lambda *a, **k: None)
    a_dir = root / COURSE / HW
    (a_dir / paths.MARKED / "0001.pdf").write_bytes(homework_pdf("x", HW))
    with (a_dir / paths.GRADES).open("w", encoding="utf-8", newline="") as fh:
        fh.write("number,grade,feedback\n0001,90,יפה\n")
    rep = actions.prepare_return(root, COURSE, HW)
    assert rep["report"]["results"] == 1 and rep["report"]["submissions"] == 3
    assert any("עוד אין ציון ל-2" in n for n in rep["notes"])
    assert any("גיליון ציונים" in n for n in rep["notes"])
    zips = list((a_dir / paths.UPLOAD).glob("*.zip"))
    assert len(zips) == 1
    with zipfile.ZipFile(zips[0]) as zf:
        assert any(n.startswith(f"{NAMES['1001']}_1001_") for n in zf.namelist())  # השם רק בתוך ה-ZIP למודל


def test_unknown_assignment_is_refused(root):
    with pytest.raises(FileNotFoundError):
        actions.pull(root, COURSE, "../../Recordings")



def test_server_pull_error_and_files(root, server, monkeypatch):
    def no_zip(*a, **k):
        raise FileNotFoundError(f"No ZIP ending in -{MID}.zip in Downloads")
    monkeypatch.setattr("moodle.ingest.ingest", no_zip)
    st, rep = call(server, "POST", "/api/pull", {"course": COURSE, "assignment": HW}, {"X-Assignment-Checker": "1"})
    assert st == 422 and "תיקיית ההורדות" in rep["error"]
    _, state = call(server, "GET", "/api/state")
    f = hw(state)["subs"][0]["files"][0]
    st, data = call(server, "GET", f"/api/file?path={quote(f['path'])}")
    assert st == 200 and data[:4] == b"%PDF"
    st, index = call(server, "GET", "/")
    assert st == 200 and b"<html" in index


def test_server_refuses_foreign_requests(root, server):
    body = {"course": COURSE, "assignment": HW}
    assert call(server, "POST", "/api/pull", body)[0] == 403
    assert call(server, "POST", "/api/return", body, {"X-Assignment-Checker": "1", "Origin": "https://evil.example"})[0] == 403
    assert call(server, "GET", "/api/state", headers={"Host": "evil.example"})[0] == 403
    assert call(server, "GET", "/api/file?path=../../Recordings")[0] == 404
    assert call(server, "GET", f"/api/file?path={quote(COURSE + '/' + HW + '/' + paths.KEY)}")[0] == 404  # טבלת המפתח לא נשלחת לאתר



SITE = "https://bodek-hacham.vercel.app"


def _raw(port, method, path, headers):
    import http.client
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    conn.request(method, path, headers={"Host": f"127.0.0.1:{port}", **headers})
    r = conn.getresponse()
    r.read()
    return r.status, {k.lower(): v for k, v in r.getheaders()}


def test_public_site_can_connect_and_others_cannot(root, server):
    """האתר הציבורי (Vercel) מתחבר לשרת שבמחשב: preflight, קריאת תשובות ופעולות. אתר אחר לא."""
    st, h = _raw(server, "OPTIONS", "/api/state", {"Origin": SITE, "Access-Control-Request-Method": "GET",
                                                   "Access-Control-Request-Private-Network": "true"})
    assert st == 204 and h["access-control-allow-origin"] == SITE and h["access-control-allow-private-network"] == "true"
    assert "X-Assignment-Checker" in h["access-control-allow-headers"]
    st, h = _raw(server, "GET", "/api/health", {"Origin": SITE})
    assert st == 200 and h["access-control-allow-origin"] == SITE
    assert call(server, "POST", "/api/open", {"course": COURSE, "assignment": "nope"},
                {"X-Assignment-Checker": "1", "Origin": SITE})[0] == 404  # עבר את בדיקת המקור
    for evil in ("https://evil.example", "https://bodek-hacham-git-x.vercel.app", "https://bodek-hacham.vercel.app.evil.example"):
        assert _raw(server, "OPTIONS", "/api/state", {"Origin": evil})[0] == 403
        assert "access-control-allow-origin" not in _raw(server, "GET", "/api/health", {"Origin": evil})[1]
        assert call(server, "POST", "/api/pull", {"course": COURSE, "assignment": HW},
                    {"X-Assignment-Checker": "1", "Origin": evil})[0] == 403


def test_activity_log_comes_from_the_folder(root):
    """היומן באתר: רק מה שבאמת קרה. משיכות (ה-ZIP-ים שנשמרו), Grades.csv, והעלאות מיומן ההעלאה."""
    a_dir = root / COURSE / HW
    assert [(x["kind"], x["at"]) for x in hw(actions.state(root))["log"]] == [("pull", "2026-10-21T16:28")]
    with (a_dir / paths.GRADES).open("w", encoding="utf-8", newline="") as fh:
        fh.write("number,grade,feedback\n0001,90,טוב\n0002,,\n")
    with (a_dir / paths.UPLOAD / "Upload log.csv").open("w", encoding="utf-8", newline="") as fh:
        fh.write("number,file,sha256,zip,uploaded_at,by\n"
                 "0001,0001.pdf,a,Graded - part 01.zip,2026-10-22T10:00:05,matan (PC)\n"
                 "0003,0003.pdf,b,Graded - part 01.zip,2026-10-22T10:00:09,matan (PC)\n")
    log = {x["kind"]: x for x in hw(actions.state(root))["log"]}
    assert log["grade"]["text"] == "Grades.csv עודכן: 1 ציונים"
    assert log["return"]["text"] == "הועלו למודל 2 עבודות מסומנות (Graded - part 01.zip)"
    assert log["return"]["actor"] == "matan (PC)" and log["return"]["at"] == "2026-10-22T10:00"
    assert "נועה" not in json.dumps(log, ensure_ascii=False)


def test_a_course_of_comments_only_says_so_and_its_log_has_no_grades(root):
    """קורס של "רק הערות, בלי ציון": האתר מקבל feedbackOnly, ובשורות של הבדיקה ביומן אין ציון."""
    from moodle import course_settings
    a_dir = root / COURSE / HW
    assert hw(actions.state(root))["feedbackOnly"] is False
    course_settings.save(a_dir.parent, "matan", {"moodle": {"mode": "none"}})
    with (a_dir / paths.GRADES).open("w", encoding="utf-8", newline="") as fh:
        fh.write("number,grade,feedback\n0001,90,טוב\n0002,,\n")
    a = hw(actions.state(root))
    assert a["feedbackOnly"] is True
    texts = [x["text"] for x in a["log"] if x["kind"] == "grade"]
    assert texts == ["נבדקו 1 עבודות"] and not any("ציון" in t or "ציונים" in t for t in texts)

# ---------- כל אחד יכול למשוך: נעילה והתנגשויות ----------
def _ok_ingest(assignment_id, *a, **k):
    return folder_view.Assignment(paths.find_assignment(assignment_id)).key_rows()


def test_pull_waits_for_someone_elses_pull(root, monkeypatch):
    import os, time
    monkeypatch.setattr("moodle.ingest.ingest", _ok_ingest)
    lock = root / COURSE / HW / actions.LOCK_FILE
    lock.write_text("uri (URI-LAPTOP)", encoding="utf-8")
    with pytest.raises(actions.UserError) as e:
        actions.pull(root, COURSE, HW)
    assert "uri (URI-LAPTOP) מושך" in str(e.value)
    assert hw(actions.state(root))["warnings"] == ["משיכה בתהליך: uri (URI-LAPTOP)"]
    old = time.time() - 31 * 60  # נעילה ישנה (משיכה שנתקעה) לא חוסמת
    os.utime(lock, (old, old))
    actions.pull(root, COURSE, HW)
    assert not lock.exists()  # הנעילה משתחררת בסוף


def test_lock_is_released_when_pull_fails(root, monkeypatch):
    def no_zip(*a, **k):
        raise FileNotFoundError(f"No ZIP ending in -{MID}.zip in Downloads")
    monkeypatch.setattr("moodle.ingest.ingest", no_zip)
    with pytest.raises(actions.UserError):
        actions.pull(root, COURSE, HW)
    assert not (root / COURSE / HW / actions.LOCK_FILE).exists()


def test_onedrive_conflict_copy_blocks_pull(root, monkeypatch):
    monkeypatch.setattr("moodle.ingest.ingest", _ok_ingest)
    a_dir = root / COURSE / HW
    (a_dir / "Key - number to student-DESKTOP-ABC.csv").write_text("number\n", encoding="utf-8")
    with pytest.raises(actions.UserError) as e:
        actions.pull(root, COURSE, HW)
    assert "עותק כפול" in str(e.value)
    assert hw(actions.state(root))["warnings"] == ["עותק כפול של טבלת המפתח: Key - number to student-DESKTOP-ABC.csv"]


# ---------- משיכה: ההורדה ממודל דרך Claude בכרום ----------
def _record_ingest(seen):
    def ingest(assignment_id, zip_path=None, *a, **k):
        seen.append(zip_path)
        return _ok_ingest(assignment_id)
    return ingest


def test_pull_downloads_from_moodle_when_no_zip_is_waiting(root, monkeypatch):
    from moodle import ingest
    seen, fake = [], FakeDownloader(ingest.downloads_dir())
    monkeypatch.setattr(actions, "_make_downloader", lambda: fake)
    monkeypatch.setattr("moodle.ingest.ingest", _record_ingest(seen))
    actions.pull(root, COURSE, HW)
    assert fake.calls == [MID]
    assert [p.name for p in seen] == [f"214193210120271-x-{MID}.zip"]


def test_pull_progress_for_the_site(root, server, monkeypatch):
    """GET /api/pull: how far the pull got, while the POST still runs. The ZIP's size is guessed from the last download."""
    from moodle import ingest
    seen = []

    def ingest_with_progress(assignment_id, zip_path=None, *a, on_progress=None, **k):
        on_progress("check", 40, 100)
        seen.append(call(server, "GET", "/api/pull")[1])
        on_progress("number", 1, 3)
        seen.append(call(server, "GET", "/api/pull")[1])
        return _ok_ingest(assignment_id)

    monkeypatch.setattr(actions, "_make_downloader", lambda: FakeDownloader(ingest.downloads_dir()))
    monkeypatch.setattr("moodle.ingest.ingest", ingest_with_progress)
    st, rep = call(server, "POST", "/api/pull", {"course": COURSE, "assignment": HW}, HDR)
    assert st == 200, rep
    assert [(x["running"], x["phase"], x["done"], x["total"], x["downloaded"]) for x in seen] == [
        (True, "check", 40, 100, True), (True, "number", 1, 3, True)]
    end = call(server, "GET", "/api/pull")[1]
    assert end["running"] is False and end["summary"] == rep["summary"] and not end["error"]
    assert actions._expected_zip_size(folder_view.Assignment(root / COURSE / HW)) > 0  # ה-ZIP הקודם שבתיקייה


def test_pull_progress_keeps_the_error(root, monkeypatch):
    monkeypatch.setattr("moodle.ingest.ingest", lambda *a, **k: (_ for _ in ()).throw(ValueError("The ZIP is incomplete")))
    with pytest.raises(actions.UserError):
        actions.pull(root, COURSE, HW)
    status = actions.pull_status()
    assert status["running"] is False and "לא שלם" in status["error"] and "7-Zip לא מותקן" not in status["error"]


def test_pull_never_takes_an_old_zip_waiting_in_downloads(root, monkeypatch):
    """משיכה היא תמיד הורדה טרייה ממודל: ZIP ישן בתיקיית ההורדות (לא ממודל, או מפעם אחרת) לא נלקח."""
    import os
    import time
    from moodle import ingest
    old = ingest.downloads_dir() / f"קורס-הגשה 0-{MID}.zip"
    old.write_bytes(b"not from this pull")
    os.utime(old, (time.time() - 3600, time.time() - 3600))
    seen, fake = [], FakeDownloader(ingest.downloads_dir())
    monkeypatch.setattr(actions, "_make_downloader", lambda: fake)
    monkeypatch.setattr("moodle.ingest.ingest", _record_ingest(seen))
    actions.pull(root, COURSE, HW)
    assert fake.calls == [MID] and [p.name for p in seen] == [f"214193210120271-x-{MID}.zip"]


@pytest.mark.parametrize("answer, says", [
    ({"chrome": False, "moodle": False, "message": "no extension", "answered": False}, "התוסף של Claude בכרום לא מחובר"),
    ({"chrome": True, "moodle": False, "message": "login page", "answered": True}, "כרום לא מחובר למודל"),
])
def test_pull_needs_the_chrome_extension_and_moodle(root, monkeypatch, answer, says):
    """בלי תוסף מחובר או בלי מודל מחובר לא מושכים כלום: לפני ההורדה, בלי נעילה ובלי לגעת בתיקייה."""
    from moodle import claude_driver, ingest
    monkeypatch.setattr(claude_driver.ClaudeChromeDriver, "answer", answer)
    fake = FakeDownloader(ingest.downloads_dir())
    monkeypatch.setattr(actions, "_make_downloader", lambda: fake)
    monkeypatch.setattr("moodle.ingest.ingest", lambda *a, **k: pytest.fail("nothing to ingest"))
    with pytest.raises(actions.UserError, match=says):
        actions.pull(root, COURSE, HW)
    assert fake.calls == [] and not (root / COURSE / HW / actions.LOCK_FILE).exists()


def test_pull_checks_chrome_once_in_30_minutes(root, monkeypatch):
    from moodle import claude_driver
    checks = []
    real = claude_driver.ClaudeChromeDriver.check
    monkeypatch.setattr(claude_driver.ClaudeChromeDriver, "check", lambda self, info: checks.append(1) or real(self, info))
    monkeypatch.setattr("moodle.ingest.ingest", _record_ingest([]))
    actions.pull(root, COURSE, HW)
    actions.pull(root, COURSE, HW)
    assert checks == [1]


def test_pull_refuses_an_empty_key_before_opening_chrome(root, monkeypatch):
    """טבלת מפתח ריקה כשכבר יש הגשות: משיכה הייתה נותנת לכולם מספרים חדשים. עוצרים לפני כרום, בלי לגעת בתיקייה."""
    from moodle import ingest
    (root / COURSE / HW / paths.KEY).write_text("", encoding="utf-8")
    fake = FakeDownloader(ingest.downloads_dir())
    monkeypatch.setattr(actions, "_make_downloader", lambda: fake)
    with pytest.raises(actions.UserError, match="טבלת המפתח של המטלה הזו ריקה או פגומה"):
        actions.pull(root, COURSE, HW)
    assert fake.calls == [] and not (root / COURSE / HW / actions.LOCK_FILE).exists()


def test_pull_explains_a_download_that_did_not_start(root, monkeypatch):
    from moodle import ingest
    fake = FakeDownloader(ingest.downloads_dir(), {"status": "needs_login", "message": "Moodle מבקש התחברות."})
    monkeypatch.setattr(actions, "_make_downloader", lambda: fake)
    monkeypatch.setattr("moodle.ingest.ingest", lambda *a, **k: pytest.fail("nothing to ingest"))
    with pytest.raises(actions.UserError, match="מבקש התחברות"):
        actions.pull(root, COURSE, HW)
    assert not (root / COURSE / HW / actions.LOCK_FILE).exists()


def test_pull_waits_for_chrome_to_finish_and_explains_a_stuck_download(root, monkeypatch):
    from moodle import ingest

    class NothingArrives:
        def download(self, info):
            return {"status": "started", "message": "ok"}

    monkeypatch.setattr(actions, "_make_downloader", NothingArrives)
    def no_start(*a, **k):
        raise TimeoutError("The download did not start in Chrome")
    monkeypatch.setattr(ingest, "wait_for_download", no_start)
    with pytest.raises(actions.UserError, match="שאל איפה לשמור"):
        actions.pull(root, COURSE, HW)


def test_pull_does_not_download_while_an_upload_uses_chrome(root, monkeypatch):
    monkeypatch.setattr(actions._send, "running", True)
    with pytest.raises(actions.UserError, match="העלאה"):
        actions.pull(root, COURSE, HW)


def test_health_answers_at_once_while_claude_is_checked_in_the_background(root, server, monkeypatch):
    """`claude auth status` לוקח במחשב של אורי עד 13 שניות. /api/health לא מחכה לו: עונה מיד עם checking,
    והבדיקה רצה ברקע. כשהיא נגמרת, השאלה הבאה מקבלת את התשובה."""
    import threading
    import time
    from moodle import claude_driver
    gate = threading.Event()

    def slow_status(*a, **k):
        gate.wait(10)
        return {"logged_in": True, "message": "Claude Code מחובר."}
    monkeypatch.setattr(claude_driver, "auth_status", slow_status)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    started = time.monotonic()
    st, h = call(server, "GET", "/api/health")
    assert st == 200 and time.monotonic() - started < 2
    assert h["ok"] and h["root"] and h["checking"] is True and h["claude"] is False
    gate.set()
    for _ in range(100):
        h = call(server, "GET", "/api/health")[1]
        if not h["checking"]:
            break
        time.sleep(0.05)
    assert h["checking"] is False and h["claude"] is True and h["moodle"] is True and h["claudeVia"] == "code"


class PartsDownloader:
    """Moodle in parts (moodle/download_parts.js): a ZIP per part in Downloads, and the list of the parts last."""

    def __init__(self, downloads, students_per_part):
        self.downloads, self.students_per_part = downloads, students_per_part

    def download(self, info):
        stem, n = f"214193210120271-הגשה 0-{info['id']}", len(self.students_per_part)
        files = []
        for i, students in enumerate(self.students_per_part, 1):
            name = f"{stem} part {i:03} of {n:03}.zip"
            with zipfile.ZipFile(self.downloads / name, "w") as z:
                for pid in students:
                    z.writestr(f"{NAMES[pid]}_{pid}_assignsubmission_file/hw.pdf", homework_pdf(NAMES[pid], HW))
            files.append({"name": name, "size": (self.downloads / name).stat().st_size})
        listed = {"users": sum(map(len, self.students_per_part)), "parts": n, "empty": [], "failed": [], "files": files}
        (self.downloads / f"{stem}.json").write_text(json.dumps(listed), encoding="utf-8")
        return {"status": "started", "message": "ok", "users": listed["users"], "parts": n}


def test_pull_in_parts_keeps_every_number_and_adds_the_new_student(root, monkeypatch, tmp_path):
    """Moodle cuts one big ZIP (2026-10-23), so the pull downloads in parts: all of them land in one originals folder."""
    from moodle import ingest
    monkeypatch.setenv("ASSIGNMENT_WORK", str(tmp_path / "Moodle originals"))  # never the real extracted folder
    try:
        ingest.seven_zip()
    except FileNotFoundError:
        pytest.skip("7-Zip is not installed")
    seven = ingest.seven_zip()
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, *a, **k: _REAL_POPEN(cmd, *a, **k) if cmd[0] == seven
                        else pytest.fail("a test started a real process"))
    monkeypatch.setattr(actions, "_make_downloader",
                        lambda: PartsDownloader(ingest.downloads_dir(), [["1001", "2000"], ["1002", "1003"]]))
    rep = actions.pull(root, COURSE, HW)
    assert rep["result"]["total"] == 4 and rep["result"]["new"] == 1
    key = {r["participant_id"]: r["number"] for r in folder_view.Assignment(root / COURSE / HW).key_rows()}
    assert key["1001"] == "0001" and key["1002"] == "0002" and key["1003"] == "0003" and key["2000"] == "0004"
    # the download is kept on this computer only, never in the shared folder; the shared folder logs the pull
    old = f"{paths.DOWNLOAD_PREFIX} 2026-10-21 16-28.zip"  # the fixture's, from before downloads stayed local
    assert [p.name for p in (root / COURSE / HW).iterdir() if p.name.startswith(paths.DOWNLOAD_PREFIX)] == [old]
    assert not (tmp_path / "Moodle originals" / paths.BACKUP / COURSE / HW).exists()  # deleted once the pull ended well
    log = (root / COURSE / HW / paths.PULL_LOG).read_text(encoding="utf-8-sig").splitlines()
    assert log[0] == "pulled_at,by,students,new,files,parts,partial" and log[-1].split(",")[2:] == ["4", "1", "4", "2", ""]
    assert list(ingest.downloads_dir().iterdir()) == []  # every part was taken
    assert actions.pull_status()["phase"] == "worksheet"  # after numbering: the grading worksheet (moodle_table.save_worksheet)
    assert len(list((tmp_path / "Moodle originals" / COURSE / HW).iterdir())) == 4


def test_a_pull_in_parts_tells_how_many_came_without_a_file(tmp_path):
    listed = tmp_path / f"x-{MID}.json"
    listed.write_text(json.dumps({"empty": 2, "files": [{"asked": 38, "students": 36}, {"asked": 38, "students": 38}]}),
                      encoding="utf-8")
    assert actions._without_file(listed) == 4
    assert actions._without_file(tmp_path / f"x-{MID}.zip") == 0  # one ZIP of all: nothing to compare with


def test_only_one_download_from_moodle_at_a_time_on_this_computer(root, monkeypatch):
    """Two pulls at once in one Chrome each clicked Moodle's folders option on 2026-10-23."""
    import os
    from moodle import lock as moodle_lock
    held = actions._work_dir() / actions.CHROME_PULL_LOCK  # another dashboard on this computer is downloading
    held.write_text(moodle_lock.my_text().replace(f"pid={os.getpid()}", "pid=1"), encoding="utf-8")
    monkeypatch.setattr(moodle_lock, "pid_alive", lambda pid: True)
    fake = FakeDownloader(actions.moodle_ingest.downloads_dir())
    monkeypatch.setattr(actions, "_make_downloader", lambda: fake)
    with pytest.raises(actions.UserError, match="משיכה אחת בכל פעם"):
        actions.pull(root, COURSE, HW)
    assert fake.calls == []  # Chrome was never asked
    held.unlink()
    assert "tmp" in str(actions._work_dir()).lower() or "pytest" in str(actions._work_dir()).lower()


def test_a_pull_without_folders_is_explained_in_hebrew(root, monkeypatch):
    def flat(*a, **k):
        raise ValueError("The download is incomplete or broken (not in a folder per student: 76 files)")
    monkeypatch.setattr("moodle.ingest.ingest", flat)
    with pytest.raises(actions.UserError, match="בלי תיקייה לכל סטודנט"):
        actions.pull(root, COURSE, HW)


def test_the_site_dates_every_kind_of_kept_download(root):
    """ingest keeps every download as "Moodle download <stamp>" (a ZIP, or a folder of parts); the site shows when."""
    from moodle import ingest, status
    a = actions.find_assignment(root, COURSE, HW)
    for p in a.dir.glob(f"{paths.DOWNLOAD_PREFIX} *"):
        p.unlink()
    (a.dir / f"{paths.DOWNLOAD_PREFIX} 2026-10-22 09-30.zip").write_bytes(b"old name, to the minute")
    stamp = ingest._free_stamp(a.dir)  # what ingest names the next one
    (a.dir / f"{paths.DOWNLOAD_PREFIX} {stamp}").mkdir()  # in parts
    again = ingest._free_stamp(a.dir)
    assert again == f"{stamp} (2)"
    (a.dir / f"{paths.DOWNLOAD_PREFIX} {again}.zip").write_bytes(b"same second")
    (a.dir / f"{paths.DOWNLOAD_PREFIX} 2026-10-23 08-00-00 (incomplete).zip").write_bytes(b"not a kept download")
    times = actions._downloads(a)
    assert len(times) == 3 and times[0] == "2026-10-22T09:30" and times == sorted(times)
    assert actions._last_download(a) == times[-1] != "2026-10-22T09:30"
    assert len(status.status(a.dir)["downloads"]) == 4  # moodle status lists the folder of parts too


def test_a_local_copy_pulls_too(tmp_path, monkeypatch):
    """תיקיית מערכת מקומית (לא בתוך YallaLinearit המסונכרנת) מושכת כמו כל מחשב אחר: אורי, בעל המשיכה, מושך
    מהמחשב שלו (2026-10-29). טבלת המפתח של התיקייה שמושכים אליה היא זו שקובעת."""
    local = tmp_path / "Exercise Checking System"
    (local / COURSE).mkdir(parents=True)
    monkeypatch.setenv("ASSIGNMENT_DATA", str(local))     # actions.pull points it at the folder it pulls into: undone with the test, not left for the next one
    seen = {}

    def fake_ingest(assignment_id, zip_path=None, course=None, name=None, **_):
        seen["id"], seen["dir"] = assignment_id, paths.find_assignment(assignment_id)
        return []

    monkeypatch.setattr("moodle.ingest.ingest", fake_ingest)
    actions.pull(local, COURSE, "Assignment 3", moodle_id="3453769")
    assert seen == {"id": "3453769", "dir": local / COURSE / "Assignment 3"}


def test_the_site_dates_pulls_from_the_pull_log_and_old_kept_zips(root):
    from moodle import ingest
    a = actions.find_assignment(root, COURSE, HW)
    (a.dir / paths.PULL_LOG).write_text("pulled_at,by,students,new,files,parts\n"
                                        "2026-10-23T10:55:07,ori34 (OriLaptop),14,10,14,1\n", encoding="utf-8-sig")
    assert ingest.pulls(a.dir) == ["2026-10-23T10:55:07"]
    times = actions._downloads(a)
    assert times[-1] == "2026-10-23T10:55" and "2026-10-21T16:28" in times  # the fixture's old ZIP still counts


# ---------- משיכה חוזרת: רק מה שהשתנה, ומועד ההגשה ממודל ----------
class RecordingDownloader(FakeDownloader):
    def __init__(self, downloads):
        super().__init__(downloads)
        self.infos = []

    def download(self, info):
        self.infos.append(info)
        return super().download(info)


def _log_a_pull(a_dir, when="2026-10-25T00:07:00"):
    (a_dir / paths.PULL_LOG).write_text("pulled_at,by,students,new,files,parts\n"
                                        f"{when},מתן (PC),3,3,3,15\n", encoding="utf-8-sig")


def test_a_pull_after_a_pull_asks_moodle_only_for_what_changed(root, monkeypatch):
    from datetime import datetime
    monkeypatch.setattr("moodle.ingest.ingest", lambda *a, **k: folder_view.Assignment(root / COURSE / HW).key_rows())
    fake = RecordingDownloader(actions.moodle_ingest.downloads_dir())
    monkeypatch.setattr(actions, "_make_downloader", lambda: fake)
    actions.pull(root, COURSE, HW)
    assert "since" not in fake.infos[-1]                       # no pull logged yet: everyone
    _log_a_pull(root / COURSE / HW)
    for p in actions.moodle_ingest.downloads_dir().iterdir():
        p.unlink()
    actions.pull(root, COURSE, HW)
    an_hour_before = int(datetime(2026, 10, 24, 23, 7).timestamp() * 1000)
    assert fake.infos[-1]["since"] == an_hour_before           # what changed since an hour before the last pull
    for p in actions.moodle_ingest.downloads_dir().iterdir():
        p.unlink()
    actions.pull(root, COURSE, HW, full=True)
    assert "since" not in fake.infos[-1]                       # "pull everything again"


class CappedDownloader(FakeDownloader):
    """Moodle with a cap: the list says what was asked for (limit) and how many there were (available)."""

    def __init__(self, downloads, available=3):
        super().__init__(downloads)
        self.infos, self.available = [], available

    def download(self, info):
        self.infos.append(info)
        limit = info.get("limit", 0)
        stem = f"214193210120271-הגשה 0-{info['id']}"
        listed = {"users": self.available, "changed": min(limit, self.available) if limit else self.available,
                  "since": info.get("since", 0), "limit": limit, "available": self.available, "parts": 0, "empty": 0,
                  "failed": [], "files": []}
        (self.downloads / f"{stem}.json").write_text(json.dumps(listed), encoding="utf-8")
        return {"status": "started", "message": "ok", "users": self.available, "parts": 0}


def test_a_capped_pull_says_so_and_the_next_pull_asks_for_everyone(root, monkeypatch, tmp_path):
    """A pull cut to N students left others out: the log marks it, and the next pull is not "only what changed since"
    (those left out would never come), until a complete pull is logged."""
    from datetime import datetime
    a_dir = root / COURSE / HW
    monkeypatch.setattr("moodle.ingest.ingest", lambda *a, **k: folder_view.Assignment(a_dir).key_rows())
    fake = CappedDownloader(actions.moodle_ingest.downloads_dir(), available=9)
    monkeypatch.setattr(actions, "_make_downloader", lambda: fake)
    _log_a_pull(a_dir, "2026-10-24T09:00:00")                          # an earlier complete pull
    rep = actions.pull(root, COURSE, HW, limit=4)
    assert fake.infos[-1]["limit"] == 4 and "since" in fake.infos[-1]  # the cap comes on top of "only what changed"
    assert any("הוגבלה ל-4 הגשות מתוך 9" in n for n in rep["notes"])
    # ingest was faked, so the log row is written by hand the way ingest does it from the list
    actions.moodle_ingest.log_pull(a_dir, folder_view.Assignment(a_dir).key_rows(), set(), 1, partial=4)
    header = (a_dir / paths.PULL_LOG).read_text(encoding="utf-8-sig").splitlines()
    assert header[0].endswith(",partial") and header[1].endswith(",15,") and header[-1].endswith(",4")  # old row kept
    assert len(actions.moodle_ingest.pulls(a_dir)) == 2 and len(actions.moodle_ingest.pulls(a_dir, complete_only=True)) == 1
    for p in actions.moodle_ingest.downloads_dir().iterdir():
        p.unlink()
    actions.pull(root, COURSE, HW)
    assert fake.infos[-1]["since"] == int(datetime(2026, 10, 24, 8, 0).timestamp() * 1000)  # the complete pull, not the cut
    assert "limit" not in fake.infos[-1]
    only_cut = tmp_path / "only-cut"
    only_cut.mkdir()
    actions.moodle_ingest.log_pull(only_cut, folder_view.Assignment(a_dir).key_rows(), set(), 1, partial=4)
    assert actions.moodle_ingest.pulls(only_cut, complete_only=True) == []                    # nothing complete: everyone


def test_partial_of_reads_the_cap_from_the_list(tmp_path):
    cut = tmp_path / "x-1.json"
    cut.write_text(json.dumps({"limit": 5, "available": 9}), encoding="utf-8")
    assert actions.moodle_ingest.partial_of(cut) == 5
    cut.write_text(json.dumps({"limit": 5, "available": 3}), encoding="utf-8")   # fewer than the cap: nothing was left out
    assert actions.moodle_ingest.partial_of(cut) == 0
    cut.write_text(json.dumps({"limit": 0, "available": 9}), encoding="utf-8")
    assert actions.moodle_ingest.partial_of(cut) == 0
    assert actions.moodle_ingest.partial_of(tmp_path / "gone.json", None) == 0


@pytest.mark.parametrize("sent, expect", [(30, 30), (0, None), (-3, None), ("30", None), (True, None), (2.5, None)])
def test_the_server_passes_only_a_whole_positive_cap(root, server, monkeypatch, sent, expect):
    seen = {}

    def fake_pull(r, course, assignment, **kwargs):
        seen.update(kwargs)
        return {"summary": "x", "result": {"total": 0, "new": 0, "files": 0}, "notes": []}

    monkeypatch.setattr(actions, "pull", fake_pull)
    st, _ = call(server, "POST", "/api/pull", {"course": COURSE, "assignment": HW, "limit": sent}, {"X-Assignment-Checker": "1"})
    assert st == 200 and seen.get("limit") == expect
    seen.clear()
    call(server, "POST", "/api/pull", {"course": COURSE, "assignment": HW, "limit": 30, "full": True}, {"X-Assignment-Checker": "1"})
    assert "limit" not in seen and seen["full"] is True                 # "pull everything again" ignores the cap


class NothingChanged:
    """Moodle when nobody submitted since the last pull: no parts, only the list, with the due date it read."""

    def __init__(self, downloads, due="2026-10-26T23:59:00"):
        self.downloads, self.due = downloads, due

    def download(self, info):
        listed = {"users": 3, "changed": 0, "since": info.get("since", 0), "due": self.due, "parts": 0, "empty": 0,
                  "failed": [], "files": []}
        (self.downloads / f"214193210120271-הגשה 0-{info['id']}.json").write_text(json.dumps(listed), encoding="utf-8")
        return {"status": "started", "message": "ok", "users": 3, "parts": 0}


def test_nothing_changed_touches_nothing_logs_the_pull_and_saves_the_due_date(root, monkeypatch):
    a_dir = root / COURSE / HW
    _log_a_pull(a_dir)
    info = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    info["due"] = "2026-10-24T23:59:00+02:00"                  # Moodle moved it two days (an extension for everyone)
    (a_dir / paths.INFO).write_text(json.dumps(info), encoding="utf-8")
    before = {p.name: p.read_bytes() for p in (a_dir / paths.TO_GRADE).iterdir()}
    key_before = (a_dir / paths.KEY).read_bytes()
    monkeypatch.setattr(actions, "_make_downloader", lambda: NothingChanged(actions.moodle_ingest.downloads_dir()))
    rep = actions.pull(root, COURSE, HW)
    assert rep["changed"] == 0 and rep["result"]["new"] == 0 and "שום הגשה לא השתנתה" in rep["notes"][0]
    assert {p.name: p.read_bytes() for p in (a_dir / paths.TO_GRADE).iterdir()} == before
    assert (a_dir / paths.KEY).read_bytes() == key_before
    assert len(actions.moodle_ingest.pulls(a_dir)) == 2         # logged: the next pull asks from here on
    assert list(actions.moodle_ingest.downloads_dir().iterdir()) == []
    assert paths.read_info(a_dir)["due"] == "2026-10-26T23:59:00"


def test_a_due_date_moodle_did_not_give_changes_nothing(root, monkeypatch):
    a_dir = root / COURSE / HW
    _log_a_pull(a_dir)
    due = paths.read_info(a_dir)["due"]
    for bad in (None, "next Monday"):
        monkeypatch.setattr(actions, "_make_downloader", lambda: NothingChanged(actions.moodle_ingest.downloads_dir(), bad))
        actions.pull(root, COURSE, HW)
    assert paths.read_info(a_dir)["due"] == due


def test_state_reports_the_rubric_pdf_and_the_site_can_open_it(root, server):
    ped = root / COURSE / HW / paths.PEDAGOGY[1]
    (ped / "Working notes").mkdir(parents=True)
    (ped / "Rubric.pdf").write_bytes(b"%PDF-1.4 rubric")
    (ped / "Rubric.md").write_text("# a\n\n> rendered from `rubric.json`\n\n| q | pts |\n|---|---|\n| 11 | 20 |\n", encoding="utf-8")
    (ped / "Working notes" / "Rubric PDF changelog.md").write_text(
        "# log\n\n- round 0: built.\n- round 1: remarks applied.\n- approved (Ori).\n", encoding="utf-8")
    _, state = call(server, "GET", "/api/state")
    r = hw(state)["rubricFile"]
    assert r["pdf"] and r["md"] == "rendered" and r["approved"] and r["rounds"] == 2 and r["path"].endswith("/Rubric.pdf")
    st, data = call(server, "GET", f"/api/file?path={quote(r['path'])}")
    assert st == 200 and data[:4] == b"%PDF"
    assert call(server, "GET", f"/api/file?path={quote(r['path'][:-4] + '.md')}")[0] == 404  # only the PDF leaves the folder


def test_state_says_when_there_is_no_rubric_pdf(root, server):
    _, state = call(server, "GET", "/api/state")
    assert hw(state)["rubricFile"] == {"pdf": False, "pdfAt": None, "path": None, "md": None, "approved": False, "rounds": 0}
