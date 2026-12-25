"""rubric/calibration.py: the calibration round after a real grading run, through the dilemma screen (item 22, Plan B Task 15).
The role is the fake of fake_roles.py: it never runs Claude Code. Every name, ID number and email here is made up."""
import csv
import json
from datetime import datetime, timedelta

import pytest
from grading import grade
from grading.claude_jobs import Job, RoleFailed

from activity_log import record
from moodle import grades, paths
from rubric import build, calibration, deliver, dilemmas, draft, schemas, skill

SECRET_NAME = "Dana Levi"
SECRET_ID = "123456782"
JOB = lambda: Job("calibrate", "k")


def put(a, n, fp="", at=None, mistakes=None, unsure=None, points=(40.0, 45.0), approved=False, review=""):
    """One graded work as grading leaves it: a notes file (`rubric_fp` when given, `graded_at` when given) and a grade row."""
    note = {"points": list(points), "comments": ["", ""], "mistakes": mistakes if mistakes is not None else [["חיתוך ריק בלי נימוק"], []],
            "unsure": unsure if unsure is not None else [False, False], "marks": [], "review": review,
            "review_kind": "unreadable" if review else ""}
    if fp:
        note["rubric_fp"] = fp
    if at:
        note["graded_at"] = at
    grade.write_notes(a, n, note)
    grades.update_own(a, n, {"grade": "85", "feedback": "f", "graded_by": "בודקת", "graded_at": at or "2026-12-20T10:00:00",
                             "approved": "בודקת 2026-12-21 10:00" if approved else ""}, who="בודקת")


def more_submissions(a, count) -> None:
    """Empty-bodied files with submission names: only their number matters to `eligible`."""
    for n in range(7, count + 1):
        (a / paths.TO_GRADE / f"{n:04d}.pdf").write_bytes(b"%PDF-1.4\n")


def current(a) -> str:
    return grade.context_fingerprint(a)


def _write_key(a, rows: dict) -> None:
    with (a / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["number", "anon_file", "participant_id", "original_folder", "original_file"])
        w.writeheader()
        for i, (n, name) in enumerate(rows.items()):
            w.writerow({"number": n, "anon_file": f"{n}.pdf", "participant_id": 7000 + i,
                        "original_folder": f"{name}_{7000 + i}_assignsubmission_file", "original_file": "hw.pdf"})


@pytest.fixture
def six_graded(assignment):
    """The assignment's six works, all graded by the current material (every submission graded: the round may run)."""
    fp = current(assignment)
    for n in range(1, 7):
        put(assignment, f"{n:04d}", fp, mistakes=[["חיתוך ריק בלי נימוק", "שכח סוגריים"], ["מחסיר איבר משותף"]] if n % 2 else None)
    return assignment


def _seen(fake_roles) -> dict:
    """What the role was given: file name -> text of each input, read while the call runs (the folder is removed after it)."""
    got: dict = {}

    def hook(call):
        if call.role != "calibration":
            return
        for p in call.inputs:
            got[p.name] = p.read_text(encoding="utf-8")
    fake_roles.hook = hook
    return got


# ---------- the schema ----------
def test_the_calibration_schema_has_the_three_parts_and_is_not_the_rounds():
    assert set(schemas.CALIBRATION["properties"]) == {"voices", "patches", "questions"}
    assert set(schemas.CALIBRATION["properties"]["patches"]["items"]["properties"]["action"]["enum"]) == {"add", "reword", "note"}
    assert schemas.CALIBRATION != schemas.ROUND


# ---------- brief test 1: not before fifty graded works ----------
def test_not_before_fifty_graded_works(assignment, fake_roles, tree_hash):
    more_submissions(assignment, 60)
    fp = current(assignment)
    for n in range(1, 50):
        put(assignment, f"{n:04d}", fp)
    assert calibration.MIN_GRADED == 50
    assert calibration.eligible(assignment) == {"graded": 49, "needed": 1, "ok": False}
    before = tree_hash(draft.pedagogy_dir(assignment))
    with pytest.raises(ValueError, match="עוד 1 עבודות"):
        calibration.run_calibration(assignment, JOB(), by="נועה", role=fake_roles)
    assert fake_roles.calls == [] and draft.read_state(assignment) is None and tree_hash(draft.pedagogy_dir(assignment)) == before
    put(assignment, "0050", fp)
    assert calibration.eligible(assignment) == {"graded": 50, "needed": 0, "ok": True}


