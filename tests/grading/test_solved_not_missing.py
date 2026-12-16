"""A part handed in with all its points never carries a "missing" comment (LA0 round 3, work 0165, 12ב)."""
from grading import grade


def test_full_points_part_loses_its_missing_comment():
    out = grade.solved_not_missing(["הסעיף חסר לגמרי", "טעות חישוב", "לא נמצא בהגשה", "לא נמצא בהגשה"],
                                   [4, 2, 0, 4], [4, 4, 4, 4], [True, True, False, False])
    assert out == ["", "טעות חישוב", "לא נמצא בהגשה", "לא נמצא בהגשה"]


def test_partial_points_keep_the_comment():
    assert grade.solved_not_missing(["חלק מהסעיף לא הוגש"], [3], [4], [True]) == ["חלק מהסעיף לא הוגש"]
