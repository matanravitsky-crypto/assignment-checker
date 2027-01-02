"""rubric/rounds.py: a remark round and the patches a person ticks (item 17). The roles are the fake of fake_roles.py: it never
runs Claude Code. Every name, ID number and email here is made up."""
import csv
import hashlib
import json

import pymupdf
import pytest
from grading.claude_jobs import Job

from moodle import paths
from rubric import build, deliver, draft, remarks, rounds, schemas, skill

ID_NUMBER = "123456782"
EMAIL = "dana.levi@example.com"
JOB = lambda: Job("round", "k")


def _errors(a, n=0):
    return draft.read_rubric(a)["questions"][n]["sections"][0]["errors"]


def _top(a) -> dict:
    """The files directly in פדגוגי (what grading reads), name -> bytes: not Working notes."""
    return {p.name: p.read_bytes() for p in draft.pedagogy_dir(a).iterdir() if p.is_file()}


def _seen(fake_roles) -> dict:
    """What the round's role was given: file name -> text of each input, read while the call is running (the folder is removed
    after it)."""
    got: dict = {}

    def hook(call):
        if call.role != "round":
            return
        for p in call.inputs:
            got[p.name] = sorted(x.name for x in p.rglob("*") if x.is_file()) if p.is_dir() else p.read_text(encoding="utf-8")
    fake_roles.hook = hook
    return got


def _agents(a) -> None:
    folder = draft.draft_dir(a) / "Agents"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "solver.md").write_text(
        "# solver\n\n- קבוצות 11 א: הפותר מחסיר איבר משותף בחיתוך\n- קבוצות 12 א: הפותר שוכח את הקבוצה הריקה\n"
        "- קבוצות 11 ב: משהו על סעיף אחר\n", encoding="utf-8")
    (folder / "grader-1.md").write_text("# grader-1\n\nקבוצות 12 א: 0004 כתב איחוד במקום חיתוך\n\nקבוצות 11 א: 0002 שכח סוגריים\n",
                                        encoding="utf-8")


def _write_key(a, rows: dict) -> None:
    with (a / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["number", "anon_file", "participant_id", "original_folder", "original_file"])
        w.writeheader()
        for i, (n, name) in enumerate(rows.items()):
            w.writerow({"number": n, "anon_file": f"{n}.pdf", "participant_id": 7000 + i,
                        "original_folder": f"{name}_{7000 + i}_assignsubmission_file", "original_file": "hw.pdf"})


def test_the_round_schema_has_the_three_parts():
    assert set(schemas.ROUND["properties"]) == {"voices", "patches", "questions"}
    assert set(schemas.ROUND["properties"]["patches"]["items"]["properties"]["action"]["enum"]) == {"add", "reword", "note", "points"}
    assert "points" not in schemas.CALIBRATION["properties"]["patches"]["items"]["properties"]["action"]["enum"]


