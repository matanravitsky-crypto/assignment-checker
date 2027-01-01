"""The two scripts a person pastes into Moodle's console, run for real: a headless Chrome opens the grading page of a
pretend Moodle (tests/dashboard/pretend_moodle.py), the script itself runs in it, and the system of the test answers it through
the site's own tab, as on a teammate's computer. Each test is something that happened against BGU Moodle
(CLAUDE.md, "What the first real run showed") or that the scripts promise. Skipped where there is no Chrome or Edge."""
import json
import threading
import time

import pytest

from dashboard import actions, web_server
from moodle import console_script, ingest, paths, upload_log

from tests.dashboard.helpers import BODY, COURSE, HDR, HW, MID, call, mark
from tests.dashboard import pretend_moodle
from tests.dashboard.pretend_moodle import Browser, PretendMoodle, Student, find_browser

pytestmark = pytest.mark.skipif(not find_browser(), reason="needs Chrome or Edge")


@pytest.fixture(autouse=True)
def no_claude(monkeypatch):
    monkeypatch.setattr(actions, "_make_driver", lambda: pytest.fail("an upload by script started Claude"))
    monkeypatch.setattr(actions, "require_moodle", lambda *a, **k: pytest.fail("an upload by script checked Chrome"))


@pytest.fixture
def moodle(root, monkeypatch):
    m = PretendMoodle.of_assignment(root / COURSE / HW, MID)
    monkeypatch.setattr(web_server, "MOODLE_ORIGIN", m.origin)  # the site's tab answers only Moodle's own page
    yield m
    m.close()


@pytest.fixture
def chrome(tmp_path):
    opened = []

    def open_(url):
        opened.append(Browser(url, tmp_path / f"profile {len(opened)}"))
        return opened[-1]
    yield open_
    for b in opened:
        b.close()


def a_dir(root):
    return root / COURSE / HW


def two_grades(root):
    (a_dir(root) / paths.GRADES).write_text("number,grade,feedback\n0001,90,ok\n0002,75,\n", encoding="utf-8")


def start(server, root, numbers=("0001", "0002"), **more):
    mark(root, *numbers)
    st, batch = call(server, "POST", "/api/upload/prepare", {**BODY, "byScript": True}, HDR)
    assert st == 200, batch
    st, rep = call(server, "POST", "/api/upload/start", {**BODY, "batchId": batch["id"], "byScript": True, **more}, HDR)
    assert st == 202, rep
    return rep["script"]


def idle(seconds=90):
    end = time.time() + seconds
    while actions.send_status()["running"] and time.time() < end:
        time.sleep(0.05)
    return actions.send_status()


def test_one_paste_uploads_the_files_and_the_grades_and_checks_them_in_moodle(root, server, moodle, chrome):
    two_grades(root)
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["stopped"] is None, (done, moodle.bars())
    assert moodle.imports == [{"files": 2, "took": 2}] and moodle.grade_runs == [2]
    assert moodle.student("1001").feedback["feedback.pdf"] == (a_dir(root) / paths.MARKED / "0001.pdf").read_bytes()
    assert float(moodle.student("1001").grade) == 90 and float(moodle.student("1002").grade) == 75
    assert done["verify"]["ok"] is True and done["verify"]["complete"] is True
    moodle.wait(lambda: moodle.last().get("upload") == "ended")
    assert moodle.last()["colour"] == "rgb(30, 123, 52)"  # green only after the check against Moodle
    assert sorted(upload_log.last_hashes(a_dir(root))) == ["0001.pdf", "0002.pdf"]


GREEN, RED = "rgb(30, 123, 52)", "rgb(179, 38, 30)"


def ended(moodle):
    """The bar the person is left with, once the script has stopped."""
    moodle.wait(lambda: moodle.last().get("upload") == "ended")
    return moodle.last()


def test_moodle_lists_fewer_files_than_the_zip_holds_and_all_of_them_arrive(root, server, moodle, chrome):
    # BGU, 21.12: the confirmation page of a ZIP of 32 listed 31, and all 32 were imported. The list is not the last
    # word: the script confirms, and the check against Moodle says what is really there
    moodle.mode["listed"] = -1
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["stopped"] is None and moodle.imports == [{"files": 2, "took": 2}], (done, moodle.bars())
    assert done["verify"]["ok"] is True and done["verify"]["files"]["ok"] == 2
    assert ended(moodle)["colour"] == GREEN


