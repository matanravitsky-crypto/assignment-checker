"""The site's upload with the script a person pastes into Moodle's console: the server gives the script, hands each
ZIP of the confirmed batch to it and logs what Moodle answered. Claude opens nothing (actions.start_send by_script,
dashboard/script_upload.py). The "browser" here is a thread that asks the server what the real script asks."""
import csv
import hashlib
import http.client
import io
import json
import re
import threading
import time

import pytest

from dashboard import actions, script_upload, web_server
from moodle import ingest, paths, send_grades, upload_log

from tests.dashboard.helpers import BODY, COURSE, HDR, HW, MID, call, mark

MOODLE = {"Origin": web_server.MOODLE_ORIGIN}


@pytest.fixture(autouse=True)
def no_claude(monkeypatch):
    monkeypatch.setattr(actions, "_make_driver", lambda: pytest.fail("an upload by script started Claude"))
    monkeypatch.setattr(actions, "require_moodle", lambda *a, **k: pytest.fail("an upload by script checked Chrome"))


def start(server, root, numbers=("0001", "0002"), **more):
    """Prepare and confirm a batch by script. Returns (the start answer, the run's token)."""
    mark(root, *numbers)
    st, batch = call(server, "POST", "/api/upload/prepare", {**BODY, "byScript": True}, HDR)
    assert st == 200, batch
    assert batch["by_script"] is True
    st, rep = call(server, "POST", "/api/upload/start", {**BODY, "batchId": batch["id"], "byScript": True, **more}, HDR)
    assert st == 202, rep
    return rep, re.search(r'TOKEN = "([\w-]+)"', rep["script"]).group(1)


def ask(server, path, token, body=None, headers=MOODLE):
    """One call of the script, as the browser makes it from Moodle's page: no site header, its Origin, the token."""
    conn = http.client.HTTPConnection("127.0.0.1", server, timeout=30)
    data = json.dumps(body).encode() if body is not None else None
    conn.request("POST" if body is not None else "GET", f"/api/upload/script/{path}{'&' if '?' in path else '?'}token={token}",
                 body=data, headers={"Host": f"localhost:{server}", "Content-Type": "text/plain", **headers})
    r = conn.getresponse()
    raw = r.read()
    kind = r.getheader("Content-Type", "")
    return r.status, (json.loads(raw) if kind.startswith("application/json") else raw), dict(r.getheaders())


SHEET = ("Identifier,Full name,Grade,Feedback comments\r\nParticipant 1002,x,,\r\nParticipant 1001,y,,\r\n"
         "Participant 1003,z,,\r\n").encode("utf-8-sig")
IMPORTED = lambda job: {"status": "imported", "numbers": [job["expected"]]}
CONFIRMED = lambda job: {"status": "dry_run_ok" if job["dry_run"] else "imported", "preview": job["expected"], "numbers": [job["expected"]]}


def post_sheet(server, token, data, headers=MOODLE):
    """The worksheet as the script hands it over: the file itself, as text/plain (no preflight from Moodle's page)."""
    conn = http.client.HTTPConnection("127.0.0.1", server, timeout=30)
    conn.request("POST", f"/api/upload/script/worksheet?token={token}", body=data,
                 headers={"Host": f"localhost:{server}", "Content-Type": "text/plain", **headers})
    r = conn.getresponse()
    raw = r.read()
    return r.status, (json.loads(raw) if r.getheader("Content-Type", "").startswith("application/json") else raw)


def two_grades(root):
    (root / COURSE / HW / paths.GRADES).write_text("number,grade,feedback\n0001,90,ok\n0002,75,\n", encoding="utf-8")


