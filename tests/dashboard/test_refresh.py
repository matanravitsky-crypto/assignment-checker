"""The site's "סנכרון" button (POST /api/refresh): it reads the shared folder again, everything, and says whether
OneDrive itself keeps that folder in sync on this computer (dashboard/onedrive_check.py)."""
from __future__ import annotations

import csv
import ctypes
import json
import os
import subprocess
import sys

import pytest

from dashboard import actions, folder_view, onedrive_check
from dashboard.onedrive_check import needs_signin as real_needs_signin, start as real_start, status as real_status
from moodle import paths

from tests.dashboard.helpers import COURSE, HDR, HW, NAMES, call, hw, write_key


def counts(state):
    a = hw(state)
    return {"pulled": len(a["subs"]), "graded": sum(s["status"] in ("graded", "returned") for s in a["subs"])}


def test_refresh_shows_what_onedrive_brought_since_the_page_loaded(root, server):
    _, rep = call(server, "POST", "/api/refresh", {}, HDR)
    assert counts(rep["state"]) == {"pulled": 3, "graded": 0}

    # OneDrive brings what another computer did: a pull of one more student, and a grade with its marked PDF
    a_dir = root / COURSE / HW
    (a_dir / paths.TO_GRADE / "0004.pdf").write_bytes(b"%PDF-1.4 new")
    with (a_dir / paths.KEY).open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    write_key(a_dir, rows + [{"number": "0004", "anon_file": "0004.pdf", "participant_id": "2000",
                              "original_folder": f"{NAMES['2000']}_2000_assignsubmission_file", "original_file": "hw.pdf"}])
    (a_dir / paths.MARKED / "0001.pdf").write_bytes(b"%PDF-1.4 marked")
    (a_dir / paths.GRADES_BY.format("אורי")).write_text(
        "number,grade,feedback,graded_at,graded_by\r\n0001,90,טוב,2026-11-03T12:00:00,אורי\r\n", encoding="utf-8")

    st, rep = call(server, "POST", "/api/refresh", {}, HDR)
    assert st == 200
    assert counts(rep["state"]) == {"pulled": 4, "graded": 1}
    # the signature it returns is the one the site polls, so the next poll doesn't load everything again
    assert rep["sig"] == call(server, "GET", "/api/changes")[1]["sig"]
    assert rep["at"] and rep["onedrive"]["running"] is True and rep["onedrive"]["signin"] is False


def test_refresh_reads_notes_again_even_when_size_and_time_did_not_change(root):
    a_dir = root / COURSE / HW
    (a_dir / paths.NOTES).mkdir()
    note = a_dir / paths.NOTES / "0001.json"
    note.write_text(json.dumps({"comments": ["aaaa"]}), encoding="utf-8")
    first = next(s for s in hw(actions.state(root))["subs"] if s["id"] == "0001")["comments"]
    st = note.stat()
    note.write_text(json.dumps({"comments": ["bbbb"]}), encoding="utf-8")  # same size
    os.utime(note, ns=(st.st_atime_ns, st.st_mtime_ns))                    # and the time OneDrive kept
    cached = next(s for s in hw(actions.state(root))["subs"] if s["id"] == "0001")["comments"]
    fresh = next(s for s in hw(actions.refresh(root)["state"])["subs"] if s["id"] == "0001")["comments"]
    assert (first, cached, fresh) == (["aaaa"], ["aaaa"], ["bbbb"])


def test_refresh_passes_on_what_is_wrong_with_onedrive(root, server, monkeypatch):
    monkeypatch.setattr(onedrive_check, "status", lambda root, folders: {
        "synced": True, "running": False, "started": True, "signin": True, "pending": 2,
        "pendingFiles": [f"{COURSE}/{HW}/1 - Submissions to grade/0004.pdf"]})
    st, rep = call(server, "POST", "/api/refresh", {}, HDR)
    assert st == 200
    assert rep["onedrive"]["signin"] is True and rep["onedrive"]["started"] is True and rep["onedrive"]["pending"] == 2


def test_refresh_needs_the_sites_header(root, server):
    assert call(server, "POST", "/api/refresh", {})[0] == 403


@pytest.mark.parametrize("platform, how", [("win32", "חיבור OneDrive BGU"), ("darwin", "מסרגל התפריטים")])
def test_refresh_says_how_to_reconnect_when_the_folder_cannot_be_read(root, server, monkeypatch, platform, how):
    def unreadable(_root):
        raise OSError(362, "The cloud file provider is not running")
    monkeypatch.setattr(folder_view, "courses", unreadable)
    monkeypatch.setattr(actions.sys, "platform", platform)  # the Windows shortcut exists only on Windows
    st, rep = call(server, "POST", "/api/refresh", {}, HDR)
    assert st == 503
    assert "The cloud file provider is not running" in rep["error"] and how in rep["error"]


# ---------- onedrive_check.status ----------

class FakeCloud:
    def __init__(self, synced=True, not_uploaded=(), connected=True):
        self._synced, self.not_uploaded, self._connected = synced, set(not_uploaded), connected

    def connected(self, folder):
        return self._connected

    def synced(self, folder):
        return self._synced

    def in_sync(self, file):
        return file.name not in self.not_uploaded