# ---------- what is sent ----------
def test_a_round_sends_only_the_named_sections_and_their_paragraphs(assignment, built_draft, fake_roles):
    _agents(assignment)
    mine = remarks.add(assignment, "דנה", "ההורדה על איבר משותף גבוהה מדי", q="קבוצות 11", letter="א")
    remarks.add(assignment, "דנה", "הערה על שאלה אחרת שלא נבחרה", q="קבוצות 12", letter="א")
    seen = _seen(fake_roles)
    done = rounds.run_round(assignment, [mine["id"]], JOB(), by="נועה", role=fake_roles)
    call = next(c for c in fake_roles.calls if c.role == "round")
    assert sorted(seen) == ["agents.md", "remarks.md", "rubric-part.json"]       # no Rubric.md, no inputs, no submissions
    part = json.loads(seen["rubric-part.json"])
    assert [q["n"] for q in part["questions"]] == ["קבוצות 11"] and [s["letter"] for s in part["questions"][0]["sections"]] == ["א"]
    assert "קבוצות 12" not in seen["rubric-part.json"]
    agents = seen["agents.md"]
    assert "הפותר מחסיר איבר משותף" in agents and "0002 שכח סוגריים" in agents          # the paragraphs of 11 א, from two files
    assert "הפותר שוכח את הקבוצה הריקה" not in agents and "0004 כתב איחוד" not in agents and "סעיף אחר" not in agents
    assert mine["text"] in seen["remarks.md"] and "שלא נבחרה" not in seen["remarks.md"]
    # the prompt: the skill's own Step 6, then the five voices; sonnet; Read only; the answer is the schema's
    assert call.model == build.SONNET and call.tools == "Read"
    assert skill.section(skill.SKILL / "SKILL.md", "## Step 6") in call.prompt
    assert all(v in call.prompt for v in ("solver", "student", "lecturer", "ta", "grader")) and "Do not write any file" in call.prompt
    assert "without pages" not in call.prompt                                        # no work was named: nothing to say
    assert done["n"] == 1 and done["remarks"] == [mine["id"]] and len(done["patches"]) == 2
    # what was done is saved in the draft, and only the named remark is handled
    saved = json.loads((draft.draft_dir(assignment) / "Rounds" / "round-1.json").read_text(encoding="utf-8"))
    assert saved["patches"] == done["patches"] and saved["accepted"] == [] and saved["by"] == "נועה"
    assert [r["text"] for r in remarks.open_remarks(assignment)] == ["הערה על שאלה אחרת שלא נבחרה"]


def test_a_round_reads_what_the_team_wrote_about_the_assignment(assignment, built_draft, fake_roles):
    info = assignment / paths.INFO
    d = json.loads(info.read_text(encoding="utf-8"))
    info.write_text(json.dumps({**d, "guidance": {"text": "על סימון לא מורידים", "level": ""}}, ensure_ascii=False), encoding="utf-8")
    mine = remarks.add(assignment, "נועה", "להוריד פחות")
    rounds.run_round(assignment, [mine["id"]], JOB(), by="נועה", role=fake_roles)
    assert "על סימון לא מורידים" in fake_roles.calls[-1].prompt


def test_a_section_the_text_of_a_remark_names_is_sent_too(rubric_json):
    section = rubric_json["questions"][0]["sections"][0]
    r = {**rubric_json, "questions": [{"n": f"דף וקטורים {n}", "points": 21, "sections": [{**section, "letter": x} for x in "אבג"]} for n in (13, 14)]}
    on = {"q": "דף וקטורים 13", "letter": "ב"}
    assert rounds.named(r, [{**on, "text": "להוריד נקודה, וגם ב-13ג"}]) == [("דף וקטורים 13", "ב"), ("דף וקטורים 13", "ג")]
    assert rounds.named(r, [{**on, "text": "כמו ב-14(א) ובשאלה 14 סעיף ג"}]) == [("דף וקטורים 13", "ב"), ("דף וקטורים 14", "א"), ("דף וקטורים 14", "ג")]
    for text in ("להוריד 3 ולא 5", "עמוד 14 בעבודה", "113ג", "14 גבוה מדי", ""):
        assert rounds.named(r, [{**on, "text": text}]) == [("דף וקטורים 13", "ב")], text


def test_a_remark_that_names_no_section_sends_the_whole_rubric_and_all_paragraphs(assignment, built_draft, fake_roles, rubric_json):
    _agents(assignment)
    general = remarks.add(assignment, "דנה", "הכלל על סימון חוזר בכל השאלות")
    seen = _seen(fake_roles)
    rounds.run_round(assignment, [general["id"]], JOB(), by="נועה", role=fake_roles)
    assert json.loads(seen["rubric-part.json"]) == rubric_json
    assert "הפותר שוכח את הקבוצה הריקה" in seen["agents.md"] and "סעיף אחר" in seen["agents.md"]


