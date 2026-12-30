import json
import threading

import pytest

from moodle import paths
from rubric import dilemmas, draft, patches

SECTION = {"q": "קבוצות 11", "letter": "א"}
ITEM = {"source": "new-grader", "q": "קבוצות 11", "section": SECTION, "seen": 2, "text": "שאלה", "options": ["כן", "לא"]}
OTHER = "dana (OTHER-PC)"


def _file(a):
    return draft.notes_dir(a) / paths.DILEMMAS


def _notes_text(a):
    f = draft.draft_dir(a) / paths.GRADING_NOTES_MD
    return f.read_text(encoding="utf-8") if f.is_file() else ""


def _lock_of_another(a):
    draft.notes_dir(a).mkdir(parents=True, exist_ok=True)
    (draft.notes_dir(a) / paths.RUBRIC_LOCK).write_text(f"{OTHER} pid=1", encoding="utf-8")


# ---------- the file ----------
def test_dilemmas_get_ids_and_the_same_source_and_text_is_not_added_twice(assignment, built_draft):
    got = dilemmas.add(assignment, [ITEM, {**ITEM, "text": "שאלה אחרת"}])
    assert [d["id"] for d in got] == ["d1", "d2"] and got[0]["decision"] is None and got[0]["applied"] == ""
    assert dilemmas.add(assignment, [ITEM]) == []                                  # same source and text
    assert len(dilemmas.add(assignment, [{**ITEM, "source": "lint"}])) == 1        # another source is another dilemma
    dilemmas.remove(assignment, "d2")
    assert dilemmas.add(assignment, [{**ITEM, "text": "עוד אחת"}])[0]["id"] == "d4"   # ids are never reused
    assert [d["id"] for d in dilemmas.read(assignment)] == ["d1", "d3", "d4"]


def test_reading_with_no_file_is_empty_and_writes_nothing(assignment, tree_hash):
    assert dilemmas.read(assignment) == [] and not _file(assignment).exists()


def test_an_unreadable_file_is_an_error_not_an_empty_list(assignment, built_draft):
    _file(assignment).write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="לא נקרא"):
        dilemmas.read(assignment)
    with pytest.raises(ValueError):
        dilemmas.add(assignment, [ITEM])
    assert _file(assignment).read_text(encoding="utf-8") == "{not json"


@pytest.mark.parametrize("bad", [{**ITEM, "source": "x"}, {**ITEM, "text": " "}, {**ITEM, "section": {"q": "a"}},
                                 {**ITEM, "options": "כן"}, {**ITEM, "seen": -1}, {**ITEM, "text": "כתבה noa@example.com"},
                                 {**ITEM, "text": "ת\"ז 123456789 כתבה"}, {**ITEM, "options": ["a@b.co"]}])
def test_a_bad_item_is_refused_and_nothing_is_written(assignment, built_draft, bad):
    with pytest.raises(ValueError):
        dilemmas.add(assignment, [ITEM, bad])
    assert not _file(assignment).exists()


def test_a_manual_dilemma_is_open_and_the_same_text_returns_the_same_one(assignment, built_draft):
    d = dilemmas.add_manual(assignment, "קבוצות 12", "האם מורידים על סימון?", "מתן")
    assert d["source"] == "manual" and d["decision"] is None and d["q"] == "קבוצות 12" and d["section"] is None and d["by"] == "מתן"
    assert dilemmas.add_manual(assignment, "קבוצות 12", "האם מורידים על סימון?", "מתן")["id"] == d["id"]
    assert len(dilemmas.read(assignment)) == 1


def test_counts_are_open_and_decided(assignment, built_draft):
    a, b = dilemmas.add(assignment, [ITEM, {**ITEM, "text": "ב"}])
    dilemmas.decide(assignment, a["id"], "כן", "course", "מתן")
    assert dilemmas.counts(dilemmas.read(assignment)) == {"open": 1, "decided": 1}


