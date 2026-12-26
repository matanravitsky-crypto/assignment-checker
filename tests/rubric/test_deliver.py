"""One delivery function for the skill and the site: what reaches `פדגוגי/` is exactly what grading reads."""
import copy
import json
from pathlib import Path

import pytest

import activity_log
from grading import grade
from moodle import grades, paths
from rubric import deliver, skill
from rubric import __main__ as cli

A_LABEL, B_LABEL = "קבוצות 11", "קבוצות 12"


def ped(a: Path) -> Path:
    return a / "פדגוגי"


def notes(a: Path) -> Path:
    return ped(a) / "Working notes"


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def details_points(a: Path) -> dict:
    return {q["label"]: q["points"] for q in grade.read_details(a)["rubric"]["questions"]}


# ---------- what reaches grading ----------
def test_delivery_from_a_draft_reaches_grading(assignment, draft_files):
    out = deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן")
    assert "Rubric.md" in out["delivered"]
    assert "מחוון הטיוטה" in grade.load_context(assignment, send_solution=False).rubric_text
    assert activity_log.read(assignment, "rubric_delivered")[-1]["points"] == {A_LABEL: 50, B_LABEL: 50}
    assert out["points"] == {A_LABEL: 50, B_LABEL: 50}
    # the files are where the skill puts them
    assert read(ped(assignment) / "Solutions.md") == "# פתרונות הטיוטה\n"
    assert read(ped(assignment) / "Solution methods.md") == "# דרכי פתרון של הטיוטה\n"
    assert (ped(assignment) / "Rubric.pdf").read_bytes() == (draft_files / "Rubric.pdf").read_bytes()
    assert json.loads(read(notes(assignment) / "rubric.json"))["questions"][0]["n"] == A_LABEL
    assert read(notes(assignment) / "findings.md") == "# ממצאים\n"
    assert read(notes(assignment) / "Rubric PDF changelog.md").startswith("סבב 1: נבנה")
    assert read(notes(assignment) / "Agents" / "solver.md") == "דוח הפותר\n"
    assert read(ped(assignment) / "Manual review rules.md") == read(skill.SKILL / "assets" / "manual-review-rules.md")
    # grading reads only the top-level .md files: nothing from Working notes
    sent = [p.name for p in grade.pedagogy_files(assignment)]
    assert sent[0] == "Rubric.md" and "findings.md" not in sent and "solver.md" not in sent
    # the draft is untouched: delivering does not delete it
    assert (draft_files / "Rubric.md").is_file()


def test_the_changelog_gets_the_line_and_the_rules_file_is_not_replaced(assignment, draft_files):
    (ped(assignment) / "Manual review rules.md").write_text("כללי הצוות", encoding="utf-8")
    deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן", line="סבב 2: אושר")
    log = read(notes(assignment) / "Rubric PDF changelog.md")
    assert log.startswith("סבב 1: נבנה") and log.rstrip().endswith("סבב 2: אושר")
    assert read(ped(assignment) / "Manual review rules.md") == "כללי הצוות"
    # no changelog file in the files: the line is added to the one that is there
    deliver.deliver(assignment, {"Rubric.md": draft_files / "Rubric.md"}, by="מתן", line="סבב 3")
    assert read(notes(assignment) / "Rubric PDF changelog.md").rstrip().endswith("סבב 3")
    assert "סבב 2: אושר" in read(notes(assignment) / "Rubric PDF changelog.md")


# ---------- nothing is written while something blocks ----------
@pytest.mark.parametrize("stray", ["פדגוגי/Rubric-DESKTOP1.md", "Grading part 1 in progress.txt",
                                   "פדגוגי/Working notes/rubric-DESKTOP1.json"])
def test_a_conflict_copy_or_running_grading_delivers_nothing(assignment, draft_files, tree_hash, stray):
    (ped(assignment) / "Rubric.md").write_text("מחוון קיים", encoding="utf-8")
    (notes(assignment)).mkdir(parents=True, exist_ok=True)
    (notes(assignment) / "rubric.json").write_text("{}", encoding="utf-8")   # the file a conflict copy is a copy of
    before = tree_hash(assignment)
    (assignment / stray).write_text("x", encoding="utf-8")
    before_with_stray = tree_hash(assignment)
    files = deliver.from_draft(draft_files)
    check = deliver.precheck(assignment, files)
    assert check.blocking
    with pytest.raises(deliver.NotDelivered):
        deliver.deliver(assignment, files, by="מתן")
    assert tree_hash(assignment) == before_with_stray != before
    assert read(ped(assignment) / "Rubric.md") == "מחוון קיים"