def test_relevant_relates_a_remark_to_a_question_only_through_the_labels_of_the_check(rubric_json):
    """The remark names the label the grading uses ("דף קבוצות 11"); the rubric's question is "11" (deliver.label_matches)."""
    r = json.loads(json.dumps(rubric_json))
    r["questions"][0]["n"], r["questions"][1]["n"] = "11", "12"
    r["questions"][1]["sections"].append({**r["questions"][1]["sections"][0], "letter": "ב", "title": "הפרשי קבוצות"})
    got = rounds.relevant(r, [{"id": "a-1", "q": "דף קבוצות 12", "letter": "ב", "text": "x"}])
    assert [q["n"] for q in got["questions"]] == ["12"] and [s["letter"] for s in got["questions"][0]["sections"]] == ["ב"]
    assert rounds.named(r, [{"id": "a-1", "q": "דף קבוצות 12", "letter": "ב"}]) == [("12", "ב")]
    both = rounds.relevant(r, [{"id": "a-1", "q": "11", "letter": "א"}, {"id": "a-2", "q": "דף קבוצות 12"}])
    assert [q["n"] for q in both["questions"]] == ["11", "12"] and len(both["questions"][1]["sections"]) == 2   # no letter: all of 12
    assert rounds.relevant(r, [{"id": "a-3", "q": "דף שלא קיים 9"}]) == r                  # a question the rubric lacks: all of it
    assert rounds.relevant(r, [{"id": "a-4", "text": "x"}]) == r and rounds.named(r, [{"id": "a-4"}]) == []
    assert r["questions"][1]["sections"][1]["letter"] == "ב" and len(r["questions"]) == 2         # r itself is not changed


def test_the_agents_paragraphs_are_capped_and_a_missing_folder_gives_nothing(tmp_path):
    folder = tmp_path / "Agents"
    folder.mkdir()
    (folder / "grader-1.md").write_text("# grader-1\n" + "".join(f"- קבוצות 11 א: טעות {i}\n" for i in range(500)), encoding="utf-8")
    got = rounds.agent_paragraphs(folder, [("קבוצות 11", "א")], cap=50)
    assert got.startswith("## grader-1\n- קבוצות 11 א: טעות 0\n") and 40 <= len(got.splitlines()) <= 50
    assert rounds.agent_paragraphs(folder, [("קבוצות 99", "א")]) == "" and rounds.agent_paragraphs(tmp_path / "none", []) == ""
    assert len(rounds.agent_paragraphs(folder, []).splitlines()) <= 200                  # no sections named: every paragraph, still capped


def test_the_pages_of_the_named_works_are_sent_when_they_are_still_here(assignment, built_draft, fake_roles, work_root):
    pages = work_root / "99000001" / "inputs" / "submissions" / "pages"
    pages.mkdir(parents=True)
    for n in ("0002", "0005"):
        for i in (1, 2):
            (pages / f"{n}_p0{i}.jpg").write_bytes(b"\xff\xd8x")
    with_pages = remarks.add(assignment, "דנה", "בעבודה הזו הסימון נראה אחרת", number="0002", q="קבוצות 11", letter="א")
    seen = _seen(fake_roles)
    rounds.run_round(assignment, [with_pages["id"]], JOB(), by="נועה", role=fake_roles)
    assert seen["pages"] == ["0002_p01.jpg", "0002_p02.jpg"]                         # only the named work's pages
    assert "without pages" not in next(c for c in fake_roles.calls if c.role == "round").prompt
    # the pages are gone: the round still runs, and the prompt says so
    for p in pages.iterdir():
        p.unlink()
    without = remarks.add(assignment, "דנה", "ועוד אחת על עבודה אחרת", number="0007", q="קבוצות 11", letter="א")
    seen.clear()
    rounds.run_round(assignment, [without["id"]], JOB(), by="נועה", role=fake_roles)
    assert "pages" not in seen and "0007" in [c for c in fake_roles.calls if c.role == "round"][-1].prompt
    assert "runs without pages" in [c for c in fake_roles.calls if c.role == "round"][-1].prompt


