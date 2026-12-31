"""The site's server on a Mac (2026-11-19): installing Claude Code, and Finder's own files, which never go up to the
lecturer's OneDrive."""
from __future__ import annotations

import pytest

from dashboard import actions, sync


def test_claude_code_installs_with_anthropics_mac_installer():
    cmd = actions.install_command("darwin")
    assert cmd[0] == "/bin/bash" and "https://claude.ai/install.sh" in cmd[-1]


def test_claude_code_installs_with_anthropics_windows_installer():
    cmd = actions.install_command("win32")
    assert cmd[0] == "powershell" and "https://claude.ai/install.ps1" in cmd[-1]


@pytest.mark.parametrize("name", [".DS_Store", "Linear Algebra/.DS_Store", "Linear Algebra/._0001.pdf"])
def test_finder_files_never_sync(name):
    assert sync.SKIP.search(name)


def test_a_normal_file_still_syncs():
    assert not sync.SKIP.search("Linear Algebra/Assignment 0/1 - Submissions to grade/0001.pdf")
