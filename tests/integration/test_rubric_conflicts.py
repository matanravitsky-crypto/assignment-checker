"""The rubric part keeps its own copy of the OneDrive conflict-copy rule (datastore is above it and may not be imported
there). This holds the copy to the original: the same file names, the same verdicts."""
from datastore import doctor
from rubric import draft

NAMES = ["Rubric.md", "Rubric-DESKTOP-ABC.md", "Rubric-LAPTOP.md", "rubric.json", "rubric-PC_2.json", "Dilemmas.json",
         "Dilemmas-DESKTOP1.json", "notes-1.md", "lonely-OTHERPC.md", "a-b.json", "a.json", "x-ab.txt", "x.txt",
         "Grades-Dana-PC.csv", "Grades.csv", "too-" + "L" * 40 + ".md", "too.md", "pdf-PC1.pdf", "pdf.pdf",
         "with space-PC1.md", "with space.md", "noext-PC1", "noext"]


def test_the_rubric_part_and_the_doctor_agree_on_what_a_conflict_copy_is(tmp_path):
    for name in NAMES:
        (tmp_path / name).write_text("x", encoding="utf-8")
    (tmp_path / "dir-PC1.md").mkdir()
    (tmp_path / "dir.md").write_text("x", encoding="utf-8")
    from_doctor = sorted(copy.name for copy, _original in doctor.conflict_copies(tmp_path))
    assert from_doctor, "the test names must hold at least one real conflict copy"
    assert draft.conflict_copies(tmp_path) == from_doctor
    assert "Rubric-DESKTOP-ABC.md" in from_doctor and "notes-1.md" not in from_doctor