# ---------- what a person ticks ----------
def test_only_ticked_patches_are_applied(assignment, built_draft, fake_roles, fake_render):
    r = remarks.add(assignment, "דנה", "חסרות שתי שורות", q="קבוצות 11", letter="א")
    rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)          # two patches: 11 א and 12 א
    before = [len(_errors(assignment, 0)), len(_errors(assignment, 1))]
    fake_render.calls.clear()
    done = rounds.accept(assignment, 1, [0], "נועה")
    assert [len(_errors(assignment, 0)), len(_errors(assignment, 1))] == [before[0] + 1, before[1]]     # one row added, the other not
    assert _errors(assignment, 0)[-1]["desc"] == "שורה חדשה 0" and not any(e["desc"] == "שורה חדשה 1" for e in _errors(assignment, 1))
    assert done["lines"][0].startswith("+") and done["round"]["accepted"] == [0]
    assert len(fake_render.calls) == 1 and draft.read_state(assignment)["rendered_from"] == draft.rubric_sha(assignment)
    log = (draft.draft_dir(assignment) / paths.RUBRIC_LOG).read_text(encoding="utf-8").splitlines()
    assert log[-1].startswith("- הערות סבב 1") and "נועה" in log[-1] and "1 תיקונים" in log[-1]
    # the same one again is refused; the other can still be ticked later
    with pytest.raises(ValueError, match="הבחירה"):
        rounds.accept(assignment, 1, [0], "נועה")
    rounds.accept(assignment, 1, [1], "נועה")
    assert _errors(assignment, 1)[-1]["desc"] == "שורה חדשה 1"
    assert json.loads((draft.draft_dir(assignment) / "Rounds" / "round-1.json").read_text(encoding="utf-8"))["accepted"] == [0, 1]


def test_every_change_of_a_round_goes_in_without_a_tick(assignment, built_draft, fake_roles, fake_render):
    rid = remarks.add(assignment, "מתן", "להוסיף שורה", number="0001", source="sample")["id"]
    rounds.run_round(assignment, [rid], JOB(), by="מתן", role=fake_roles)
    before = [len(_errors(assignment, i)) for i in (0, 1)]
    got = rounds.take_all(assignment, 1, "מתן")
    assert [len(_errors(assignment, i)) for i in (0, 1)] == [n + 1 for n in before] and len(got["lines"]) == 2
    assert got["round"]["accepted"] == [0, 1] and rounds.read_all(assignment)[0]["accepted"] == [0, 1]
    assert rounds.take_all(assignment, 1, "מתן")["lines"] == []                              # nothing left: nothing twice
    assert [len(_errors(assignment, i)) for i in (0, 1)] == [n + 1 for n in before]


def test_a_change_that_does_not_fit_stays_open_and_the_others_go_in(assignment, built_draft, fake_roles, fake_render, rubric_json):
    rid = remarks.add(assignment, "מתן", "לשנות ניסוח", number="0001", source="sample")["id"]
    row = rubric_json["questions"][0]["sections"][0]["errors"][0]["desc"]
    same = {"q": rubric_json["questions"][0]["n"], "letter": "א", "action": "reword", "old_desc": row}
    other = {"q": rubric_json["questions"][1]["n"], "letter": "א", "action": "note", "note": "הערה חדשה"}
    fake_roles.round = {"voices": "", "questions": [], "patches": [{**same, "desc": "נוסח ראשון"}, {**same, "desc": "נוסח שני"}, other]}
    rounds.run_round(assignment, [rid], JOB(), by="מתן", role=fake_roles)
    got = rounds.take_all(assignment, 1, "מתן")
    assert got["round"]["accepted"] == [0, 2] and len(got["lines"]) == 2                     # the second rewording finds no such row now
    assert _errors(assignment)[0]["desc"] == "נוסח ראשון"


@pytest.mark.parametrize("pick", [[], [5], [-1], ["0"], [True], "0"])
def test_a_wrong_pick_changes_nothing(assignment, built_draft, fake_roles, tree_hash, pick):
    r = remarks.add(assignment, "דנה", "תיקון", q="קבוצות 11", letter="א")
    rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    before = tree_hash(draft.draft_dir(assignment))
    with pytest.raises(ValueError):
        rounds.accept(assignment, 1, pick, "נועה")
    with pytest.raises(ValueError, match="אין סבב"):
        rounds.accept(assignment, 9, [0], "נועה")
    assert tree_hash(draft.draft_dir(assignment)) == before