def test_moodle_lists_more_files_than_the_zip_holds_and_nothing_is_imported(root, server, moodle, chrome):
    moodle.mode["listed"] = 1
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["stopped"] == "error" and "3 קבצים" in done["message"] and "יש 2" in done["message"], done
    assert moodle.imports == [] and not upload_log.last_hashes(a_dir(root))
    assert not any(f.get("confirm") == "1" for f in moodle.posts)
    assert ended(moodle)["colour"] == RED


def test_a_confirmation_page_with_no_button_is_not_confirmed(root, server, moodle, chrome):
    moodle.mode["no_confirm_button"] = True
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["stopped"] == "error" and "כפתור האישור" in done["message"], done
    assert moodle.imports == [] and not upload_log.last_hashes(a_dir(root))


def test_a_moodle_that_imports_with_no_confirmation_page_works_too(root, server, moodle, chrome):
    moodle.mode["at_once"] = True
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["stopped"] is None and moodle.imports == [{"files": 2, "took": 2}], (done, moodle.bars())
    assert done["verify"]["ok"] is True


def test_a_file_moodle_dropped_goes_up_again_by_itself_in_the_same_run(root, server, moodle, chrome):
    # BGU, 21.12: 3 of 1000 files were not there after an import that said it took them all (ZIPs 13 and 16)
    two_grades(root)
    moodle.mode["drop_once"] = {"1002"}
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["stopped"] is None, (done, moodle.bars())
    assert moodle.imports == [{"files": 2, "took": 1}, {"files": 1, "took": 1}]  # the second round: only what was missing
    assert moodle.student("1002").feedback["feedback.pdf"] == (a_dir(root) / paths.MARKED / "0002.pdf").read_bytes()
    assert done["verify"]["ok"] is True and done["verify"]["complete"] is True and done["verify"]["files"]["ok"] == 2
    assert ended(moodle)["colour"] == GREEN


def test_a_file_moodle_never_keeps_ends_red_with_its_number(root, server, moodle, chrome, monkeypatch):
    monkeypatch.setattr(actions, "AGAIN_ROUNDS", 1)
    moodle.mode["drop"] = {"1002"}
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    # nothing is with a wrong student, and not everything is there: never a green bar, and the number is named
    assert done["verify"]["complete"] is False and done["verify"]["files"]["missing"] == 1, done
    assert "לא קיבל" in done["message"]
    assert "0002" in (a_dir(root) / paths.UPLOAD_VERIFICATION_REPORT).read_text(encoding="utf-8-sig")
    assert not moodle.student("1002").feedback and len(moodle.imports) == 2
    assert ended(moodle)["colour"] == RED


def test_a_file_that_landed_with_another_student_ends_red(root, server, moodle, chrome):
    moodle.mode["swap"] = {"1001": "1003"}  # the file of 1001 is saved with 1003
    moodle.script = start(server, root, numbers=("0001",))
    chrome(moodle.grading_url)
    done = idle()
    assert done["verify"]["ok"] is False and done["verify"]["wrong_student"] == 1, done
    assert ended(moodle)["colour"] == RED
    assert len(moodle.imports) == 1  # a file with the wrong student is for a person: nothing goes up again by itself


def test_a_filter_left_on_the_grading_table_is_never_a_green_bar(root, server, moodle, chrome):
    # BGU, 21.12: with the person's filter on, the table showed 8 of 1122 students and the bar was green
    moodle.mode["filter"] = {"1001"}
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert moodle.imports == [{"files": 2, "took": 2}]
    assert done["verify"]["complete"] is False and done["verify"]["files"]["not_seen"] == 1, done
    last = ended(moodle)
    assert last["colour"] == RED and "1 מתוך 3" in last["bar"], last
    assert len(moodle.imports) == 1  # not seen is not missing: nothing is uploaded twice because of a filter


def test_grades_are_recognized_when_the_page_is_in_another_language_than_the_person(root, server, moodle, chrome):
    # BGU, 21.12: the confirmation page listed 1000 lines and none was recognized, since the words came in one
    # language and the page in another. Names in the lines carry invisible direction marks
    two_grades(root)
    moodle.mode.update(lang="en", own_lang="he", bidi=True)
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["stopped"] is None and done["grades_status"] == "done" and done["grades_sent"] == 2, (done, moodle.bars())
    assert moodle.grade_runs == [2] and float(moodle.student("1002").grade) == 75