# ---------- decisions ----------
def test_a_section_decision_becomes_a_note_in_the_draft(assignment, built_draft, fake_render):
    d = dilemmas.add(assignment, [ITEM])[0]
    done = dilemmas.decide(assignment, d["id"], "לא מורידים על סימון", "section", "מתן")
    assert "לא מורידים על סימון" in draft.read_rubric(assignment)["questions"][0]["sections"][0]["note"]
    assert done["decision"]["scope"] == "section" and done["decision"]["by"] == "מתן" and done["decision"]["at"]
    assert "סעיף א" in done["applied"] and dilemmas.read(assignment)[0]["decision"]["text"] == "לא מורידים על סימון"
    assert draft.read_state(assignment)["rendered_from"] == draft.rubric_sha(assignment)        # built again from the new table
    assert fake_render.calls[-1]["questions"][0]["sections"][0]["note"].endswith("לא מורידים על סימון.")


def test_what_the_grader_reads_makes_sense_on_its_own():
    guess = {"source": "new-grader", "text": "חץ חסר: מורידים?", "options": ["חץ חסר מעל וקטור: הערה בלבד", "חץ חסר מעל וקטור: מורידים 1"]}
    assert dilemmas.rule_text(guess, guess["options"][1]) == "חץ חסר מעל וקטור: מורידים 1"            # a whole instruction, as it is
    assert dilemmas.rule_text({**guess, "source": "chair"}, guess["options"][0]) == "חץ חסר מעל וקטור: הערה בלבד"
    assert dilemmas.rule_text(guess, "לא") == "חץ חסר: מורידים? — הוכרע: לא"
    assert dilemmas.rule_text({"source": "manual", "text": "האם לקבל גאוס?"}, "כן") == "האם לקבל גאוס? — הוכרע: כן"


def test_an_item_keeps_the_work_it_came_from(assignment, built_draft):
    got = dilemmas.add(assignment, [{**ITEM, "work": "0002"}, {**ITEM, "text": "ב", "work": "Dana"}])
    assert got[0]["work"] == "0002" and "work" not in got[1]


def test_two_decisions_in_one_section_are_two_sentences(assignment, built_draft):
    guess = {**ITEM, "options": ["חץ חסר: הערה בלבד", "חץ חסר: מורידים 1"]}
    for text in ("חץ חסר", "סוגריים חסרים"):
        d = dilemmas.add(assignment, [{**guess, "text": text, "options": [f"{text}: הערה בלבד", f"{text}: מורידים 1"]}])[0]
        dilemmas.decide(assignment, d["id"], f"{text}: מורידים 1", "section", "מתן", build=False)
    note = draft.read_rubric(assignment)["questions"][0]["sections"][0]["note"]
    assert note.endswith("חץ חסר: מורידים 1. סוגריים חסרים: מורידים 1.")


def test_an_assignment_decision_is_a_line_for_the_grader(assignment, built_draft, fake_render):
    before, calls = draft.rubric_sha(assignment), len(fake_render.calls)
    d = dilemmas.add(assignment, [ITEM])[0]
    done = dilemmas.decide(assignment, d["id"], "מתחשבים בסימון אחר", "assignment", "מתן")
    assert "- קבוצות 11: שאלה — הוכרע: מתחשבים בסימון אחר" in _notes_text(assignment).splitlines()
    assert draft.rubric_sha(assignment) == before and len(fake_render.calls) == calls          # the table is not touched or built again
    assert "הערות לבדיקה" in done["applied"] and "d1" in (draft.draft_dir(assignment) / paths.RUBRIC_LOG).read_text(encoding="utf-8")
    d2 = dilemmas.add(assignment, [{**ITEM, "text": "עוד"}])[0]
    dilemmas.decide(assignment, d2["id"], "כלל שני", "assignment", "מתן")
    lines = _notes_text(assignment).splitlines()
    assert lines[0].startswith("#") and lines[-2:] == ["- קבוצות 11: שאלה — הוכרע: מתחשבים בסימון אחר", "- קבוצות 11: עוד — הוכרע: כלל שני"]


def test_a_course_decision_changes_nothing_in_the_draft(assignment, built_draft, tree_hash):
    d = dilemmas.add(assignment, [ITEM])[0]
    tree = tree_hash(draft.draft_dir(assignment))
    done = dilemmas.decide(assignment, d["id"], "לכל הקורס: לא מורידים", "course", "מתן")
    assert tree_hash(draft.draft_dir(assignment)) == tree                                       # not one byte of the draft
    assert done["decision"]["scope"] == "course" and done["decision"]["text"] == "לכל הקורס: לא מורידים"
    assert dilemmas.read(assignment)[0]["decision"]["scope"] == "course" and "קורס" in done["applied"]
    assert not (draft.draft_dir(assignment) / paths.GRADING_NOTES_MD).exists()