def browser(server, token, answer, sheet=SHEET, grades=CONFIRMED, verify=None):
    """The script's loop: take each ZIP, check it is the one promised, and report `answer(job)`. Returns the jobs."""
    jobs = []
    end = time.time() + 10
    while time.time() < end:
        st, job, _ = ask(server, "next", token)
        assert st == 200
        if job["state"] == "done":
            jobs.append(job)
            break
        if job["state"] == "verify":  # after the upload: what Moodle holds, as the script read it
            jobs.append(job)
            said = {"status": "verified", "rows": verify()} if verify else {"status": "error", "message": "לא נקרא"}
            assert ask(server, "result", token, {"name": "verify", **said})[1] == {"ok": True}
            continue
        if job["state"] == "worksheet":
            jobs.append(job)
            if callable(sheet):  # the second worksheet of a run is the one the check reads
                assert post_sheet(server, token, sheet()) == (200, {"ok": True})
            elif isinstance(sheet, dict):  # Moodle gave no worksheet: the script says why
                assert ask(server, "result", token, {"name": "worksheet", **sheet})[1] == {"ok": True}
            else:
                assert post_sheet(server, token, sheet) == (200, {"ok": True})
            continue
        if job["state"] == "grades":
            st, data, _ = ask(server, f"zip?name={job['name'].replace(' ', '%20')}", token)
            assert st == 200 and hashlib.sha256(data).hexdigest() == job["sha256"]
            job["rows"] = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
            jobs.append(job)
            assert ask(server, "result", token, {"name": job["name"], **grades(job)})[1] == {"ok": True}
            continue
        if job["state"] != "zip":
            time.sleep(0.02)
            continue
        st, data, _ = ask(server, f"zip?name={job['name'].replace(' ', '%20')}", token)
        assert st == 200 and len(data) == job["size"] and hashlib.sha256(data).hexdigest() == job["sha256"]
        jobs.append(job)
        assert ask(server, "result", token, {"name": job["name"], **answer(job)})[1] == {"ok": True}
    return jobs


def idle():
    end = time.time() + 10
    while actions.send_status()["running"] and time.time() < end:
        time.sleep(0.01)
    return actions.send_status()


def logged(root):
    return upload_log.last_hashes(root / COURSE / HW)


def test_the_site_gets_the_script_and_the_upload_waits_for_it(root, server):
    rep, token = start(server, root)
    assert rep["url"].endswith(f"view.php?id={MID}&action=grading")
    assert f'const ID = "{MID}"' in rep["script"] and f'"http://127.0.0.1:{server}"' in rep["script"] and '"https://bodek-hacham.vercel.app"' in rep["script"]
    assert rep["running"] is True and rep["by_script"] is True and rep["script_state"] == "paste"
    assert "script" not in call(server, "GET", "/api/upload")[1]  # the token stays out of the status everyone polls
    actions.stop_send()
    assert idle()["stopped"] == "user" and not logged(root)  # cancelled before anything was taken: may be resumed


def test_every_zip_goes_through_the_script_and_into_the_log(root, server):
    _, token = start(server, root)
    jobs = browser(server, token, lambda job: {"status": "imported", "numbers": [0, job["expected"], job["expected"]]})
    done = idle()
    assert done["stopped"] is None and done["done"] == done["total"] == 1
    assert [j["state"] for j in jobs] == ["zip", "worksheet", "verify", "done"] and jobs[0]["expected"] == 2
    assert jobs[-1]["ok"] is False  # everything went up, and the check against Moodle did not run: not a green bar
    assert sorted(logged(root)) == ["0001.pdf", "0002.pdf"]


def test_only_the_moodle_page_with_the_token_is_answered(root, server):
    _, token = start(server, root)
    assert ask(server, "next", "x" * 32)[0] == 403  # another token
    assert ask(server, "next", token, headers={"Origin": "https://example.com"})[0] == 403  # another site
    st, job, headers = ask(server, "next", token)
    while job["state"] == "wait":  # the run has not reached its first ZIP yet
        time.sleep(0.02)
        st, job, headers = ask(server, "next", token)
    assert st == 200 and job["state"] == "zip"
    assert headers["Access-Control-Allow-Origin"] == web_server.MOODLE_ORIGIN
    assert ask(server, "zip?name=Upload%20log.csv", token)[0] == 404  # only the ZIP it holds now
    assert ask(server, "next", token)[1] == {"state": "wait"}  # a ZIP is given out once
    conn = http.client.HTTPConnection("127.0.0.1", server, timeout=30)
    conn.request("GET", "/api/health", headers={"Host": f"localhost:{server}", **MOODLE})
    assert conn.getresponse().getheader("Access-Control-Allow-Origin") is None
    ask(server, "result", token, {"name": job["name"], "status": "error", "message": "x"})
    idle()


def test_numbers_that_do_not_add_up_stop_for_a_person(root, server):
    _, token = start(server, root)
    browser(server, token, lambda job: {"status": "imported", "numbers": [1]})
    done = idle()
    assert done["stopped"] == "mismatch" and "מודל כבר ייבא" in done["message"]
    assert not logged(root)


def test_an_answer_that_was_not_read_is_never_logged(root, server):
    _, token = start(server, root)
    browser(server, token, lambda job: {"status": "unknown"})
    assert idle()["stopped"] == "mismatch" and not logged(root)


