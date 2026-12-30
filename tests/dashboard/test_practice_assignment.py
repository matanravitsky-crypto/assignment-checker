"""A practice assignment ("practice_of" in its details): its works are pulled from a real Moodle assignment that already
has a folder in another course, that folder is never touched, and nothing goes back to Moodle from the practice one."""
import json

import pytest

from dashboard import actions, new_rubric_skill, scheduler
from moodle import ingest, paths

from tests.dashboard.helpers import COURSE, HW, MID, call

HDR = {"X-Assignment-Checker": "1"}
OWN = f"99{MID}"
PLAY = "2026-2027/A/Practice"


@pytest.fixture
def practice(root):
    a = root / PLAY / "Assignment 2"
    for sub in (paths.TO_GRADE, paths.MARKED, paths.UPLOAD):
        (a / sub).mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({"id": OWN, paths.PRACTICE_OF: MID, "course": "Practice", "name": "Assignment 2",
                                            "title": "תרגול", "due": "2026-10-26T23:59:00"}, ensure_ascii=False), encoding="utf-8")
    return a


def everything(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_the_script_opens_the_real_assignment(root, server, practice):
    st, rep = call(server, "POST", "/api/pull", {"course": PLAY, "assignment": "Assignment 2", "script": True, "limit": 20}, HDR)
    assert st == 200, rep
    assert rep["id"] == MID and rep["url"].endswith(f"view.php?id={MID}&action=grading") and rep["since"] == 0
    assert f'const ID = "{MID}";' in rep["script"] and OWN not in rep["script"]


def test_the_works_go_to_the_practice_folder_and_the_real_one_stays_as_it_was(root, practice, monkeypatch):
    monkeypatch.setattr(actions, "require_moodle", lambda *a, **k: pytest.fail("a pull by script checked Chrome"))
    before, seen = everything(root / COURSE / HW), []
    listed = ingest.downloads_dir() / f"y-{MID}.json"
    monkeypatch.setattr(actions, "_list_from_script", lambda mid: seen.append(mid) or listed)
    listed.write_text('{"files": []}', encoding="utf-8")
    monkeypatch.setattr("moodle.ingest.ingest", lambda mid, *a, **k: seen.append(paths.find_assignment(mid)) or [])
    actions.pull(root, PLAY, "Assignment 2", by_script=True)
    assert seen[0] == MID and seen[1].resolve() == practice.resolve()
    assert everything(root / COURSE / HW) == before
    assert paths.find_assignment(MID).resolve() == (root / COURSE / HW).resolve()  # still one folder for the real number


@pytest.mark.parametrize("go", [
    lambda root: actions.prepare_return(root, PLAY, "Assignment 2"),
    lambda root: actions.start_send(root, PLAY, "Assignment 2", "a-batch", by_script=True),
    lambda root: actions.start_grades(root, PLAY, "Assignment 2", by_script=True),
])
def test_nothing_goes_back_to_moodle(root, practice, go):
    with pytest.raises(actions.UserError, match="מטלת תרגול"):
        go(root)
    assert actions._send.running is False


def test_no_night_pull_and_no_skill_for_the_team(root, practice):
    folders = [folder for _, folder, _, _ in scheduler.scheduled(root)]
    assert HW in folders and "Assignment 2" not in folders
    assert new_rubric_skill.can_publish(practice) == new_rubric_skill.PRACTICE


def test_the_site_links_to_the_page_the_works_come_from(root, practice):
    a = next(a for a in actions.state(root)["assignments"] if a["folder"] == "Assignment 2" and "Practice" in a["courseFolder"])
    assert (a["moodleId"], a["practiceOf"], a["empty"]) == (OWN, MID, False)