def test_every_submission_graded_is_enough_below_fifty(assignment, six_graded):
    assert calibration.eligible(six_graded) == {"graded": 6, "needed": 0, "ok": True}


def test_works_left_to_grade_are_counted_when_fewer_than_fifty_exist(assignment):
    fp = current(assignment)
    for n in (1, 2, 3):
        put(assignment, f"{n:04d}", fp)
    assert calibration.eligible(assignment) == {"graded": 3, "needed": 3, "ok": False}      # 3 of the 6 works: 3 more make "all graded"


def test_no_graded_work_at_all_is_never_enough(tmp_path, assignment):
    assert calibration.eligible(assignment) == {"graded": 0, "needed": 6, "ok": False}


# ---------- brief test 2: only the notes of the current rubric count ----------
def test_only_notes_of_the_current_rubric_count(assignment):
    more_submissions(assignment, 60)
    now = current(assignment)
    delivered = record(assignment, "rubric_delivered", "מתן", points={}, files=[])["at"]
    mark = datetime.fromisoformat(delivered).astimezone().replace(tzinfo=None)
    before, after = (mark - timedelta(hours=1)).isoformat(timespec="seconds"), (mark + timedelta(hours=1)).isoformat(timespec="seconds")
    put(assignment, "0001", now, at=before)                       # the current rubric: counts whatever its time
    put(assignment, "0002", "aaaaaaaaaaaaaaaa", at=after)         # another rubric's fingerprint: never, however late
    put(assignment, "0003", "", at=before)                        # no fingerprint, graded before the delivery: no
    put(assignment, "0004", "", at=after)                         # no fingerprint, graded after the delivery: yes
    put(assignment, "0005", now, at=after, approved=True)         # an approved work counts too
    assert [n["number"] for n in calibration.notes_for(assignment)] == ["0001", "0004", "0005"]
    assert calibration.eligible(assignment)["graded"] == 3


def test_the_last_delivery_is_the_one_that_counts(assignment):
    first = record(assignment, "rubric_delivered", "מתן", points={}, files=[])["at"]
    second = datetime.fromisoformat(first) + timedelta(days=2)
    # a second delivery two days later, written as its own line
    log = next((assignment / paths.ACTIVITY_LOG).glob("*.jsonl"))
    entry = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
    entry.update(at=second.isoformat(timespec="microseconds"), id="x2", seq=2)
    log.write_text(log.read_text(encoding="utf-8") + json.dumps(entry, ensure_ascii=False) + "\n", encoding="utf-8")
    between = (datetime.fromisoformat(first) + timedelta(days=1)).astimezone().replace(tzinfo=None).isoformat(timespec="seconds")
    put(assignment, "0001", "", at=between)
    assert calibration.notes_for(assignment) == []                # graded after the first delivery, before the second


def test_a_note_without_a_fingerprint_and_no_delivery_on_record_does_not_count(assignment):
    put(assignment, "0001", "", at="2026-12-20T10:00:00")
    assert calibration.notes_for(assignment) == []


def test_a_note_without_points_or_a_broken_note_is_not_a_graded_work(assignment):
    now = current(assignment)
    put(assignment, "0001", now)
    grade.write_notes(assignment, "0002", {"points": [], "rubric_fp": now})
    (assignment / paths.NOTES / "0003.json").write_text("{not json", encoding="utf-8")
    assert [n["number"] for n in calibration.notes_for(assignment)] == ["0001"]


def test_eligible_reads_a_note_only_when_it_changed(assignment, monkeypatch):
    now = current(assignment)
    for n in range(1, 7):
        put(assignment, f"{n:04d}", now)
    reads = []
    real = calibration._load
    monkeypatch.setattr(calibration, "_load", lambda path: reads.append(path.name) or real(path))
    assert calibration.eligible(assignment)["graded"] == 6 and len(reads) == 6
    reads.clear()
    assert calibration.eligible(assignment)["graded"] == 6 and reads == []           # every poll after the first: no note is read
    put(assignment, "0003", "aaaaaaaaaaaaaaaa")                                       # one note changed: only it is read again
    assert calibration.eligible(assignment)["graded"] == 5 and reads == ["0003.json"]