def test_a_form_the_script_does_not_know_uploads_nothing(root, server):
    _, token = start(server, root)
    jobs = browser(server, token, lambda job: {"status": "error", "message": "הטופס של מודל בנוי אחרת"})
    done = idle()
    assert done["stopped"] == "error" and "הטופס של מודל בנוי אחרת" in done["message"] and not logged(root)
    assert jobs[-1]["state"] == "done" and jobs[-1]["ok"] is False


def test_a_dry_run_imports_and_logs_nothing(root, server):
    rep, token = start(server, root, dryRun=True)
    assert rep["dry_run"] is True
    jobs = browser(server, token, lambda job: {"status": "dry_run_ok", "fields": ["id", "feedbackzip", "sesskey"]})
    done = idle()
    assert jobs[0]["dry_run"] is True and done["stopped"] is None and "בדיקה יבשה עברה" in done["message"]
    assert not logged(root)


def test_nobody_pasted(root, server, monkeypatch):
    monkeypatch.setattr(script_upload, "PASTE_WAIT_S", 0.05)
    start(server, root)
    done = idle()
    assert done["stopped"] == "error" and "לא הודבק" in done["message"] and not logged(root)


def test_a_tab_that_went_away_before_taking_the_next_zip(root, server, monkeypatch):
    monkeypatch.setattr(script_upload, "GONE_S", 0.05)
    monkeypatch.setattr(actions, "SCRIPT_MAX_ZIP_BYTES", 30)  # a ZIP per student
    mark(root, "0001", "0002")
    batch = actions.prepare_send(root, COURSE, HW, by_script=True)
    assert len(batch["zips"]) == 2
    rep = actions.start_send(root, COURSE, HW, batch["id"], by_script=True, home=["http://127.0.0.1:8765"])
    driver = actions.script_driver(re.search(r'TOKEN = "([\w-]+)"', rep["script"]).group(1))
    first = driver.next()
    while first["state"] != "zip":  # the run has not reached its first ZIP yet
        time.sleep(0.01)
        first = driver.next()
    assert driver.result({"name": first["name"], "status": "imported", "numbers": [1]}) is True
    done = idle()  # the script never asked for the second
    assert done["stopped"] == "error" and done["done"] == 1 and len(logged(root)) == 1


def test_the_message_is_read_by_its_numbers():
    assert script_upload.read_numbers([35], 35) == (35, True)
    assert script_upload.read_numbers([5, 30, 35], 35) == (35, True)  # added + updated
    assert script_upload.read_numbers([34], 35) == (34, False)
    assert script_upload.read_numbers([], 35) == (None, False)
    assert script_upload.read_numbers(["35", True, -1], 35) == (None, False)


# ---------- the grades, after the files, through the same script ----------
def test_the_grades_follow_the_files_through_the_same_script(root, server):
    two_grades(root)
    _, token = start(server, root)
    jobs = browser(server, token, IMPORTED)
    done = idle()
    assert [j["state"] for j in jobs] == ["zip", "worksheet", "grades", "worksheet", "verify", "done"]
    assert (done["stopped"], done["phase"], done["grades_status"], done["grades_sent"]) == (None, "verify", "done", 2)
    # filled by participant id, never by row order; the student with no grade here stays empty
    assert {r[0]: r[2] for r in jobs[2]["rows"][1:]} == {"Participant 1001": "90", "Participant 1002": "75", "Participant 1003": ""}
    assert jobs[2]["expected"] == 2 and jobs[2]["dry_run"] is False
    assert [r["number"] for r in send_grades.read_log(root / COURSE / HW)] == ["0001", "0002"]
    assert not list(ingest.downloads_dir().glob("*.csv"))  # Moodle's sheet (names) never lands in Downloads
    assert actions._script._inbox is None  # and the run's own copy of it is gone


def test_a_confirmation_page_that_does_not_match_changes_no_grade(root, server):
    two_grades(root)
    _, token = start(server, root)
    browser(server, token, IMPORTED, grades=lambda job: {"status": "mismatch", "preview": 1})
    done = idle()
    assert done["stopped"] == "mismatch" and "הקבצים עלו" in done["message"] and "שום ציון לא השתנה" in done["message"]
    assert sorted(logged(root)) == ["0001.pdf", "0002.pdf"] and not send_grades.read_log(root / COURSE / HW)


