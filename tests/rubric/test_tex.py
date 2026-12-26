"""rubric/tex.py: finding MiKTeX, the readiness check (cached per xelatex version) and the installer's command. Every
subprocess is faked, and no installer runs here; one test builds a real PDF where there is an xelatex."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from rubric import skill, tex, work

XELATEX = "xelatex.exe" if sys.platform == "win32" else "xelatex"


@pytest.fixture
def bin_dir(tmp_path, monkeypatch):
    """A made-up MiKTeX bin folder with an xelatex in it, found only through tex.DIRS (not on the PATH)."""
    d = tmp_path / "MiKTeX" / "bin"
    d.mkdir(parents=True)
    (d / XELATEX).write_text("fake", encoding="utf-8")
    monkeypatch.setattr(tex, "DIRS", [tmp_path / "nothing", d])
    return d


@pytest.fixture
def versions(monkeypatch):
    """The xelatex version this computer 'has': a one-item list the test can change."""
    box = ["XeTeX 3.14159265-2.6-0.999996 (MiKTeX 24.1)"]
    monkeypatch.setattr(tex, "_version", lambda path: box[0])
    return box


@pytest.fixture
def fake_build(monkeypatch):
    """Records every make_pdf run `check` makes and answers with the returncode in `box[0]`."""
    seen, box = [], [0]

    def run_script(name, *args, env=None, timeout=600):
        assert skill.script(name).is_file()             # the real name, as run_script looks it up
        seen.append({"name": name, "args": args, "env": env, "timeout": timeout, "folder": Path(args[0]).parent})
        return subprocess.CompletedProcess([name, *args], box[0], stdout="", stderr="! LaTeX Error: boom\n" if box[0] else "")
    monkeypatch.setattr(skill, "run_script", run_script)
    return seen, box


def test_xelatex_on_the_path_or_in_mikTeXs_folder(monkeypatch, tmp_path, bin_dir):
    on_path = tmp_path / "onpath"
    on_path.mkdir()
    (on_path / XELATEX).write_text("fake", encoding="utf-8")
    monkeypatch.setattr(tex, "which", lambda name: str(on_path / XELATEX))
    assert tex.find() == on_path / XELATEX                      # the PATH first
    monkeypatch.setattr(tex, "which", lambda name: None)
    assert tex.find() == bin_dir / XELATEX                      # then the folders, in order
    monkeypatch.setattr(tex, "DIRS", [tmp_path / "nothing"])
    assert tex.find() is None


def test_the_default_folders():
    dirs = [str(d).replace("\\", "/") for d in tex._default_dirs()]
    if sys.platform == "win32":
        assert len(dirs) == 2 and dirs[0].endswith("/Programs/MiKTeX/miktex/bin/x64")
        assert dirs[1].endswith("/MiKTeX/miktex/bin/x64") and "/Programs/" not in dirs[1]
    else:
        assert dirs == ["/Library/TeX/texbin"]


def test_env_puts_the_bin_first(bin_dir):
    path = tex.env()["PATH"].split(os.pathsep)
    assert path[0] == str(bin_dir) and len(path) > 1


def test_env_without_a_tex_changes_nothing():
    assert tex.env()["PATH"] == os.environ["PATH"]


def test_without_xelatex_nothing_is_ready_and_nothing_runs(fake_build):
    seen, _ = fake_build
    r = tex.ready()
    assert r["found"] is False and r["checked"] is False and r["ok"] is False and "MiKTeX" in r["message"]
    assert tex.check()["found"] is False and seen == []


def test_found_but_not_checked_yet(bin_dir, versions):
    r = tex.ready()
    assert (r["found"], r["checked"], r["ok"]) == (True, False, False) and r["message"]


def test_check_runs_the_skills_script_and_is_cached(bin_dir, versions, fake_build):
    seen, box = fake_build
    got = tex.check()
    assert got["found"] and got["checked"] and got["ok"] is True
    assert [s["name"] for s in seen] == ["make_pdf"]
    folder = seen[0]["folder"]
    assert "OneDrive" not in str(folder) and not folder.exists()           # outside OneDrive, removed after
    assert seen[0]["env"]["PATH"].split(os.pathsep)[0] == str(bin_dir)     # MiKTeX first on the PATH
    assert seen[0]["timeout"] == 300
    cache = work.root() / "tex-check.json"
    assert json.loads(cache.read_text(encoding="utf-8"))["version"] == versions[0]
    again = tex.ready()                                                     # read from the cache: no new run
    assert (again["found"], again["checked"], again["ok"]) == (True, True, True) and len(seen) == 1


def test_another_xelatex_version_is_not_cached(bin_dir, versions, fake_build):
    tex.check()
    assert tex.ready()["checked"] is True
    versions[0] = "XeTeX 3.14159265-2.6-0.999996 (MiKTeX 25.1)"
    r = tex.ready()
    assert (r["found"], r["checked"], r["ok"]) == (True, False, False)


def test_a_failed_build_is_not_ok_and_says_why(bin_dir, versions, fake_build):
    seen, box = fake_build
    box[0] = 1
    got = tex.check()
    assert got["ok"] is False and got["checked"] is True and "LaTeX Error: boom" in got["message"]
    assert tex.ready()["ok"] is False                                       # a failure is remembered until the next check
    box[0] = 0
    assert tex.check()["ok"] is True and tex.ready()["ok"] is True


def test_a_build_that_takes_too_long_is_a_failed_check(bin_dir, versions, monkeypatch):
    def slow(name, *args, env=None, timeout=600):
        raise subprocess.TimeoutExpired(name, timeout)
    monkeypatch.setattr(skill, "run_script", slow)
    got = tex.check(timeout=5)
    assert got["ok"] is False and got["checked"] is True and got["message"]


def test_check_builds_a_real_pdf_where_there_is_mikTeX(monkeypatch):
    """The one test with a real xelatex (skipped without one): until 2026-12-25 every fake accepted the name "make_pdf.py",
    and the first real check failed."""
    monkeypatch.setattr(tex, "which", shutil.which)
    monkeypatch.setattr(tex, "DIRS", tex._default_dirs())
    if tex.find() is None:
        pytest.skip("no xelatex on this computer")
    got = tex.check()
    assert got["ok"] is True and got["checked"] is True, got


def test_a_rubric_that_was_built_counts_as_the_check(bin_dir, versions, fake_build):
    assert tex.ready()["checked"] is False
    tex.worked()
    assert tex.ready() == {"found": True, "checked": True, "ok": True, "message": tex.READY}
    assert fake_build[0] == []                                  # nothing was built for it
    versions[0] = "XeTeX 3.15 (MiKTeX 25.1)"                    # another version: not known yet
    assert tex.ready()["checked"] is False


def test_worked_with_no_xelatex_is_quiet(monkeypatch, tmp_path):
    tex.worked()
    monkeypatch.setattr(tex, "find", lambda: tmp_path / "gone" / "xelatex")
    tex.worked()


def test_the_made_up_rubric_of_the_check_is_valid():
    assert skill.load("validate_rubric").problems(tex.TINY_RUBRIC) == []


def test_install_is_the_skills_installer_without_perl_or_update():
    cmd = tex.install_command()
    if sys.platform == "win32":
        assert {"-NoPerl", "-NoUpdate"} <= set(cmd)
        assert any(c.endswith("install-windows.ps1") for c in cmd)
    else:
        assert any(c.endswith("install-mac.sh") for c in cmd)
    assert all(Path(c).is_file() for c in cmd if c.endswith((".ps1", ".sh")))


def test_install_runs_the_installer_then_checks(bin_dir, versions, fake_build, monkeypatch):
    ran = []

    def run_bounded(cmd, **kw):
        ran.append((cmd, kw))
        return subprocess.CompletedProcess(cmd, 0, stdout="installed\n", stderr="")
    monkeypatch.setattr(tex.claude_cli, "run_bounded", run_bounded)
    from grading.claude_jobs import Job
    job = Job("tex-install", "tex/install")
    result = tex.install(job)
    assert ran[0][0] == tex.install_command() and ran[0][1]["timeout"] >= 1800
    assert result["ok"] is True and tex.ready()["checked"] is True and job.phase


def test_a_failed_install_raises_with_the_end_of_its_output(monkeypatch):
    def run_bounded(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 1, stdout="a\nSTOPPED: winget is not available\n", stderr="")
    monkeypatch.setattr(tex.claude_cli, "run_bounded", run_bounded)
    from grading.claude_jobs import Job
    with pytest.raises(RuntimeError, match="winget is not available"):
        tex.install(Job("tex-install", "tex/install"))
