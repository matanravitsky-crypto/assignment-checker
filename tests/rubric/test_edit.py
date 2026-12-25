"""rubric/edit.py: the table editor's save and render, the checks of a table, and approve (delivery + the approval line)."""
import copy
import json
from datetime import datetime

import pytest

from grading import grade
from moodle import paths
from rubric import deliver, draft, edit, pdf, work

A, B = "קבוצות 11", "קבוצות 12"
ID = "99000001"


def move(r: dict, a: int, b: int) -> dict:
    """The two questions at these points (sections and steps follow, so the validator is content); the total stays 100."""
    r = copy.deepcopy(r)
    for q, p in zip(r["questions"], (a, b)):
        q["points"] = q["sections"][0]["points"] = p
        q["sections"][0]["steps"] = [{"desc": "מוצא את האיברים המשותפים", "points": p - 20},
                                     {"desc": "כותב את התשובה בסימון נכון", "points": 20}]
    return r


def log_lines(a_dir) -> list[str]:
    return (draft.notes_dir(a_dir) / paths.RUBRIC_LOG).read_text(encoding="utf-8").splitlines()


def top(a_dir) -> str:
    return (draft.pedagogy_dir(a_dir) / "Rubric.md").read_text(encoding="utf-8")


# ---------- what grading uses now, and the check of a table ----------
def test_question_points_are_what_grading_uses_now(assignment):
    assert edit.question_points(assignment) == {A: 50, B: 50}


def test_a_valid_table_with_the_same_totals_has_nothing_to_say(assignment, rubric_json):
    assert edit.check_table(assignment, rubric_json) == ([], [])


def test_a_total_that_differs_is_a_warning_that_names_where_the_points_are_now(assignment, rubric_json):
    blocking, warnings = edit.check_table(assignment, move(rubric_json, 45, 55))
    assert blocking == []
    assert warnings == [f"{A}: 45 בטבלה, 50 בפרטי המטלה", f"{B}: 55 בטבלה, 50 בפרטי המטלה"]