def test_a_patch_that_no_longer_fits_the_table_changes_nothing(assignment, built_draft, fake_roles, tree_hash):
    was = _errors(assignment)[0]["desc"]
    fake_roles.round = {"voices": "v", "questions": [], "patches": [
        {"q": "קבוצות 11", "letter": "א", "action": "reword", "old_desc": was, "desc": "ניסוח אחר"}]}
    r = remarks.add(assignment, "דנה", "תיקון", q="קבוצות 11", letter="א")
    rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    table = draft.read_rubric(assignment)                                             # the row is changed by hand after the round
    table["questions"][0]["sections"][0]["errors"][0]["desc"] = "שורה שנכתבה מחדש ביד"
    with draft.writing(assignment):
        draft.save_rubric(assignment, table)
    before = tree_hash(draft.draft_dir(assignment))
    from rubric import patches
    with pytest.raises(patches.PatchFailed):
        rounds.accept(assignment, 1, [0], "נועה")
    assert tree_hash(draft.draft_dir(assignment)) == before                          # and the patch is still not "accepted"


def test_only_a_change_the_table_takes_can_be_ticked(assignment, built_draft, fake_roles):
    add = {"q": "קבוצות 11", "letter": "א", "action": "add", "type": "סימון"}
    fake_roles.round = {"voices": "v", "questions": ["שאלה"], "patches": [
        {**add, "desc": "חצי נקודה", "regular": "0.5", "strict": "1"},                 # 2026-12-25: this one blocked the row beside it
        {**add, "desc": "שורה רגילה", "regular": "1", "strict": "2"},
        {**add, "letter": "ז", "desc": "סעיף שאין", "regular": "1", "strict": "2"}]}
    r = remarks.add(assignment, "דנה", "תיקון", q="קבוצות 11", letter="א")
    done = rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    assert [p["desc"] for p in done["patches"]] == ["שורה רגילה"] and done["questions"][0] == "שאלה" and len(done["questions"]) == 3
    assert "חצי נקודה" in done["questions"][1] and "מספר שלם" in done["questions"][1]
    assert "סעיף שאין" in done["questions"][2] and "rubric.json" not in " ".join(done["questions"])
    rounds.accept(assignment, 1, [0], "נועה")
    assert _errors(assignment)[-1]["desc"] == "שורה רגילה"
    assert "whole points" in rounds.PROMPT


def test_a_points_question_is_never_applied(assignment, built_draft, fake_roles, rubric_json):
    ask = "להעלות את סעיף א של קבוצות 11 מ-50 ל-60?"
    fake_roles.round = {"voices": "המרצה: הניקוד נמוך", "questions": [ask], "patches": [
        {"q": "קבוצות 11", "letter": "א", "action": "add", "desc": "שורה אמיתית", "type": "סימון", "regular": "2", "strict": "3"},
        {"q": "קבוצות 11", "letter": "א", "action": "points", "points": 60}]}              # a points change dressed as a patch
    r = remarks.add(assignment, "דנה", "הניקוד של סעיף א נמוך", q="קבוצות 11", letter="א")
    done = rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    assert [p["action"] for p in done["patches"]] == ["add"]                          # the points one is not a patch
    assert done["questions"][0] == ask and "points" in done["questions"][1] and len(done["questions"]) == 2
    rounds.accept(assignment, 1, list(range(len(done["patches"]))), "נועה")
    after = draft.read_rubric(assignment)
    assert [q["points"] for q in after["questions"]] == [50, 50] and after["questions"][0]["sections"][0]["points"] == 50
    assert [s["points"] for s in after["questions"][0]["sections"]] == [50]
    assert _errors(assignment)[-1]["desc"] == "שורה אמיתית"
    assert json.loads((draft.draft_dir(assignment) / "Rounds" / "round-1.json").read_text(encoding="utf-8"))["questions"] == done["questions"]


