import json
import os
import threading
import time
from datetime import datetime

import pytest

from moodle import lock as moodle_lock, paths
from rubric import draft
from grading import grade

OTHER = "dana (OTHER-PC)"


def _notes(a):
    n = draft.notes_dir(a)
    n.mkdir(parents=True, exist_ok=True)
    return n


def _lock_file(a, text, age_seconds=0):
    f = _notes(a) / paths.RUBRIC_LOCK
    f.write_text(text, encoding="utf-8")
    if age_seconds:
        t = time.time() - age_seconds
        os.utime(f, (t, t))
    return f


def test_the_folders_are_the_skills(assignment):
    assert draft.pedagogy_dir(assignment) == assignment / "פדגוגי"
    assert draft.notes_dir(assignment) == assignment / "פדגוגי" / "Working notes"
    assert draft.draft_dir(assignment) == assignment / "פדגוגי" / "Working notes" / "Draft"


def test_the_english_pedagogy_folder_is_used_when_that_is_the_one_there(tmp_path):
    a = tmp_path / "Assignment 1"
    (a / "Pedagogy").mkdir(parents=True)
    assert draft.pedagogy_dir(a) == a / "Pedagogy"
    assert draft.pedagogy_dir(tmp_path / "Assignment 2") == tmp_path / "Assignment 2" / "פדגוגי"


def test_writing_is_refused_while_another_holds_the_lock(assignment):
    _lock_file(assignment, f"{OTHER} pid=1")
    with pytest.raises(draft.Busy) as e:
        with draft.writing(assignment):
            pytest.fail("must not get in")
    assert e.value.who == OTHER
    assert isinstance(e.value.since, datetime) and (datetime.now() - e.value.since).total_seconds() < 60
    assert draft.busy(assignment)[0] == OTHER


@pytest.mark.parametrize("text", [f"{OTHER} 2026-12-23 14:05", f"{OTHER} 14:05", f"{OTHER} 2026-12-23T14:05:09",
                                  f"{OTHER} 23.12.2026 14:05", f"{OTHER} 14:05 pid=9"])
def test_the_chat_skills_lock_text_names_who_without_the_time(assignment, text):
    _lock_file(assignment, text)
    assert draft.busy(assignment)[0] == OTHER


def test_an_empty_lock_is_someone_else(assignment):
    _lock_file(assignment, "")
    assert draft.busy(assignment)[0] == moodle_lock.SOMEONE_ELSE


def test_a_lock_older_than_a_day_is_a_dead_run(assignment):
    _lock_file(assignment, f"{OTHER} pid=1", age_seconds=draft.LOCK_MINUTES * 60 + 60)
    assert draft.busy(assignment) is None
    with draft.writing(assignment):
        pass
    _lock_file(assignment, f"{OTHER} pid=1", age_seconds=23 * 3600)     # 23 hours: still a run
    assert draft.busy(assignment) is not None


def test_the_lock_lasts_a_day_as_the_skill_says():
    assert draft.LOCK_MINUTES == 24 * 60


def test_holding_takes_the_lock_and_removes_it_at_the_end(assignment):
    lock_file = draft.notes_dir(assignment) / paths.RUBRIC_LOCK
    with draft.holding(assignment) as taken:
        assert taken == lock_file and lock_file.read_text(encoding="utf-8") == moodle_lock.my_text()
    assert not lock_file.exists()


def test_holding_removes_the_lock_when_the_run_fails(assignment):
    with pytest.raises(RuntimeError):
        with draft.holding(assignment):
            raise RuntimeError("the run failed")
    assert not (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).exists()
    with draft.holding(assignment):                  # and the next run can start
        pass


def test_holding_is_refused_when_another_computer_holds_it(assignment):
    f = _lock_file(assignment, f"{OTHER} 2026-12-23 14:05")
    with pytest.raises(draft.Busy) as e:
        with draft.holding(assignment):
            pytest.fail("must not get in")
    assert e.value.who == OTHER
    assert f.read_text(encoding="utf-8").startswith(OTHER)       # their lock is not touched


