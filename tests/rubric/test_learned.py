"""Learned-rule proposals (rubric/learned.py, item 23): course-wide dilemma decisions and repeated grade edits of one question
in one direction become proposals; only `accept` (a course manager's, by the server's gate) changes the course settings."""
import csv
import json
import shutil

import pytest

from activity_log import record
from moodle import course_settings, paths
from rubric import dilemmas, learned
from tests.rubric.conftest import LABELS

ME = "מנהלת (PC)"
OTHER = "בודק (OTHER-PC)"
SECTION = {"q": LABELS[0], "letter": "א"}
RULE = "לא מורידים על סימון וקטור"


def _second(assignment):
    """`Assignment 1` of the same course: the same details, no draft."""
    b = assignment.parent / "Assignment 1"
    b.mkdir()
    shutil.copy(assignment / paths.INFO, b / paths.INFO)
    return b


def _decide(a, text, scope="course", source="new-grader", options=("כן", "לא")):
    got = dilemmas.add(a, [{"source": source, "q": LABELS[0], "section": SECTION, "seen": 3, "text": text, "options": list(options)}])
    return dilemmas.decide(a, got[0]["id"], RULE, scope, ME)


def _edit(a, number, question=0, down=True, reason="", by=OTHER, points=(40, 30)):
    """One `grade_edit` event as grading/grade_edit.py writes it: points per question in order, ";" between them."""
    before = list(points)
    after = list(points)
    after[question] += -5 if down else 5
    return record(a, "grade_edit", by, number=number, **{"from": 70, "to": 65 if down else 75},
                  points_from=";".join(map(str, before)), points_to=";".join(map(str, after)), reason=reason, kind="graded")


def _key(a, rows):
    """The key table: number → a made-up name inside `original_folder` (grading.student_names reads it)."""
    with (a / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["number", "anon_file", "participant_id", "original_folder", "original_file"])
        w.writeheader()
        for number, name in rows:
            w.writerow({"number": number, "anon_file": f"{number}.pdf", "participant_id": "1",
                        "original_folder": f"{name}_1_assignsubmission_file", "original_file": "x.pdf"})


def _done(course_dir):
    return sorted(p.name for p in (course_dir / paths.LEARNED_PROPOSALS).glob("*.json")) if (course_dir / paths.LEARNED_PROPOSALS).is_dir() else []


def test_a_course_decision_is_a_proposal(assignment, built_draft, course_dir):
    _decide(assignment, "סימון של וקטור: האם להוריד?")
    got = learned.proposals(course_dir)
    assert len(got) == 1
    p = got[0]
    assert p["kind"] == "dilemma" and p["from"] == "Assignment 0" and p["text"] == f"סימון של וקטור: האם להוריד? — {RULE}" and isinstance(p["id"], str) and p["id"]
    assert p["label"] == LABELS[0] and p["question"] == "סימון של וקטור: האם להוריד?"
    assert set(p) <= {"id", "kind", "text", "from", "label", "question", "reasons"}
    # a decision for the section or the assignment, or none at all, is not for the course
    _decide(assignment, "דילמה של סעיף", scope="section")
    got2 = dilemmas.add(assignment, [{"source": "new-grader", "q": LABELS[1], "section": None, "seen": 1, "text": "עוד אחת", "options": ["א", "ב"]}])
    dilemmas.decide(assignment, got2[0]["id"], "כל המטלה", "assignment", ME)
    dilemmas.add(assignment, [{"source": "new-grader", "q": LABELS[1], "section": None, "seen": 1, "text": "פתוחה", "options": ["א", "ב"]}])
    assert [x["id"] for x in learned.proposals(course_dir)] == [p["id"]]


def test_a_dilemma_proposal_comes_from_every_assignment_of_the_course(assignment, built_draft, course_dir):
    _decide(assignment, "אחת")
    b = _second(assignment)
    _decide(b, "שתיים")
    assert sorted(p["from"] for p in learned.proposals(course_dir)) == ["Assignment 0", "Assignment 1"]