def test_grades_go_up_with_update_even_if_newer_ticked(root, server, moodle, chrome):
    # Hebrew Moodle cannot read its own dates and skips every row as "changed since" unless this is ticked (13.12)
    two_grades(root)
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    idle()
    sent = [f for f in moodle.posts if f.get("pluginaction") == "uploadgrades" and "gradesfile" in f]
    assert sent and all(f["ignoremodified"] == "1" and f["encoding"] == "UTF-8" and f["separator"] == "comma" for f in sent)


def test_a_grades_preview_that_does_not_add_up_changes_no_grade(root, server, moodle, chrome):
    two_grades(root)
    moodle.mode["skip_lines"] = 1  # Moodle's list has one grade less than was sent
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["grades_status"] == "mismatch" and moodle.grade_runs == [], done
    assert "1 שינויי ציון" in done["message"] and "צפויים 2" in done["message"], done["message"]
    assert moodle.student("1001").grade == "" and moodle.student("1002").grade == ""
    assert moodle.imports == [{"files": 2, "took": 2}]  # the files stay in Moodle, and the message says so
    assert ended(moodle)["colour"] == RED


def test_an_assignment_without_the_grading_worksheet_gets_its_files_and_says_so(root, server, moodle, chrome):
    two_grades(root)
    moodle.mode["no_worksheet"] = True
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["grades_status"] == "not_enabled" and moodle.grade_runs == [], done
    assert moodle.imports == [{"files": 2, "took": 2}] and sorted(upload_log.last_hashes(a_dir(root))) == ["0001.pdf", "0002.pdf"]
    assert ended(moodle)["colour"] == RED


def test_an_ended_moodle_session_uploads_nothing_and_asks_to_sign_in(root, server, moodle, chrome):
    # an ended session at BGU answers nginx's "404 Not Found", not a login page
    moodle.mode["expired"] = True
    moodle.script = start(server, root)
    chrome(moodle.grading_url.replace("&action=grading", "&action=grading&x=1"))
    moodle.mode["expired"] = False  # the grading page itself was already open when the session ended
    moodle.wait(lambda: moodle.bars())
    moodle.mode["expired"] = True
    done = idle()
    assert done["stopped"] == "needs_login" and "להתחבר" in done["message"], done
    assert moodle.imports == [] and not upload_log.last_hashes(a_dir(root))


def test_a_form_moodle_changed_uploads_nothing_and_names_what_it_found(root, server, moodle, chrome):
    moodle.mode["no_upload_repo"] = True
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["stopped"] == "error" and "בנוי אחרת" in done["message"] and "feedbackzip" in done["message"], done
    assert moodle.imports == [] and not moodle.posts


def test_a_renamed_file_field_is_still_found_by_the_picker(root, server, moodle, chrome):
    moodle.mode["zip_field"] = "feedbackzip_new"  # the hidden field is found by the picker's item id, not by its name
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    idle()
    assert any("feedbackzip_new" in f for f in moodle.posts)


def test_a_zip_moodle_refuses_changes_nothing(root, server, moodle, chrome):
    moodle.mode["draft_refused"] = True
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["stopped"] == "error" and "הקובץ גדול מדי" in done["message"], done
    assert moodle.imports == [] and not moodle.posts


def test_a_dry_run_attaches_the_first_zip_and_imports_nothing(root, server, moodle, chrome):
    two_grades(root)
    moodle.script = start(server, root, dryRun=True)
    chrome(moodle.grading_url)
    done = idle()
    assert done["dry_run"] is True and done["stopped"] is None, (done, moodle.bars())
    assert moodle.imports == [] and moodle.grade_runs == [] and not upload_log.last_hashes(a_dir(root))
    assert not any(f.get("pluginaction") == "uploadzip" for f in moodle.posts)  # the import button was never pressed
    assert not any(f.get("confirm") == "1" for f in moodle.posts)


def test_what_moodle_answered_is_read_without_its_message_drawer(root, server, moodle, chrome):
    # BGU, 21.12: the console showed a line of Moodle's message drawer as "what Moodle answered"
    moodle.mode["drawer"] = True
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    done = idle()
    assert done["stopped"] is None and done["verify"]["ok"] is True, (done, moodle.bars())
    assert not any("מחק עבורי" in b for b in moodle.bars())