def test_keep_moves_the_locks_time(assignment):
    with draft.holding(assignment) as taken:
        old = time.time() - 3600
        os.utime(taken, (old, old))
        draft.keep(taken)
        assert time.time() - taken.stat().st_mtime < 60


def test_a_job_of_this_computer_holds_writes_from_other_threads(assignment):
    seen = {}

    def other_thread():
        try:
            with draft.writing(assignment):
                seen["got in"] = True
        except draft.Busy as e:
            seen["busy"] = e.who

    with draft.holding(assignment):
        with draft.writing(assignment):          # the job's own thread passes
            pass
        t = threading.Thread(target=other_thread)
        t.start()
        t.join()
        again = []
        t2 = threading.Thread(target=lambda: again.append(_try_holding(assignment)))
        t2.start()
        t2.join()
    assert seen == {"busy": moodle_lock.me()}
    assert again == ["busy"]
    with draft.writing(assignment):              # the hold is over: anyone may write
        pass


def _try_holding(a):
    try:
        with draft.holding(a):
            return "got in"
    except draft.Busy:
        return "busy"


def test_a_conflict_copy_stops_writes(assignment):
    notes = _notes(assignment)
    (notes / paths.DILEMMAS).write_text("[]", encoding="utf-8")
    (notes / "Dilemmas-DESKTOP1.json").write_text("[]", encoding="utf-8")
    with pytest.raises(draft.Conflict) as e:
        with draft.writing(assignment):
            pytest.fail("must not get in")
    assert e.value.names == ["Dilemmas-DESKTOP1.json"]
    (notes / "Dilemmas-DESKTOP1.json").unlink()
    with draft.writing(assignment):
        pass


def test_a_conflict_copy_in_the_draft_folder_stops_writes_too(assignment):
    d = draft.draft_dir(assignment)
    d.mkdir(parents=True)
    (d / "rubric.json").write_text("{}", encoding="utf-8")
    (d / "rubric-LAPTOP-2.json").write_text("{}", encoding="utf-8")
    with pytest.raises(draft.Conflict) as e:
        draft.write_state(assignment, step="x")
    assert e.value.names == ["rubric-LAPTOP-2.json"]