def test_a_ticked_change_of_what_a_row_deducts_goes_into_the_table(assignment, built_draft, fake_roles):
    row = dict(_errors(assignment)[0])
    fake_roles.round = {"voices": "v", "questions": [], "patches": [
        {"q": "קבוצות 11", "letter": "א", "action": "points", "desc": row["desc"], "regular": "0", "strict": "1"},
        {"q": "קבוצות 11", "letter": "א", "action": "note", "note": "הערה בלבד"},
        {"q": "קבוצות 11", "letter": "א", "action": "points", "desc": "שורה שאין", "regular": "0", "strict": "1"}]}
    r = remarks.add(assignment, "דנה", "לא להוריד על זה", q="קבוצות 11", letter="א")
    done = rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    assert [p["action"] for p in done["patches"]] == ["points", "note"] and done["patches"][0]["was"] == row["regular"]
    assert len(done["questions"]) == 1 and "שורה שאין" in done["questions"][0]          # no such row: a question, never a patch
    lines = rounds.accept(assignment, 1, [0, 1], "נועה")["lines"]
    after = _errors(assignment)[0]
    assert (after["desc"], after["regular"], after["strict"]) == (row["desc"], "0", "1") and lines[0].startswith("± ")
    assert draft.read_rubric(assignment)["questions"][0]["sections"][0]["note"].endswith("הערה בלבד.")
    assert [q["points"] for q in draft.read_rubric(assignment)["questions"]] == [50, 50]


def test_a_remark_on_a_sample_work_brings_the_page_the_check_marked_and_what_it_wrote(assignment, built_draft, fake_roles, monkeypatch):
    from rubric import samples
    pdf = assignment / "1 - Submissions to grade" / "0003.pdf"
    doc = pymupdf.open()
    for i in range(11):
        doc.new_page().insert_text((72, 90), f"page {i + 1} " * 8)
    doc.save(pdf)
    monkeypatch.setattr(samples, "results", lambda a: [{"number": "0003", "marks": [
        {"page": 10, "part": "קבוצות 11", "text": "חסר: נימוק", "deduct": 2.0}, {"page": 1, "part": "קבוצות 12", "text": "אחר", "deduct": 1.0}]}])
    r = remarks.add(assignment, "דנה", "לא להוריד על זה", number="0003", q="קבוצות 11", source="sample")
    seen = _seen(fake_roles)
    done = rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    assert seen["pages"] == ["0003_p10.jpg"] and done["withoutPages"] == []           # past the first 8 pages: the one that matters
    assert "עמוד 10: חסר: נימוק (הוריד 2)" in seen["remarks.md"] and "אחר" not in seen["remarks.md"]
    # nothing marked there: the first pages of the work
    plain = remarks.add(assignment, "דנה", "ועוד אחת", number="0003", q="קבוצות 12", letter="א")
    rounds.run_round(assignment, [plain["id"]], JOB(), by="נועה", role=fake_roles)
    assert len(seen["pages"]) == rounds.PAGES_PER_WORK and seen["pages"][0] == "0003_p01.jpg"


# ---------- after the approval, and what is kept private ----------
def test_a_round_after_approval_opens_a_draft_and_grading_waits(assignment, built_draft, fake_roles, fake_render):
    deliver.deliver(assignment, deliver.from_draft(built_draft), by="מתן")
    draft.discard(assignment)
    assert draft.read_state(assignment) is None and (draft.notes_dir(assignment) / paths.RUBRIC_JSON).is_file()
    top = _top(assignment)
    r = remarks.add(assignment, "דנה", "אחרי האישור: חסרה שורה", q="קבוצות 11", letter="א")
    rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    state = draft.read_state(assignment)
    assert state["kind"] == "reopened" and (draft.draft_dir(assignment) / "Rounds" / "round-1.json").is_file()
    assert _top(assignment) == top                                                      # grading still reads the approved rubric
    rounds.accept(assignment, 1, [0], "נועה")
    assert _errors(assignment)[-1]["desc"] == "שורה חדשה 0"                           # the draft changed...
    assert _top(assignment) == top                                                      # ...and the top of פדגוגי did not, until approve
    assert not any(e["desc"] == "שורה חדשה 0" for q in json.loads((draft.notes_dir(assignment) / paths.RUBRIC_JSON).read_text(encoding="utf-8"))["questions"]
                   for s in q["sections"] for e in s["errors"])