def test_pasted_on_another_assignment_it_does_nothing(root, server, moodle, chrome):
    moodle.script = start(server, root).replace(f'const ID = "{MID}"', 'const ID = "999"')
    chrome(moodle.grading_url)
    assert "זה לא עמוד ההגשות של המטלה הזו" in moodle.wait_bar("לא עמוד ההגשות")
    time.sleep(1)
    assert moodle.imports == [] and not moodle.posts and actions.send_status()["script_state"] == "paste"
    actions.stop_send()
    idle()


def test_a_page_that_is_not_moodle_gets_no_answer_from_the_system(root, server, moodle, chrome, monkeypatch):
    # the site's tab answers only Moodle's own page: the same script on any other site reaches nothing
    monkeypatch.setattr(web_server, "MOODLE_ORIGIN", "https://moodle.bgu.ac.il")
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    last = ended_slowly(moodle)
    assert last["colour"] == RED and "לא מחוברת לאתר" in last["bar"]
    assert moodle.imports == [] and not moodle.posts and actions.send_status()["script_state"] == "paste"
    actions.stop_send()
    idle()


def ended_slowly(moodle):
    moodle.wait(lambda: moodle.last().get("upload") == "ended", 120)
    return moodle.last()


def test_only_the_check_reads_moodle_and_changes_nothing(root, server, moodle, chrome):
    two_grades(root)
    moodle.script = start(server, root)
    chrome(moodle.grading_url)
    assert idle()["verify"]["ok"] is True
    ended(moodle)
    before = len(moodle.posts)
    # later, with nothing new to upload: "check against Moodle" alone. A student handed in again meanwhile
    moodle.student("1001").files["hw.pdf"] = b"%PDF-1.4 handed in again"
    st, rep = call(server, "POST", "/api/upload/verify/start", BODY, HDR)
    assert st == 202, rep
    moodle.script, moodle.states = rep["script"], []
    chrome(moodle.grading_url)
    done = idle()
    assert done["verify"]["files"]["ok"] == 2 and done["verify"]["grades"]["ok"] == 2, done
    assert done["verify"]["submissions"]["changed"] == 1  # what was graded is no longer what Moodle holds (LA6, 0219)
    assert len(moodle.posts) == before  # reads only: not one form was sent to Moodle


# ---------- the pull script (moodle/console_watch.js around moodle/download_parts.js) ----------


def pull(moodle, chrome, since=0, limit=0, url=None):
    """Paste the pull script of this assignment on the grading page, and wait until it has stopped."""
    moodle.script = console_script.build(MID, since, limit)
    chrome(url or moodle.grading_url)
    moodle.wait(lambda: moodle.last().get("colour") in (GREEN, RED) and
                (moodle.last()["colour"] == RED or (moodle.last().get("pull") or {}).get("state") == "saved"))
    time.sleep(0.3)  # the list is the last thing saved
    return moodle.last()


def the_list(moodle):
    names = [n for n in moodle.saved if n.endswith(".json")]
    assert len(names) <= 1 and all(n.endswith(f"-{MID}.json") for n in names), names  # the id last: ingest finds it by that
    return json.loads(moodle.saved[names[0]]) if names else None


def parts(moodle):
    return sorted(n for n in moodle.saved if n.endswith(".zip"))


def test_a_pull_brings_every_student_in_parts_and_the_list_last(root, server, moodle, chrome):
    last = pull(moodle, chrome)
    lst = the_list(moodle)
    assert last["colour"] == GREEN and "המשיכה הסתיימה: 3 סטודנטים ב-1 חלקים" in last["bar"], last
    assert parts(moodle) == [f"{moodle.name}-{MID} part 001 of 001.zip"]  # Moodle's own Hebrew name, and the id last
    assert lst["users"] == 3 and lst["changed"] == 3 and lst["parts"] == 1 and lst["since"] == 0 and lst["failed"] == []
    assert sorted(lst["files"][0]["ids"]) == ["1001", "1002", "1003"]  # participant ids, read from the ZIP itself
    assert lst["files"][0]["size"] == len(moodle.saved[parts(moodle)[0]]) and len(lst["with_date"]) == 3
    assert lst["due"] == "2026-10-28T23:59:00"  # read from the assignment's page, so nobody types it
    assert sorted(sum(moodle.asked, [])) == ["51001", "51002", "51003"]  # the table was read page after page (2 a page)


