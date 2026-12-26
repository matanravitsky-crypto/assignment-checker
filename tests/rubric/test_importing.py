"""rubric/importing.py: a rubric that already exists (PDF, image, Word, Markdown or text) is transcribed by one headless Claude
run, linted by Python, matched against the assignment's points and delivered with its original file (item 18).
Every name, ID number and email here is made up."""
from __future__ import annotations

import csv
import io
import json
import re
import threading
import zipfile
from pathlib import Path

import pymupdf
import pytest

from grading import grade
from moodle import paths
from rubric import build, deliver, dilemmas, draft, edit, import_points, importing, samples, schemas, skill
from grading.claude_jobs import Job
from tests.rubric.conftest import LABELS

SECRET_NAME, SECRET_ID, SECRET_EMAIL = "Dana Levi", "123456782", "dana.levi@example.com"
TABLE = "# מחוון מיובא\n\n| שאלה | נק' |\n|---|---|\n| קבוצות 11 | 50 |\n| קבוצות 12 | 50 |\n"


def pdf_bytes(pages: int = 3) -> bytes:
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 72), f"rubric page {i}")
    data = doc.tobytes()
    doc.close()
    return data


def docx_bytes(lines: list[str]) -> bytes:
    body = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in lines)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="x"><w:body>{body}</w:body></w:document>')
    return out.getvalue()


def write_key(a: Path) -> None:
    with (a / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["number", "anon_file", "participant_id", "original_folder", "original_file"])
        w.writeheader()
        w.writerow({"number": "0001", "anon_file": "0001.pdf", "participant_id": "7001",
                    "original_folder": f"{SECRET_NAME}_7001_assignsubmission_file", "original_file": "hw.pdf"})


def imported(a, fake_roles, name="rubric.pdf", data=None, **answer):
    """save_source + run_import with the fake roles, as the route's job does. Returns the run's result."""
    if answer:
        fake_roles.imported = {"markdown": TABLE, "points": [{"label": "קבוצות 11", "points": 50}, {"label": "קבוצות 12", "points": 50}],
                               "unsure": [], "total": 100, **answer}
    source = importing.save_source(a, name, pdf_bytes() if data is None else data, "מתן")
    return importing.run_import(a, source, Job("import", "k"), by="מתן", role=fake_roles)


def test_only_known_files_of_a_sane_size(assignment):
    with pytest.raises(ValueError, match="exe"):
        importing.save_source(assignment, "rubric.exe", b"MZ", "מתן")
    with pytest.raises(ValueError):
        importing.save_source(assignment, "rubric.pdf", b"x" * (importing.MAX_BYTES + 1), "מתן")
    with pytest.raises(ValueError):
        importing.save_source(assignment, "rubric.pdf", b"", "מתן")
    assert draft.read_state(assignment) is None and not draft.draft_dir(assignment).exists()      # nothing was written
    assert importing.ACCEPT == {".pdf", ".png", ".jpg", ".jpeg", ".docx", ".md", ".txt"} and importing.MAX_BYTES == 30_000_000
    for ok in sorted(importing.ACCEPT):
        got = importing.save_source(assignment, "My rubric" + ok.upper(), b"x", "מתן", restart=True)
        assert got.parent == draft.draft_dir(assignment) / "Source" and got.read_bytes() == b"x"
    # a name never leaves the Source folder
    for evil in ("../../evil.md", "..\\..\\evil.md", "a/b/c.md", "C:\\x\\y.md"):
        got = importing.save_source(assignment, evil, b"x", "מתן", restart=True)
        assert got.parent == draft.draft_dir(assignment) / "Source" and ".." not in got.name and "/" not in got.name and "\\" not in got.name
    for bad in ("..", ".md", "", "   .pdf", None, 5):
        with pytest.raises(ValueError):
            importing.save_source(assignment, bad, b"x", "מתן", restart=True)


def test_a_draft_is_set_aside_only_on_restart(assignment, built_draft, tree_hash):
    before = tree_hash(draft.notes_dir(assignment))
    with pytest.raises(ValueError, match="טיוטה"):
        importing.save_source(assignment, "rubric.md", b"# x", "מתן")
    assert tree_hash(draft.notes_dir(assignment)) == before and draft.read_state(assignment)["kind"] == "built"
    got = importing.save_source(assignment, "rubric.md", b"# x", "נועה", restart=True)
    state = draft.read_state(assignment)
    assert state["kind"] == "imported" and state["step"] == "importing" and state["by"] == "נועה" and state["source"] == "rubric.md"
    assert got.read_bytes() == b"# x" and not (draft.draft_dir(assignment) / "rubric.json").exists()
    [kept] = list((draft.notes_dir(assignment) / "Earlier drafts").iterdir())
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d-\d\d", kept.name)
    assert (kept / "rubric.json").is_file() and (kept / "Rubric.md").is_file() and (kept / "State.json").is_file()


def test_set_aside_moves_the_draft_and_keeps_two_in_one_minute(assignment, built_draft):
    first = draft.set_aside(assignment)
    assert first.parent == draft.notes_dir(assignment) / "Earlier drafts" and (first / "rubric.json").is_file()
    assert not draft.draft_dir(assignment).exists()
    draft.write_state(assignment, kind="built", step="approve")                       # another draft, in the same minute
    second = draft.set_aside(assignment)
    assert second != first and first.is_dir() and second.is_dir()