def test_a_calibration_decline_is_record_only_but_a_course_answer_is_a_proposal(assignment, built_draft, course_dir):
    patch = {"q": LABELS[0], "letter": "א", "action": "note", "note": "x"}
    got = dilemmas.add(assignment, [
        {"source": "calibration", "q": LABELS[0], "section": SECTION, "seen": 5, "text": "להוסיף שורה?", "options": ["כן", "לא"], "patch": patch},
        {"source": "calibration", "q": LABELS[1], "section": None, "seen": 5, "text": "כמה נקודות?", "options": []}])
    dilemmas.decide(assignment, got[0]["id"], "לא", "course", ME)                  # the decline option, any scope: record only
    assert learned.proposals(course_dir) == []
    dilemmas.decide(assignment, got[1]["id"], "הכול, בלי הפחתה על סימון", "course", ME)
    assert [p["text"] for p in learned.proposals(course_dir)] == ["כמה נקודות? — הכול, בלי הפחתה על סימון"]


def test_three_edits_of_one_question_in_one_direction_are_a_proposal(assignment, course_dir):
    _edit(assignment, "0001")
    _edit(assignment, "0002")
    assert learned.proposals(course_dir) == []                                        # two are not
    _edit(assignment, "0003", reason="הסימון [v]B לא טעות")
    got = learned.proposals(course_dir)
    assert len(got) == 1
    p = got[0]
    assert p["kind"] == "edits" and p["count"] == learned.REPEATS == 3 and p["label"] == LABELS[0] and p["direction"] == "down"
    assert p["from"] == "Assignment 0" and p["reasons"] == ["הסימון [v]B לא טעות"] and p["text"].strip()
    assert "0001" not in json.dumps(p, ensure_ascii=False)                              # a proposal carries counts, never a work's number


def test_edits_are_counted_by_question_direction_and_work(assignment, course_dir):
    _edit(assignment, "0001")                        # one down in question 1
    _edit(assignment, "0003", down=False)            # one up in question 1: another direction
    _edit(assignment, "0004", question=1)            # one down in question 2: another question
    for _ in range(3):
        _edit(assignment, "0005", down=True, by=ME)  # one work edited three times is one edit: two works so far
    assert learned.proposals(course_dir) == []
    _edit(assignment, "0006")                        # the third work: now three works went down in question 1
    p = learned.proposals(course_dir)
    assert [(x["label"], x["direction"], x["count"]) for x in p] == [(LABELS[0], "down", 3)]
    for n in ("0007", "0008", "0009"):
        _edit(assignment, n, down=False)
    assert sorted((x["label"], x["direction"]) for x in learned.proposals(course_dir)) == [(LABELS[0], "down"), (LABELS[0], "up")]


def test_an_edit_that_changed_no_question_or_has_no_points_is_not_counted(assignment, course_dir):
    for n in ("0001", "0002", "0003"):
        record(assignment, "grade_edit", OTHER, number=n, **{"from": 70, "to": 70}, points_from="40;30", points_to="40;30", reason="", kind="graded")
        record(assignment, "grade_edit", OTHER, number=n, **{"from": 70, "to": 65}, points_from=None, points_to="35;30", reason="", kind="graded")
        record(assignment, "grade_edit_failed", OTHER, number=n, **{"from": 70, "to": 65}, points_from="40;30", points_to="35;30", reason="")
    assert learned.proposals(course_dir) == []


def test_the_reasons_are_distinct_at_most_five_and_scrubbed_with_the_assignments_own_names(assignment, course_dir):
    _key(assignment, [("0001", "Dana Levi")])
    reasons = ["Dana Levi כתבה נכון", "לא טעות", "לא טעות", "סימון שונה", "דרך אחרת", "עוד דרך", "ועוד", "שביעית"]
    for i, why in enumerate(reasons, start=1):
        _edit(assignment, f"{i:04d}", reason=why)
    got = learned.proposals(course_dir)[0]
    assert len(got["reasons"]) == 5 and len(set(got["reasons"])) == 5
    assert all("Dana" not in r and "Levi" not in r for r in got["reasons"]), got["reasons"]
    assert got["reasons"][0].strip() == "כתבה נכון" and "לא טעות" in got["reasons"]


def test_an_email_or_id_in_a_reason_is_dropped_even_if_the_edit_left_it(assignment, course_dir):
    # edit_grade scrubs a reason before it is logged; an older or hand-written event may still hold one
    for n, why in (("0001", "כתבה noa@example.com"), ("0002", "ת\"ז 123456789"), ("0003", "")):
        _edit(assignment, n, reason=why)
    text = json.dumps(learned.proposals(course_dir), ensure_ascii=False)
    assert "example.com" not in text and "123456789" not in text