def test_the_source_of_the_points_is_named_the_table_when_the_details_have_none(assignment, rubric_json, md_for):
    d = grade.read_details(assignment)
    del d["rubric"]
    (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    (draft.pedagogy_dir(assignment) / "Rubric.md").write_text(md_for({A: 50, B: 50}), encoding="utf-8")
    assert edit.question_points(assignment) == {A: 50, B: 50}
    warnings = edit.check_table(assignment, move(rubric_json, 45, 55))[1]
    assert warnings[0] == f"{A}: 45 בטבלה, 50 במחוון"


def test_the_official_key_that_disagrees_blocks_and_names_the_key(assignment, rubric_json):
    (assignment / paths.OFFICIAL_KEY_TEXT).write_text("המכוון", encoding="utf-8")
    d = grade.read_details(assignment)
    d["official_key_points"] = {A: 50}
    (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    blocking, warnings = edit.check_table(assignment, move(rubric_json, 45, 55))
    assert len(blocking) == 1 and blocking[0].startswith(f"{A}: 45 בטבלה, 50 במכוון")
    assert warnings == [f"{B}: 55 בטבלה, 50 בפרטי המטלה"]          # the key says nothing about this one


def test_a_question_the_assignment_does_not_have_blocks(assignment, rubric_json):
    r = copy.deepcopy(rubric_json)
    r["questions"][1]["n"] = "קבוצות 99"
    blocking, _ = edit.check_table(assignment, r)
    assert len(blocking) == 1 and "קבוצות 99" in blocking[0] and A in blocking[0]


def test_the_validators_problems_block(assignment, rubric_json):
    r = copy.deepcopy(rubric_json)
    r["questions"][0]["sections"][0]["steps"][0]["points"] = 1
    blocking, warnings = edit.check_table(assignment, r)
    assert blocking == pdf.problems(r) and blocking and warnings == []


# ---------- save ----------
def test_save_writes_the_draft_and_renders(assignment, rubric_json, built_draft, fake_render):
    r = copy.deepcopy(rubric_json)
    r["questions"][0]["sections"][0]["steps"][0]["desc"] = "תיאור חדש של שלב"
    got = edit.save_table(assignment, r, "מתן")
    assert got["saved"] is True and got["rendered"] is True and got["error"] == "" and got["warnings"] == []
    assert draft.read_rubric(assignment) == r
    state = draft.read_state(assignment)
    assert state["rendered_from"] == draft.rubric_sha(assignment) and state["edited_by"] == "מתן"
    assert "תיאור חדש של שלב" in (built_draft / "Rubric.md").read_text(encoding="utf-8")   # the md and the pdf are of the edit
    assert (built_draft / "Rubric.pdf").is_file() and fake_render.calls[-1] == r
    assert edit.rendered(assignment) is True


def test_save_warns_when_a_question_total_differs(assignment, rubric_json, built_draft):
    r = move(rubric_json, 45, 55)
    got = edit.save_table(assignment, r, "מתן")
    assert got["saved"] is True and got["rendered"] is True
    assert f"{A}: 45 בטבלה, 50 בפרטי המטלה" in got["warnings"]
    assert draft.read_rubric(assignment)["questions"][0]["points"] == 45          # saved anyway: the total changes at approve


def test_save_refuses_a_total_that_differs_from_the_official_key(assignment, rubric_json, built_draft, tree_hash):
    (assignment / paths.OFFICIAL_KEY_TEXT).write_text("המכוון", encoding="utf-8")
    d = grade.read_details(assignment)
    d["official_key_points"] = {A: 50}
    (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    before = tree_hash(assignment)
    with pytest.raises(ValueError, match=f"{A}: 45 בטבלה, 50 במכוון"):
        edit.save_table(assignment, move(rubric_json, 45, 55), "מתן")
    assert tree_hash(assignment) == before


def test_save_refuses_a_label_the_assignment_does_not_have(assignment, rubric_json, built_draft, tree_hash):
    r = copy.deepcopy(rubric_json)
    r["questions"][1]["n"] = "קבוצות 99"
    before = tree_hash(assignment)
    with pytest.raises(ValueError, match="קבוצות 99"):
        edit.save_table(assignment, r, "מתן")
    assert tree_hash(assignment) == before


def test_save_refuses_a_table_the_validator_refuses(assignment, rubric_json, built_draft, tree_hash):
    r = copy.deepcopy(rubric_json)
    r["questions"][0]["sections"][0]["errors"][0]["type"] = "סוג שלא קיים"
    before = tree_hash(assignment)
    with pytest.raises(ValueError, match="סוג טעות לא מוכר"):
        edit.save_table(assignment, r, "מתן")
    assert tree_hash(assignment) == before


def test_save_without_a_draft_is_refused(assignment, rubric_json, fake_render):
    with pytest.raises(ValueError, match="טיוטה"):
        edit.save_table(assignment, rubric_json, "מתן")
    assert not draft.draft_dir(assignment).exists()


def test_a_failed_render_keeps_the_table(assignment, rubric_json, built_draft, fake_render):
    fake_render.fail = pdf.RenderFailed("missing", "MiKTeX חסר")
    r = copy.deepcopy(rubric_json)
    r["questions"][0]["sections"][0]["answer"] = "תשובה אחרת"
    got = edit.save_table(assignment, r, "מתן")
    assert got["saved"] is True and got["rendered"] is False and "MiKTeX" in got["error"]
    assert draft.read_rubric(assignment) == r                                       # the table is kept
    assert "תשובה אחרת" not in (built_draft / "Rubric.md").read_text(encoding="utf-8")   # the old files are untouched
    assert edit.rendered(assignment) is False


def test_a_tex_error_is_told_with_its_text(assignment, rubric_json, built_draft, fake_render):
    fake_render.fail = pdf.RenderFailed("tex", "! Undefined control sequence.")
    got = edit.save_table(assignment, copy.deepcopy(rubric_json), "מתן")
    assert got["rendered"] is False and "Undefined control sequence" in got["error"]


def test_render_again_builds_the_saved_table(assignment, rubric_json, built_draft, fake_render):
    fake_render.fail = pdf.RenderFailed("tex", "x")
    r = copy.deepcopy(rubric_json)
    r["questions"][0]["sections"][0]["title"] = "כותרת חדשה"
    assert edit.save_table(assignment, r, "מתן")["rendered"] is False
    fake_render.fail = None
    assert edit.render_again(assignment) == {"rendered": True, "error": ""}
    assert "כותרת חדשה" in (built_draft / "Rubric.md").read_text(encoding="utf-8") and edit.rendered(assignment) is True


def test_render_again_without_a_rubric_json_is_refused(assignment, fake_render):
    draft.write_state(assignment, kind="imported", step="approve", by="מתן", rendered_from="imported")
    with pytest.raises(ValueError, match="rubric.json"):
        edit.render_again(assignment)


def test_a_table_save_during_anothers_build_is_refused(assignment, rubric_json, built_draft, tree_hash):
    lock = draft.notes_dir(assignment) / paths.RUBRIC_LOCK
    lock.write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
    before = tree_hash(assignment)
    with pytest.raises(draft.Busy) as e:
        edit.save_table(assignment, move(rubric_json, 45, 55), "מתן")
    assert e.value.who == "נועה (OTHER-PC-9)" and e.value.since
    assert tree_hash(assignment) == before                                          # not rubric.json, not the state


def test_a_table_saved_again_while_a_render_runs_is_not_overwritten_by_the_older_render(
        assignment, rubric_json, built_draft, fake_render, monkeypatch):
    first = copy.deepcopy(rubric_json)
    first["questions"][0]["sections"][0]["title"] = "ראשון"
    second = copy.deepcopy(rubric_json)
    second["questions"][0]["sections"][0]["title"] = "שני"
    real = fake_render
    saved = []

    def render_then_a_newer_save(r, out):
        got = real(r, out)
        if not saved:
            saved.append(None)
            saved[0] = edit.save_table(assignment, second, "נועה")                  # a save lands while the first one renders
        return got
    monkeypatch.setattr(pdf, "render", render_then_a_newer_save)
    got = edit.save_table(assignment, first, "מתן")
    assert saved[0]["rendered"] is True and got["rendered"] is False and "השתנתה" in got["error"]
    assert draft.read_rubric(assignment) == second and edit.rendered(assignment) is True
    assert "שני" in (built_draft / "Rubric.md").read_text(encoding="utf-8")


# ---------- approve ----------
def test_approve_refuses_a_draft_rendered_from_an_older_table(assignment, rubric_json, built_draft, fake_render, tree_hash):
    first = copy.deepcopy(rubric_json)
    first["questions"][0]["sections"][0]["answer"] = "תשובה א"
    assert edit.save_table(assignment, first, "מתן")["rendered"] is True            # a working render
    fake_render.fail = pdf.RenderFailed("tex", "! Emergency stop")
    second = copy.deepcopy(rubric_json)
    second["questions"][0]["sections"][0]["answer"] = "תשובה ב"
    assert edit.save_table(assignment, second, "מתן")["rendered"] is False          # the edit whose render fails
    before = tree_hash(assignment)
    with pytest.raises(deliver.NotDelivered, match="לא נבנו מהטבלה האחרונה"):
        edit.approve(assignment, "מתן")
    assert tree_hash(assignment) == before                                          # nothing delivered, nothing thrown away
    assert not (draft.pedagogy_dir(assignment) / "Rubric.md").exists()              # the top-level פדגוגי has no new Rubric.md
    assert draft.draft_dir(assignment).is_dir()


def test_approve_delivers_writes_the_line_and_deletes_the_pages(assignment, rubric_json, built_draft, work_root):
    r = copy.deepcopy(rubric_json)
    r["questions"][0]["sections"][0]["steps"][0]["desc"] = "שלב שנערך בטבלה"
    edit.save_table(assignment, r, "מתן")
    pages = work.pages_dir(ID)
    pages.mkdir(parents=True)
    (pages / "0001-1.png").write_bytes(b"x")
    out = edit.approve(assignment, "מתן")
    day = f"{datetime.now():%Y-%m-%d}"
    assert out["line"] == f"- מאושר (מתן, {day})" and out["skill"] is None
    assert "Rubric.md" in out["delivered"] and "Working notes/rubric.json" in out["delivered"]
    lines = [l for l in log_lines(assignment) if l.startswith("- ")]
    assert lines[-2:] == [f"- נמסר (מתן, {day})", f"- מאושר (מתן, {day})"]         # the delivery, then the approval
    assert draft.approved_after_delivery(assignment) is True
    assert "שלב שנערך בטבלה" in top(assignment)                                    # what grading reads is the edited table
    assert json.loads((draft.notes_dir(assignment) / "rubric.json").read_text(encoding="utf-8")) == r
    assert not pages.exists() and not draft.draft_dir(assignment).exists()
    assert not (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).exists()           # the hold is released


def test_approve_asks_for_the_count_when_the_points_change_and_then_moves_them(assignment, rubric_json, built_draft):
    from moodle import grades
    grades.write_file(assignment / "Grades.csv", {f"{n:04d}": {"grade": "80", "feedback": "x"} for n in (1, 2, 3)})
    edit.save_table(assignment, move(rubric_json, 45, 55), "מתן")
    check = edit.precheck(assignment)
    assert check.changes_points and check.graded == 3 and check.blocking is None
    with pytest.raises(deliver.PointsChange) as e:
        edit.approve(assignment, "מתן")
    assert e.value.count == 3 and e.value.new == {A: 45, B: 55} and draft.draft_dir(assignment).is_dir()
    assert draft.approved_after_delivery(assignment) is None                        # nothing was delivered
    edit.approve(assignment, "מתן", confirm_points=3)
    assert edit.question_points(assignment) == {A: 45, B: 55}                       # the details' points follow the rubric
    assert draft.approved_after_delivery(assignment) is True


def test_approve_of_a_chat_rubric_without_a_draft_only_writes_the_line(assignment, draft_files, work_root, tree_hash):
    deliver.deliver(assignment, deliver.from_draft(draft_files), by="אורי")         # what the chat skill leaves: delivered, not approved
    assert draft.approved_after_delivery(assignment) is False and not draft.draft_dir(assignment).exists()
    pages = work.pages_dir(ID)
    pages.mkdir(parents=True)
    (pages / "0001-1.png").write_bytes(b"x")
    ped_before = {p.name: p.read_bytes() for p in draft.pedagogy_dir(assignment).iterdir() if p.is_file()}
    notes_before = tree_hash(draft.notes_dir(assignment))
    out = edit.approve(assignment, "מתן")
    assert out["delivered"] == [] and out["line"].startswith("- מאושר (מתן, ")
    assert draft.approved_after_delivery(assignment) is True
    assert log_lines(assignment)[-1] == out["line"]
    assert {p.name: p.read_bytes() for p in draft.pedagogy_dir(assignment).iterdir() if p.is_file()} == ped_before
    assert tree_hash(draft.notes_dir(assignment)) != notes_before                   # only the changelog changed
    assert not pages.exists()


def test_approve_with_nothing_delivered_and_no_draft_is_refused(assignment, tree_hash):
    before = tree_hash(assignment)
    with pytest.raises(deliver.NotDelivered, match="אין מחוון"):
        edit.approve(assignment, "מתן")
    assert tree_hash(assignment) == before


def test_approving_an_approved_rubric_is_refused(assignment, draft_files):
    deliver.deliver(assignment, deliver.from_draft(draft_files), by="אורי", line="- מאושר (אורי, 2026-12-23)")
    with pytest.raises(deliver.NotDelivered, match="כבר מאושר"):
        edit.approve(assignment, "מתן")


def test_approve_publishes_the_skill_after_the_delivery_and_an_error_does_not_undo_the_approval(
        assignment, rubric_json, built_draft):
    seen = []
    out = edit.approve(assignment, "מתן", publish=lambda a, by: seen.append((a, by, draft.approved_after_delivery(a))) or {"built": True})
    assert out["skill"] == {"built": True} and seen == [(assignment, "מתן", True)]    # it runs after the delivery

    def broken(a, by):
        raise RuntimeError("הסקיל לא נבנה")
    draft.open_draft(assignment, "מתן")
    out = edit.approve(assignment, "מתן", publish=broken)
    assert out["skill"] == {"error": "הסקיל לא נבנה"} and draft.approved_after_delivery(assignment) is True


def test_a_refused_delivery_leaves_the_draft_and_releases_the_hold(assignment, rubric_json, built_draft):
    edit.save_table(assignment, move(rubric_json, 45, 55), "מתן")
    (assignment / paths.OFFICIAL_KEY_TEXT).write_text("המכוון", encoding="utf-8")   # a key arrives after the save
    d = grade.read_details(assignment)
    d["official_key_points"] = {A: 50}
    (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(deliver.NotDelivered, match="המכוון הרשמי"):                 # a check only deliver runs
        edit.approve(assignment, "מתן", confirm_points=0)
    assert draft.draft_dir(assignment).is_dir() and not (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).exists()


def test_rendered_follows_the_sha_of_the_table_or_the_imported_mark(assignment, rubric_json, built_draft):
    assert edit.rendered(assignment) is True
    draft.write_state(assignment, rendered_from="0" * 64)
    assert edit.rendered(assignment) is False
    draft.write_state(assignment, rendered_from="imported")
    assert edit.rendered(assignment) is True
    draft.write_state(assignment, rendered_from=None)
    assert edit.rendered(assignment) is False


def test_an_edited_imported_draft_is_not_rendered_while_its_render_is_not_written(
        assignment, rubric_json, built_draft, fake_render, monkeypatch):
    draft.write_state(assignment, kind="imported", step="approve", by="מתן", rendered_from=edit.IMPORTED)
    assert edit.rendered(assignment) is True                                        # the imported Rubric.md is what rubric.json says
    lock = draft.notes_dir(assignment) / paths.RUBRIC_LOCK
    real = fake_render

    def render_then_another_computer_starts_a_run(r, out):
        got = real(r, out)
        lock.write_text(f"נועה (OTHER-PC-9) {datetime.now():%Y-%m-%d %H:%M}", encoding="utf-8")
        return got
    monkeypatch.setattr(pdf, "render", render_then_another_computer_starts_a_run)
    got = edit.save_table(assignment, move(rubric_json, 45, 55), "מתן")
    assert got["saved"] is True and got["rendered"] is False                        # the write of the render met the other run
    assert edit.rendered(assignment) is False                                       # the mark was cleared with the save
    lock.unlink()
    with pytest.raises(deliver.NotDelivered, match="לא נבנו מהטבלה האחרונה"):
        edit.approve(assignment, "מתן")
    assert draft.draft_dir(assignment).is_dir()


def test_a_draft_that_cannot_be_removed_after_the_delivery_is_told_and_the_approval_stands(
        assignment, rubric_json, built_draft, work_root, monkeypatch):
    def locked(a_dir):
        raise PermissionError(13, "הקובץ פתוח בתוכנה אחרת")
    monkeypatch.setattr(draft, "discard", locked)
    out = edit.approve(assignment, "מתן")
    assert "הטיוטה לא נמחקה" in out["draftError"] and "הקובץ פתוח" in out["draftError"]
    assert draft.approved_after_delivery(assignment) is True and out["delivered"]   # delivered and approved all the same
    assert not (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).exists()


# ---------- Ruling F2-render-hash: the rendered files on THIS disk are the ones the render wrote ----------
def test_the_render_records_the_hashes_of_what_it_wrote(assignment, rubric_json, built_draft):
    import hashlib
    assert edit.save_table(assignment, rubric_json, "מתן")["rendered"] is True
    state = draft.read_state(assignment)
    for key, name in (("rendered_md", "Rubric.md"), ("rendered_pdf", "Rubric.pdf")):
        assert state[key] == hashlib.sha256((built_draft / name).read_bytes()).hexdigest(), key
    assert edit.rendered(assignment) is True and edit.syncing(assignment) is False


@pytest.mark.parametrize("name", ["Rubric.md", "Rubric.pdf"])
def test_a_rendered_file_that_is_not_the_recorded_one_is_still_syncing_and_approve_delivers_nothing(
        assignment, rubric_json, built_draft, tree_hash, name):
    assert edit.save_table(assignment, rubric_json, "מתן")["rendered"] is True
    newer = (built_draft / name).read_bytes()
    (built_draft / name).write_bytes(newer + b"\n% an older copy that OneDrive has not replaced yet\n")
    assert draft.read_state(assignment)["rendered_from"] == draft.rubric_sha(assignment)     # State and rubric.json agree
    assert edit.rendered(assignment) is False and edit.syncing(assignment) is True
    with pytest.raises(deliver.NotDelivered, match="מסתנכרנת ממחשב אחר"):
        edit.precheck(assignment)
    before = tree_hash(assignment)
    with pytest.raises(deliver.NotDelivered, match="מסתנכרנת ממחשב אחר"):
        edit.approve(assignment, "מתן")
    assert tree_hash(assignment) == before and not (draft.pedagogy_dir(assignment) / "Rubric.md").exists()
    (built_draft / name).write_bytes(newer)                                                  # the sync ends: the same bytes again
    assert edit.rendered(assignment) is True and edit.syncing(assignment) is False
    assert edit.approve(assignment, "מתן")["delivered"]


def test_a_missing_rendered_file_is_still_syncing(assignment, rubric_json, built_draft):
    assert edit.save_table(assignment, rubric_json, "מתן")["rendered"] is True
    (built_draft / "Rubric.pdf").unlink()
    assert edit.rendered(assignment) is False and edit.syncing(assignment) is True


def test_a_state_from_before_the_hashes_keeps_todays_rule(assignment, rubric_json, built_draft):
    # built_draft writes State.json as the code before this fix did: rendered_from and no hashes
    assert "rendered_md" not in draft.read_state(assignment) and "rendered_pdf" not in draft.read_state(assignment)
    (built_draft / "Rubric.md").write_text("# נערך ביד\n", encoding="utf-8")
    assert edit.rendered(assignment) is True and edit.syncing(assignment) is False


def test_a_reopened_draft_records_the_hashes_of_the_files_it_copied(assignment, draft_files):
    import hashlib
    deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן", line="- מאושר (מתן, 2026-12-23)")
    state = draft.open_draft(assignment, "נועה")
    folder = draft.draft_dir(assignment)
    assert state["rendered_md"] == hashlib.sha256((folder / "Rubric.md").read_bytes()).hexdigest()
    assert state["rendered_pdf"] == hashlib.sha256((folder / "Rubric.pdf").read_bytes()).hexdigest()