def test_a_decision_on_an_imported_draft_goes_to_the_notes_file(assignment, tree_hash):
    draft.write_state(assignment, kind="imported", step="dilemmas", by="מתן", rendered_from="imported")
    assert draft.read_rubric(assignment) is None
    d = dilemmas.add(assignment, [ITEM])[0]
    done = dilemmas.decide(assignment, d["id"], "מקבלים גם סימון אחר", "section", "מתן")        # a section, but no rubric.json to patch
    assert "- קבוצות 11 סעיף א: שאלה — הוכרע: מקבלים גם סימון אחר" in _notes_text(assignment).splitlines()
    assert not (draft.draft_dir(assignment) / paths.RUBRIC_JSON).exists() and "הערות לבדיקה" in done["applied"]
    assert draft.read_state(assignment)["rendered_from"] == "imported"


def test_the_line_for_the_grader_names_the_question_as_the_grading_knows_it(assignment, built_draft):
    details = assignment / paths.INFO
    info = json.loads(details.read_text(encoding="utf-8"))
    info["rubric"] = {"questions": [{"label": "דף קבוצות 11", "points": 50}, {"label": "דף קבוצות 12", "points": 50}]}
    details.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    d = dilemmas.add(assignment, [ITEM])[0]
    dilemmas.decide(assignment, d["id"], "כלל", "assignment", "מתן")
    assert "- דף קבוצות 11: שאלה — הוכרע: כלל" in _notes_text(assignment).splitlines()


def test_a_decision_during_anothers_build_is_refused(assignment, built_draft, tree_hash):
    d = dilemmas.add(assignment, [ITEM, {**ITEM, "text": "ב", "section": None}])[0]
    _lock_of_another(assignment)
    file, tree = _file(assignment).read_bytes(), tree_hash(draft.draft_dir(assignment))
    for scope in dilemmas.SCOPES:
        with pytest.raises(draft.Busy) as e:
            dilemmas.decide(assignment, d["id"], "כן", scope, "מתן")
        assert e.value.who == OTHER and e.value.since
    with pytest.raises(draft.Busy):
        dilemmas.add(assignment, [{**ITEM, "text": "חדשה"}])
    with pytest.raises(draft.Busy):
        dilemmas.remove(assignment, d["id"])
    assert _file(assignment).read_bytes() == file and tree_hash(draft.draft_dir(assignment)) == tree


def test_a_conflict_copy_of_dilemmas_json_refuses_every_write(assignment, built_draft):
    d = dilemmas.add(assignment, [ITEM])[0]
    copy = draft.notes_dir(assignment) / "Dilemmas-DESKTOP1.json"
    copy.write_text("{}", encoding="utf-8")
    file = _file(assignment).read_bytes()
    for call in (lambda: dilemmas.add(assignment, [{**ITEM, "text": "ב"}]), lambda: dilemmas.decide(assignment, d["id"], "כן", "course", "מתן"),
                 lambda: dilemmas.remove(assignment, d["id"])):
        with pytest.raises(draft.Conflict) as e:
            call()
        assert e.value.names == ["Dilemmas-DESKTOP1.json"]
    assert _file(assignment).read_bytes() == file and len(dilemmas.read(assignment)) == 1      # reading still works


def test_a_stale_patch_decision_changes_nothing_and_stays_open(assignment, built_draft, tree_hash):
    stale = {"q": "קבוצות 11", "letter": "א", "action": "reword", "old_desc": "אין כזו", "desc": "x"}
    d = dilemmas.add(assignment, [{**ITEM, "options": ["תקנו את הניסוח", "השאירו"], "patch": stale}])[0]
    tree, file = tree_hash(draft.draft_dir(assignment)), _file(assignment).read_bytes()
    with pytest.raises(patches.PatchFailed, match="לא נמצאה שורה"):
        dilemmas.decide(assignment, d["id"], "תקנו את הניסוח", "section", "מתן")
    assert tree_hash(draft.draft_dir(assignment)) == tree and _file(assignment).read_bytes() == file
    assert dilemmas.read(assignment)[0]["decision"] is None


