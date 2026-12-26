import json

import pytest

from moodle import paths
from rubric import draft, patches, pdf

ADD = {"q": "קבוצות 11", "letter": "א", "action": "add", "desc": "שוכח סוגריים", "type": "סימון", "regular": "2", "strict": "3"}
REWORD = {"q": "קבוצות 11", "letter": "א", "action": "reword", "old_desc": "מחסיר איבר משותף", "desc": "מחסיר איבר מהחיתוך"}


def _errors(assignment, n=0):
    return draft.read_rubric(assignment)["questions"][n]["sections"][0]["errors"]


def test_a_stale_patch_changes_nothing(assignment, built_draft, tree_hash):
    sha_before, tree = draft.rubric_sha(assignment), tree_hash(draft.draft_dir(assignment))
    with pytest.raises(patches.PatchFailed, match="לא נמצאה שורה"):
        patches.apply_to_draft(assignment, [{"q": "קבוצות 11", "letter": "א", "action": "reword", "old_desc": "אין כזו", "desc": "x"}], by="מתן")
    assert draft.rubric_sha(assignment) == sha_before
    assert tree_hash(draft.draft_dir(assignment)) == tree        # the state, the changelog and the PDF too


def test_patches_are_applied_the_draft_is_rendered_again_and_the_changelog_says_so(assignment, built_draft, fake_render):
    fake_render.calls.clear()
    lines = patches.apply_to_draft(assignment, [ADD, REWORD], by="מתן", line="- דילמה d1: בדיקה (מתן, 2026-12-24)")
    assert len(lines) == 2 and lines[0].startswith("+") and lines[1].startswith("~")
    errors = _errors(assignment)
    assert errors[-1]["desc"] == "שוכח סוגריים" and errors[0]["desc"] == "מחסיר איבר מהחיתוך"
    assert fake_render.calls == [draft.read_rubric(assignment)]
    state = draft.read_state(assignment)
    assert state["rendered_from"] == draft.rubric_sha(assignment) and state["edited_by"] == "מתן"
    assert "- דילמה d1: בדיקה" in (draft.draft_dir(assignment) / paths.RUBRIC_LOG).read_text(encoding="utf-8")
    assert not list(draft.draft_dir(assignment).glob("*.bak")) and not list(draft.draft_dir(assignment).glob("*.tmp"))
    assert "מחסיר איבר מהחיתוך" in (draft.draft_dir(assignment) / paths.RUBRIC_MD).read_text(encoding="utf-8")


def test_a_note_comes_after_the_one_that_is_there_as_a_sentence_of_its_own(assignment, built_draft):
    r = draft.read_rubric(assignment)
    r["questions"][0]["sections"][0]["note"] = "הערה בלי נקודה"
    draft.save_rubric(assignment, r)
    n = r["questions"][0]["n"]
    patches.apply_to_draft(assignment, [{"q": n, "letter": "א", "action": "note", "note": "ועוד אחת"}], by="דנה")
    assert draft.read_rubric(assignment)["questions"][0]["sections"][0]["note"] == "הערה בלי נקודה. ועוד אחת."


def test_without_a_line_the_changelog_gets_a_general_one(assignment, built_draft):
    patches.apply_to_draft(assignment, [ADD], by="מתן")
    last = (draft.draft_dir(assignment) / paths.RUBRIC_LOG).read_text(encoding="utf-8").splitlines()[-1]
    assert last.startswith("- ") and "מתן" in last


def test_a_patch_that_is_there_already_writes_and_builds_nothing(assignment, built_draft, fake_render, tree_hash):
    patches.apply_to_draft(assignment, [ADD], by="מתן")
    fake_render.calls.clear()
    tree = tree_hash(draft.draft_dir(assignment))
    lines = patches.apply_to_draft(assignment, [ADD], by="מתן")
    assert lines[0].startswith("=") and fake_render.calls == [] and tree_hash(draft.draft_dir(assignment)) == tree


def test_a_failed_render_keeps_the_patch_and_says_the_pdf_is_not_the_table(assignment, built_draft, fake_render):
    fake_render.fail = pdf.RenderFailed("missing", "MiKTeX חסר")
    lines = patches.apply_to_draft(assignment, [ADD], by="מתן")
    assert lines[-1].startswith("ה-PDF לא נבנה") and "MiKTeX" in lines[-1]
    assert _errors(assignment)[-1]["desc"] == "שוכח סוגריים" and draft.read_state(assignment)["rendered_from"] is None


@pytest.mark.parametrize("bad", [[], "x", [5], [{"q": "קבוצות 11", "letter": "א", "action": "delete"}],
                                 [{"q": "קבוצות 11", "letter": "א", "action": "note"}],
                                 [{"q": "קבוצות 11", "action": "note", "note": "x"}]])
def test_a_patch_of_a_wrong_shape_is_refused_before_anything_runs(assignment, built_draft, tree_hash, bad):
    tree = tree_hash(draft.draft_dir(assignment))
    with pytest.raises(patches.PatchFailed):
        patches.apply_to_draft(assignment, bad, by="מתן")
    assert tree_hash(draft.draft_dir(assignment)) == tree


def test_a_section_that_is_not_there_changes_nothing(assignment, built_draft, tree_hash):
    tree = tree_hash(draft.draft_dir(assignment))
    with pytest.raises(patches.PatchFailed, match="אין סעיף"):
        patches.apply_to_draft(assignment, [{**ADD, "letter": "ז"}], by="מתן")
    assert tree_hash(draft.draft_dir(assignment)) == tree


def test_a_patch_the_validator_rejects_changes_nothing(assignment, built_draft, tree_hash):
    tree = tree_hash(draft.draft_dir(assignment))
    with pytest.raises(patches.PatchFailed, match="לא נכתב"):
        patches.apply_to_draft(assignment, [{**ADD, "type": "לא קיים"}], by="מתן")
    assert tree_hash(draft.draft_dir(assignment)) == tree


def test_another_computers_build_refuses_the_patch_and_nothing_is_written(assignment, built_draft, tree_hash):
    (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).write_text("dana (OTHER-PC) pid=1", encoding="utf-8")
    tree = tree_hash(draft.draft_dir(assignment))
    with pytest.raises(draft.Busy):
        patches.apply_to_draft(assignment, [ADD], by="מתן")
    assert tree_hash(draft.draft_dir(assignment)) == tree


def test_no_draft_or_no_rubric_json_is_a_value_error(assignment):
    with pytest.raises(ValueError):
        patches.apply_to_draft(assignment, [ADD], by="מתן")
    draft.write_state(assignment, kind="imported", step="approve", by="מתן")
    with pytest.raises(ValueError, match="rubric.json"):
        patches.apply_to_draft(assignment, [ADD], by="מתן")


def test_the_rubric_json_stays_valid_json_in_the_skills_own_shape(assignment, built_draft):
    patches.apply_to_draft(assignment, [ADD], by="מתן")
    r = json.loads((draft.draft_dir(assignment) / paths.RUBRIC_JSON).read_text(encoding="utf-8"))
    assert [q["n"] for q in r["questions"]] == ["קבוצות 11", "קבוצות 12"] and r["questions"][0]["points"] == 50