# ---------- brief test 3: patches become dilemmas and apply on yes ----------
def test_patches_become_dilemmas_and_apply_on_yes(six_graded, built_draft, fake_roles, fake_render, tree_hash):
    a = six_graded
    seen = _seen(fake_roles)
    table_before = (draft.draft_dir(a) / paths.RUBRIC_JSON).read_bytes()
    done = calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    # what was sent: the skill's own Step 7, the input of calibrate.py, the rubric and the agents' paragraphs; sonnet, Read only
    call = next(c for c in fake_roles.calls if c.role == "calibration")
    assert call.model == build.SONNET and call.tools == "Read"
    assert skill.section(skill.SKILL / "SKILL.md", "## Step 7") in call.prompt and "Do not write any file" in call.prompt
    assert sorted(seen) == ["agents.md", "calibration-input.md", "rubric.json"]
    assert "קלט לסבב כיול · 6 עבודות שנבדקו" in seen["calibration-input.md"] and "חיתוך ריק בלי נימוק" in seen["calibration-input.md"]
    # nothing touched the draft's table before a person's yes
    assert (draft.draft_dir(a) / paths.RUBRIC_JSON).read_bytes() == table_before
    [item] = dilemmas.read(a)
    assert item["source"] == "calibration" and item["options"] == ["להוסיף למחוון", "לא"] and item["decision"] is None
    assert item["patch"]["action"] == "add" and item["section"] == {"q": item["patch"]["q"], "letter": "א"}
    assert done["n"] == 1 and done["works"] == 6 and done["dilemmas"] == [item["id"]] and draft.read_state(a)["step"] == "dilemmas"
    saved = json.loads((draft.draft_dir(a) / "Rounds" / "calibration-1.json").read_text(encoding="utf-8"))
    assert saved["numbers"] == [f"{n:04d}" for n in range(1, 7)] and saved["dilemmas"] == [item["id"]] and saved["by"] == "נועה"
    # the first option applies the patch through the re-render flow
    rows = lambda: [e["desc"] for e in draft.read_rubric(a)["questions"][0]["sections"][0]["errors"]]
    assert "חיתוך ריק בלי נימוק" not in rows()
    decided = dilemmas.decide(a, item["id"], "להוסיף למחוון", "section", "נועה")
    assert "חיתוך ריק בלי נימוק" in rows() and decided["decision"]["scope"] == "section" and fake_render.calls
    assert draft.read_state(a)["rendered_from"] == draft.rubric_sha(a)


def test_the_changelog_line_comes_when_every_dilemma_of_the_round_is_decided(six_graded, built_draft, fake_roles, fake_render):
    a = six_graded
    q0, q1 = (q["n"] for q in json.loads((built_draft / paths.RUBRIC_JSON).read_text(encoding="utf-8"))["questions"])
    fake_roles.calibration = {"voices": "ok", "questions": [], "patches": [
        {"q": q0, "letter": "א", "action": "add", "desc": "שורה חדשה", "type": "סימון", "regular": "2", "strict": "3"},
        {"q": q1, "letter": "א", "action": "reword", "old_desc": "מחסיר איבר משותף", "desc": "מחסיר איבר משותף אחד או יותר"},
        {"q": q1, "letter": "א", "action": "note", "note": "אם חיתוך ריק בלי נימוק: ראו שורה"}]}
    calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    log = draft.draft_dir(a) / paths.RUBRIC_LOG
    items = dilemmas.read(a)
    assert [i["options"][0] for i in items] == ["להוסיף למחוון", "לנסח מחדש", "להוסיף הערה"] and all(i["options"][1] == "לא" for i in items)
    dilemmas.decide(a, items[0]["id"], items[0]["options"][0], "section", "נועה")
    assert calibration.close_decided(a) == [] and "כיול מ-" not in log.read_text(encoding="utf-8")       # one of three: not yet
    dilemmas.decide(a, items[1]["id"], items[1]["options"][0], "section", "נועה")
    dilemmas.decide(a, items[2]["id"], items[2]["options"][1], "section", "נועה")                           # "לא", as the screen sends it
    assert calibration.close_decided(a) == ["- כיול מ-6 דוחות: +1 שורות, 1 ניסוחים"]
    assert log.read_text(encoding="utf-8").count("כיול מ-6 דוחות: +1 שורות, 1 ניסוחים") == 1
    assert calibration.close_decided(a) == []                                                               # written once
    assert json.loads((draft.draft_dir(a) / "Rounds" / "calibration-1.json").read_text(encoding="utf-8"))["logged"] is True


