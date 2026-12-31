"""What a long grading run needs from the computer: to stay awake, and the submissions to be on it.

31.12.2026: a laptop went to sleep in the middle of a run of about 130 works. When it woke, OneDrive could not bring files
yet, and 85 submissions that were only in the cloud failed one after the other, a second each, as if they were broken."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

_ES_CONTINUOUS, _ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
WAITS_S = (2, 5, 10, 20, 30, 60, 60)   # between the tries to read a file OneDrive does not bring: about three minutes


@contextmanager
def stay_awake():
    """The computer does not fall asleep by itself while this is open; the screen still turns off. A closed lid, the power
    button and an empty battery still put it to sleep. On Windows the request belongs to the thread that made it. Never
    raises: a computer that refuses grades as before."""
    helper = None
    try:
        if os.name == "nt":
            ctypes.windll.kernel32.SetThreadExecutionState(_ES_CONTINUOUS | _ES_SYSTEM_REQUIRED)
        elif sys.platform == "darwin":
            helper = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
    except (OSError, AttributeError):
        pass
    try:
        yield
    finally:
        try:
            if os.name == "nt":
                ctypes.windll.kernel32.SetThreadExecutionState(_ES_CONTINUOUS)
            elif helper is not None:
                helper.terminate()
                helper.wait(5)
        except (OSError, AttributeError, subprocess.SubprocessError):
            pass


def _read(f: Path) -> None:
    """Reads the file to its end: that is what makes OneDrive bring one that is only in the cloud."""
    with open(f, "rb") as fh:
        while fh.read(1 << 20):
            pass


def missing(files: list[Path], wait=None, waits=WAITS_S) -> list[str]:
    """The names of the files that cannot be read, after waiting for OneDrive to bring them. [] = all of them are here.
    `wait(seconds)` returns True to give up (the run was stopped). A file that is not in the folder is not waited for."""
    left = list(files)
    for pause in (*waits, None):
        still = []
        for f in left:
            try:
                _read(f)
            except FileNotFoundError:
                continue   # gone, not waiting in the cloud: whoever opens it says so
            except OSError:
                still.append(f)
        left = still
        if not left or pause is None:
            break
        if (wait or time.sleep)(pause):
            break
    return [f.name for f in left]