def test_accept_adds_a_learned_rule_and_it_is_not_proposed_again(assignment, built_draft, course_dir):
    course_settings.save(course_dir, "מישהי", {"level": "strict", "learned": [{"text": "כלל קודם", "at": "2026-12-01T10:00:00", "by": "מישהי"}]})
    _decide(assignment, "סימון של וקטור")
    pid = learned.proposals(course_dir)[0]["id"]
    got = learned.accept(course_dir, pid, "לא מורידים על סימון וקטור", "מנהלת")
    saved = course_settings.read(course_dir)
    assert got == saved
    assert saved["learned"][-1]["text"] == "לא מורידים על סימון וקטור" and saved["learned"][-1]["by"] == "מנהלת"
    assert saved["learned"][-1]["at"] and saved["learned"][0]["text"] == "כלל קודם" and len(saved["learned"]) == 2
    assert saved["level"] == "strict" and saved["by"] == "מנהלת"                      # the whole current settings, plus the rule
    assert pid not in [p["id"] for p in learned.proposals(course_dir)]
    assert _done(course_dir) == ["מנהלת.json"]
    assert json.loads((course_dir / paths.LEARNED_PROPOSALS / "מנהלת.json").read_text(encoding="utf-8")) == {"done": [pid]}


def test_accept_with_no_settings_yet_starts_from_the_defaults(assignment, built_draft, course_dir):
    _decide(assignment, "סימון של וקטור")
    pid = learned.proposals(course_dir)[0]["id"]
    saved = learned.accept(course_dir, pid, "כלל", "מנהלת")
    assert saved["level"] == "normal" and [x["text"] for x in saved["learned"]] == ["כלל"]


@pytest.mark.parametrize("text", ["", "   ", "\n"])
def test_accept_refuses_an_empty_text_and_writes_nothing(assignment, built_draft, course_dir, text):
    _decide(assignment, "סימון של וקטור")
    pid = learned.proposals(course_dir)[0]["id"]
    with pytest.raises(ValueError, match="כלל"):
        learned.accept(course_dir, pid, text, "מנהלת")
    assert not (course_dir / paths.COURSE_SETTINGS).exists() and _done(course_dir) == []
    assert [p["id"] for p in learned.proposals(course_dir)] == [pid]


def test_accept_refuses_a_text_past_the_limit_and_a_full_list(assignment, built_draft, course_dir):
    _decide(assignment, "סימון של וקטור")
    pid = learned.proposals(course_dir)[0]["id"]
    with pytest.raises(ValueError, match=str(course_settings.MAX_LEARNED_TEXT)):
        learned.accept(course_dir, pid, "א" * (course_settings.MAX_LEARNED_TEXT + 1), "מנהלת")
    assert learned.accept(course_dir, pid, "א" * course_settings.MAX_LEARNED_TEXT, "מנהלת")["learned"][-1]["text"] == "א" * 500
    _decide(_second(assignment), "אחרת")
    full = {"learned": [{"text": f"כלל {i}", "at": "2026-12-01T10:00:00", "by": "x"} for i in range(course_settings.MAX_LEARNED)]}
    course_settings.save(course_dir, "מנהלת", full)
    pid2 = learned.proposals(course_dir)[0]["id"]
    with pytest.raises(ValueError, match=str(course_settings.MAX_LEARNED)):
        learned.accept(course_dir, pid2, "כלל נוסף", "מנהלת")
    assert len(course_settings.read(course_dir)["learned"]) == course_settings.MAX_LEARNED
    assert pid2 in [p["id"] for p in learned.proposals(course_dir)]                   # a refused accept does not use the proposal up


def test_accept_of_an_id_that_is_not_proposed_is_refused(assignment, built_draft, course_dir):
    _decide(assignment, "סימון של וקטור")
    pid = learned.proposals(course_dir)[0]["id"]
    with pytest.raises(ValueError, match="הצעה"):
        learned.accept(course_dir, "nothing", "כלל", "מנהלת")
    learned.accept(course_dir, pid, "כלל", "מנהלת")
    with pytest.raises(ValueError, match="הצעה"):
        learned.accept(course_dir, pid, "כלל שוב", "מנהלת")                            # already taken: not added twice
    assert len(course_settings.read(course_dir)["learned"]) == 1


def test_a_proposal_whose_text_is_already_a_rule_is_not_proposed(assignment, built_draft, course_dir):
    course_settings.save(course_dir, "מישהי", {"learned": [{"text": f" סימון של וקטור  —  {RULE} ", "at": "2026-12-01T10:00:00", "by": "מישהי"}]})
    _decide(assignment, "סימון של וקטור")
    assert learned.proposals(course_dir) == []