def test_a_round_that_found_nothing_to_decide_writes_no_changelog_line(six_graded, built_draft, fake_roles):
    fake_roles.calibration = {"voices": "הכול מכוסה במחוון", "patches": [], "questions": []}
    done = calibration.run_calibration(six_graded, JOB(), by="נועה", role=fake_roles)
    assert done["dilemmas"] == [] and dilemmas.read(six_graded) == []
    assert calibration.close_decided(six_graded) == []


# ---------- brief test 4: a points question changes no points ----------
def test_a_points_question_changes_no_points(six_graded, built_draft, fake_roles, fake_render, tree_hash):
    a = six_graded
    renders = len(fake_render.calls)                                  # the draft's own first render
    q0 = json.loads((built_draft / paths.RUBRIC_JSON).read_text(encoding="utf-8"))["questions"][0]["n"]
    fake_roles.calibration = {
        "voices": "ok", "questions": ["להעלות את הניקוד של סעיף א מ-50 ל-60? (הניקוד משתנה רק בעורך הטבלה)"],
        "patches": [{"q": q0, "letter": "א", "action": "points", "points": 60}]}              # a patch that changes points: no such action
    calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    items = dilemmas.read(a)
    assert len(items) == 2 and all(i["patch"] is None and i["source"] == "calibration" for i in items)
    assert any("להעלות את הניקוד" in i["text"] for i in items) and any("שינוי שאינו תיקון" in i["text"] for i in items)
    before = draft.read_rubric(a)
    notes_md = draft.draft_dir(a) / paths.GRADING_NOTES_MD
    notes_before = notes_md.read_bytes() if notes_md.is_file() else None
    points = lambda r: [(q["points"], [s["points"] for s in q["sections"]]) for q in r["questions"]]
    for i in items:
        done = dilemmas.decide(a, i["id"], "להשאיר כמו שהוא", "assignment", "נועה")           # a dilemma without a patch: the answer is recorded
        assert done["decision"]["scope"] == "assignment" and done["decision"]["text"] == "להשאיר כמו שהוא"
        assert done["applied"] == dilemmas.CALIBRATION_ANSWERED
    after = draft.read_rubric(a)
    assert points(after) == points(before) == [(50, [50]), (50, [50])] and after == before
    assert len(fake_render.calls) == renders                                                 # the table was never rebuilt
    assert (notes_md.read_bytes() if notes_md.is_file() else None) == notes_before           # no context-less line for the grader (P1)
    assert "להשאיר כמו שהוא" not in (notes_md.read_text(encoding="utf-8") if notes_md.is_file() else "")


# ---------- Ruling T15-decline: "לא" is recorded and writes nothing ----------
@pytest.mark.parametrize("scope", ["section", "assignment", "course"])
def test_declining_a_suggestion_records_the_decision_and_changes_nothing(scope, six_graded, built_draft, fake_roles, fake_render, tree_hash):
    a = six_graded
    calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    [item] = dilemmas.read(a)
    d = draft.draft_dir(a)
    snap = {n: (d / n).read_bytes() for n in (paths.RUBRIC_JSON, paths.RUBRIC_MD) if (d / n).is_file()}
    notes_md = d / paths.GRADING_NOTES_MD
    notes_before = notes_md.read_bytes() if notes_md.is_file() else None
    log_before = (d / paths.RUBRIC_LOG).read_bytes() if (d / paths.RUBRIC_LOG).is_file() else None
    renders = len(fake_render.calls)
    done = dilemmas.decide(a, item["id"], "לא", scope, "נועה")
    assert done["applied"] == "נדחה" and done["decision"]["text"] == "לא" and done["decision"]["scope"] == scope
    assert {n: (d / n).read_bytes() for n in snap} == snap                             # rubric.json and Rubric.md: byte for byte
    assert (notes_md.read_bytes() if notes_md.is_file() else None) == notes_before     # הערות לבדיקה.md: no "- <label>: לא"
    assert len(fake_render.calls) == renders
    assert ((d / paths.RUBRIC_LOG).read_bytes() if (d / paths.RUBRIC_LOG).is_file() else None) == log_before       # no changelog line either