def test_grading_that_runs_now_on_this_computer_delivers_nothing(assignment, draft_files, tree_hash):
    before = tree_hash(assignment)
    with pytest.raises(deliver.NotDelivered, match="בדיקה"):
        deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן", grading_now=True)
    assert tree_hash(assignment) == before
    assert deliver.precheck(assignment, deliver.from_draft(draft_files), grading_now=True).blocking
    assert deliver.precheck(assignment, deliver.from_draft(draft_files)).blocking is None


def test_a_run_of_another_computer_delivers_nothing(assignment, draft_files, tree_hash):
    notes(assignment).mkdir(parents=True)
    (notes(assignment) / paths.RUBRIC_LOCK).write_text("dana (OTHER-PC) 2026-12-23 10:00", encoding="utf-8")
    before = tree_hash(assignment)
    with pytest.raises(deliver.NotDelivered, match="dana"):
        deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן")
    assert tree_hash(assignment) == before


# ---------- the points ----------
def test_points_change_with_graded_works_needs_their_count(assignment, draft_files_45_55, tree_hash):
    files = deliver.from_draft(draft_files_45_55)
    before = tree_hash(assignment)
    check = deliver.precheck(assignment, files)
    assert check.changes_points and check.graded == 3
    assert check.points_now == {A_LABEL: 50, B_LABEL: 50} and check.points_new == {A_LABEL: 45, B_LABEL: 55}
    with pytest.raises(deliver.PointsChange) as e:
        deliver.deliver(assignment, files, by="מתן")
    assert e.value.count == 3
    assert e.value.now == {A_LABEL: 50, B_LABEL: 50} and e.value.new == {A_LABEL: 45, B_LABEL: 55}
    with pytest.raises(deliver.PointsChange):
        deliver.deliver(assignment, files, by="מתן", confirm_points=2)
    assert tree_hash(assignment) == before
    out = deliver.deliver(assignment, files, by="מתן", confirm_points=3)
    assert out["delivered"] and out["points"] == {A_LABEL: 45, B_LABEL: 55}
    assert details_points(assignment) == {A_LABEL: 45, B_LABEL: 55}
    assert grade.load_context(assignment, send_solution=False).questions[0].points == 45
    last = activity_log.read(assignment, "rubric_delivered")[-1]
    assert last["points_from"] == {A_LABEL: 50, B_LABEL: 50} and last["points_to"] == {A_LABEL: 45, B_LABEL: 55}


def test_a_question_total_that_is_not_the_details_needs_a_yes_even_with_no_graded_works(
        assignment, make_draft, tree_hash):
    files = deliver.from_draft(make_draft((40, 50)))
    details_before = grade.read_details(assignment)
    before = tree_hash(assignment)
    with pytest.raises(deliver.PointsChange) as e:
        deliver.deliver(assignment, files, by="מתן")
    assert e.value.count == 0 and e.value.now[A_LABEL] == 50 and e.value.new[A_LABEL] == 40
    assert tree_hash(assignment) == before
    deliver.deliver(assignment, files, by="מתן", confirm_points=0)
    assert details_points(assignment) == {A_LABEL: 40, B_LABEL: 50}
    expected = copy.deepcopy(details_before)
    expected["rubric"]["questions"][0]["points"] = 40
    after = grade.read_details(assignment)
    confirmed = after.pop("points_confirmed")                  # the yes at delivery confirms the points
    assert confirmed["by"] == "מתן" and confirmed["at"]
    assert after == expected                                   # every other key and field as it was
    last = activity_log.read(assignment, "rubric_delivered")[-1]
    assert last["points_from"] == {A_LABEL: 50} and last["points_to"] == {A_LABEL: 40}   # only what changed
    assert grade.load_context(assignment, send_solution=False).questions[0].points == 40