def test_a_pdf_rubric_is_transcribed_from_its_pages(assignment, fake_roles):
    write_key(assignment)
    original = pdf_bytes(3)
    seen = {}

    def hook(call):
        seen["lock"] = (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).is_file()           # the job holds the assignment while Claude reads
        seen["thread"] = threading.get_ident()
        seen["pages"] = sorted(p.name for p in call.inputs[0].rglob("*.jpg")) if call.inputs and call.inputs[0].is_dir() else None
    fake_roles.hook = hook
    leak = f"{TABLE}\n> כתבה Dana Levi, ת\"ז {SECRET_ID}, {SECRET_EMAIL}\n"
    result = imported(assignment, fake_roles, data=original, markdown=leak)
    [call] = fake_roles.calls
    assert call.role == "import" and call.tools == "Read" and call.model == build.SONNET
    assert call.input_names == ["pages"] and seen["pages"] == ["page-01.jpg", "page-02.jpg", "page-03.jpg"]
    assert seen["lock"] is True and seen["thread"] == threading.get_ident()
    assert not (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).exists()
    brief = (skill.FACTORY / "references" / "brief-rubric-from-pdf.md").read_text(encoding="utf-8")
    assert call.prompt.startswith(brief.rstrip()) and "Return" in call.prompt.split(brief.rstrip())[1] and "markdown" in call.prompt.split(brief.rstrip())[1]
    d = draft.draft_dir(assignment)
    md = (d / "Rubric.md").read_text(encoding="utf-8")
    from rubric import privacy
    assert md == privacy.scrub(leak, [SECRET_NAME, "Levi Dana"]).strip() + "\n" and "קבוצות 11" in md
    assert (d / "Rubric.pdf").read_bytes() == original and (d / "Source" / "rubric.pdf").read_bytes() == original
    state = draft.read_state(assignment)
    assert state["kind"] == "imported" and state["step"] == "dilemmas" and state["rendered_from"] == "imported" and state["by"] == "מתן"
    assert result["unmatched"] == [] and edit.rendered(assignment)
    for p in [*d.rglob("*"), draft.notes_dir(assignment) / paths.DILEMMAS]:
        if p.is_file() and p.suffix in (".md", ".json"):
            text = p.read_text(encoding="utf-8-sig")
            for secret in ("Dana", "Levi", SECRET_ID, SECRET_EMAIL):
                assert secret not in text, f"{secret} in {p}"


def test_the_other_sources_are_given_to_the_role_in_their_own_way(assignment, fake_roles):
    seen = []

    def hook(call):                                                                  # the inputs live in a temp folder that goes after the run
        seen.append({p.name: (p.read_text(encoding="utf-8") if p.is_file() else sorted(q.name for q in p.iterdir())) for p in call.inputs})
    fake_roles.hook = hook
    imported(assignment, fake_roles, name="rubric.docx", data=docx_bytes(["| שאלה | נק' |", "| קבוצות 11 | 50 |"]))
    assert list(seen[-1]) == ["source.txt"] and "קבוצות 11" in seen[-1]["source.txt"]
    assert not (draft.draft_dir(assignment) / "Rubric.pdf").exists()                  # only a PDF is also the people's file
    draft.discard(assignment)
    imported(assignment, fake_roles, name="rubric.md", data="# מחוון\n| קבוצות 11 | 50 |\n".encode("utf-8"))
    assert list(seen[-1]) == ["source.txt"] and "מחוון" in seen[-1]["source.txt"]
    draft.discard(assignment)
    doc = pymupdf.open()
    page = doc.new_page(width=300, height=400)
    page.insert_text((20, 40), "x")
    imported(assignment, fake_roles, name="rubric.png", data=page.get_pixmap().tobytes("png"))
    assert seen[-1] == {"pages": ["page-01.jpg"]}


def test_a_source_that_cannot_be_read_is_an_error_and_the_draft_waits(assignment, fake_roles):
    with pytest.raises(ValueError):
        imported(assignment, fake_roles, name="rubric.docx", data=b"not a zip")
    with pytest.raises(ValueError):
        source = importing.save_source(assignment, "rubric.pdf", b"%PDF-broken", "מתן", restart=True)
        importing.run_import(assignment, source, Job("import", "k"), by="מתן", role=fake_roles)
    assert draft.read_state(assignment)["step"] == "importing" and fake_roles.calls == []
    assert not (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).exists()


def test_an_empty_transcription_is_an_error(assignment, fake_roles):
    with pytest.raises(ValueError):
        imported(assignment, fake_roles, markdown="  ", points=[])
    assert draft.read_state(assignment)["step"] == "importing" and not (draft.draft_dir(assignment) / "Rubric.md").exists()


