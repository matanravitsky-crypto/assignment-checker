"""The course's "Course settings" folder is not an assignment and takes no slot (it has no Assignment details.json)."""
from dashboard import folder_view
from moodle import course_settings, paths


def test_the_folder_is_not_taken_for_an_assignment(tmp_path):
    course = tmp_path / "Linear Algebra"
    (course / "Assignment 1 - Vectors").mkdir(parents=True)
    (course / "Assignment 1 - Vectors" / paths.INFO).write_text("{}", encoding="utf-8")
    before = [a.dir.name for a in folder_view.assignments(course)]
    course_settings.save(course, "dana", {"level": "strict"})
    assert (course / paths.COURSE_SETTINGS).is_dir()
    assert [a.dir.name for a in folder_view.assignments(course)] == before == ["Assignment 1 - Vectors"]
    assert folder_view.slot(paths.COURSE_SETTINGS) is None
