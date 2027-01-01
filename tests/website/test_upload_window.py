"""The screens of the upload window (website/upload-window.js), in Node without a browser."""
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="Node is not on this computer")
def test_the_window_shows_what_the_server_says():
    here = Path(__file__).parent
    r = subprocess.run([NODE, str(here / "upload_window_test.mjs")], capture_output=True, text=True, encoding="utf-8",
                       timeout=60, check=False)
    assert r.returncode == 0 and "all passed" in r.stdout, r.stdout + r.stderr