def test_declining_leaves_no_note_in_the_section(six_graded, built_draft, fake_roles, fake_render):
    a = six_graded
    calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    [item] = dilemmas.read(a)
    before = draft.read_rubric(a)
    dilemmas.decide(a, item["id"], "לא", "section", "נועה")
    assert draft.read_rubric(a) == before                                              # no "note" key appeared in any section
    assert dilemmas.read(a)[0]["decision"]["scope"] == "section"


def test_a_free_text_answer_to_a_calibration_suggestion_is_still_a_note(six_graded, built_draft, fake_roles, fake_render):
    """Only the decline option is special: a person's own words are the person's note (today's behaviour)."""
    a = six_graded
    calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    [item] = dilemmas.read(a)
    done = dilemmas.decide(a, item["id"], "בודקים רק כשיש נימוק חסר", "section", "נועה")
    assert done["applied"].startswith("הערה בסעיף")


def test_other_sources_keep_declining_as_a_note(six_graded, built_draft, fake_render):
    a = six_graded
    q = json.loads((built_draft / paths.RUBRIC_JSON).read_text(encoding="utf-8"))["questions"][0]["n"]
    [item] = dilemmas.add(a, [{"source": "new-grader", "q": q, "section": {"q": q, "letter": "א"}, "seen": 2, "text": "מקבלים דוגמה?",
                               "options": ["כן", "לא"]}])
    done = dilemmas.decide(a, item["id"], "לא", "section", "נועה")
    assert done["applied"].startswith("הערה בסעיף")                                     # unchanged: the note "לא" in the section


# ---------- Ruling T15-second: a second round waits for the first one's open dilemmas ----------
def test_a_second_round_is_refused_while_calibration_dilemmas_are_open(six_graded, built_draft, fake_roles, fake_render):
    a = six_graded
    calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    assert calibration.open_count(a) == 1 and calibration.view(a)["open"] == 1
    calls = len(fake_roles.calls)
    with pytest.raises(ValueError) as e:
        calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    assert str(e.value) == calibration.OPEN and len(fake_roles.calls) == calls and len(dilemmas.read(a)) == 1
    [item] = dilemmas.read(a)
    dilemmas.decide(a, item["id"], "לא", "section", "נועה")
    assert calibration.open_count(a) == 0


def test_a_round_takes_its_dilemma_ids_from_add_not_from_the_text(six_graded, built_draft, fake_roles, fake_render):
    a = six_graded
    first = calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    [item] = dilemmas.read(a)
    dilemmas.decide(a, item["id"], "לא", "section", "נועה")
    # the same words are on record from an earlier round (the draft was approved and discarded, Dilemmas.json stayed): add skips them
    again = calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    assert first["dilemmas"] == [item["id"]] and again["dilemmas"] == [] and [i["id"] for i in dilemmas.read(a)] == [item["id"]]


# ---------- R15: a changed calibrate.py is never read as "nothing found" ----------
TABLE = "# קלט\n\n## לפי שאלה\n\n| שאלה | עבודות | לא מכוסות |\n|---|---|---|\n| 1 | 6 | 2 |\n| 2 | 6 | 0 |\n"


def test_the_per_question_table_is_read_and_a_changed_one_raises_skill_changed():
    table = {"questions": [{"n": "1", "sections": [{"letter": "א"}]}, {"n": "2", "sections": [{"letter": "א"}]}]}
    assert calibration._sections_of(table, TABLE) == [("1", "א")]
    with pytest.raises(skill.SkillChanged, match="לפי שאלה"):
        calibration._sections_of(table, "# קלט\n\nשום טבלה\n")                      # the heading is gone
    with pytest.raises(skill.SkillChanged, match=r"1 שורות, 2 שאלות"):
        calibration._sections_of(table, TABLE.replace("| 2 | 6 | 0 |\n", ""))        # a row per question is missing
    with pytest.raises(skill.SkillChanged):
        calibration._sections_of(table, TABLE.replace("| 2 | 6 | 0 |", "| 2 | 6 | אין |"))   # a last column that is no number