def test_a_confirmation_the_script_sent_and_could_not_read_is_not_logged(root, server):
    two_grades(root)
    _, token = start(server, root)
    browser(server, token, IMPORTED, grades=lambda job: {"status": "unknown"})
    done = idle()
    assert done["stopped"] == "error" and "העלאה חוזרת של אותם ציונים בטוחה" in done["message"]
    assert not send_grades.read_log(root / COURSE / HW)


def test_an_assignment_without_the_grading_worksheet_says_so(root, server):
    two_grades(root)
    _, token = start(server, root)
    jobs = browser(server, token, IMPORTED, sheet={"status": "not_enabled"})
    done = idle()
    assert [j["state"] for j in jobs] == ["zip", "worksheet", "done"] and jobs[-1]["ok"] is False
    assert done["stopped"] == "not_enabled" and "Offline grading worksheet" in done["message"]
    assert sorted(logged(root)) == ["0001.pdf", "0002.pdf"]


def test_the_grades_button_alone_gives_the_script_too(root, server):
    two_grades(root)
    _, token = start(server, root)
    browser(server, token, IMPORTED, sheet={"status": "not_enabled"})  # the files went up, the grades did not
    idle()
    st, rep = call(server, "POST", "/api/grades/start", {**BODY, "byScript": True}, HDR)
    assert st == 202 and rep["by_script"] is True and rep["script_state"] == "paste" and rep["phase"] == "grades"
    token = re.search(r'TOKEN = "([\w-]+)"', rep["script"]).group(1)
    jobs = browser(server, token, IMPORTED)
    done = idle()
    assert [j["state"] for j in jobs] == ["worksheet", "grades", "worksheet", "verify", "done"]
    assert (done["stopped"], done["grades_status"], done["grades_sent"]) == (None, "done", 2)


def test_a_worksheet_is_taken_only_when_the_run_waits_for_one(root, server):
    two_grades(root)
    _, token = start(server, root)
    assert post_sheet(server, "x" * 32, SHEET)[0] == 403
    assert post_sheet(server, token, SHEET, headers={"Origin": "https://example.com"})[0] == 403
    assert post_sheet(server, token, SHEET) == (200, {"ok": False})  # the run is at its ZIP, not at the worksheet
    assert post_sheet(server, token, b"")[0] == 400
    browser(server, token, IMPORTED)
    assert idle()["stopped"] is None


def test_a_dry_run_of_the_grades_stops_at_the_confirmation_page(root, server):
    two_grades(root)
    _, token = start(server, root)
    browser(server, token, IMPORTED, sheet={"status": "not_enabled"})
    idle()
    st, rep = call(server, "POST", "/api/grades/start", {**BODY, "byScript": True, "dryRun": True}, HDR)
    token = re.search(r'TOKEN = "([\w-]+)"', rep["script"]).group(1)
    jobs = browser(server, token, IMPORTED)
    done = idle()
    assert jobs[1]["state"] == "grades" and jobs[1]["dry_run"] is True
    assert done["stopped"] is None and done["grades_status"] == "dry_run_ok"
    assert not send_grades.read_log(root / COURSE / HW)


def test_a_zip_moodle_lists_fewer_files_of_goes_up_and_the_run_says_how_many(root, server):
    _, token = start(server, root)
    browser(server, token, lambda job: {"status": "imported", "numbers": [], "preview": job["expected"] - 1})
    done = idle()
    assert done["stopped"] is None and "מודל לא קיבל 1 קבצים: Graded - part 01.zip (1)" in done["message"]
    assert sorted(logged(root)) == ["0001.pdf", "0002.pdf"]


# ---------- the check against Moodle after the upload (moodle/moodle_verify.py) ----------
def in_moodle(root, change=lambda rows: None):
    """What the script would read from Moodle after an upload that went right: (the worksheet, the table's rows)."""
    a = root / COURSE / HW
    key = list(csv.DictReader(open(a / paths.KEY, encoding="utf-8-sig", newline="")))
    sent, grades = upload_log.last_hashes(a), send_grades.last_sent(a)
    sheet = "Identifier,Full name,Email address,Grade\r\n"
    rows = {}
    for r in key:
        sub = a / paths.TO_GRADE / r["anon_file"]
        mine = {"sha256": hashlib.sha256(sub.read_bytes()).hexdigest(), "size": sub.stat().st_size}
        if r["number"] in rows:  # a second file of the same student
            rows[r["number"]]["submission"].append(mine)
            continue
        mail = f"s{r['participant_id']}@x.il"
        sheet += f"Participant {r['participant_id']},x,{mail},{grades.get(r['number'], ('',))[0]}\r\n"
        up = sent.get(r["number"] + ".pdf")
        rows[r["number"]] = {"email": mail, "feedback": [{"sha256": up, "size": 1}] if up else [], "submission": [mine]}
    change(rows)
    return sheet.encode("utf-8-sig"), list(rows.values())