def test_a_zip_moodle_cut_is_asked_again_in_halves(root, server, moodle, chrome):
    # BGU, 23.10: Moodle ended big ZIPs early, and Chrome saved the cut file as a finished one
    moodle.mode.update(cut=1, always_zip=True)
    last = pull(moodle, chrome)
    lst = the_list(moodle)
    assert last["colour"] == GREEN and lst["retried"] == 1 and lst["parts"] == 2, (last, lst)
    assert sorted(i for f in lst["files"] for i in f["ids"]) == ["1001", "1002", "1003"]
    assert all(lst["files"][i]["size"] == len(moodle.saved[n]) for i, n in enumerate(parts(moodle)))
    assert parts(moodle) == [f"{moodle.name}-{MID} part 001 of 002.zip", f"{moodle.name}-{MID} part 002 of 002.zip"]


def test_one_student_whose_file_comes_without_a_zip_is_paired_with_another(root, server, moodle, chrome):
    # one student with one file: Moodle sends the file as it is. Asked again with a student who already came
    moodle.mode["cut"] = 1
    last = pull(moodle, chrome)
    lst = the_list(moodle)
    assert last["colour"] == GREEN, last
    assert moodle.asked[-1] == ["51003", "51001"]  # 1003 alone gave a bare file: again, with 1001
    assert sorted(set(i for f in lst["files"] for i in f["ids"])) == ["1001", "1002", "1003"]


def test_a_student_who_never_arrives_whole_stops_it_all_with_no_list(root, server, moodle, chrome):
    moodle.mode["cut"] = 99
    last = pull(moodle, chrome)
    assert last["colour"] == RED and "לא הגיעו שלמות" in last["bar"] and "שום דבר לא נקלט" in last["bar"], last
    assert the_list(moodle) is None  # without the list nothing is ever taken from Downloads


def test_the_folders_option_off_stops_before_anything_is_downloaded(root, server, moodle, chrome):
    # 23.10: two pulls at once left the option off, and the parts came with no folder per student
    moodle.mode["folders_off"] = True
    last = pull(moodle, chrome)
    assert last["colour"] == RED and "לתיקיות לפי סטודנט" in last["bar"], last
    assert moodle.asked == [] and moodle.saved == {}


def test_a_part_that_comes_without_folders_stops_it_all(root, server, moodle, chrome):
    moodle.mode.update(flat=True, no_folders_box=True)
    last = pull(moodle, chrome)
    assert last["colour"] == RED and "לתיקיות לפי סטודנט" in last["bar"], last
    assert the_list(moodle) is None and parts(moodle) == []


def test_pasted_on_another_page_the_pull_says_so(root, server, moodle, chrome):
    last = pull(moodle, chrome, url=moodle.grading_url.replace(f"id={MID}", "id=999"))
    assert last["colour"] == RED and "זה לא עמוד ההגשות של המטלה הזו" in last["bar"]
    assert moodle.asked == [] and moodle.saved == {}


def test_an_ended_session_stops_the_pull_and_asks_to_sign_in(root, server, moodle, chrome):
    chrome(moodle.grading_url)  # the page was open when the session ended; then the script is pasted
    moodle.wait(lambda: moodle.states)
    moodle.mode["expired"] = True
    moodle.mode["paste"] = console_script.build(MID)
    moodle.wait(lambda: moodle.last().get("colour") == RED, 30)
    assert "מודל ביקש להתחבר מחדש" in moodle.last()["bar"] and moodle.saved == {}


def test_a_table_with_no_students_says_to_check_the_filter(root, server, moodle, chrome):
    moodle.mode["filter"] = set()
    last = pull(moodle, chrome)
    assert last["colour"] == RED and "אין סטודנטים בטבלת ההגשות" in last["bar"] and "סינון" in last["bar"]


def test_a_filter_left_on_is_written_in_the_list_as_fewer_students(root, server, moodle, chrome):
    # the script takes what the table shows; the list says how many it saw, and the pull check compares with the key
    moodle.mode.update(filter={"1002"}, always_zip=True)
    pull(moodle, chrome)
    lst = the_list(moodle)
    assert lst["users"] == 1 and lst["files"][0]["ids"] == ["1002"]