def test_the_first_option_of_a_dilemma_with_a_patch_applies_the_patch(assignment, built_draft):
    patch = {"q": "קבוצות 11", "letter": "א", "action": "reword", "old_desc": "מחסיר איבר משותף", "desc": "מחסיר איבר מהחיתוך"}
    d = dilemmas.add(assignment, [{**ITEM, "options": ["תקנו את הניסוח", "השאירו"], "patch": patch}])[0]
    done = dilemmas.decide(assignment, d["id"], "תקנו את הניסוח", "section", "מתן")
    sec = draft.read_rubric(assignment)["questions"][0]["sections"][0]
    assert sec["errors"][0]["desc"] == "מחסיר איבר מהחיתוך" and not sec.get("note") and "תיקון" in done["applied"]
    d2 = dilemmas.add(assignment, [{**ITEM, "text": "ב", "options": ["תקנו", "השאירו"], "patch": patch}])[0]
    dilemmas.decide(assignment, d2["id"], "השאירו", "section", "מתן")                           # not the first option: a note
    assert draft.read_rubric(assignment)["questions"][0]["sections"][0]["note"] == "השאירו."


def _note(a):
    return str(draft.read_rubric(a)["questions"][0]["sections"][0].get("note") or "")


def test_another_answer_takes_the_place_of_the_one_before_wherever_it_was_written(assignment, built_draft):
    d = dilemmas.add(assignment, [ITEM, {**ITEM, "text": "ב"}])
    dilemmas.decide(assignment, d[0]["id"], "ראשון", "section", "מתן")
    dilemmas.decide(assignment, d[1]["id"], "נשאר", "section", "מתן")
    dilemmas.decide(assignment, d[0]["id"], "שני", "section", "נועה")
    assert "ראשון" not in _note(assignment) and _note(assignment) == "ב — הוכרע: נשאר. שאלה — הוכרע: שני."
    dilemmas.decide(assignment, d[0]["id"], "לכל המטלה", "assignment", "נועה")               # from the section to a line for the grader
    assert _note(assignment) == "ב — הוכרע: נשאר." and "לכל המטלה" in _notes_text(assignment)
    dilemmas.decide(assignment, d[0]["id"], "הצעה", "course", "נועה")                         # and out of the draft altogether
    assert "לכל המטלה" not in _notes_text(assignment) and dilemmas.read(assignment)[0]["decision"]["scope"] == "course"


def test_an_answer_that_changed_a_row_of_the_table_is_edited_there(assignment, built_draft):
    patch = {"q": "קבוצות 11", "letter": "א", "action": "reword", "old_desc": "מחסיר איבר משותף", "desc": "מחסיר איבר מהחיתוך"}
    d = dilemmas.add(assignment, [{**ITEM, "patch": patch}])[0]
    dilemmas.decide(assignment, d["id"], "כן", "section", "מתן")
    with pytest.raises(ValueError, match="כבר נכנסה לטיוטה"):
        dilemmas.decide(assignment, d["id"], "לא", "section", "מתן")


# ---------- a question nobody answered ----------
GUESS = {**ITEM, "text": "חץ חסר: מורידים?", "options": ["חץ חסר: הערה בלבד", "חץ חסר: מורידים 1"]}


def test_a_question_nobody_answered_gets_its_first_option_and_the_rubric_is_written_once(assignment, built_draft, fake_render):
    calls = len(fake_render.calls)
    dilemmas.add(assignment, [
        GUESS, {**GUESS, "text": "ב", "options": ["סוגריים חסרים: הערה בלבד", "x"]},
        {**GUESS, "text": "ג", "section": None, "options": ["דף הפוך: קוראים אותו", "x"]},             # about the whole question: a line for the grader
        {**GUESS, "source": "chair", "text": "ד", "options": ["חישוב: מורידים 1", "חישוב: מורידים 2"]},   # what the rubric does now
        {**GUESS, "text": "ה", "options": []}, {**GUESS, "source": "manual", "text": "ו"}])
    answered = dilemmas.add(assignment, [{**GUESS, "text": "ז"}])[0]
    dilemmas.decide(assignment, answered["id"], "חץ חסר: מורידים 1", "section", "נועה", build=False)
    assert dilemmas.settle(assignment, "מתן") == ["d1", "d2", "d3", "d4"]
    assert _note(assignment) == "חץ חסר: מורידים 1. חץ חסר: הערה בלבד. סוגריים חסרים: הערה בלבד."
    assert _notes_text(assignment).splitlines()[-1] == "- קבוצות 11: דף הפוך: קוראים אותו" and "חישוב" not in _notes_text(assignment)
    got = {i["id"]: i for i in dilemmas.read(assignment)}
    assert all(got[k]["decision"]["default"] is True and got[k]["decision"]["by"] == "מתן" for k in ("d1", "d2", "d3", "d4"))
    assert got["d4"]["applied"] == dilemmas.AS_IS and "default" not in got[answered["id"]]["decision"]
    assert got["d5"]["decision"] is None and got["d6"]["decision"] is None                      # nothing to choose from, or a person's own
    assert dilemmas.settle(assignment, "מתן") == [] and len(fake_render.calls) == calls          # once, and the PDF waits for the step