def test_the_lints_open_questions_and_unsure_items_become_dilemmas(assignment, fake_roles):
    text = (TABLE + "\n## קבוצות 11\n\n| 11.1 | מחסיר איבר | −5 |\n| 11.2 | כמו 11.9 | −3 |\n")
    imported(assignment, fake_roles, markdown=text, unsure=["[?] הניקוד של 11.2: 3 או 8"])
    items = dilemmas.read(assignment)
    lint = [i for i in items if i["source"] == "lint"]
    mine = [i for i in items if i["source"] == "import"]
    assert any("11.9" in i["text"] for i in lint)                                       # a contradiction (a row that is not there)
    # sections_without_rows: the lint compares what it is given with the row ids ("11" for 11.1), so only the section with no rows is
    # flagged (not "קבוצות 11", which has 11.1 and 11.2), and its question is the assignment's own label
    assert {i["q"] for i in lint if "אין" in i["text"] and i["q"]} == {"קבוצות 12"}
    assert [i["text"] for i in mine] == ["[?] הניקוד של 11.2: 3 או 8"]
    assert all(i["decision"] is None for i in items)
    assert dilemmas.counts(items)["open"] == len(items) >= 3


def test_an_open_question_of_the_lint_is_a_dilemma():
    report = {"questions": [{"id": "a", "state": "open", "what": "סימון = במקום →: הורדה או הערה?"},
                            {"id": "b", "state": "team", "what": "הוכרע"}, {"id": "c", "state": "rubric", "what": "המחוון מכריע"}],
              "contradictions": [{"kind": "missing_ref", "line": 7, "what": "15.25 מוזכר ואין שורה כזו"}],
              "sections_without_rows": ["9א"]}
    got = importing.lint_dilemmas(report)
    assert [(i["source"], i["q"]) for i in got] == [("lint", ""), ("lint", ""), ("lint", "9א")]
    assert "סימון = במקום" in got[0]["text"] and "15.25" in got[1]["text"] and "9א" in got[2]["text"]


def test_the_lint_runs_on_a_folder_whose_details_hold_the_matched_points(assignment, fake_roles, monkeypatch):
    seen = {}

    class Spy:
        @staticmethod
        def lint(folder):
            seen["details"] = json.loads((folder / "Assignment details.json").read_text(encoding="utf-8"))
            seen["rubric"] = (folder / "פדגוגי" / "Rubric.md").read_text(encoding="utf-8")
            return {"questions": [], "contradictions": [], "sections_without_rows": []}
    monkeypatch.setattr(importing.skill, "load", lambda name: Spy if name == "rubric_lint" else pytest.fail(name))
    imported(assignment, fake_roles, markdown="| שאלה | נק' |\n|---|---|\n| קבוצות 11 | 50 |\n| שאלה 9 | 5 |\n",
             points=[{"label": "קבוצות 11", "points": 50}, {"label": "שאלה 9", "points": 5}])
    assert seen["details"]["rubric"]["questions"] == [{"label": "11", "points": 50}]          # the matched point only (P21), as the row ids' prefix
    assert seen["details"]["id"] == "99000001" and "קבוצות 11" in seen["rubric"]
    assert not any(p.name == "Assignment details.json" for p in draft.draft_dir(assignment).rglob("*"))


def test_match_points_uses_the_deliver_rules():
    labels = ["וקטורים 8א", "וקטורים 8ב", "קבוצות 11", "מרוכבים 11"]
    got, unmatched = importing.match_points([{"label": "8א", "points": 7}, {"label": "וקטורים 8ב", "points": 8}], labels)
    assert got == {"וקטורים 8א": 7, "וקטורים 8ב": 8} and unmatched == []
    got, unmatched = importing.match_points([{"label": "11", "points": 1}, {"label": "קבוצות 11", "points": 6}], labels)
    assert unmatched == ["11"] and got == {"קבוצות 11": 6}                          # "11" is the tail of two labels: ambiguity refused
    got, unmatched = importing.match_points([{"label": "א", "points": 1}, {"label": "שאלה 9", "points": 5}, {"label": "", "points": 2}], labels)
    assert got == {} and unmatched == ["א", "שאלה 9", ""]
    got, unmatched = importing.match_points([{"label": "8", "points": 15}], ["וקטורים 18", "וקטורים 8"])
    assert got == {"וקטורים 8": 15} and unmatched == []                              # whitespace-bounded: "8" is not the tail of "18"
    got, unmatched = importing.match_points([{"label": "8א", "points": 7}, {"label": "וקטורים 8א", "points": 7}], labels)
    assert got == {"וקטורים 8א": 7} and unmatched == ["וקטורים 8א"]                  # one assignment label, one import label
    assert importing.match_points([], labels) == ({}, [])


def test_an_unmatched_label_blocks_approve(assignment, fake_roles, tree_hash):
    imported(assignment, fake_roles, markdown=TABLE.replace("קבוצות 12", "שאלה 9"),
             points=[{"label": "קבוצות 11", "points": 50}, {"label": "שאלה 9", "points": 50}])
    assert draft.read_state(assignment)["unmatched"] == ["שאלה 9"]
    review = importing.review(assignment)
    assert review["unmatched"] == ["שאלה 9"] and "שאלה 9" in "\n".join(review["problems"])
    before = tree_hash(draft.pedagogy_dir(assignment))
    with pytest.raises(deliver.NotDelivered) as e:
        edit.approve(assignment, "מתן")
    assert "שאלה 9" in str(e.value) and "#details" in str(e.value)
    assert tree_hash(draft.pedagogy_dir(assignment)) == before and draft.read_state(assignment) is not None
    with pytest.raises(deliver.NotDelivered):
        edit.precheck(assignment)                                                  # and the screen's check says it before the job starts