def test_a_yes_for_the_points_does_not_change_which_labels_the_details_have(assignment, make_draft):
    d = json.loads(read(assignment / paths.INFO))
    d["rubric"]["questions"][0]["criteria"] = "קריטריון"
    d["rubric"]["notes"] = "הערה"
    (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    deliver.deliver(assignment, deliver.from_draft(make_draft((45, 55))), by="מתן", confirm_points=0)
    after = grade.read_details(assignment)
    assert [q["label"] for q in after["rubric"]["questions"]] == [A_LABEL, B_LABEL]
    assert after["rubric"]["questions"][0]["criteria"] == "קריטריון" and after["rubric"]["notes"] == "הערה"
    assert after["id"] == "99000001" and after["max_grade"] == 100


# ---------- the questions of the details by section (the site's approval; 2026-12-25) ----------
def _in_sections(d: Path, parts=(("א", 20), ("ב", 30))) -> Path:
    """The first question of the draft `d` in sections: 50 points as 20 and 30."""
    r = json.loads(read(d / "rubric.json"))
    one = r["questions"][0]["sections"][0]
    r["questions"][0]["sections"] = [{**copy.deepcopy(one), "letter": letter, "points": p} for letter, p in parts]
    (d / "rubric.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return d


def test_the_sites_approval_writes_the_questions_by_section(assignment, draft_files):
    files = deliver.from_draft(_in_sections(draft_files))
    out = deliver.deliver(assignment, files, by="מתן", by_section=True)
    want = {A_LABEL + "א": 20, A_LABEL + "ב": 30, B_LABEL: 50}                    # one section: the question stays one row
    assert details_points(assignment) == want and out["points"] == want and list(want) == list(details_points(assignment))
    assert {q.label: q.points for q in grade.load_context(assignment, send_solution=False).questions} == want
    assert activity_log.read(assignment, "rubric_delivered")[-1]["points"] == want
    d = grade.read_details(assignment)
    assert d["points_confirmed"]["by"] == "מתן" and d["questions"] == [{"sheet": "קבוצות", "numbers": [11, 12]}] and d["id"] == "99000001"
    deliver.deliver(assignment, files, by="מתן", by_section=True)                  # again: the same rows
    assert details_points(assignment) == want
    _in_sections(draft_files, (("א", 10), ("ב", 15), ("ג", 25)))                 # another cut of the question, nothing graded yet
    deliver.deliver(assignment, files, by="מתן", by_section=True, confirm_points=0)
    assert details_points(assignment) == {A_LABEL + "א": 10, A_LABEL + "ב": 15, A_LABEL + "ג": 25, B_LABEL: 50}


def test_details_with_no_points_yet_get_the_rows_of_the_rubric(assignment, draft_files):
    d = grade.read_details(assignment)
    del d["rubric"]
    (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    deliver.deliver(assignment, deliver.from_draft(_in_sections(draft_files)), by="מתן", by_section=True)
    assert details_points(assignment) == {A_LABEL + "א": 20, A_LABEL + "ב": 30, B_LABEL: 50}


@pytest.mark.parametrize("why", ["the skill", "graded", "written by hand", "the key", "halves", "no letters"])
def test_the_questions_stay_as_they_are_when_they_cannot_be_by_section(assignment, draft_files, why):
    files, by_section = deliver.from_draft(_in_sections(draft_files)), why != "the skill"      # python -m rubric deliver: as it always was
    if why == "graded":
        grades.update_own(assignment, "0001", {"grade": "90", "feedback": "", "graded_by": "מתן", "graded_at": "2026-12-25T10:00:00"}, who="מתן")
    if why == "written by hand":
        d = grade.read_details(assignment)
        d["rubric"]["questions"][0]["criteria"] = "קריטריון"
        (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    if why == "the key":
        (assignment / paths.OFFICIAL_KEY_TEXT).write_text("המכוון", encoding="utf-8")
        d = grade.read_details(assignment)
        (assignment / paths.INFO).write_text(json.dumps({**d, "official_key_points": {A_LABEL: 50, B_LABEL: 50}}, ensure_ascii=False), encoding="utf-8")
    if why == "halves":
        _in_sections(draft_files, (("א, ב, ג", 20), ("ד", 30)))                  # 20 points of three letters
    if why == "no letters":
        _in_sections(draft_files, (("1", 20), ("2", 30)))
    deliver.deliver(assignment, files, by="מתן", by_section=by_section)
    assert details_points(assignment) == {A_LABEL: 50, B_LABEL: 50}


def test_a_work_graded_during_the_approval_stops_the_change_of_the_questions(assignment, draft_files, monkeypatch):
    real = deliver._archive

    def graded_meanwhile(*a, **k):
        grades.update_own(assignment, "0001", {"grade": "90", "feedback": "", "graded_by": "נועה", "graded_at": "2026-12-25T10:00:00"}, who="נועה")
        return real(*a, **k)
    monkeypatch.setattr(deliver, "_archive", graded_meanwhile)
    with pytest.raises(deliver.PartlyDelivered, match="השתנו בינתיים"):
        deliver.deliver(assignment, deliver.from_draft(_in_sections(draft_files)), by="מתן", by_section=True)
    assert details_points(assignment) == {A_LABEL: 50, B_LABEL: 50}


def test_the_official_key_decides_the_points_and_a_rubric_that_disagrees_is_not_delivered(
        assignment, make_draft, tree_hash):
    (assignment / paths.OFFICIAL_KEY_TEXT).write_text("המכוון: שאלה 11 היא 50", encoding="utf-8")
    d = grade.read_details(assignment)
    d["official_key_points"] = {A_LABEL: 50}
    (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    before = tree_hash(assignment)
    with pytest.raises(deliver.NotDelivered, match="המכוון הרשמי") as e:
        deliver.deliver(assignment, deliver.from_draft(make_draft((40, 60))), by="מתן", confirm_points=0)
    assert A_LABEL in str(e.value) and B_LABEL not in str(e.value) and not isinstance(e.value, deliver.PointsChange)
    assert tree_hash(assignment) == before
    # a rubric that agrees with the key (and moves only a label the key says nothing about) is delivered
    assert deliver.deliver(assignment, deliver.from_draft(make_draft((50, 60), name="d2")), by="מתן",
                           confirm_points=0)["delivered"]


def test_a_rubric_md_that_was_not_rendered_from_the_rubric_json_is_not_delivered(assignment, make_draft, tree_hash):
    files = deliver.from_draft(make_draft((45, 55), table=(50, 50)))   # rubric.json says 45/55, the table still 50/50
    before = tree_hash(assignment)
    with pytest.raises(deliver.NotDelivered, match="Rubric.md לא נבנה מחדש מ-rubric.json") as e:
        deliver.deliver(assignment, files, by="מתן", confirm_points=0)
    assert not isinstance(e.value, deliver.PointsChange) and A_LABEL in str(e.value)
    assert "50" in str(e.value) and "45" in str(e.value)
    assert tree_hash(assignment) == before


def test_a_delivery_after_which_a_question_has_no_points_is_not_delivered(assignment, make_draft, tree_hash):
    d = make_draft((0, 50))
    before = tree_hash(assignment)
    with pytest.raises(deliver.NotDelivered):
        deliver.deliver(assignment, deliver.from_draft(d), by="מתן", confirm_points=0)
    assert tree_hash(assignment) == before


def test_without_a_rubric_json_the_points_come_from_the_table_in_the_md_files(assignment, tmp_path, md_for):
    only_md = tmp_path / "only.md"
    only_md.write_text(md_for({A_LABEL: 45}, "מחוון בלי json"), encoding="utf-8")
    check = deliver.precheck(assignment, {"Rubric.md": only_md})
    assert check.points_new == {A_LABEL: 45, B_LABEL: 50}      # a label the table does not name keeps its points
    with pytest.raises(deliver.PointsChange) as e:
        deliver.deliver(assignment, {"Rubric.md": only_md}, by="מתן")
    assert e.value.count == 0 and e.value.new[A_LABEL] == 45


def test_rubric_points_adds_sections_times_count_and_matches_a_label_by_its_end():
    r = {"questions": [{"n": "11", "points": 20, "sections": [{"points": 5, "count": 2}, {"points": 10}]},
                       {"n": "קבוצות 12", "points": 30}], "american": [{"n": "13", "points": 7}]}
    labels = ["דף קבוצות 11", "דף קבוצות 111", "דף קבוצות 12", "דף קבוצות 13", "דף קבוצות 14"]
    assert deliver.rubric_points(r, labels) == {"דף קבוצות 11": 20, "דף קבוצות 12": 30, "דף קבוצות 13": 7}


# ---------- the archive ----------
def test_a_council_rubric_is_archived_and_edited_files_are_kept(assignment, draft_files):
    (ped(assignment) / "Rubric.md").write_text("מחוון של המועצה, בלי ההפניה לקובץ המקור", encoding="utf-8")
    (ped(assignment) / "Solution methods.md").write_text("דרכי פתרון שאדם ערך", encoding="utf-8")
    notes(assignment).mkdir(parents=True, exist_ok=True)
    (notes(assignment) / "Rubric v3 (council).md").write_text("ישן", encoding="utf-8")   # N = 1 + the highest v<n>
    out = deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן")
    assert read(notes(assignment) / "Rubric v4 (council).md") == "מחוון של המועצה, בלי ההפניה לקובץ המקור"
    assert read(notes(assignment) / "Solution methods v4.md") == "דרכי פתרון שאדם ערך"
    assert "Rubric v4 (council).md" in " ".join(out["archived"])
    assert "מחוון הטיוטה" in read(ped(assignment) / "Rubric.md")
    # the second delivery: the top Rubric.md is the skill's own (rubric.json in its head): not archived again
    # and a Solution methods.md that is identical is not archived either
    out2 = deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן")
    assert out2["archived"] == []
    assert sorted(p.name for p in notes(assignment).glob("*v*")) == ["Rubric v3 (council).md", "Rubric v4 (council).md",
                                                                     "Solution methods v4.md"]


def test_changed_findings_and_rubric_json_are_archived_before_they_are_replaced(assignment, draft_files):
    notes(assignment).mkdir(parents=True, exist_ok=True)
    (notes(assignment) / "findings.md").write_text("ממצאים ישנים", encoding="utf-8")
    (notes(assignment) / "rubric.json").write_text('{"old": true}', encoding="utf-8")
    deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן")
    assert read(notes(assignment) / "findings v1.md") == "ממצאים ישנים"
    assert read(notes(assignment) / "rubric v1.json") == '{"old": true}'
    assert read(notes(assignment) / "findings.md") == "# ממצאים\n"


# ---------- the files ----------
def test_only_markdown_reports_go_to_agents(assignment, draft_files):
    (draft_files / "Agents" / "photo.jpg").write_bytes(b"\xff\xd8\xff")
    (draft_files / "Agents" / "grader-1.md").write_text("דוח", encoding="utf-8")
    files = deliver.from_draft(draft_files)
    assert "Agents/grader-1.md" in files and "Agents/photo.jpg" not in files
    files["Agents/photo.jpg"] = draft_files / "Agents" / "photo.jpg"      # even if a caller hands one in
    deliver.deliver(assignment, files, by="מתן")
    assert sorted(p.name for p in (notes(assignment) / "Agents").iterdir()) == ["grader-1.md", "solver.md"]


def test_from_draft_maps_the_changelog_and_the_grading_notes(draft_files):
    (draft_files / "הערות לבדיקה.md").write_text("הערה לבוט", encoding="utf-8")
    files = deliver.from_draft(draft_files)
    assert files["changelog"] == draft_files / "Rubric PDF changelog.md"
    assert files["הערות לבדיקה.md"] == draft_files / "הערות לבדיקה.md"
    assert {"rubric.json", "Rubric.md", "Rubric.pdf", "Solutions.md", "Solution methods.md", "findings.md",
            "Agents/solver.md"} <= set(files)


def test_a_missing_or_unknown_file_is_not_delivered(assignment, tmp_path, tree_hash):
    before = tree_hash(assignment)
    with pytest.raises(deliver.NotDelivered):
        deliver.deliver(assignment, {"Rubric.md": tmp_path / "nope.md"}, by="מתן")
    (tmp_path / "x.txt").write_text("x", encoding="utf-8")
    with pytest.raises(deliver.NotDelivered):
        deliver.deliver(assignment, {"../evil.md": tmp_path / "x.txt"}, by="מתן")
    assert tree_hash(assignment) == before


def _work(tmp_path: Path) -> Path:
    w = tmp_path / "work"
    (w / "inputs").mkdir(parents=True)
    (w / "agents").mkdir()
    for rel, body in {"rubric.json": "{}", "Rubric.md": "md", "rubric.pdf": "pdf", "inputs/Solutions.md": "sol",
                      "Solution methods.md": "methods", "CHANGELOG.md": "log", "agents/errors-summary.md": "err",
                      "agents/solver.md": "s", "agents/grader-1.md": "g", "agents/calibration-input.md": "c",
                      "agents/calibration-2.md": "c2", "agents/pic.jpg": "j", "rubric.tex": "tex"}.items():
        (w / rel).write_text(body, encoding="utf-8")
    return w


def test_from_work_reads_the_skills_layout(tmp_path):
    w = _work(tmp_path)
    assert deliver.from_work(w) == {
        "rubric.json": w / "rubric.json", "Rubric.md": w / "Rubric.md", "Rubric.pdf": w / "rubric.pdf",
        "Solutions.md": w / "inputs" / "Solutions.md", "Solution methods.md": w / "Solution methods.md",
        "findings.md": w / "agents" / "errors-summary.md", "changelog": w / "CHANGELOG.md",
        "Agents/solver.md": w / "agents" / "solver.md", "Agents/grader-1.md": w / "agents" / "grader-1.md"}
    (w / "Rubric.md").unlink()
    (w / "inputs" / "Solutions.md").unlink()
    assert "Rubric.md" not in deliver.from_work(w) and "Solutions.md" not in deliver.from_work(w)


# ---------- the command line ----------
def _work_of(tmp_path, make_draft, points=(50, 50), table=None) -> Path:
    d = make_draft(points, table, name="forwork")
    w = tmp_path / "w2"
    (w / "inputs").mkdir(parents=True)
    (w / "agents").mkdir()
    (w / "rubric.json").write_bytes((d / "rubric.json").read_bytes())
    (w / "Rubric.md").write_bytes((d / "Rubric.md").read_bytes())
    (w / "rubric.pdf").write_bytes((d / "Rubric.pdf").read_bytes())
    (w / "CHANGELOG.md").write_text("סבב 1", encoding="utf-8")
    return w


def test_the_command_line_exit_codes(assignment, make_draft, tmp_path, capsys):
    ok = _work_of(tmp_path, make_draft)
    assert cli.main(["deliver", "99000001", "--work", str(ok), "--line", "סבב 2"]) == 0
    out = capsys.readouterr().out
    assert "Rubric.md" in out
    assert read(notes(assignment) / "Rubric PDF changelog.md").rstrip().endswith("סבב 2")

    moved = _work_of(tmp_path / "m", make_draft, (45, 55))
    from moodle import grades
    grades.write_file(assignment / "Grades.csv", {f"{n:04d}": {"grade": "80", "feedback": "x"} for n in (1, 2, 3)})
    assert cli.main(["deliver", "99000001", "--work", str(moved)]) == 2
    out = capsys.readouterr().out
    assert "3" in out and "--confirm-points 3" in out
    assert details_points(assignment) == {A_LABEL: 50, B_LABEL: 50}
    assert cli.main(["deliver", "99000001", "--work", str(moved), "--confirm-points", "2"]) == 2
    capsys.readouterr()
    assert cli.main(["deliver", "99000001", "--work", str(moved), "--confirm-points", "3"]) == 0
    assert details_points(assignment) == {A_LABEL: 45, B_LABEL: 55}
    capsys.readouterr()

    (assignment / "Grading part 1 in progress.txt").write_text("x", encoding="utf-8")
    assert cli.main(["deliver", "99000001", "--work", str(ok)]) == 1
    assert "Grading part" in capsys.readouterr().out
    (assignment / "Grading part 1 in progress.txt").unlink()
    assert cli.main(["deliver", "99000001", "--work", str(tmp_path / "no such folder")]) == 1
    assert capsys.readouterr().out.strip()
    assert cli.main(["deliver", "11111111", "--work", str(ok)]) == 1
    assert capsys.readouterr().out.strip()


def test_a_first_rubric_needs_no_yes_for_points(assignment, make_draft):
    d = grade.read_details(assignment)
    d["rubric"]["questions"][0]["points"] = 0          # a question with no points yet: nothing was graded on it
    (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    assert not deliver.precheck(assignment, deliver.from_draft(make_draft())).changes_points
    deliver.deliver(assignment, deliver.from_draft(make_draft()), by="מתן")
    assert details_points(assignment) == {A_LABEL: 50, B_LABEL: 50}
    assert grade.load_context(assignment, send_solution=False).no_rubric == ""


def test_the_rubric_md_that_grading_will_read_is_checked_even_when_it_is_not_delivered(
        assignment, make_draft, md_for, tree_hash):
    (ped(assignment) / "Rubric.md").write_text(md_for({A_LABEL: 50, B_LABEL: 50}, "מחוון ישן"), encoding="utf-8")
    files = deliver.from_draft(make_draft((45, 55)))
    del files["Rubric.md"]                                      # rubric.json only: the old top Rubric.md stays
    before = tree_hash(assignment)
    with pytest.raises(deliver.NotDelivered, match="Rubric.md לא נבנה מחדש") as e:
        deliver.deliver(assignment, files, by="מתן")            # refused before asking for any yes
    assert not isinstance(e.value, deliver.PointsChange)
    assert tree_hash(assignment) == before


def _fail_on(monkeypatch, name: str):
    real = deliver.atomic.write_atomic

    def write(path, data, **kw):
        if Path(path).name == name:
            raise PermissionError(f"{name} is open in a viewer")
        return real(path, data, **kw)
    monkeypatch.setattr(deliver.atomic, "write_atomic", write)
    return real


def _grading_reads(a: Path) -> dict:
    out = {p.name: p.read_bytes() for p in ped(a).iterdir() if p.is_file() and p.suffix == ".md"}
    out[paths.INFO] = (a / paths.INFO).read_bytes()
    return out


def test_a_write_that_fails_midway_is_reported_and_a_rerun_converges(assignment, make_draft, monkeypatch, tree_hash):
    deliver.deliver(assignment, deliver.from_draft(make_draft()), by="מתן")          # the earlier delivery
    new = make_draft((45, 55), name="newer")
    (new / "Solutions.md").write_text("# פתרונות חדשים\n", encoding="utf-8")
    files = deliver.from_draft(new)
    before = _grading_reads(assignment)
    # (a) a file grading does not read (Rubric.pdf open in a viewer): everything grading reads is as it was
    _fail_on(monkeypatch, "Rubric.pdf")
    with pytest.raises(deliver.PartlyDelivered) as e:
        deliver.deliver(assignment, files, by="מתן", confirm_points=0)
    assert isinstance(e.value, deliver.NotDelivered) and "Rubric.pdf" in e.value.not_written
    assert "Working notes/rubric.json" in e.value.written and "Rubric.md" in e.value.not_written
    assert _grading_reads(assignment) == before
    assert activity_log.read(assignment, "rubric_delivery_failed")[-1]["not_written"]
    monkeypatch.undo()
    # (b) a file grading reads: the ones before it are written, the ones after are named
    _fail_on(monkeypatch, "Solution methods.md")
    with pytest.raises(deliver.PartlyDelivered) as e:
        deliver.deliver(assignment, files, by="מתן", confirm_points=0)
    assert "Rubric.pdf" in e.value.written and "Solutions.md" in e.value.written
    assert {"Solution methods.md", "Rubric.md", "Assignment details.json"} <= set(e.value.not_written)
    assert details_points(assignment) == {A_LABEL: 50, B_LABEL: 50}      # the points go with Rubric.md, not before it
    monkeypatch.undo()
    # a rerun converges to what a clean delivery gives
    out = deliver.deliver(assignment, files, by="מתן", confirm_points=0)
    assert out["points"] == {A_LABEL: 45, B_LABEL: 55} and details_points(assignment) == {A_LABEL: 45, B_LABEL: 55}
    assert read(ped(assignment) / "Solutions.md") == "# פתרונות חדשים\n"
    assert "45" in read(ped(assignment) / "Rubric.md")


def test_the_command_line_says_a_partial_delivery_is_partial(assignment, make_draft, tmp_path, monkeypatch, capsys):
    _fail_on(monkeypatch, "Rubric.pdf")
    assert cli.main(["deliver", "99000001", "--work", str(_work_of(tmp_path, make_draft))]) == 1
    out = capsys.readouterr().out
    assert "נמסר בחלקו" in out and "Rubric.pdf" in out and "לא נמסר:" not in out


def test_the_details_are_written_under_the_lock_of_the_details_screen_and_only_if_unchanged(
        assignment, make_draft, monkeypatch):
    locks = []
    real = deliver.atomic.process_lock
    monkeypatch.setattr(deliver.atomic, "process_lock", lambda name, *a, **k: (locks.append(name), real(name, *a, **k))[1])
    check = deliver.precheck(assignment, deliver.from_draft(make_draft((45, 55))))
    # someone saved other points in the details screen after the precheck
    d = grade.read_details(assignment)
    d["rubric"]["questions"][0]["points"] = 47
    (assignment / paths.INFO).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    before = (assignment / paths.INFO).read_bytes()
    with pytest.raises(deliver.NotDelivered, match="השתנה בינתיים"):
        deliver._write_details_points(assignment, check, "מתן")
    assert str((assignment / paths.INFO).resolve()) in locks
    assert (assignment / paths.INFO).read_bytes() == before


# ---------- delivered, and approved after it (Task 4) ----------
def lines(a):
    return [l for l in read(notes(a) / "Rubric PDF changelog.md").splitlines() if l.startswith("- ")]


def test_every_delivery_writes_a_delivered_line_and_the_line_of_the_caller_follows_it(assignment, draft_files):
    from datetime import date
    deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן", line="סבב 2: אושר")
    log = read(notes(assignment) / "Rubric PDF changelog.md")
    assert f"- נמסר (מתן, {date.today():%Y-%m-%d})" in log
    assert log.rstrip().endswith("סבב 2: אושר") and log.index("- נמסר") < log.index("סבב 2: אושר")
    deliver.deliver(assignment, {"Rubric.md": draft_files / "Rubric.md"}, by="נועה")        # no line, no changelog file
    assert [l.split(",")[0] for l in lines(assignment)] == ["- נמסר (מתן", "- נמסר (נועה"]


def _approve(a, by="מתן", day="2026-12-23"):
    log = notes(a) / "Rubric PDF changelog.md"
    log.write_text(read(log).rstrip("\n") + f"\n- מאושר ({by}, {day})\n", encoding="utf-8")


def test_approved_is_what_comes_after_the_last_delivery(assignment, draft_files):
    from rubric import draft
    assert draft.approved_after_delivery(assignment) is None                  # no changelog at all
    deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן")
    assert draft.approved_after_delivery(assignment) is False
    _approve(assignment)                                                       # (d) approved after the delivery
    assert draft.approved_after_delivery(assignment) is True


def test_a_site_re_delivery_after_an_approval_needs_a_new_approval(assignment, draft_files):
    """The real flow: open_draft copies the delivered log (with its approval) into the draft, a change writes its own line,
    deliver copies the log back and appends a new delivered line."""
    from rubric import draft
    deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן", line="סבב 1")
    _approve(assignment)
    assert draft.approved_after_delivery(assignment) is True
    draft.open_draft(assignment, "נועה")
    d = draft.draft_dir(assignment)
    assert "מאושר" in read(d / "Rubric PDF changelog.md")                      # the draft carries the approved log
    (d / "Rubric PDF changelog.md").write_text(read(d / "Rubric PDF changelog.md").rstrip("\n") + "\n- סבב 2: שינוי נקודות\n",
                                                encoding="utf-8")
    deliver.deliver(assignment, deliver.from_draft(d), by="נועה")
    assert "מאושר" in read(notes(assignment) / "Rubric PDF changelog.md")      # the old approval is still in the log...
    assert draft.approved_after_delivery(assignment) is False                  # ...but it no longer counts
    _approve(assignment, "נועה", "2026-12-24")
    assert draft.approved_after_delivery(assignment) is True


def test_a_chat_skill_approval_written_before_its_delivery_counts(assignment, tmp_path, make_draft):
    from rubric import draft
    w = _work_of(tmp_path, make_draft)
    (w / "CHANGELOG.md").write_text("סבב 1\n- סבב 1: נבנה\n- מאושר (אורי, 2026-12-23)\n", encoding="utf-8")
    deliver.deliver(assignment, deliver.from_work(w), by="אורי")               # (a) approved, then delivered by the chat skill
    assert draft.approved_after_delivery(assignment) is True


def test_a_chat_skill_change_after_its_approval_is_not_approved(assignment, tmp_path, make_draft):
    from rubric import draft
    w = _work_of(tmp_path, make_draft)
    (w / "CHANGELOG.md").write_text("- מאושר (אורי, 2026-12-23)\n- סבב 2: שינוי נקודות\n", encoding="utf-8")
    deliver.deliver(assignment, deliver.from_work(w), by="אורי")               # (b) a later round line breaks the adjacency
    assert draft.approved_after_delivery(assignment) is False


def test_a_chat_skill_log_with_no_delivered_line_says_nothing(assignment):
    from rubric import draft
    log = notes(assignment) / "Rubric PDF changelog.md"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("סבב 1: נבנה\n- מאושר (אורי)\n", encoding="utf-8")
    assert draft.approved_after_delivery(assignment) is None