def test_a_round_without_a_rubric_or_on_a_stopped_build_is_refused_and_keeps_the_remark_open(assignment, fake_roles):
    r = remarks.add(assignment, "דנה", "הערה", q="קבוצות 11")
    with pytest.raises(ValueError, match="אין מכוון"):
        rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    draft.write_state(assignment, kind="built", step="building", y=5, by="מתן")
    with pytest.raises(ValueError, match="לא הסתיימה"):
        rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    with pytest.raises(ValueError, match="אין הערות פתוחות"):
        rounds.run_round(assignment, ["no-such-1"], JOB(), by="נועה", role=fake_roles)
    assert fake_roles.calls == [] and [x["id"] for x in remarks.open_remarks(assignment)] == [r["id"]]


def test_a_failed_role_leaves_the_remarks_open_and_the_lock_released(assignment, built_draft, fake_roles):
    from grading.claude_jobs import RoleFailed
    fake_roles.fail["round"] = RoleFailed("המכסה נגמרה", limit=True)
    r = remarks.add(assignment, "דנה", "הערה", q="קבוצות 11", letter="א")
    with pytest.raises(RoleFailed):
        rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    assert [x["id"] for x in remarks.open_remarks(assignment)] == [r["id"]] and rounds.read_all(assignment) == []
    assert not (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).exists()


def test_the_role_runs_in_the_jobs_own_thread_and_only_the_job_writes(assignment, built_draft, fake_roles):
    import threading
    threads = {}
    fake_roles.hook = lambda call: threads.setdefault("role", threading.get_ident())
    r = remarks.add(assignment, "דנה", "הערה", q="קבוצות 11", letter="א")
    rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    assert threads["role"] == threading.get_ident()                                     # the call returns text; the caller writes


def test_a_name_from_the_voices_or_a_patch_never_reaches_the_round_file(assignment, built_draft, fake_roles):
    _write_key(assignment, {"0002": "Dana Levi", "0003": "Noa Bar"})
    leak = f"Dana Levi (ת\"ז {ID_NUMBER}, {EMAIL})"
    fake_roles.round = {"voices": f"מתרגל: {leak} כתבה כך. LEVI DANA שוב", "questions": [f"לשאול את {EMAIL}", "מה עם Noa  Bar?"],
                        "patches": [{"q": "קבוצות 11", "letter": "א", "action": "note", "note": f"כמו אצל {leak}"},
                                    {"q": "קבוצות 11", "letter": "א", "action": "add", "desc": f"שורה של {EMAIL}", "type": "סימון",
                                     "regular": "2", "strict": "3"}]}
    typed = remarks.add(assignment, "דנה", f"בעבודה של Dana Levi ו-{EMAIL} ההורדה גבוהה", number="0002", q="קבוצות 11", letter="א")
    sent = _seen(fake_roles)
    other = remarks.add(assignment, "דנה", "ועוד על Noa Bar", number="0003", q="קבוצות 11", letter="א")
    rounds.run_round(assignment, [typed["id"], other["id"]], JOB(), by="נועה", role=fake_roles)
    files = [p for p in [*draft.draft_dir(assignment).rglob("*.json"), *remarks.folder(assignment).rglob("*.json")] if p.is_file()]
    assert any(p.name == "round-1.json" for p in files)
    for p in files:
        text = p.read_text(encoding="utf-8")
        for secret in ("Dana", "Levi", "Noa", "Bar", ID_NUMBER, EMAIL):
            assert secret not in text, f"{secret} in {p.name}"
    for secret in ("Dana", "Levi", "Noa Bar", ID_NUMBER, EMAIL):
        assert secret not in sent["remarks.md"], secret                                # and not in what the role was given either
    assert "ההורדה גבוהה" in sent["remarks.md"]