def test_the_review_lists_an_unmatched_label_at_once_and_after_each_save(assignment, fake_roles):
    imported(assignment, fake_roles, markdown=TABLE.replace("קבוצות 12", "שאלה 9"),
             points=[{"label": "קבוצות 11", "points": 50}, {"label": "שאלה 9", "points": 50}])
    assert importing.review(assignment)["points"] == [{"label": "קבוצות 11", "points": 50, "match": "קבוצות 11"},
                                                      {"label": "שאלה 9", "points": 50, "match": None}]
    fixed = TABLE.replace("| קבוצות 12 | 50 |", "| שאלה 9 | 50 |")
    got = importing.save_text(assignment, fixed, "נועה")
    assert got["unmatched"] == ["שאלה 9"] and got["problems"]                      # a save that leaves it says so, and is saved
    got = importing.save_text(assignment, TABLE, "נועה")
    assert got["unmatched"] == [] and got["problems"] == [] and draft.read_state(assignment)["unmatched"] == []
    assert edit.precheck(assignment) is not None


def test_a_different_value_is_a_points_change_and_the_details_follow_the_yes(assignment, fake_roles):
    from moodle import grades
    grades.write_file(assignment / "Grades.csv", {f"{n:04d}": {"grade": "80", "feedback": "x"} for n in (1, 2, 3)})
    imported(assignment, fake_roles, markdown=TABLE.replace("| 50 |\n| קבוצות 12 | 50 |", "| 45 |\n| קבוצות 12 | 55 |"),
             points=[{"label": "קבוצות 11", "points": 45}, {"label": "קבוצות 12", "points": 55}])
    assert importing.review(assignment)["problems"] == []                            # not a refusal: the yes path of Task 6
    with pytest.raises(deliver.PointsChange) as e:
        edit.approve(assignment, "מתן")
    assert e.value.count == 3 and e.value.now == {l: 50 for l in LABELS} and e.value.new == {"קבוצות 11": 45, "קבוצות 12": 55}
    edit.approve(assignment, "מתן", confirm_points=3)
    assert edit.question_points(assignment) == {"קבוצות 11": 45, "קבוצות 12": 55}


def test_an_imported_rubric_is_delivered_with_its_original(assignment, fake_roles):
    original = pdf_bytes(2)
    imported(assignment, fake_roles, name="Lecturer rubric.pdf", data=original)
    ped = draft.pedagogy_dir(assignment)
    assert not (ped / "Rubric.md").exists()
    done = edit.approve(assignment, "מתן")
    assert "Rubric.md" in done["delivered"] and "Rubric.pdf" in done["delivered"] and "Working notes/Imported/Lecturer rubric.pdf" in done["delivered"]
    assert (ped / "Rubric.md").read_text(encoding="utf-8").startswith("# מחוון מיובא")
    assert (ped / "Rubric.pdf").read_bytes() == original
    assert (draft.notes_dir(assignment) / "Imported" / "Lecturer rubric.pdf").read_bytes() == original
    assert grade.load_context(assignment, send_solution=False).questions[0].points == 50
    assert not draft.draft_dir(assignment).exists() and draft.approved_after_delivery(assignment) is True
    log = (draft.notes_dir(assignment) / paths.RUBRIC_LOG).read_text(encoding="utf-8")
    assert "יובא" in log and log.index("- נמסר") < log.index("- מאושר")


def test_the_original_file_keeps_to_the_imported_folder_on_delivery(assignment, fake_roles, tmp_path):
    imported(assignment, fake_roles, name="rubric.md", data=TABLE.encode("utf-8"))
    files = deliver.from_draft(draft.draft_dir(assignment))
    assert files["Imported/rubric.md"] == draft.draft_dir(assignment) / "Source" / "rubric.md"
    with pytest.raises(deliver.NotDelivered):
        deliver.deliver(assignment, {**files, "Imported/../x.md": files["Imported/rubric.md"]}, by="מתן")
    with pytest.raises(deliver.NotDelivered):
        deliver.deliver(assignment, {**files, "Imported/a/b.md": files["Imported/rubric.md"]}, by="מתן")


def test_saving_the_text_rewrites_the_points_and_removes_names(assignment, fake_roles):
    write_key(assignment)
    imported(assignment, fake_roles)
    got = importing.save_text(assignment, TABLE.replace("| 50 |\n| קבוצות 12 | 50 |", "| 40 |\n| קבוצות 12 | 60 |")
                              + f"\nכתבה {SECRET_NAME} {SECRET_EMAIL}\n", "נועה")
    d = draft.draft_dir(assignment)
    text = (d / "Rubric.md").read_text(encoding="utf-8")
    assert SECRET_NAME not in text and SECRET_EMAIL not in text and "| קבוצות 11 | 40 |" in text
    assert got["points"] == [{"label": "קבוצות 11", "points": 40, "match": "קבוצות 11"},
                             {"label": "קבוצות 12", "points": 60, "match": "קבוצות 12"}]
    assert got["markdown"] == text
    assert draft.read_state(assignment)["edited_by"] == "נועה"
    with pytest.raises(ValueError):
        importing.save_text(assignment, "   ", "נועה")                              # an empty rubric is not a rubric