def test_a_decision_that_is_only_an_options_words_carries_its_question_and_one_rule_does_not_hide_another(assignment, built_draft, course_dir):
    first = dilemmas.add(assignment, [{"source": "new-grader", "q": LABELS[0], "section": SECTION, "seen": 3, "text": "וקטור שסומן בחץ: מורידים?", "options": ["לקבל", "לא לקבל"]}])
    second = dilemmas.add(assignment, [{"source": "new-grader", "q": LABELS[1], "section": None, "seen": 2, "text": "פתרון בהצבה ישירה: מקבלים?", "options": ["לקבל", "לא לקבל"]}])
    dilemmas.decide(assignment, first[0]["id"], "לקבל", "course", ME)
    got = learned.proposals(course_dir)
    assert [(p["label"], p["question"], p["text"]) for p in got] == [(LABELS[0], "וקטור שסומן בחץ: מורידים?", "וקטור שסומן בחץ: מורידים? — לקבל")]
    learned.accept(course_dir, got[0]["id"], got[0]["text"], "מנהלת")
    dilemmas.decide(assignment, second[0]["id"], "לקבל", "course", ME)            # the same word, another question: still proposed
    assert [p["text"] for p in learned.proposals(course_dir)] == ["פתרון בהצבה ישירה: מקבלים? — לקבל"]


def test_a_long_question_is_cut_so_the_default_text_fits_a_rule(assignment, built_draft, course_dir):
    dilemmas.add(assignment, [{"source": "new-grader", "q": LABELS[0], "section": SECTION, "seen": 3, "text": "ש" * 900, "options": ["לקבל"]}])
    dilemmas.decide(assignment, "d1", "לקבל", "course", ME)
    p = learned.proposals(course_dir)[0]
    assert len(p["text"]) <= course_settings.MAX_LEARNED_TEXT and p["text"].endswith(" — לקבל")
    learned.accept(course_dir, p["id"], p["text"], "מנהלת")


def test_the_unfinished_stub_of_an_edits_proposal_is_refused(assignment, course_dir):
    for n in ("0001", "0002", "0003"):
        _edit(assignment, n)
    p = learned.proposals(course_dir)[0]
    for text in (p["text"], p["text"].strip(), "משהו אחר. הכלל:", "  הכלל:  "):
        with pytest.raises(ValueError, match="הכלל"):
            learned.accept(course_dir, p["id"], text, "מנהלת")
    assert not (course_dir / paths.COURSE_SETTINGS).exists() and _done(course_dir) == []
    assert learned.accept(course_dir, p["id"], p["text"] + "לא מורידים על סימון", "מנהלת")["learned"][-1]["text"].endswith("לא מורידים על סימון")