def test_conflict_copies_need_their_original(tmp_path):
    for name in ("Rubric.md", "Rubric-DESKTOP-ABC.md", "notes-1.md", "lonely-OTHERPC.md", "a-b.json", "a.json"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    (tmp_path / "sub-PCNAME.md").mkdir()
    assert draft.conflict_copies(tmp_path) == ["Rubric-DESKTOP-ABC.md"]
    assert draft.conflict_copies(tmp_path / "missing") == []


def test_writes_are_serialized_by_the_process_lock(assignment):
    inside, order = [], []

    def go(i):
        with draft.writing(assignment):
            inside.append(i)
            assert len(inside) == 1
            time.sleep(0.05)
            order.append(i)
            inside.remove(i)

    threads = [threading.Thread(target=go, args=(i,)) for i in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(order) == [0, 1, 2, 3]


def _approved(a, rubric_json, top_md="> נוצר מ-`rubric.json`\n\n# מחוון\n"):
    n = _notes(a)
    p = draft.pedagogy_dir(a)
    (n / paths.RUBRIC_JSON).write_text(json.dumps(rubric_json, ensure_ascii=False), encoding="utf-8")
    (n / "Agents").mkdir()
    (n / "Agents" / "solver.md").write_text("שיטות", encoding="utf-8")
    (n / "findings.md").write_text("טעויות", encoding="utf-8")
    (n / paths.RUBRIC_LOG).write_text("מאושר", encoding="utf-8")
    (p / "Rubric.md").write_text(top_md, encoding="utf-8")
    (p / "Rubric.pdf").write_bytes(b"%PDF-1.4 x")
    (p / "Solutions.md").write_text("פתרון", encoding="utf-8")
    (p / "Solution methods.md").write_text("דרכים", encoding="utf-8")
    (p / paths.GRADING_NOTES_MD).write_text("הערה", encoding="utf-8")


def test_open_draft_starts_from_the_approved_rubric(assignment, rubric_json):
    _approved(assignment, rubric_json)
    st = draft.open_draft(assignment, "מתן")
    assert st["kind"] == "reopened" and st["step"] == "approve" and st["by"] == "מתן"
    assert draft.read_rubric(assignment) == rubric_json
    d = draft.draft_dir(assignment)
    assert (d / "Agents" / "solver.md").read_text(encoding="utf-8") == "שיטות"
    assert (d / "findings.md").is_file() and (d / paths.RUBRIC_LOG).is_file()
    for name in ("Rubric.md", "Rubric.pdf", "Solutions.md", "Solution methods.md", paths.GRADING_NOTES_MD):
        assert (d / name).is_file(), name
    assert draft.read_state(assignment) == st
    assert st["rendered_from"] == draft.rubric_sha(assignment) is not None


def test_the_approved_files_are_left_alone(assignment, rubric_json):
    _approved(assignment, rubric_json)
    before = {p: p.read_bytes() for p in draft.pedagogy_dir(assignment).rglob("*") if p.is_file()}
    draft.open_draft(assignment, "מתן")
    draft.save_rubric(assignment, {"changed": True})
    draft.discard(assignment)
    assert {p: p.read_bytes() for p in draft.pedagogy_dir(assignment).rglob("*") if p.is_file()} == before


def test_a_rubric_md_not_made_from_rubric_json_is_not_rendered_from_it(assignment, rubric_json):
    _approved(assignment, rubric_json, top_md="# מחוון של המועצה\n\nטבלה\n")
    assert draft.open_draft(assignment, "מתן")["rendered_from"] is None


def test_rubric_json_mentioned_after_the_fifth_line_does_not_count(assignment, rubric_json):
    _approved(assignment, rubric_json, top_md="1\n2\n3\n4\n5\nrubric.json\n")
    assert draft.open_draft(assignment, "מתן")["rendered_from"] is None


def test_a_draft_that_is_open_stays_as_it_is(assignment, rubric_json):
    _approved(assignment, rubric_json)
    draft.open_draft(assignment, "מתן")
    draft.save_rubric(assignment, {"edited": 1})
    again = draft.open_draft(assignment, "דנה")
    assert again["by"] == "מתן" and draft.read_rubric(assignment) == {"edited": 1}


def test_files_without_a_state_file_are_never_deleted_by_opening(assignment, rubric_json):
    _approved(assignment, rubric_json)
    left = draft.draft_dir(assignment)
    (left / "Agents").mkdir(parents=True)
    (left / "stale.md").write_text("x", encoding="utf-8")
    (left / "Agents" / "solver-DESKTOP1.md").write_text("y", encoding="utf-8")
    with pytest.raises(ValueError) as e:
        draft.open_draft(assignment, "מתן")
    assert "State.json" in str(e.value) and "OneDrive" in str(e.value)
    assert (left / "stale.md").read_text(encoding="utf-8") == "x"
    assert (left / "Agents" / "solver-DESKTOP1.md").read_text(encoding="utf-8") == "y"
    assert draft.read_state(assignment) is None
    draft.discard(assignment)                       # only a person's explicit discard removes it
    assert draft.open_draft(assignment, "מתן")["by"] == "מתן"


def _break_state(a):
    f = draft.draft_dir(a) / draft.STATE
    f.write_bytes(b'{"kind": "reopened", "by"')
    return f


def test_the_state_file_is_called_State_json(assignment):
    draft.write_state(assignment, step="x")
    assert sorted(p.name for p in draft.draft_dir(assignment).iterdir()) == ["State.json"]


def test_an_unreadable_state_file_is_an_error_not_no_draft(assignment, rubric_json):
    _approved(assignment, rubric_json)
    draft.open_draft(assignment, "מתן")
    f = _break_state(assignment)
    with pytest.raises(ValueError) as e:
        draft.read_state(assignment)
    assert "State.json" in str(e.value)
    f.write_text("[1, 2]", encoding="utf-8")               # valid JSON, not an object
    with pytest.raises(ValueError):
        draft.read_state(assignment)


def test_write_state_does_not_overwrite_a_state_it_cannot_read(assignment, rubric_json):
    _approved(assignment, rubric_json)
    draft.open_draft(assignment, "מתן")
    f = _break_state(assignment)
    before = f.read_bytes()
    with pytest.raises(ValueError):
        draft.write_state(assignment, step="build")
    assert f.read_bytes() == before


def test_open_draft_with_an_unreadable_state_deletes_nothing(assignment, rubric_json):
    _approved(assignment, rubric_json)
    draft.open_draft(assignment, "מתן")
    f = _break_state(assignment)
    files = {p: p.read_bytes() for p in draft.draft_dir(assignment).rglob("*") if p.is_file()}
    with pytest.raises(ValueError):
        draft.open_draft(assignment, "דנה")
    assert {p: p.read_bytes() for p in draft.draft_dir(assignment).rglob("*") if p.is_file()} == files and f.exists()


def test_the_draft_is_never_sent_to_grading(assignment, rubric_json):
    _approved(assignment, rubric_json)
    before = grade.pedagogy_files(assignment)
    assert before and before[0].name == "Rubric.md" and all(p.parent == draft.pedagogy_dir(assignment) for p in before)
    draft.open_draft(assignment, "מתן")
    draft.save_rubric(assignment, {"x": 1})
    assert grade.pedagogy_files(assignment) == before
    assert not any("Draft" in p.parts for p in grade.pedagogy_files(assignment))


def test_open_draft_without_rubric_json_says_so(assignment):
    with pytest.raises(ValueError) as e:
        draft.open_draft(assignment, "מתן")
    assert "מחוון" in str(e.value) and "rubric.json" in str(e.value)
    assert draft.read_state(assignment) is None and not draft.draft_dir(assignment).exists()


def test_save_rubric_returns_the_hash_of_what_it_wrote(assignment, rubric_json):
    import hashlib
    sha = draft.save_rubric(assignment, rubric_json)
    raw = (draft.draft_dir(assignment) / paths.RUBRIC_JSON).read_bytes()
    assert sha == hashlib.sha256(raw).hexdigest() == draft.rubric_sha(assignment)
    assert json.loads(raw.decode("utf-8")) == rubric_json and "קבוצות 11" in raw.decode("utf-8")   # Hebrew as itself
    assert draft.save_rubric(assignment, {**rubric_json, "max_grade": 90}) != sha
    assert draft.rubric_sha(assignment) != sha


def test_state_fields_add_up(assignment):
    assert draft.read_state(assignment) is None and draft.read_rubric(assignment) is None
    assert draft.rubric_sha(assignment) is None
    assert draft.write_state(assignment, step="build") == {"step": "build"}
    assert draft.write_state(assignment, round=2) == {"step": "build", "round": 2}
    assert draft.read_state(assignment) == {"step": "build", "round": 2}


def test_discard_removes_the_draft_only(assignment, rubric_json):
    _approved(assignment, rubric_json)
    draft.open_draft(assignment, "מתן")
    draft.discard(assignment)
    assert not draft.draft_dir(assignment).exists() and draft.read_state(assignment) is None
    assert (draft.notes_dir(assignment) / paths.RUBRIC_JSON).is_file()
    draft.discard(assignment)                       # nothing to discard: no error


def test_writes_inside_a_hold_pass_and_outside_another_computers_lock_stop(assignment, rubric_json):
    _approved(assignment, rubric_json)
    with draft.holding(assignment):
        draft.open_draft(assignment, "מתן")
        draft.write_state(assignment, step="build")
    _lock_file(assignment, f"{OTHER} pid=1")
    for call in (lambda: draft.write_state(assignment, step="x"), lambda: draft.save_rubric(assignment, {}),
                 lambda: draft.discard(assignment), lambda: draft.open_draft(assignment, "x")):
        with pytest.raises(draft.Busy):
            call()
    assert draft.read_state(assignment)["step"] == "build"       # nothing was written