def test_the_review_reads_the_saved_markdown_not_the_roles_points(assignment, fake_roles, tree_hash):
    # the role's structured points say 45/55, its own markdown table says 50/50: the file grading reads is the truth, and a disagreement blocks
    imported(assignment, fake_roles, markdown=TABLE, points=[{"label": "קבוצות 11", "points": 45}, {"label": "קבוצות 12", "points": 55}])
    review = importing.review(assignment)
    assert review["points"] == [{"label": "קבוצות 11", "points": 50, "match": "קבוצות 11"},
                                {"label": "קבוצות 12", "points": 50, "match": "קבוצות 12"}]
    assert review["unmatched"] == [] and len(review["problems"]) == 1 and "שונה מהטבלה" in review["problems"][0]
    before = tree_hash(draft.pedagogy_dir(assignment))
    with pytest.raises(deliver.NotDelivered, match="שונה מהטבלה"):
        edit.approve(assignment, "מתן")
    assert tree_hash(draft.pedagogy_dir(assignment)) == before
    assert importing.save_text(assignment, TABLE, "נועה")["problems"] == []          # a save reads the table again: they agree
    assert edit.precheck(assignment) is not None


def test_a_label_the_role_missed_in_its_points_is_found_in_the_table(assignment, fake_roles):
    imported(assignment, fake_roles, markdown=TABLE.replace("קבוצות 12", "שאלה 9"), points=[{"label": "קבוצות 11", "points": 50}])
    review = importing.review(assignment)
    assert review["unmatched"] == ["שאלה 9"] and draft.read_state(assignment)["unmatched"] == ["שאלה 9"]
    assert any("שאלה 9" in p for p in review["problems"])


def test_the_table_is_found_under_any_header_and_a_save_clears_stale_points(assignment, fake_roles):
    assert importing.table_rows("| Question | Points |\n|---|---|\n| קבוצות 11 | 50 |\n| **סה\"כ** | 100 |\n") == [{"label": "קבוצות 11", "points": 50}]
    assert importing.table_rows("| שאלה | ניקוד |\n|---|---|\n| 11 | 2.5 |\n\ntext\n\n| 12 | 7 |\n") == [{"label": "11", "points": 2.5}]   # the first table
    assert importing.table_rows("no table at all\n| a | b |\n") == []
    imported(assignment, fake_roles, markdown=TABLE.replace("קבוצות 12", "שאלה 9"),
             points=[{"label": "קבוצות 11", "points": 50}, {"label": "שאלה 9", "points": 50}])
    assert importing.review(assignment)["unmatched"] == ["שאלה 9"]
    fixed = "| Question | Points |\n|---|---|\n| קבוצות 11 | 50 |\n| קבוצות 12 | 50 |\n"        # a header with no "נק"
    got = importing.save_text(assignment, fixed, "נועה")
    assert got["unmatched"] == [] and got["problems"] == [] and draft.read_state(assignment)["unmatched"] == []
    assert importing._info(assignment)["points"] == [{"label": "קבוצות 11", "points": 50}, {"label": "קבוצות 12", "points": 50}]


def _details(a, **change):
    """the assignment's details with `change` applied; None removes a key"""
    info = a / paths.INFO
    d = json.loads(info.read_text(encoding="utf-8-sig"))
    for k, v in change.items():
        d.pop(k, None) if v is None else d.__setitem__(k, v)
    info.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def _rows(a):
    rubric = grade.read_details(a).get("rubric") or {}
    return [(q["label"], q["points"]) for q in rubric.get("questions") or []]


# a rubric as people write one: the table by question, the sections with their points in the body (the team's rubric of LA1)
BY_QUESTION = "# מחוון\n\n| שאלה | נק' |\n|---|---|\n| 11 | 60 |\n| 12 | 40 |\n| סה\"כ | 100 |\n\n#### 11א (25 נק')\n#### 11ב (35 נק')\n"
SECTIONS = [{"label": "11א", "points": 25}, {"label": "11ב", "points": 35}, {"label": "12", "points": 40}]


def test_a_rubric_fills_the_details_of_an_assignment_with_no_questions(assignment, fake_roles):
    _details(assignment, questions=None, rubric=None)
    imported(assignment, fake_roles, markdown=BY_QUESTION, points=SECTIONS)
    review = importing.review(assignment)
    rows = [("11א", 25), ("11ב", 35), ("12", 40)]
    assert review["problems"] == [] and review["warnings"] == [] and review["unmatched"] == [] and review["now"] == {}
    assert [(r["label"], r["points"]) for r in review["writes"]] == rows == [(r["label"], r["points"]) for r in review["points"]]
    assert _rows(assignment) == []                                                    # nothing in the details before a person approves
    assert [(q.label, q.points) for q in samples._context(assignment).questions] == rows    # the 5 sample works are graded by them already
    assert edit.precheck(assignment).points_new == dict(rows)
    edit.approve(assignment, "מתן")
    assert _rows(assignment) == rows and grade.read_details(assignment)["points_confirmed"]["by"] == "מתן"
    ctx = grade.load_context(assignment)
    assert ctx.no_rubric == "" and [(q.label, q.points) for q in ctx.questions] == rows