def test_an_accept_that_another_computers_newer_settings_overrode_is_not_marked_done(assignment, built_draft, course_dir):
    _decide(assignment, "סימון של וקטור")
    pid = learned.proposals(course_dir)[0]["id"]
    mine = course_settings.read(course_dir)
    other = {k: v for k, v in mine.items() if k != "by"} | {"level": "strict", "at": "2099-01-01T00:00:00+00:00", "by": "אחר"}
    folder = course_dir / paths.COURSE_SETTINGS
    folder.mkdir(parents=True)
    (folder / "אחר.json").write_text(json.dumps(other, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(learned.NotTaken, match="נשארה"):
        learned.accept(course_dir, pid, "כלל", "מנהלת")
    assert _done(course_dir) == [] and [p["id"] for p in learned.proposals(course_dir)] == [pid]      # still waiting


def test_an_edits_id_follows_the_question_position_not_its_label(assignment, course_dir, monkeypatch):
    from rubric import edit
    for n in ("0001", "0002", "0003"):
        _edit(assignment, n, question=1)
    named = learned.proposals(course_dir)[0]
    assert named["label"] == LABELS[1]
    learned.dismiss(course_dir, named["id"], "מנהלת")
    for failure in (ValueError("no details now"), OSError("OneDrive is syncing it")):
        def boom(a_dir, failure=failure):
            raise failure
        monkeypatch.setattr(edit, "question_points", boom)
        assert learned.proposals(course_dir) == [], failure          # the dismissed one does not come back, and the read does not fail
    monkeypatch.undo()
    _edit(assignment, "0004", question=1)
    monkeypatch.setattr(edit, "question_points", lambda a: (_ for _ in ()).throw(OSError("x")))
    assert learned.proposals(course_dir) == []


def test_dismissed_is_gone_for_everyone(assignment, built_draft, course_dir):
    _decide(assignment, "סימון של וקטור")
    _decide(_second(assignment), "אחרת")
    first, second = (p["id"] for p in learned.proposals(course_dir))
    assert learned.dismiss(course_dir, first, "מנהלת") is None
    assert [p["id"] for p in learned.proposals(course_dir)] == [second]                # gone for the one who dismissed it
    # a person on another computer: their file is theirs; the done-set is the union of all files, so it is gone for them too
    other = course_dir / paths.LEARNED_PROPOSALS / "אחר.json"
    other.write_text(json.dumps({"done": [second]}), encoding="utf-8")
    assert learned.proposals(course_dir) == []
    assert not (course_dir / paths.COURSE_SETTINGS).exists()                           # dismissing never changes the settings
    # each person wrote only their own file
    assert json.loads((course_dir / paths.LEARNED_PROPOSALS / "מנהלת.json").read_text(encoding="utf-8")) == {"done": [first]}
    assert json.loads(other.read_text(encoding="utf-8")) == {"done": [second]}


def test_dismiss_adds_to_my_own_file_and_leaves_the_others_alone(assignment, built_draft, course_dir):
    _decide(assignment, "סימון של וקטור")
    _decide(_second(assignment), "אחרת")
    first, second = (p["id"] for p in learned.proposals(course_dir))
    folder = course_dir / paths.LEARNED_PROPOSALS
    folder.mkdir()
    (folder / "אחר.json").write_text(json.dumps({"done": ["old"]}), encoding="utf-8")
    before = (folder / "אחר.json").read_bytes()
    learned.dismiss(course_dir, first, "מנהלת")
    learned.dismiss(course_dir, second, "מנהלת")
    learned.dismiss(course_dir, second, "מנהלת")                                       # twice is once
    assert json.loads((folder / "מנהלת.json").read_text(encoding="utf-8")) == {"done": [first, second]}
    assert (folder / "אחר.json").read_bytes() == before


def test_dismissing_an_id_that_is_not_proposed_writes_nothing(assignment, built_draft, course_dir):
    learned.dismiss(course_dir, "never-proposed", "מנהלת")
    assert _done(course_dir) == []


def test_a_broken_proposal_file_is_skipped(assignment, built_draft, course_dir):
    _decide(assignment, "סימון של וקטור")
    folder = course_dir / paths.LEARNED_PROPOSALS
    folder.mkdir()
    (folder / "שבור.json").write_text("{not json", encoding="utf-8")
    (folder / "זר.json").write_text(json.dumps({"done": "not a list"}), encoding="utf-8")
    assert len(learned.proposals(course_dir)) == 1


def test_proposals_only_reads(assignment, built_draft, course_dir, tree_hash):
    _decide(assignment, "סימון של וקטור")
    for n in ("0001", "0002", "0003"):
        _edit(assignment, n, reason="סיבה")
    before = tree_hash(course_dir.parent.parent.parent)
    first = learned.proposals(course_dir)
    assert len(first) == 2
    assert tree_hash(course_dir.parent.parent.parent) == before and learned.proposals(course_dir) == first


def test_a_course_without_proposals_or_with_an_unreadable_dilemmas_file_answers(assignment, course_dir):
    assert learned.proposals(course_dir) == []
    notes = assignment / paths.PEDAGOGY[1] / paths.RUBRIC_NOTES
    notes.mkdir(parents=True, exist_ok=True)
    (notes / paths.DILEMMAS).write_text("{not json", encoding="utf-8")
    for n in ("0001", "0002", "0003"):
        _edit(assignment, n)
    assert [p["kind"] for p in learned.proposals(course_dir)] == ["edits"]             # the other source still shows


def test_the_label_falls_back_to_the_question_number_without_details(tmp_path, monkeypatch):
    monkeypatch.setenv("ASSIGNMENT_DATA", str(tmp_path))
    course = tmp_path / "2026-2027" / "A" / "Linear Algebra"
    a = course / "Assignment 0"
    a.mkdir(parents=True)
    (a / paths.INFO).write_text("{}", encoding="utf-8")                                 # details that say no questions
    for n in ("0001", "0002", "0003"):
        _edit(a, n, question=1)
    p = learned.proposals(course)
    assert [(x["label"], x["count"]) for x in p] == [("שאלה 2", 3)]
