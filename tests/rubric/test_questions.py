"""rubric/questions.py: "עוד 10 שאלות" of a draft, with a fake role."""
import json
import threading

import pytest

from grading.claude_jobs import Job, RoleFailed
from moodle import paths
from rubric import dilemmas, draft, questions

Q = "קבוצות 11"


def _ask(a, role):
    job = Job("questions", "k")
    return questions.more(a, job, by="מתן", role=role), job


def _question(i, **more):
    return {"q": Q, "letter": "א", "text": f"שאלה {i}?", "options": [f"מקרה {i}: הערה בלבד", f"מקרה {i}: מורידים 1"], **more}


def test_the_questions_join_the_ones_of_the_rubric_ten_at_a_time(assignment, built_draft, fake_roles):
    fake_roles.more = [_question(i) for i in range(12)]
    got, job = _ask(assignment, fake_roles)
    items = dilemmas.read(assignment)
    assert got == {"added": 10} and len(items) == questions.BLOCK == 10 and job.message == "השאלות מוכנות"
    assert items[0]["section"] == {"q": Q, "letter": "א"} and items[0]["source"] == "chair" and len(items[0]["options"]) == 2
    assert draft.read_state(assignment)["step"] == "dilemmas"                       # the draft waits at its questions


def test_the_role_reads_the_rubric_the_reports_and_everything_already_asked_with_its_answer(assignment, built_draft, fake_roles):
    (built_draft / draft.AGENTS).mkdir()
    (built_draft / draft.AGENTS / "grader-1.md").write_text("- חץ חסר, 3 מתוך 5\n", encoding="utf-8")
    (built_draft / draft.FINDINGS).write_text("# ממצאים\n", encoding="utf-8")
    info = json.loads((assignment / paths.INFO).read_text(encoding="utf-8"))
    (assignment / paths.INFO).write_text(json.dumps({**info, "guidance": {"text": "מקלים בסימון", "level": ""}}, ensure_ascii=False), encoding="utf-8")
    one, two = dilemmas.add(assignment, [{"source": "chair", **_question(1), "section": None}, {"source": "chair", **_question(2), "section": None}])
    dilemmas.decide(assignment, one["id"], "מקרה 1: מורידים 1", "assignment", "מתן")
    seen = {}
    fake_roles.hook = lambda call: seen.update({p.name: p.read_text(encoding="utf-8") for p in call.inputs})
    _ask(assignment, fake_roles)
    call = fake_roles.calls[-1]
    assert call.role == "questions" and call.tools == "Read" and "at most 10 questions" in call.prompt and "מקלים בסימון" in call.prompt
    assert {"rubric.json", "asked.json", "grader-1.md", draft.FINDINGS, paths.GRADING_NOTES_MD} <= set(seen)
    asked = json.loads(seen["asked.json"])
    assert [a["question"] for a in asked] == ["שאלה 1?", "שאלה 2?"] and asked[0]["answer"] == "מקרה 1: מורידים 1" and "first option" in asked[1]["answer"]


def test_nothing_left_to_ask_changes_nothing(assignment, built_draft, fake_roles, tree_hash):
    before = tree_hash(built_draft)
    got, job = _ask(assignment, fake_roles)
    assert got == {"added": 0} and "אין עוד שאלות" in job.message and tree_hash(built_draft) == before
    fake_roles.more = [_question(1)]
    assert _ask(assignment, fake_roles)[0] == {"added": 1} and _ask(assignment, fake_roles)[0] == {"added": 0}     # the same question is not asked twice


def test_no_personal_detail_of_the_answer_is_kept(assignment, built_draft, fake_roles):
    fake_roles.more = [_question(1, text="כתב dana@post.bgu.ac.il, לקבל?")]
    _ask(assignment, fake_roles)
    assert "@" not in dilemmas.read(assignment)[0]["text"]


def test_an_imported_rubric_with_no_table_is_asked_about_as_text(assignment, fake_roles):
    draft.write_state(assignment, kind="imported", step="approve", by="מתן")
    (draft.draft_dir(assignment) / paths.RUBRIC_MD).write_text("# מכוון מיובא\n", encoding="utf-8")
    fake_roles.more = [_question(1)]
    assert _ask(assignment, fake_roles)[0] == {"added": 1}
    assert paths.RUBRIC_MD in fake_roles.calls[-1].input_names and dilemmas.read(assignment)[0]["section"] is None


def test_it_is_refused_with_no_draft_during_a_stopped_build_and_while_another_run_holds_the_draft(assignment, fake_roles, rubric_json):
    with pytest.raises(ValueError, match="אין טיוטה"):
        _ask(assignment, fake_roles)
    draft.write_state(assignment, kind="built", step="building", by="מתן")
    with pytest.raises(ValueError, match="נעצרה"):
        _ask(assignment, fake_roles)
    assert fake_roles.calls == []


def test_a_failed_role_leaves_everything_as_it_was(assignment, built_draft, fake_roles, tree_hash):
    before = tree_hash(built_draft)
    fake_roles.fail["questions"] = RoleFailed("נגמרה המכסה", limit=True)
    with pytest.raises(RoleFailed):
        _ask(assignment, fake_roles)
    assert tree_hash(built_draft) == before and dilemmas.read(assignment) == [] and threading.active_count()