def test_a_rubric_gives_its_sections_and_points_to_the_questions_of_the_details(assignment, fake_roles):
    for rubric in (None, {"questions": [{"label": "קבוצות 11", "points": 60}, {"label": "קבוצות 12", "points": 40}]}):
        _details(assignment, questions=[{"sheet": "קבוצות", "numbers": [11, 12]}], rubric=rubric)
        source = importing.save_source(assignment, "rubric.pdf", pdf_bytes(), "מתן", restart=True)
        fake_roles.imported = {"markdown": BY_QUESTION, "points": SECTIONS, "unsure": [], "total": 100}
        importing.run_import(assignment, source, Job("import", "k"), by="מתן", role=fake_roles)
        review = importing.review(assignment)
        assert review["problems"] == [] and [(p["label"], p["points"], p["match"]) for p in review["points"]] == [
            ("11", 60, "קבוצות 11"), ("12", 40, "קבוצות 12")]
        edit.approve(assignment, "מתן")
        assert _rows(assignment) == [("קבוצות 11א", 25), ("קבוצות 11ב", 35), ("קבוצות 12", 40)]


def test_a_table_by_question_meets_details_written_by_section(assignment, fake_roles):
    # as assignments 1-6 of the team are written: "11א", "11ב", "12", with no sheet and no `questions`
    own = {"questions": [{"label": "11א", "points": 30}, {"label": "11ב", "points": 30}, {"label": "12", "points": 40}]}
    _details(assignment, questions=None, rubric=own)
    imported(assignment, fake_roles, markdown=BY_QUESTION, points=SECTIONS)
    review = importing.review(assignment)
    assert review["problems"] == [] and review["writes"] is None
    assert [(p["label"], p["points"], p["match"]) for p in review["points"]] == [("11א", 25, "11א"), ("11ב", 35, "11ב"), ("12", 40, "12")]
    edit.approve(assignment, "מתן", confirm_points=0)
    assert _rows(assignment) == [("11א", 25), ("11ב", 35), ("12", 40)]


def test_the_details_are_filled_only_when_nothing_was_graded_and_the_points_are_whole(assignment, fake_roles):
    from moodle import grades
    _details(assignment, questions=None, rubric=None)
    imported(assignment, fake_roles, markdown=BY_QUESTION.replace("| 12 | 40 |", "| 12 | 0 |"), points=[*SECTIONS[:2], {"label": "12", "points": 0}])
    assert importing.review(assignment)["writes"] is None and importing.review(assignment)["problems"]
    importing.save_text(assignment, BY_QUESTION, "נועה")
    assert importing.review(assignment)["writes"]
    grades.write_file(assignment / "Grades.csv", {"0001": {"grade": "80", "feedback": "x"}})
    assert importing.review(assignment)["writes"] is None                             # grades are written by the labels there were
    with pytest.raises(deliver.NotDelivered, match="#details"):
        edit.approve(assignment, "מתן")


def test_the_sections_stay_after_a_save_of_the_text_that_keeps_the_points(assignment, fake_roles):
    _details(assignment, questions=None, rubric=None)
    imported(assignment, fake_roles, markdown=BY_QUESTION, points=SECTIONS)
    got = importing.save_text(assignment, BY_QUESTION + "\nעוד שורה\n", "נועה")
    assert got["problems"] == [] and [r["label"] for r in got["writes"]] == ["11א", "11ב", "12"]
    got = importing.save_text(assignment, BY_QUESTION.replace("| 11 | 60 |", "| 11 | 50 |").replace("| 12 | 40 |", "| 12 | 50 |"), "נועה")
    assert got["problems"] == [] and [(r["label"], r["points"]) for r in got["writes"]] == [("11", 50), ("12", 50)]    # the table decides


def test_points_that_disagree_are_named_question_by_question():
    said = [{"label": "11א", "points": 25}, {"label": "11ב", "points": 35}, {"label": "12", "points": 40}]
    assert import_points.differ([{"label": "11", "points": 60}, {"label": "שאלה 12", "points": 40}], said) == []
    assert import_points.differ([{"label": "11", "points": 55}, {"label": "13", "points": 45}], said) == [
        "11: 60 בתמלול, 55 בטבלה", "13: אין בתמלול, 45 בטבלה", "12: 40 בתמלול, אין בטבלה"]
    assert import_points.differ([{"label": "11א", "points": 30}, {"label": "11ב", "points": 30}, {"label": "12", "points": 40}], said) == [
        "11: הסעיפים מחולקים אחרת בתמלול ובטבלה"]
    assert import_points.questions([{"label": "11", "points": 50}, {"label": "11א", "points": 25}, {"label": "11ב", "points": 35}])[1] == [
        "11: בשורה של השאלה 50 נק', וסכום הסעיפים שלה 60"]
    assert import_points.questions([{"label": "11", "points": 5}, {"label": "11", "points": 6}])[1] == ["11 מופיע פעמיים בטבלת הניקוד"]