# ---------- Ruling F3-discard-remarks: discarding a draft brings back what its rounds handled; approving does not ----------
def test_discarding_a_draft_reopens_every_remark_its_rounds_handled(assignment, built_draft, fake_roles):
    first = remarks.add(assignment, "דנה", "חסרה שורה", q="קבוצות 11", letter="א")
    second = remarks.add(assignment, "יוסי", "ועוד אחת", q="קבוצות 12", letter="א")
    left = remarks.add(assignment, "דנה", "הערה שלא נכנסה לסבב")
    rounds.run_round(assignment, [first["id"]], JOB(), by="נועה", role=fake_roles)
    rounds.run_round(assignment, [second["id"]], JOB(), by="נועה", role=fake_roles)
    assert [x["id"] for x in remarks.open_remarks(assignment)] == [left["id"]]
    noa = remarks.folder(assignment) / "נועה.json"
    before = hashlib.sha256(noa.read_bytes()).hexdigest()
    assert rounds.discard(assignment, "דנה") == {"reopened": 2}
    assert not draft.draft_dir(assignment).exists()
    assert sorted(x["id"] for x in remarks.open_remarks(assignment)) == sorted([first["id"], second["id"], left["id"]])
    assert hashlib.sha256(noa.read_bytes()).hexdigest() == before                       # the handler's file is not touched
    assert rounds.discard(assignment, "דנה") == {"reopened": 0}                         # nothing left: still fine


def test_discarding_a_draft_with_no_rounds_reopens_nothing(assignment, built_draft):
    r = remarks.add(assignment, "דנה", "הערה")
    remarks.mark_handled(assignment, "נועה", [r["id"]], 1)                              # handled by a round of an EARLIER draft
    assert rounds.discard(assignment, "דנה") == {"reopened": 0}
    assert remarks.open_remarks(assignment) == [] and not draft.draft_dir(assignment).exists()


def test_a_round_file_that_cannot_be_read_stops_the_discard(assignment, built_draft, fake_roles):
    r = remarks.add(assignment, "דנה", "הערה", q="קבוצות 11", letter="א")
    rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    (draft.draft_dir(assignment) / "Rounds" / "round-1.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="round-1.json"):
        rounds.discard(assignment, "דנה")
    assert draft.draft_dir(assignment).is_dir() and remarks.open_remarks(assignment) == []


def test_approving_a_draft_keeps_its_rounds_remarks_handled(assignment, built_draft, fake_roles):
    from rubric import edit
    r = remarks.add(assignment, "דנה", "חסרה שורה", q="קבוצות 11", letter="א")
    rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    assert edit.approve(assignment, "מתן")["delivered"]
    assert not draft.draft_dir(assignment).exists() and remarks.open_remarks(assignment) == []


def test_two_accepts_of_one_patch_apply_it_once(assignment, built_draft, fake_roles, monkeypatch):
    # the second tab read the round before the first accept wrote it: the check that counts is the one inside the write
    fake_roles.round = {"voices": "v", "questions": [], "patches": [
        {"q": "קבוצות 11", "letter": "א", "action": "note", "note": "בודקים גם את הסימון"}]}
    r = remarks.add(assignment, "דנה", "הערה", q="קבוצות 11", letter="א")
    rounds.run_round(assignment, [r["id"]], JOB(), by="נועה", role=fake_roles)
    path = draft.draft_dir(assignment) / "Rounds" / "round-1.json"
    seen_by_the_second_tab = rounds._read_round(path)
    rounds.accept(assignment, 1, [0], "נועה")
    real, reads = rounds._read_round, []

    def first_read_is_the_older_one(p):
        reads.append(p)
        return json.loads(json.dumps(seen_by_the_second_tab)) if len(reads) == 1 else real(p)
    monkeypatch.setattr(rounds, "_read_round", first_read_is_the_older_one)
    with pytest.raises(ValueError, match="הבחירה"):
        rounds.accept(assignment, 1, [0], "נועה")
    note = draft.read_rubric(assignment)["questions"][0]["sections"][0].get("note", "")
    assert note.count("בודקים גם את הסימון") == 1, note
    log = (draft.draft_dir(assignment) / paths.RUBRIC_LOG).read_text(encoding="utf-8")
    assert log.count("- הערות סבב 1") == 1