def test_a_person_answers_later_and_the_default_leaves_the_rubric(assignment, built_draft):
    dilemmas.add(assignment, [GUESS, {**GUESS, "text": "ג", "section": None}, {**GUESS, "source": "chair", "text": "ד", "options": ["חישוב: מורידים 1", "חישוב: מורידים 2"]}])
    dilemmas.settle(assignment, "מתן")
    for d, scope in (("d1", "section"), ("d2", "assignment"), ("d3", "section")):
        done = dilemmas.decide(assignment, d, "חישוב: מורידים 2" if d == "d3" else "חץ חסר: מורידים 1", scope, "נועה")
        assert "default" not in done["decision"] and done["decision"]["by"] == "נועה"
    assert _note(assignment) == "חץ חסר: מורידים 1. חישוב: מורידים 2."
    assert [l for l in _notes_text(assignment).splitlines() if l.startswith("-")] == ["- קבוצות 11: חץ חסר: מורידים 1"]


def test_a_default_whose_sentence_a_person_already_changed_in_the_table_stays_as_they_left_it(assignment, built_draft):
    dilemmas.add(assignment, [GUESS])
    dilemmas.settle(assignment, "מתן")
    r = draft.read_rubric(assignment)
    r["questions"][0]["sections"][0]["note"] = "ניסוח של אדם."
    draft.save_rubric(assignment, r)
    dilemmas.decide(assignment, "d1", "חץ חסר: מורידים 1", "section", "נועה")
    assert _note(assignment) == "ניסוח של אדם. חץ חסר: מורידים 1."


def test_a_course_answer_becomes_a_section_one(assignment, built_draft):
    d = dilemmas.add(assignment, [ITEM, {**ITEM, "text": "ב"}])
    dilemmas.decide(assignment, d[1]["id"], "אולי", "course", "מתן")
    again = dilemmas.decide(assignment, d[1]["id"], "בעצם כן", "section", "נועה")
    assert again["decision"]["by"] == "נועה" and again["decision"]["scope"] == "section"


def test_a_refused_decision_says_why(assignment, built_draft):
    d = dilemmas.add(assignment, [ITEM, {**ITEM, "text": "בלי סעיף", "section": None}])
    for args, why in (((d[0]["id"], "כן", "everything"), "ההיקף"), (("d99", "כן", "course"), "אין דילמה"), ((d[0]["id"], " ", "course"), "חסר"),
                      ((d[1]["id"], "כן", "section"), "אין סעיף"), ((d[0]["id"], "ת\"ז 123456789", "course"), "זהות")):
        with pytest.raises(ValueError, match=why):
            dilemmas.decide(assignment, *args, "מתן")
    assert all(i["decision"] is None for i in dilemmas.read(assignment))


def test_a_decision_with_no_draft_is_refused_except_for_the_course(assignment):
    d = dilemmas.add(assignment, [ITEM])[0]
    for scope in ("section", "assignment"):
        with pytest.raises(ValueError, match="טיוטה"):
            dilemmas.decide(assignment, d["id"], "כן", scope, "מתן")
    assert dilemmas.decide(assignment, d["id"], "כן", "course", "מתן")["decision"]["scope"] == "course"


def test_remove_deletes_the_record_only(assignment, built_draft):
    d = dilemmas.add(assignment, [ITEM])[0]
    dilemmas.decide(assignment, d["id"], "הערה לסעיף", "section", "מתן")
    dilemmas.remove(assignment, d["id"])
    assert dilemmas.read(assignment) == []
    assert "הערה לסעיף" in draft.read_rubric(assignment)["questions"][0]["sections"][0]["note"]
    with pytest.raises(ValueError, match="אין דילמה"):
        dilemmas.remove(assignment, d["id"])