def test_the_ways_people_write_a_section():
    for text in ("8א", "8 א", "8(א)", "8.א", "8א'", "8 סעיף א"):
        assert import_points.split(text) == ("8", "א"), text
    assert import_points.split("שאלה 8 סעיף א") == ("שאלה 8", "א") and import_points.split("דף וקטורים 8א") == ("דף וקטורים 8", "א")
    for text in ("8", "קבוצות 11", "א", "", "8.1"):
        assert import_points.split(text) == (text, "")
    got, unmatched = importing.match_points([{"label": "שאלה 8", "points": 15}, {"label": "שאלה 9 סעיף א", "points": 5}], ["וקטורים 8", "9א"])
    assert got == {"וקטורים 8": 15, "9א": 5} and unmatched == []


def test_a_row_grading_would_not_read_the_way_we_do_is_a_problem_when_only_the_table_has_the_points(assignment, fake_roles):
    # a label in backticks: our table reader strips them and matches, grading's `pedagogy_points` does not
    from moodle import grades
    text = "| שאלה | נק' |\n|---|---|\n| `קבוצות 11` | 45 |\n| קבוצות 12 | 55 |\n"
    points = [{"label": "קבוצות 11", "points": 45}, {"label": "קבוצות 12", "points": 55}]
    imported(assignment, fake_roles, markdown=text, points=points)
    assert importing.review(assignment)["problems"] == []                             # the approval writes the details, and grading reads them
    _details(assignment, rubric=None)
    grades.write_file(assignment / "Grades.csv", {"0001": {"grade": "80", "feedback": "x"}})     # graded: the details stay as they are
    problems = importing.review(assignment)["problems"]
    assert len(problems) == 1 and "תקרא כלום" in problems[0] and "קבוצות 11" in problems[0]
    with pytest.raises(deliver.NotDelivered, match="תקרא כלום"):
        edit.approve(assignment, "מתן")
    fixed = importing.save_text(assignment, text.replace("`", ""), "נועה")
    assert fixed["problems"] == [] and edit.precheck(assignment) is not None


def test_a_transcription_with_no_points_table_is_saved_and_approval_waits_for_confirmed_details(assignment, fake_roles):
    imported(assignment, fake_roles, markdown="# מחוון\n\nאין כאן טבלה\n", points=[])
    d = draft.draft_dir(assignment)
    assert (d / "Rubric.md").read_text(encoding="utf-8").startswith("# מחוון") and draft.read_state(assignment)["step"] == "dilemmas"
    review = importing.review(assignment)
    assert review["noTable"] is True and review["points"] == [] and review["unmatched"] == []
    assert any("אין טבלת ניקוד" in p and "#details" in p for p in review["problems"])   # details not confirmed: blocked, with the link
    with pytest.raises(deliver.NotDelivered, match="#details"):
        edit.precheck(assignment)
    details = json.loads((assignment / paths.INFO).read_text(encoding="utf-8-sig"))
    details["points_confirmed"] = {"by": "מתן", "at": "2026-12-24T10:00:00"}
    (assignment / paths.INFO).write_text(json.dumps(details, ensure_ascii=False), encoding="utf-8")
    review = importing.review(assignment)
    assert review["problems"] == [] and any("אין טבלת ניקוד" in w for w in review["warnings"])
    assert edit.precheck(assignment) is not None
    done = edit.approve(assignment, "מתן")
    assert "Rubric.md" in done["delivered"] and edit.question_points(assignment) == {l: 50 for l in LABELS}


def test_the_lint_gets_labels_it_can_match_to_row_ids(assignment, fake_roles, monkeypatch):
    seen = {}

    class Spy:
        @staticmethod
        def lint(folder):
            seen["labels"] = [q["label"] for q in json.loads((folder / "Assignment details.json").read_text(encoding="utf-8"))["rubric"]["questions"]]
            return {"questions": [], "contradictions": [], "sections_without_rows": ["12"]}
    monkeypatch.setattr(importing.skill, "load", lambda name: Spy)
    imported(assignment, fake_roles, markdown=TABLE, points=[{"label": "קבוצות 11", "points": 50}, {"label": "קבוצות 12", "points": 50}])
    assert seen["labels"] == ["11", "12"]
    assert [(i["source"], i["q"]) for i in dilemmas.read(assignment) if i["source"] == "lint"] == [("lint", "קבוצות 12")]


def _previous_rubric(a):
    """a rubric that was built and delivered before: its table in Working notes and its PDF and Rubric.md at the top of פדגוגי"""
    (draft.notes_dir(a)).mkdir(parents=True, exist_ok=True)
    (draft.notes_dir(a) / "rubric.json").write_text(json.dumps({"title": "old", "questions": []}), encoding="utf-8")
    ped = draft.pedagogy_dir(a)
    ped.mkdir(parents=True, exist_ok=True)
    (ped / "Rubric.pdf").write_bytes(b"%PDF-old-people-pdf")
    (ped / "Rubric.md").write_text("old", encoding="utf-8")