def test_a_run_whose_skill_output_changed_stops_before_asking_claude(six_graded, built_draft, fake_roles, monkeypatch, tree_hash):
    a = six_graded
    real = skill.load

    class Stub:
        build = staticmethod(lambda *args, **kw: "# קלט לסבב כיול\n\nבלי טבלה\n")

    monkeypatch.setattr(skill, "load", lambda name: Stub if name == "calibrate" else real(name))
    before = tree_hash(draft.notes_dir(a))
    with pytest.raises(skill.SkillChanged):
        calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    assert fake_roles.calls == [] and dilemmas.read(a) == [] and tree_hash(draft.notes_dir(a)) == before and not draft.busy(a)


# ---------- brief test 5: an imported rubric cannot be calibrated ----------
def test_an_imported_rubric_cannot_be_calibrated(six_graded, fake_roles, tree_hash):
    a = six_graded
    imported = draft.notes_dir(a) / "Imported"
    imported.mkdir(parents=True)
    (imported / "Rubric.pdf").write_bytes(b"%PDF-1.4\n")             # the delivered rubric came from a file: no rubric.json
    assert not (draft.notes_dir(a) / paths.RUBRIC_JSON).is_file()
    before = tree_hash(draft.notes_dir(a))
    with pytest.raises(ValueError) as e:
        calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    assert str(e.value) == "כיול צריך מחוון שנבנה מ-rubric.json"
    assert fake_roles.calls == [] and draft.read_state(a) is None and tree_hash(draft.notes_dir(a)) == before
    assert calibration.imported(a) is True


def test_an_imported_draft_cannot_be_calibrated_either(six_graded, fake_roles):
    a = six_graded
    draft.write_state(a, kind="imported", step="dilemmas", by="מתן")                 # a draft with no rubric.json: an import being reviewed
    with pytest.raises(ValueError, match="כיול צריך מחוון שנבנה מ-rubric.json"):
        calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    assert fake_roles.calls == []


def test_no_rubric_at_all_is_told_and_a_stopped_build_is_refused(six_graded, fake_roles, rubric_json):
    a = six_graded
    with pytest.raises(ValueError, match="אין מחוון"):
        calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    draft.save_rubric(a, rubric_json)
    draft.write_state(a, kind="built", step="building", by="מתן")
    with pytest.raises(ValueError, match="הבנייה"):
        calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    assert fake_roles.calls == []


# ---------- the draft is opened from the approved rubric, and only after the role answered ----------
def test_a_draft_is_opened_from_the_approved_rubric_when_there_is_none(six_graded, fake_roles, rubric_json, fake_render):
    a = six_graded
    draft.notes_dir(a).mkdir(parents=True, exist_ok=True)
    (draft.notes_dir(a) / paths.RUBRIC_JSON).write_text(json.dumps(rubric_json, ensure_ascii=False), encoding="utf-8")
    assert draft.read_state(a) is None
    calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    state = draft.read_state(a)
    assert state["kind"] == "reopened" and state["step"] == "dilemmas" and draft.read_rubric(a) == rubric_json
    assert len(dilemmas.read(a)) == 1 and not draft.busy(a)


def test_a_failed_role_leaves_no_draft_no_dilemma_and_no_lock(six_graded, fake_roles, rubric_json):
    a = six_graded
    draft.notes_dir(a).mkdir(parents=True, exist_ok=True)
    (draft.notes_dir(a) / paths.RUBRIC_JSON).write_text(json.dumps(rubric_json, ensure_ascii=False), encoding="utf-8")
    fake_roles.fail["calibration"] = RoleFailed("נגמרה המכסה של Claude", limit=True)
    with pytest.raises(RoleFailed):
        calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    assert draft.read_state(a) is None and dilemmas.read(a) == [] and draft.busy(a) is None and not (draft.notes_dir(a) / paths.RUBRIC_LOCK).exists()