def test_after_the_upload_moodle_is_read_back_and_compared(root, server):
    two_grades(root)
    _, token = start(server, root)
    sheets = iter([lambda: SHEET, lambda: in_moodle(root)[0]])
    jobs = browser(server, token, IMPORTED, sheet=lambda: next(sheets)(), verify=lambda: in_moodle(root)[1])
    assert [j["state"] for j in jobs][-3:] == ["worksheet", "verify", "done"] and jobs[-1]["ok"] is True
    done = idle()
    assert done["stopped"] is None and done["verify"]["ok"] is True and done["verify"]["complete"] is True
    assert done["verify"]["files"]["ok"] == 2 and done["verify"]["grades"]["ok"] == 2 and done["verify"]["submissions"]["same"] == 2
    saved = json.loads((root / COURSE / HW / paths.UPLOAD_VERIFICATION).read_text(encoding="utf-8"))
    assert saved["files"]["ok"] == ["0001", "0002"] and "@" not in json.dumps(saved)


def test_a_file_that_sits_with_another_student_turns_the_run_red(root, server):
    two_grades(root)
    _, token = start(server, root)

    def swapped(rows):
        rows["0001"]["feedback"], rows["0002"]["feedback"] = rows["0002"]["feedback"], rows["0001"]["feedback"]
    sheets = iter([lambda: SHEET, lambda: in_moodle(root)[0]])
    jobs = browser(server, token, IMPORTED, sheet=lambda: next(sheets)(), verify=lambda: in_moodle(root, swapped)[1])
    done = idle()
    assert jobs[-1]["ok"] is False and done["stopped"] == "mismatch"
    assert done["verify"]["ok"] is False and done["verify"]["wrong_student"] == 2
    assert "קובץ אצל סטודנט אחר: 2" in done["message"]


def test_a_file_moodle_left_out_goes_up_again_in_the_same_run(root, server):
    """One paste, end to end: Moodle did not keep 0002 the first time; the run sends it again by itself and checks
    everyone again, and only then is the bar green."""
    two_grades(root)
    _, token = start(server, root)
    sheets = iter([lambda: SHEET] + [lambda: in_moodle(root)[0]] * 5)
    checks = []

    def moodle_now():
        checks.append(1)
        drop = (lambda rows: rows["0002"].update(feedback=[])) if len(checks) == 1 else (lambda rows: None)
        return in_moodle(root, drop)[1]
    jobs = browser(server, token, IMPORTED, sheet=lambda: next(sheets)(), verify=moodle_now)
    done = idle()
    assert [j["state"] for j in jobs] == ["zip", "worksheet", "grades", "worksheet", "verify", "zip", "worksheet", "verify", "done"]
    assert jobs[5]["expected"] == 1 and jobs[-1]["ok"] is True
    assert done["stopped"] is None and done["verify"]["complete"] is True and done["verify"]["files"]["ok"] == 2
    assert all(logged(root).values())


def test_a_file_moodle_never_keeps_stops_red_with_its_number(root, server, monkeypatch):
    monkeypatch.setattr(actions, "AGAIN_ROUNDS", 1)
    two_grades(root)
    _, token = start(server, root)
    sheets = iter([lambda: SHEET] + [lambda: in_moodle(root)[0]] * 5)
    jobs = browser(server, token, IMPORTED, sheet=lambda: next(sheets)(),
                   verify=lambda: in_moodle(root, lambda rows: rows["0002"].update(feedback=[]))[1])
    done = idle()
    assert [j["state"] for j in jobs].count("zip") == 2 and jobs[-1]["ok"] is False
    assert done["verify"]["ok"] is True and done["verify"]["complete"] is False and done["verify"]["files"]["missing"] == 1
    assert "0002" in (root / COURSE / HW / paths.UPLOAD_VERIFICATION_REPORT).read_text(encoding="utf-8")
    assert logged(root)["0002.pdf"] == "" and logged(root)["0001.pdf"]  # it waits for the next upload


def test_a_check_that_could_not_run_says_so_and_is_not_a_pass(root, server):
    two_grades(root)
    _, token = start(server, root)
    browser(server, token, IMPORTED)
    done = idle()
    assert done["verify"]["ok"] is None and "הווידוא מול מודל לא רץ" in done["message"]
    assert sorted(logged(root)) == ["0001.pdf", "0002.pdf"]


