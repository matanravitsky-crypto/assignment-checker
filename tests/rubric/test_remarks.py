"""rubric/remarks.py: remarks on the rubric, one file per writer, and what a remark about a work may carry (Ruling R6, C5).
Every name, ID number and email here is made up."""
import csv
import hashlib
import json

import pytest

from moodle import claims, paths
from rubric import draft, remarks

ID_NUMBER = "123456782"
EMAIL = "dana.levi@example.com"


def _write_key(a, rows: dict) -> None:
    """The key table with made-up names (grade.student_names reads them from `original_folder`)."""
    with (a / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["number", "anon_file", "participant_id", "original_folder", "original_file"])
        w.writeheader()
        for i, (n, name) in enumerate(rows.items()):
            w.writerow({"number": n, "anon_file": f"{n}.pdf", "participant_id": 7000 + i,
                        "original_folder": f"{name}_{7000 + i}_assignsubmission_file", "original_file": "hw.pdf"})


def _bytes(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_remarks_are_one_file_per_writer_and_handled_ones_drop(assignment):
    first = remarks.add(assignment, "דנה", "ההורדה על סימון גבוהה מדי", q="קבוצות 11", letter="א", source="sample")
    second = remarks.add(assignment, "דנה", "חסרה דרך פתרון באיחוד", q="קבוצות 12")
    other = remarks.add(assignment, "נועה", "הערה מהבדיקה", number="0003", source="review")
    folder = remarks.folder(assignment)
    assert folder == draft.notes_dir(assignment) / "Rubric remarks"
    assert sorted(p.name for p in folder.glob("*.json")) == [f"{claims.file_name('דנה')}.json", f"{claims.file_name('נועה')}.json"]
    mine = json.loads((folder / f"{claims.file_name('דנה')}.json").read_text(encoding="utf-8"))
    assert [r["id"] for r in mine["remarks"]] == [first["id"], second["id"]] and mine["handled"] == {}
    assert first["source"] == "sample" and first["q"] == "קבוצות 11" and first["letter"] == "א" and first["by"] == "דנה"
    assert other["number"] == "0003" and other["source"] == "review"
    assert len({first["id"], second["id"], other["id"]}) == 3                    # ids never repeat across writers
    # every reader merges all the files, by time
    assert [r["id"] for r in remarks.open_remarks(assignment)] == [first["id"], second["id"], other["id"]]
    # a handler writes in HIS OWN file: the writer's file is not touched, and the handled ones leave every reader's list
    dana_before = _bytes(folder / f"{claims.file_name('דנה')}.json")
    remarks.mark_handled(assignment, "נועה", [first["id"], other["id"]], 1)
    assert _bytes(folder / f"{claims.file_name('דנה')}.json") == dana_before
    noa = json.loads((folder / f"{claims.file_name('נועה')}.json").read_text(encoding="utf-8"))
    assert noa["handled"] == {first["id"]: 1, other["id"]: 1} and [r["id"] for r in noa["remarks"]] == [other["id"]]
    assert [r["id"] for r in remarks.open_remarks(assignment)] == [second["id"]]
    # a handler with no file of his own gets one; a later remark of the writer is added beside the old ones
    remarks.mark_handled(assignment, "יוסי", [second["id"]], 2)
    assert remarks.open_remarks(assignment) == []
    third = remarks.add(assignment, "דנה", "עוד אחת")
    assert third["id"] not in {first["id"], second["id"]} and [r["id"] for r in remarks.open_remarks(assignment)] == [third["id"]]


@pytest.mark.parametrize("kwargs,why", [({"text": ""}, "חסר טקסט"), ({"text": "   "}, "חסר טקסט"),
                                        ({"text": "א" * 1001}, "ארוכה מדי"), ({"text": "x", "source": "other"}, "מקור"),
                                        ({"text": "x", "number": "12ab"}, "ספרות"), ({"text": "x", "number": "123456789"}, "ספרות")])
def test_a_wrong_remark_is_refused_and_writes_nothing(assignment, tree_hash, kwargs, why):
    before = tree_hash(assignment)
    with pytest.raises(ValueError, match=why):
        remarks.add(assignment, "דנה", **kwargs)
    assert tree_hash(assignment) == before


def test_a_remark_of_exactly_the_longest_text_is_kept(assignment):
    assert remarks.add(assignment, "דנה", "א" * 1000)["text"] == "א" * 1000


def test_a_remark_on_a_work_is_scrubbed(assignment):
    _write_key(assignment, {"0001": "Dana Levi", "0002": "Noa Bar"})
    text = f"Dana  Levi כתבה ב-{ID_NUMBER} ומייל {EMAIL}; LEVI DANA שוב, וגם הסימון שגוי"
    got = remarks.add(assignment, "נועה", text, number="0001", q="קבוצות 11", source="review")
    for secret in ("Dana", "Levi", "DANA", ID_NUMBER, EMAIL):
        assert secret not in got["text"], secret
    assert "הסימון שגוי" in got["text"] and got["number"] == "0001"
    on_disk = (remarks.folder(assignment) / f"{claims.file_name('נועה')}.json").read_text(encoding="utf-8")
    for secret in ("Dana", "Levi", ID_NUMBER, EMAIL):
        assert secret not in on_disk, secret
    # the question and the letter too, and a remark on no work still loses its ID number and email
    odd = remarks.add(assignment, "נועה", f"שלחו אל {EMAIL} את {ID_NUMBER} בבקשה", q=f"קבוצות 11 {EMAIL}")
    assert odd["text"].split() == ["שלחו", "אל", "את", "בבקשה"] and odd["q"].strip() == "קבוצות 11"
    # a text of nothing but a person's details is refused, not saved empty
    with pytest.raises(ValueError, match="לא נשאר טקסט"):
        remarks.add(assignment, "נועה", f"Dana Levi {ID_NUMBER}", number="0001")


def test_a_remark_is_added_while_another_computer_builds_but_not_handled_and_a_conflict_copy_refuses(assignment, tree_hash):
    first = remarks.add(assignment, "דנה", "הראשונה")
    (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).write_text("dana (OTHER-PC) pid=1", encoding="utf-8")
    second = remarks.add(assignment, "נועה", "השנייה")                       # T10-remark-lock: only her own file, no draft lock
    assert second["id"].endswith("-1") and [r["id"] for r in remarks.open_remarks(assignment)] == [first["id"], second["id"]]
    assert (remarks.folder(assignment) / f"{claims.file_name('נועה')}.json").is_file()
    with pytest.raises(draft.Busy):                                          # marking handled belongs to a round, which holds the draft
        remarks.mark_handled(assignment, "נועה", [first["id"]], 1)
    (draft.notes_dir(assignment) / paths.RUBRIC_LOCK).unlink()
    mine = remarks.folder(assignment) / f"{claims.file_name('דנה')}.json"
    (remarks.folder(assignment) / "דנה-DESKTOP1.json").write_text(mine.read_text(encoding="utf-8"), encoding="utf-8")
    before = tree_hash(assignment)
    with pytest.raises(draft.Conflict) as conflict:
        remarks.add(assignment, "דנה", "השלישית")
    assert conflict.value.names == ["דנה-DESKTOP1.json"] and tree_hash(assignment) == before
    with pytest.raises(draft.Conflict):
        remarks.mark_handled(assignment, "דנה", [first["id"]], 1)


def test_a_file_that_cannot_be_read_is_an_error_and_is_not_overwritten(assignment):
    remarks.add(assignment, "דנה", "הראשונה")
    mine = remarks.folder(assignment) / f"{claims.file_name('דנה')}.json"
    mine.write_text("{broken", encoding="utf-8")
    with pytest.raises(ValueError, match="לא נקרא"):
        remarks.open_remarks(assignment)
    with pytest.raises(ValueError, match="לא נקרא"):
        remarks.add(assignment, "דנה", "השנייה")
    assert mine.read_text(encoding="utf-8") == "{broken"


# ---------- Ruling F3-discard-remarks: a reopen entry in the reopener's own file; the latest event of a remark wins ----------
def test_a_reopen_in_my_own_file_beats_another_writers_earlier_handled_mark(assignment):
    r = remarks.add(assignment, "דנה", "ההורדה על סימון גבוהה מדי", q="קבוצות 11", letter="א")
    other = remarks.add(assignment, "דנה", "הערה שנשארת מטופלת")
    remarks.mark_handled(assignment, "נועה", [r["id"], other["id"]], 1)
    assert remarks.open_remarks(assignment) == []
    folder = remarks.folder(assignment)
    dana, noa = folder / f"{claims.file_name('דנה')}.json", folder / f"{claims.file_name('נועה')}.json"
    before = {p.name: _bytes(p) for p in (dana, noa)}
    remarks.reopen(assignment, "יוסי", [r["id"]])
    assert [x["id"] for x in remarks.open_remarks(assignment)] == [r["id"]]               # back, for every reader
    assert {p.name: _bytes(p) for p in (dana, noa)} == before                               # nobody else's file was written
    mine = json.loads((folder / f"{claims.file_name('יוסי')}.json").read_text(encoding="utf-8"))
    assert list(mine["reopened"]) == [r["id"]] and mine["remarks"] == [] and mine["handled"] == {}
    every, handled = remarks.read(assignment)
    assert handled == {other["id"]: 1} and {x["id"] for x in every} == {r["id"], other["id"]}
    remarks.mark_handled(assignment, "נועה", [r["id"]], 2)                                 # a later round handles it again: it leaves
    assert remarks.open_remarks(assignment) == [] and remarks.read(assignment)[1][r["id"]] == 2


def test_the_reopener_and_the_handler_can_be_the_same_person(assignment):
    r = remarks.add(assignment, "דנה", "הערה")
    remarks.mark_handled(assignment, "נועה", [r["id"]], 1)
    remarks.reopen(assignment, "נועה", [r["id"]])
    assert [x["id"] for x in remarks.open_remarks(assignment)] == [r["id"]]
    remarks.mark_handled(assignment, "נועה", [r["id"]], 1)
    assert remarks.open_remarks(assignment) == []
    remarks.reopen(assignment, "נועה", [r["id"]])
    assert [x["id"] for x in remarks.open_remarks(assignment)] == [r["id"]]


def test_a_remark_added_after_a_reopen_keeps_the_reopen_entry(assignment):
    r = remarks.add(assignment, "דנה", "הערה")
    remarks.mark_handled(assignment, "נועה", [r["id"]], 1)
    remarks.reopen(assignment, "דנה", [r["id"]])
    remarks.add(assignment, "דנה", "הערה נוספת")                                           # add rewrites the same file
    mine = json.loads((remarks.folder(assignment) / f"{claims.file_name('דנה')}.json").read_text(encoding="utf-8"))
    assert r["id"] in mine["reopened"] and len(remarks.open_remarks(assignment)) == 2


def test_a_handled_mark_from_before_the_times_is_older_than_any_reopen(assignment):
    r = remarks.add(assignment, "דנה", "הערה")
    folder = remarks.folder(assignment)
    (folder / "אורי.json").write_text(json.dumps({"remarks": [], "handled": {r["id"]: 1}}, ensure_ascii=False), encoding="utf-8")
    assert remarks.open_remarks(assignment) == []                                           # an old file: handled, as before
    remarks.reopen(assignment, "דנה", [r["id"]])
    assert [x["id"] for x in remarks.open_remarks(assignment)] == [r["id"]]


def test_a_reopen_is_refused_on_a_conflict_copy_and_writes_nothing(assignment):
    r = remarks.add(assignment, "דנה", "הערה")
    remarks.mark_handled(assignment, "נועה", [r["id"]], 1)
    folder = remarks.folder(assignment)
    (folder / f"{claims.file_name('נועה')}-DESKTOP1.json").write_text("{}", encoding="utf-8")
    with pytest.raises(draft.Conflict):
        remarks.reopen(assignment, "יוסי", [r["id"]])
    assert not (folder / f"{claims.file_name('יוסי')}.json").exists()