def test_an_empty_answer_is_refused(six_graded, built_draft, fake_roles):
    fake_roles.calibration = {"voices": "", "patches": [], "questions": []}
    with pytest.raises(ValueError, match="ריקה"):
        calibration.run_calibration(six_graded, JOB(), by="נועה", role=fake_roles)
    assert dilemmas.read(six_graded) == []


def test_the_round_runs_in_the_jobs_own_thread_inside_the_draft_hold(six_graded, built_draft, fake_roles):
    import threading
    mine = threading.get_ident()
    seen = {}

    def hook(call):
        seen["thread"], seen["busy"] = threading.get_ident(), draft.busy(six_graded) is not None or (draft.notes_dir(six_graded) / paths.RUBRIC_LOCK).exists()
    fake_roles.hook = hook
    worker = threading.Thread(target=lambda: calibration.run_calibration(six_graded, JOB(), by="נועה", role=fake_roles))
    worker.start()
    worker.join(30)
    assert seen["thread"] != mine and seen["busy"] is True
    assert not (draft.notes_dir(six_graded) / paths.RUBRIC_LOCK).exists() and len(dilemmas.read(six_graded)) == 1


# ---------- what the role reads: the questions with most uncovered mistakes ----------
def test_the_agents_paragraphs_are_those_of_the_questions_with_most_uncovered_mistakes(six_graded, built_draft, fake_roles, rubric_json):
    a = six_graded
    q0, q1 = (q["n"] for q in rubric_json["questions"])
    agents = draft.draft_dir(a) / "Agents"
    agents.mkdir(parents=True, exist_ok=True)
    (agents / "solver.md").write_text(f"# solver\n\n- {q0} א: הפותר כתב משהו אחר לגמרי\n", encoding="utf-8")        # only grader-*.md and findings.md are read
    (agents / "grader-1.md").write_text(f"# grader-1\n\n- {q0} א: 0002 כתב איחוד במקום חיתוך\n- {q1} א: 0004 שכח את הקבוצה הריקה\n", encoding="utf-8")
    (draft.draft_dir(a) / "findings.md").write_text(f"# ממצאים\n\n- {q0} א: חיתוך ריק בלי נימוק, 3 מתוך 6\n", encoding="utf-8")
    # question 0 has uncovered mistakes (the default notes), question 1 has none of its own: no mistake is listed for it
    for n in range(1, 7):
        put(a, f"{n:04d}", current(a), mistakes=[["טעות חדשה שאין לה שורה"], []])
    seen = _seen(fake_roles)
    calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    assert "0002 כתב איחוד" in seen["agents.md"] and "חיתוך ריק בלי נימוק, 3 מתוך 6" in seen["agents.md"]
    assert "0004 שכח את הקבוצה הריקה" not in seen["agents.md"] and "הפותר כתב משהו אחר" not in seen["agents.md"]
    assert json.loads(seen["rubric.json"]) == rubric_json                       # the whole rubric: the rows to compare with


def test_a_labels_of_the_check_map_to_the_rubrics_questions_only_through_deliver(six_graded, built_draft, fake_roles, rubric_json):
    """calibrate.build counts a question's mistakes by the question's index; the notes' points are by the grading labels, so the
    notes are laid out by `deliver.label_matches` first: a question that two labels belong to gets both labels' mistakes."""
    a = six_graded
    r = json.loads(json.dumps(rubric_json))
    r["questions"] = [{**r["questions"][0], "n": "9", "sections": [{**r["questions"][0]["sections"][0], "letter": "א", "points": 25},
                                                                    {**r["questions"][0]["sections"][0], "letter": "ב", "points": 25}]}]
    r["questions"][0]["points"] = 50
    labels = ["9א", "9ב"]
    laid = calibration.by_question(
        [{"number": "0001", "points": [10.0, 20.0], "mistakes": [["א"], ["ב"]], "unsure": [False, True]}], r, labels)
    [q] = laid
    assert q["points"] == [30.0] and q["mistakes"] == [["א", "ב"]] and q["unsure"] == [True] and q["number"] == "0001"
    both = r["questions"][0]
    assert [m["label"] for m in deliver.label_matches(both, labels)] == labels