def dirs(root):
    return actions._watched_dirs(root)


def test_status_counts_files_onedrive_has_not_uploaded_yet(root, monkeypatch):
    monkeypatch.setattr(onedrive_check, "_cloud_files", lambda: FakeCloud(not_uploaded={"0002.pdf", "0002-2.pdf"}))
    od = real_status(root, dirs(root))
    assert od["synced"] is True and od["pending"] == 2
    assert sorted(od["pendingFiles"]) == [f"{COURSE}/{HW}/{paths.TO_GRADE}/0002-2.pdf", f"{COURSE}/{HW}/{paths.TO_GRADE}/0002.pdf"]


def test_status_starts_onedrive_when_it_is_not_running(root, monkeypatch):
    started = []
    monkeypatch.setattr(onedrive_check, "_cloud_files", lambda: FakeCloud())
    monkeypatch.setattr(onedrive_check, "running", lambda: False)
    monkeypatch.setattr(onedrive_check, "start", lambda: started.append(1) or True)
    assert real_status(root, dirs(root))["started"] is True and started == [1]
    assert real_status(root, dirs(root), start_if_stopped=False)["started"] is False and started == [1]


def test_status_of_a_local_copy_checks_nothing_else(root, monkeypatch):
    monkeypatch.setattr(onedrive_check, "_cloud_files", lambda: FakeCloud(synced=False))
    monkeypatch.setattr(onedrive_check, "running", lambda: pytest.fail("a local copy has nothing to do with OneDrive"))
    assert real_status(root, dirs(root)) == {"synced": False, "connected": None, "running": None, "started": False,
                                             "signin": None, "pending": None, "pendingFiles": []}


@pytest.mark.parametrize("link", [True, False, None])
def test_a_running_onedrive_that_did_not_connect_the_folder_is_said(root, server, monkeypatch, link):
    """2026-12-31: OneDrive.exe ran (the personal one too), the folder was disconnected, and the site said all is well."""
    monkeypatch.setattr(onedrive_check, "_cloud_files", lambda: FakeCloud(connected=link))
    assert real_status(root, dirs(root))["connected"] is link
    assert call(server, "GET", "/api/changes")[1]["oneDriveConnected"] is link  # with no click on "sync"


@pytest.mark.parametrize("provider, expected", [(0x0, False), (0x1, True), (0x8, True), (0x10, True), (0x20, True),
                                                (0x40, False), (0xC0000001, False), (0xC0000002, False)])
def test_connected_reads_the_provider_status_windows_keeps(provider, expected):
    cloud = onedrive_check._CloudFiles.__new__(onedrive_check._CloudFiles)
    cloud.buf, cloud.n = ctypes.create_string_buffer(64), ctypes.c_ulong()

    class Dll:
        hr = 0

        def CfGetSyncRootInfoByPath(self, path, kind, buf, size, n):
            assert kind == 2
            buf[0:4] = provider.to_bytes(4, "little")
            return self.hr
    cloud.cf = Dll()
    assert cloud.connected("x") is expected
    Dll.hr = -2147024496  # not a OneDrive folder
    assert cloud.connected("x") is None


def test_onedrive_is_not_started_as_a_child_of_the_server(monkeypatch, tmp_path):
    """Stopping the server with everything it started (taskkill /T) closed OneDrive in the middle of a sync."""
    seen, exe = [], tmp_path / "OneDrive.exe"
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(onedrive_check, "exe", lambda: exe)
    monkeypatch.setattr(onedrive_check.subprocess, "Popen", lambda args, **kw: seen.append(args))
    assert real_start() is True and seen == [["explorer.exe", str(exe)]]


@pytest.mark.parametrize("out, code, expected", [
    ("Event[0]:\n  Description: Error: 0xCAA2000C ... AADSTS50076: Due to a configuration change made by your administrator", 0, True),
    ("Event[0]:\n  Description: Error: 0xCAA70004 The server or proxy was not found.", 0, False),
    ("", 0, False),
    ("Failed to read", 15, None),
])
def test_needs_signin_looks_for_the_mfa_error_in_the_aad_log(monkeypatch, out, code, expected):
    seen = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(onedrive_check, "_run", lambda args, timeout=15: seen.append(args) or subprocess.CompletedProcess(args, code, out, ""))
    assert real_needs_signin() is expected
    assert seen[0][:3] == ["wevtutil", "qe", onedrive_check.AAD_LOG]
    assert f"timediff(@SystemTime) <= {onedrive_check.SIGNIN_MINUTES * 60_000}" in seen[0][3]


@pytest.mark.skipif(sys.platform != "win32", reason="the Cloud Files API is Windows only")
def test_a_temp_folder_is_not_a_onedrive_folder(tmp_path):
    cloud = onedrive_check._CloudFiles()
    (tmp_path / "x.txt").write_text("x")
    assert cloud.synced(tmp_path) is False
    assert cloud.in_sync(tmp_path / "missing.txt") is None
