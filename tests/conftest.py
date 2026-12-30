"""For every test: never the real Claude Code of this computer.

grading finds Claude Code through the core (moodle/claude_code.py), and a computer of the team has it installed and signed
in, so a test that grades without its own fake Claude would run the real one. Here it is "not installed" for everyone;
a test that needs it says so with its own monkeypatch (tests/grading/test_claude_cli.py). The site's readiness check
goes through moodle/claude_driver.py, which the dashboard's tests fake on their own (tests/dashboard/conftest.py).
"""
import pytest

from moodle import claude_code


@pytest.fixture(autouse=True)
def no_claude_code_of_this_computer(monkeypatch):
    monkeypatch.setattr(claude_code, "find_claude", lambda: None)
    monkeypatch.delenv(claude_code.YEAR_KEY, raising=False)  # a year-long key someone set in their own environment


@pytest.fixture(autouse=True)
def no_work_folder_of_this_computer(monkeypatch, tmp_path):
    """The local work folder (Moodle originals: extracted ZIPs, the page cache of the manual review screen) is a temp one
    for every test, never the real one in the home folder. A test that needs its own sets ASSIGNMENT_WORK itself."""
    monkeypatch.setenv("ASSIGNMENT_WORK", str(tmp_path / "Moodle originals"))


@pytest.fixture(autouse=True)
def no_rubric_work_folder_of_this_computer(monkeypatch, tmp_path):
    """The rubric part's local work folder (rendered student pages, the agents' reports) is a temp one for every test,
    never ~/.rubric-work. rubric/work.py reads RUBRIC_WORK; a test that needs its own sets it itself."""
    monkeypatch.setenv("RUBRIC_WORK", str(tmp_path / "rubric-work"))


@pytest.fixture(autouse=True)
def no_miktex_of_this_computer(monkeypatch):
    """MiKTeX is "not installed" for every test: `rubric.tex.find` looks only on a PATH with no xelatex and in no folder, so
    nothing runs the real xelatex or its installer. A test that needs a TeX says so with its own monkeypatch."""
    from rubric import tex
    monkeypatch.setattr(tex, "which", lambda name: None)
    monkeypatch.setattr(tex, "DIRS", [])