# ---------- privacy ----------
def test_a_name_from_a_note_or_the_answer_never_reaches_a_file_the_input_or_a_dilemma(six_graded, built_draft, fake_roles, work_root):
    a = six_graded
    _write_key(a, {"0001": SECRET_NAME})
    for n in range(1, 7):
        put(a, f"{n:04d}", current(a), mistakes=[[f"{SECRET_NAME} כתבה ל-dana.levi@example.com את {SECRET_ID} חיתוך ריק"], []])
    q0 = json.loads((built_draft / paths.RUBRIC_JSON).read_text(encoding="utf-8"))["questions"][0]["n"]
    fake_roles.calibration = {
        "voices": f"{SECRET_NAME} כתבה את זה", "questions": [f"האם {SECRET_NAME} ({SECRET_ID}) צדקה?"],
        "patches": [{"q": q0, "letter": "א", "action": "add", "desc": f"{SECRET_NAME} חיתוך ריק dana.levi@example.com",
                     "type": "סימון", "regular": "2", "strict": "3"}]}
    seen = _seen(fake_roles)
    calibration.run_calibration(a, JOB(), by="נועה", role=fake_roles)
    for secret in ("Dana", "Levi", SECRET_ID, "dana.levi@example.com"):
        assert secret not in "".join(seen.values())
        assert secret not in "".join(p.read_text(encoding="utf-8", errors="replace") for p in draft.notes_dir(a).rglob("*") if p.is_file()
                                     and p.suffix in (".json", ".md"))
    assert dilemmas.read(a)                                                    # the round still made its dilemmas


def test_the_round_file_holds_work_numbers_and_never_a_name(six_graded, built_draft, fake_roles):
    _write_key(six_graded, {"0003": SECRET_NAME})
    calibration.run_calibration(six_graded, JOB(), by="נועה", role=fake_roles)
    saved = (draft.draft_dir(six_graded) / "Rounds" / "calibration-1.json").read_text(encoding="utf-8")
    assert "0003" in saved and SECRET_NAME not in saved and set(json.loads(saved)) >= {"n", "at", "by", "numbers", "voices", "dilemmas", "logged"}


def test_the_cost_line_is_the_briefs():
    assert calibration.COST == "≈ 15–25K טוקנים"


# ---------- Ruling F-minors (b): the works that do not count toward the 50, and why ----------
def test_graded_works_with_no_fingerprint_that_do_not_count_are_counted_apart(assignment):
    more_submissions(assignment, 60)
    now = current(assignment)
    delivered = record(assignment, "rubric_delivered", "מתן", points={}, files=[])["at"]
    mark = datetime.fromisoformat(delivered).astimezone().replace(tzinfo=None)
    before, after = (mark - timedelta(hours=1)).isoformat(timespec="seconds"), (mark + timedelta(hours=1)).isoformat(timespec="seconds")
    put(assignment, "0001", now, at=before)                       # counts
    put(assignment, "0002", "aaaaaaaaaaaaaaaa", at=after)         # another rubric's: not one of these
    put(assignment, "0003", "", at=before)                        # no fingerprint, before the delivery: one of these
    put(assignment, "0004", "", at=after)                         # no fingerprint, after the delivery: counts
    put(assignment, "0005", "", at=before, approved=True)         # one of these, approved or not
    assert calibration.eligible(assignment) == {"graded": 2, "needed": 48, "ok": False}
    assert calibration.uncounted(assignment) == 2
    got = calibration.view(assignment)
    assert got["uncounted"] == 2 and got["graded"] == 2


def test_with_no_delivery_on_record_every_work_with_no_fingerprint_is_apart(assignment):
    put(assignment, "0001", "", at="2026-12-20T10:00:00")
    put(assignment, "0002", "", at="2026-12-20T11:00:00")
    put(assignment, "0003", current(assignment), at="2026-12-20T12:00:00")
    assert calibration.uncounted(assignment) == 2 and calibration.eligible(assignment)["graded"] == 1
    assert calibration.uncounted(assignment.parent / "no such folder") == 0