def test_an_imported_delivery_archives_the_previous_table_and_pdf_and_leaves_no_stale_ones(assignment, fake_roles):
    _previous_rubric(assignment)
    imported(assignment, fake_roles, name="rubric.md", data=TABLE.encode("utf-8"))
    done = edit.approve(assignment, "מתן")
    notes, ped = draft.notes_dir(assignment), draft.pedagogy_dir(assignment)
    assert (notes / "rubric v1.json").is_file() and (notes / "Rubric v1.pdf").read_bytes() == b"%PDF-old-people-pdf"
    assert not (notes / "rubric.json").exists() and not (ped / "Rubric.pdf").exists()          # no stale table or PDF beside the new Rubric.md
    assert (ped / "Rubric.md").read_text(encoding="utf-8").startswith("# מחוון מיובא")
    assert "Rubric.pdf" not in done["delivered"] and "Rubric.md" in done["delivered"]
    assert importing.delivered_import(assignment) is True


def test_an_imported_pdf_delivery_replaces_the_pdf_and_still_archives_the_table(assignment, fake_roles):
    _previous_rubric(assignment)
    original = pdf_bytes(2)
    imported(assignment, fake_roles, name="r.pdf", data=original)
    edit.approve(assignment, "מתן")
    ped, notes = draft.pedagogy_dir(assignment), draft.notes_dir(assignment)
    assert (ped / "Rubric.pdf").read_bytes() == original and not (notes / "rubric.json").exists()
    assert (notes / "rubric v1.json").is_file() and not (notes / "Rubric v1.pdf").exists()    # the PDF was replaced, the archive of it is the usual one


def test_a_built_delivery_is_not_an_imported_one(assignment, rubric_json, built_draft):
    assert importing.delivered_import(assignment) is False
    edit.approve(assignment, "מתן")
    assert importing.delivered_import(assignment) is False


def test_an_imported_rubric_cannot_be_reopened_or_run_in_a_round(assignment, fake_roles):
    from rubric import remarks, rounds
    imported(assignment, fake_roles, name="rubric.md", data=TABLE.encode("utf-8"))
    edit.approve(assignment, "מתן")
    assert draft.read_state(assignment) is None and importing.delivered_import(assignment) is True
    note = remarks.add(assignment, "מתן", "להוריד נקודה")
    with pytest.raises(ValueError, match="בייבוא מחדש"):
        rounds.run_round(assignment, [note["id"]], Job("round", "k"), by="מתן", role=fake_roles)
    assert draft.read_state(assignment) is None                                   # nothing opened


def test_the_text_of_an_unfinished_import_or_a_built_draft_is_not_saved(assignment, fake_roles, built_draft):
    with pytest.raises(ValueError):
        importing.save_text(assignment, TABLE, "נועה")                              # a built draft is edited in the table editor
    draft.discard(assignment)
    importing.save_source(assignment, "rubric.md", b"# x", "מתן")
    with pytest.raises(ValueError):
        importing.save_text(assignment, TABLE, "נועה")                              # the import has not finished


def test_run_import_refuses_a_draft_that_is_not_waiting_for_it(assignment, fake_roles, built_draft):
    with pytest.raises(ValueError):
        importing.run_import(assignment, built_draft / "Rubric.md", Job("import", "k"), by="מתן", role=fake_roles)
    assert fake_roles.calls == []


def test_the_schema_is_the_briefs():
    s = schemas.IMPORT
    assert set(s["properties"]) == {"markdown", "points", "unsure", "total"} and s["additionalProperties"] is False
    assert set(s["properties"]["points"]["items"]["properties"]) == {"label", "points"}


def test_the_prompt_is_the_factorys_brief_and_fails_loudly_when_it_changes(assignment, fake_roles, monkeypatch, tmp_path):
    brief = skill.FACTORY / "references" / "brief-rubric-from-pdf.md"
    assert "[?]" in brief.read_text(encoding="utf-8")
    monkeypatch.setattr(skill, "FACTORY", tmp_path)
    with pytest.raises(skill.SkillChanged):
        importing.prompt()
    (tmp_path / "references").mkdir()
    (tmp_path / "references" / "brief-rubric-from-pdf.md").write_text("# something else\n", encoding="utf-8")
    with pytest.raises(skill.SkillChanged):
        importing.prompt()


def test_an_imported_draft_records_its_files_and_a_text_save_moves_the_hash_along(assignment, fake_roles):
    # Ruling F2-render-hash: the transcription and the uploaded PDF are what the draft delivers; an older copy is still syncing
    import hashlib
    imported(assignment, fake_roles, data=pdf_bytes(2))
    d = draft.draft_dir(assignment)
    sha = lambda name: hashlib.sha256((d / name).read_bytes()).hexdigest()
    state = draft.read_state(assignment)
    assert state["rendered_md"] == sha("Rubric.md") and state["rendered_pdf"] == sha("Rubric.pdf")
    importing.save_text(assignment, TABLE + "\nהערה שנוספה\n", "נועה")
    assert draft.read_state(assignment)["rendered_md"] == sha("Rubric.md") and edit.rendered(assignment) is True
    (d / "Rubric.md").write_text(TABLE, encoding="utf-8")                          # the text before the save, from another computer
    assert edit.rendered(assignment) is False and edit.syncing(assignment) is True