# ---------- a build's own thread ----------
def test_add_inside_a_hold_on_the_same_thread_works(assignment, built_draft):
    with draft.holding(assignment):
        got = dilemmas.add(assignment, [ITEM])
        assert [d["id"] for d in got] == ["d1"]
        dilemmas.add(assignment, [{**ITEM, "text": "ב"}])
        assert [d["text"] for d in dilemmas.read(assignment)] == ["שאלה", "ב"]
        assert (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).is_file()                      # the hold is still ours
    assert not (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).exists() and len(dilemmas.read(assignment)) == 2


def test_a_decision_inside_a_hold_on_the_same_thread_works_too(assignment, built_draft):
    d = dilemmas.add(assignment, [ITEM])[0]
    with draft.holding(assignment):
        dilemmas.decide(assignment, d["id"], "כלל", "section", "מתן")
    assert dilemmas.read(assignment)[0]["decision"]["text"] == "כלל"


def test_another_thread_cannot_write_while_a_job_holds_the_draft(assignment, built_draft):
    held, release, seen = threading.Event(), threading.Event(), []

    def job():
        with draft.holding(assignment):
            held.set()
            release.wait(10)
    t = threading.Thread(target=job)
    t.start()
    try:
        assert held.wait(10)
        with pytest.raises(draft.Busy):
            dilemmas.add(assignment, [ITEM])
    finally:
        release.set()
        t.join(10)
    assert not _file(assignment).exists()


@pytest.mark.parametrize("arrives", ["conflict copy", "another computers lock"])
def test_something_arriving_during_the_render_never_leaves_a_patched_draft_with_the_dilemma_open(assignment, built_draft, monkeypatch, arrives):
    from rubric import edit
    d = dilemmas.add(assignment, [ITEM])[0]
    real = edit._render

    def render_then_it_arrives(*a, **k):
        if arrives == "conflict copy":
            (draft.notes_dir(assignment) / "Dilemmas-DESKTOP1.json").write_text("{}", encoding="utf-8")
        else:
            (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).write_text(f"{OTHER} pid=1", encoding="utf-8")
        return real(*a, **k)
    monkeypatch.setattr(edit, "_render", render_then_it_arrives)
    done = dilemmas.decide(assignment, d["id"], "לא מורידים על סימון", "section", "מתן")
    note = draft.read_rubric(assignment)["questions"][0]["sections"][0]["note"]
    assert note == "שאלה — הוכרע: לא מורידים על סימון." and done["decision"]["text"] == "לא מורידים על סימון"
    assert dilemmas.read(assignment)[0]["decision"] is not None                      # patched and recorded together, never one alone
    if arrives == "conflict copy":
        (draft.notes_dir(assignment) / "Dilemmas-DESKTOP1.json").unlink()
    else:
        (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).unlink()


def test_a_decision_that_finds_the_patch_already_there_is_still_recorded(assignment, built_draft):
    patch = {"q": "קבוצות 11", "letter": "א", "action": "add", "desc": "שוכח סוגריים", "type": "סימון", "regular": "2", "strict": "3"}
    patches.apply_to_draft(assignment, [patch], by="מתן")
    d = dilemmas.add(assignment, [{**ITEM, "options": ["הוסיפו", "השאירו"], "patch": patch}])[0]
    assert dilemmas.decide(assignment, d["id"], "הוסיפו", "section", "מתן")["decision"]["scope"] == "section"


def test_an_item_with_a_patch_and_no_section_gets_the_patchs_section_and_decides_with_it(assignment, built_draft):
    patch = {"q": "קבוצות 11", "letter": "א", "action": "reword", "old_desc": "מחסיר איבר משותף", "desc": "מחסיר איבר מהחיתוך"}
    d = dilemmas.add(assignment, [{"source": "lint", "q": "", "section": None, "text": "ניסוח לא ברור", "options": ["תקנו", "השאירו"], "patch": patch}])[0]
    assert d["section"] == {"q": "קבוצות 11", "letter": "א"} and d["q"] == "קבוצות 11"
    dilemmas.decide(assignment, d["id"], "תקנו", "section", "מתן")
    assert draft.read_rubric(assignment)["questions"][0]["sections"][0]["errors"][0]["desc"] == "מחסיר איבר מהחיתוך"
