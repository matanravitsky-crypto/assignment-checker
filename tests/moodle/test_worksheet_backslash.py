"""A feedback with a backslash right before a double quote must not break the worksheet for Moodle (PHP fgetcsv)."""
import csv

from moodle import upload

HEADER = ["Identifier", "Full name", "Grade", "Maximum Grade", "Last modified (grade)", "Feedback comments"]


def _sheet(tmp_path):
    src = tmp_path / "in.csv"
    with open(src, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([HEADER, ["Participant 11", "", "", "100.00", "-", ""],
                                 ["Participant 22", "", "", "100.00", "-", ""]])
    return src


RESULTS = {"0001": {"number": "0001", "grade": "90", "feedback": 'do not write \\"x=1\\" here'},
           "0002": {"number": "0002", "grade": "80", "feedback": "ends with a backslash \\"}}
MAPPING = {"0001": {"participant_id": "11"}, "0002": {"participant_id": "22"}}


def test_for_moodle_drops_only_the_backslash_that_escapes():
    assert upload.for_moodle('a \\"b\\" c') == 'a "b" c'
    assert upload.for_moodle("tail \\") == "tail "
    assert upload.for_moodle(r"$3\times 4$ and \frac{1}{2}") == r"$3\times 4$ and \frac{1}{2}"
    assert upload.for_moodle("") == "" and upload.for_moodle(None) == ""


def test_filled_worksheets_have_no_backslash_before_a_quote(tmp_path):
    src = _sheet(tmp_path)
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    assert upload.fill_worksheet(src, a, RESULTS, MAPPING, 100) == 2
    assert upload.fill_for_upload(src, b, RESULTS, MAPPING, 100)["filled"] == ["0001", "0002"]
    for out in (a, b):
        raw = out.read_text(encoding="utf-8-sig")
        assert '\\"' not in raw
        rows = list(csv.reader(raw.splitlines()))
        assert rows[1][5] == 'do not write "x=1" here' and rows[1][2] == "90"
        assert rows[2][5] == "ends with a backslash" or rows[2][5] == "ends with a backslash "