def test_a_later_pull_asks_only_for_who_handed_in_since(root, server, moodle, chrome):
    from datetime import datetime
    moodle.student("1001").submitted = "יום ראשון, 1 נובמבר 2026, 9:00 AM"
    moodle.student("1002").submitted = "Tuesday, 15 December 2026, 2:01 PM"   # a table in English
    moodle.student("1003").submitted = "יום שלישי, 15 דצמבר 2026, 14:01"      # and with no AM/PM
    moodle.mode["always_zip"] = True
    since = int(datetime(2026, 12, 1).timestamp() * 1000)
    last = pull(moodle, chrome, since=since)
    lst = the_list(moodle)
    assert last["colour"] == GREEN and lst["users"] == 3 and lst["changed"] == 2 and lst["since"] == since, lst
    assert sorted(sum(moodle.asked, [])) == ["51002", "51003"]


def test_a_date_the_script_cannot_read_counts_as_changed(root, server, moodle, chrome):
    from datetime import datetime
    for s in moodle.students:
        s.submitted = "יום ראשון, 1 נובמבר 2026, 9:00 AM"
    moodle.student("1003").submitted = "2026 בנובמבר, לפני הצהריים"  # a year, and nothing the script can read as a date
    moodle.mode["always_zip"] = True
    pull(moodle, chrome, since=int(datetime(2026, 12, 1).timestamp() * 1000))
    assert sum(moodle.asked, []) == ["51003"]


def test_nothing_new_since_the_last_pull_saves_a_list_with_no_parts(root, server, moodle, chrome):
    from datetime import datetime
    last = pull(moodle, chrome, since=int(datetime(2027, 6, 1).timestamp() * 1000))
    lst = the_list(moodle)
    assert last["colour"] == GREEN and "אין הגשות חדשות" in last["bar"], last
    assert lst["parts"] == 0 and lst["changed"] == 0 and lst["users"] == 3 and moodle.asked == []


def test_a_student_with_no_submission_is_counted_and_comes_in_no_part(root, server, moodle, chrome):
    moodle.students.append(Student("2000", "יונתן פרץ", {}))
    moodle.mode["always_zip"] = True
    last = pull(moodle, chrome)
    lst = the_list(moodle)
    assert last["colour"] == GREEN and lst["users"] == 4 and len(lst["with_date"]) == 3, lst
    assert sorted(i for f in lst["files"] for i in f["ids"]) == ["1001", "1002", "1003"]
    assert lst["files"][0]["asked"] == 4 and lst["files"][0]["students"] == 3


def test_a_cap_takes_the_first_students_and_says_how_many_there_were(root, server, moodle, chrome):
    moodle.mode["always_zip"] = True
    pull(moodle, chrome, limit=2)
    lst = the_list(moodle)
    assert lst["limit"] == 2 and lst["available"] == 3 and lst["changed"] == 2
    assert sum(moodle.asked, []) == ["51001", "51002"]


def test_the_parts_are_taken_into_the_folder_and_every_student_keeps_their_number(root, server, moodle, chrome, monkeypatch):
    # the whole way: the site's pull waits, the script downloads in the browser, and the parts land as numbered files
    try:
        ingest.seven_zip()
    except Exception:
        pytest.skip("needs 7-Zip")
    monkeypatch.setattr(ingest.subprocess, "Popen", pretend_moodle.Popen)  # 7-Zip itself runs here, as in a real pull
    new = Student("2000", "יונתן פרץ", {"שיעורי בית.pdf": b"%PDF-1.4 a new student"})
    moodle.students.append(new)
    moodle.student("1001").files["hw.pdf"] = b"%PDF-1.4 handed in again"
    moodle.mode.update(downloads=str(ingest.downloads_dir()), perpage=3)
    before = {n: (a_dir(root) / paths.TO_GRADE / n).read_bytes() for n in ("0002.pdf", "0002-2.pdf", "0003.pdf")}
    st, rep = call(server, "POST", "/api/pull", {**BODY, "script": True}, HDR)
    assert st == 200, rep
    answer = []
    waiting = threading.Thread(target=lambda: answer.append(call(server, "POST", "/api/pull", {**BODY, "byScript": True}, HDR, timeout=120)))
    waiting.start()  # the site's "משוך": it waits for the parts in Downloads
    moodle.script = rep["script"]
    chrome(moodle.grading_url)
    waiting.join(120)
    assert answer and answer[0][0] == 200, answer
    folder = a_dir(root) / paths.TO_GRADE
    assert (folder / "0004.pdf").read_bytes() == b"%PDF-1.4 a new student"   # the new student: the next free number
    assert (folder / "0001.pdf").read_bytes() == b"%PDF-1.4 handed in again"  # the same number, the new file
    assert all((folder / n).read_bytes() == data for n, data in before.items())
