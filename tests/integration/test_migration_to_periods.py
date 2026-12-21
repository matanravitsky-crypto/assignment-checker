"""tools/migrate_to_periods.py moves the old data folder (<course>/<assignment>) into <year>/<semester>/ once.

It must lose nothing, change nothing on a dry run, stop on a running pull, never overwrite, and leave the folders that
are not courses where they are. Built on made-up folders, no student data."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from moodle import paths
from tools import migrate_to_periods as mig

PERIOD = "2026-2027/A"


def put(path: Path, text: str = "x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def assignment(course_dir: Path, name: str, mid: str, numbers: int = 3) -> Path:
    a = course_dir / name
    put(a / paths.INFO, json.dumps({"id": mid, "course": course_dir.name, "name": name}))
    for i in range(1, numbers + 1):
        put(a / paths.TO_GRADE / f"{i:04d}.pdf", f"pdf {mid} {i}")
    put(a / paths.KEY, "number,anon_file,participant_id,original_folder,original_file\n1,0001.pdf,9001,f,a.pdf\n")
    put(a / "Grades by Dana.csv", "number,grade,feedback\n1,90,ok\n")
    put(a / paths.NOTES / "0001.json", "{}")
    return a


@pytest.fixture()
def old(tmp_path: Path):
    """The data folder as it is today, and a computer's work folder."""
    data = tmp_path / "Exercise Checking System"
    la, dm = data / "Linear Algebra", data / "Discrete Mathematics"
    assignment(la, "Assignment 0 - Sets", "100")
    assignment(la, "Assignment 1 - Vectors", "101")
    assignment(dm, "Assignment 0 - Logic", "200")
    put(la / paths.TASKS / "Dana.json", "{}")
    put(la / paths.GRADING_SKILLS / "grade-linear-1" / mig.MANIFEST,
        json.dumps({"kind": "assignment-grading-skill", "assignment": "Linear Algebra/Assignment 1 - Vectors"}))
    put(data / paths.STATISTICS / "Linear Algebra" / "Assignment 0.json", "{}")
    put(data / paths.STATISTICS / paths.README, "stats")
    put(data / "from nadav" / "note.txt")               # not a course
    put(data / paths.README, "readme")
    work = tmp_path / "Moodle originals"
    put(work / "Linear Algebra" / "Assignment 0 - Sets" / "S_9001_assignsubmission_file" / "a.pdf")
    put(work / paths.BACKUP / "Linear Algebra" / "Assignment 0 - Sets" / "Moodle download x.zip")
    put(work / "Page cache" / "keep.txt")
    return data, work


def tree(root: Path) -> dict[str, str]:
    """Every file under root, relative, with a hash of its content."""
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}


def moved(before: dict[str, str], prefix: str) -> dict[str, str]:
    """Where every file should be after the move: courses and Statistics/<course> go under <prefix>."""
    out = {}
    for k, v in before.items():
        top, _, rest = k.partition("/")
        if top in ("Linear Algebra", "Discrete Mathematics"):
            k = f"{prefix}/{k}"
        elif top == paths.STATISTICS and rest.split("/")[0] in ("Linear Algebra", "Discrete Mathematics"):
            k = f"{paths.STATISTICS}/{prefix}/{rest}"
        out[k] = v
    return out


def test_a_dry_run_changes_nothing_and_says_what_would_move(old):
    data, _ = old
    before = tree(data)
    moves, skipped = mig.plan(data, PERIOD)
    assert sorted((m.kind, m.src.name) for m in moves) == [("course", "Discrete Mathematics"), ("course", "Linear Algebra"),
                                                           ("statistics", "Linear Algebra")]
    assert skipped == ["from nadav"] and tree(data) == before
    assert mig.main(["--period", PERIOD, "--data", str(data)]) == 0 and tree(data) == before


def test_the_move_loses_nothing_and_the_system_finds_everything(old, monkeypatch):
    data, _ = old
    before = tree(data)
    moves, _ = mig.plan(data, PERIOD)
    done = mig.apply(data, moves, PERIOD, log=lambda *_: None)
    assert any("3 מטלות" in line for line in done)
    after = tree(data)
    # every file is where the layout says, with the same bytes (the skill manifest is rewritten on purpose)
    expected = moved(before, "2026-2027/A")
    manifest = "2026-2027/A/Linear Algebra/Grading skills/grade-linear-1/MANIFEST.json"
    assert after.pop(manifest) != expected.pop(manifest)
    assert after == expected
    monkeypatch.setenv("ASSIGNMENT_DATA", str(data))
    assert paths.find_assignment("101") == data / "2026-2027" / "A" / "Linear Algebra" / "Assignment 1 - Vectors"
    assert paths.find_assignment("200") == data / "2026-2027" / "A" / "Discrete Mathematics" / "Assignment 0 - Logic"
    assert len(paths.assignment_dirs()) == 3
    assert not (data / "Linear Algebra").exists() and (data / "from nadav" / "note.txt").is_file()


def test_the_skill_package_is_told_its_new_place(old):
    data, _ = old
    mig.apply(data, mig.plan(data, PERIOD)[0], PERIOD, log=lambda *_: None)
    m = json.loads((data / "2026-2027" / "A" / "Linear Algebra" / paths.GRADING_SKILLS / "grade-linear-1" / mig.MANIFEST).read_text("utf-8"))
    assert m["assignment"] == "2026-2027/A/Linear Algebra/Assignment 1 - Vectors"


def test_running_it_again_finds_nothing_to_move(old):
    data, _ = old
    mig.apply(data, mig.plan(data, PERIOD)[0], PERIOD, log=lambda *_: None)
    assert mig.plan(data, PERIOD)[0] == []