def test_the_check_alone_reads_and_uploads_nothing(root, server):
    two_grades(root)
    _, token = start(server, root)
    browser(server, token, IMPORTED)
    idle()
    st, rep = call(server, "POST", "/api/upload/verify/start", BODY, HDR)
    assert st == 202 and rep["phase"] == "verify"
    token = re.search(r'TOKEN = "([\w-]+)"', rep["script"]).group(1)
    jobs = browser(server, token, lambda job: pytest.fail("the check asked for a ZIP"),
                   sheet=lambda: in_moodle(root)[0], verify=lambda: in_moodle(root)[1])
    assert [j["state"] for j in jobs] == ["worksheet", "verify", "done"]
    assert idle()["verify"]["complete"] is True


def test_with_a_permissions_list_the_script_is_still_let_in_by_its_token_alone(root, server, monkeypatch):
    """With a permissions list on (dashboard/permissions.py), the script's questions still come with no sign-in key: from
    Moodle's page, or passed on by the site's tab (website/app.js and website/new/screens/review/upload-run.js, the "message" listener, which
    send no X-Session). The run's token is their key, as for the POSTs worksheet and result that never reach the gate."""
    from dashboard import auth, permissions
    from moodle import access
    monkeypatch.setattr(web_server, "_sessions", auth.Sessions())
    access.init(root, "lecturer@example.com", "מרצה לדוגמה")
    who = {**HDR, permissions.HEADER: web_server._sessions.open("lecturer@example.com")[0]}
    mark(root, "0001", "0002")
    st, batch = call(server, "POST", "/api/upload/prepare", {**BODY, "byScript": True}, who)
    assert st == 200, batch
    st, rep = call(server, "POST", "/api/upload/start", {**BODY, "batchId": batch["id"], "byScript": True}, who)
    assert st == 202, rep
    token = re.search(r'TOKEN = "([\w-]+)"', rep["script"]).group(1)
    assert ask(server, "next", "x" * 32)[0] == 403  # without the run's token: nothing
    assert ask(server, "next", "x" * 32, headers={})[0] == 403
    for _ in range(100):  # passed on by the site's tab: same origin, no Origin header and no sign-in key
        st, job, _ = ask(server, "next", token, headers={})
        assert st == 200, job
        if job.get("name"):
            break
        time.sleep(0.05)
    assert job.get("name"), job
    st, data, _ = ask(server, f"zip?name={job['name'].replace(' ', '%20')}", token, headers={})
    assert st == 200 and data[:2] == b"PK"
    assert call(server, "POST", "/api/upload/stop", {}, who)[0] == 200


def test_one_file_that_differs_does_not_leave_the_missing_ones_out(root, server):
    """Calculus 7, 2027-01-01: one file looked different, so 14 that Moodle dropped waited for a second paste."""
    two_grades(root)
    _, token = start(server, root)
    sheets = iter([lambda: SHEET] + [lambda: in_moodle(root)[0]] * 5)
    checks = []

    def moodle_now():
        checks.append(1)

        def change(rows):
            rows["0001"]["feedback"] = [{"sha256": "f" * 64, "size": 1}]
            if len(checks) == 1:
                rows["0002"]["feedback"] = []
        return in_moodle(root, change)[1]
    jobs = browser(server, token, IMPORTED, sheet=lambda: next(sheets)(), verify=moodle_now)
    done = idle()
    assert [j["state"] for j in jobs].count("zip") == 2 and [j.get("submissions") for j in jobs if j["state"] == "verify"] == [True, False]
    assert done["stopped"] == "mismatch" and jobs[-1]["ok"] is False  # the one that differs is still for a person
    assert done["verify"]["files"]["missing"] == 0 and done["verify"]["files"]["different"] == 1
    assert done["verify"]["submissions"]["same"] == 2  # from the run's first check


def test_the_window_lists_zeros_no_person_approved(root):
    two_grades(root)
    mark(root, "0001", "0002")
    path = next((root / COURSE / HW).glob("Grades by *.csv"), root / COURSE / HW / "Grades.csv")
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["grade"] = "0"
        r["approved"] = "someone" if r["number"] == "0001" else ""
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys([*rows[0], "approved"])))
        w.writeheader()
        w.writerows(rows)
    assert actions.prepare_send(root, COURSE, HW, by_script=True)["zeros"] == ["0002"]