def test_a_running_pull_stops_it_before_anything_moves(old):
    data, _ = old
    put(data / "Linear Algebra" / "Assignment 0 - Sets" / paths.PULL_LOCK, "Dana (PC) pid=1")
    before = tree(data)
    with pytest.raises(mig.MigrationError, match="משיכה"):
        mig.apply(data, mig.plan(data, PERIOD)[0], PERIOD, log=lambda *_: None)
    assert tree(data) == before and mig.main(["--period", PERIOD, "--data", str(data), "--apply"]) == 2


def test_an_existing_target_is_never_overwritten(old):
    data, _ = old
    put(data / "2026-2027" / "A" / "Linear Algebra" / "mine.txt")
    before = tree(data)
    with pytest.raises(mig.MigrationError, match="כבר קיים"):
        mig.plan(data, PERIOD)
    assert tree(data) == before


def test_a_move_that_changes_the_files_is_put_back(old, monkeypatch):
    data, _ = old
    moves, _ = mig.plan(data, PERIOD)
    real, calls = mig.snapshot, {"n": 0}

    def flaky(folder):  # the second look (after the move) sees one file fewer
        calls["n"] += 1
        snap = real(folder)
        if calls["n"] == 2:
            snap.pop(next(iter(snap)))
        return snap
    before = tree(data)
    monkeypatch.setattr(mig, "snapshot", flaky)
    with pytest.raises(mig.MigrationError, match="החזרתי"):
        mig.apply(data, moves, PERIOD, log=lambda *_: None)
    assert tree(data) == before


def test_this_computers_work_folder_moves_on_its_own(old):
    data, work = old
    before_data = tree(data)
    moves, _ = mig.plan(data, PERIOD, work, data_too=False)
    assert sorted((m.kind, m.src.name) for m in moves) == [("backup", "Linear Algebra"), ("work", "Linear Algebra")]
    mig.apply(data, moves, PERIOD, data_too=False, log=lambda *_: None)
    assert (work / "2026-2027" / "A" / "Linear Algebra" / "Assignment 0 - Sets" / "S_9001_assignsubmission_file" / "a.pdf").is_file()
    assert (work / paths.BACKUP / "2026-2027" / "A" / "Linear Algebra" / "Assignment 0 - Sets" / "Moodle download x.zip").is_file()
    assert (work / "Page cache" / "keep.txt").is_file() and tree(data) == before_data  # the shared folder is not touched


def test_this_computer_can_move_its_folders_after_the_shared_folder_was_moved(old):
    data, work = old
    mig.apply(data, mig.plan(data, PERIOD)[0], PERIOD, log=lambda *_: None)   # another computer did it
    moves, _ = mig.plan(data, PERIOD, work, data_too=False)
    assert sorted(m.kind for m in moves) == ["backup", "work"]


def test_a_bad_period_is_refused(old):
    data, _ = old
    for bad in ("2026/A", "2026-2027", "2026-2027/D", "A/2026-2027"):
        with pytest.raises(mig.MigrationError):
            mig.plan(data, bad)
    assert mig.main(["--period", "oops", "--data", str(data)]) == 2


def year_dirs(data: Path) -> list[str]:
    return sorted(p.relative_to(data).as_posix() for p in data.glob("????-????/?") if p.is_dir())


def test_years_open_ahead_each_with_three_semesters_and_the_dry_run_opens_nothing(old, capsys):
    data, _ = old
    assert mig.main(["--period", PERIOD, "--data", str(data)]) == 0
    assert year_dirs(data) == [] and "2025-2026 עד 2030-2031" in capsys.readouterr().out
    assert mig.main(["--period", PERIOD, "--data", str(data), "--apply"]) == 0
    assert year_dirs(data) == sorted(f"{y}-{y + 1}/{s}" for y in range(2025, 2031) for s in "ABC")
    assert (data / "2026-2027" / "A" / "Linear Algebra" / "Assignment 0 - Sets" / paths.INFO).is_file()


def test_a_rerun_opens_only_what_is_missing_and_moves_nothing(old):
    data, _ = old
    assert mig.main(["--period", PERIOD, "--data", str(data), "--apply", "--years", "none"]) == 0 and year_dirs(data) == ["2026-2027/A"]
    (data / "2030-2031" / "B").mkdir(parents=True)
    before = tree(data)
    assert mig.main(["--period", PERIOD, "--data", str(data), "--apply"]) == 0
    assert tree(data) == {**before, **{k: v for k, v in tree(data).items() if k.startswith("Migration to periods")}}
    assert len(year_dirs(data)) == 18


def test_the_years_can_be_chosen_and_a_bad_range_is_refused(old):
    data, _ = old
    assert mig.main(["--period", PERIOD, "--data", str(data), "--apply", "--years", "2027-2028..2028-2029"]) == 0
    assert year_dirs(data) == ["2026-2027/A"] + [f"{y}-{y + 1}/{s}" for y in (2027, 2028) for s in "ABC"]
    assert mig.main(["--period", PERIOD, "--data", str(data), "--years", "2029"]) == 2
    assert mig.main(["--period", PERIOD, "--data", str(data), "--years", "2030-2031..2026-2027"]) == 2
    assert mig.main(["--period", PERIOD, "--data", str(data), "--years", "2026-2027..2090-2091"]) == 2


def test_the_permissions_folder_stays_at_the_top_and_is_not_listed_as_left_behind(old, capsys):
    data, _ = old
    put(data / paths.ACCESS / paths.PERMISSIONS, "{}")
    assert mig.main(["--period", PERIOD, "--data", str(data), "--apply", "--years", "none"]) == 0
    assert (data / paths.ACCESS / paths.PERMISSIONS).is_file()
    out = capsys.readouterr().out
    assert "from nadav" in out and paths.ACCESS not in out.split("נשארות במקומן")[1].split("\n")[0]
