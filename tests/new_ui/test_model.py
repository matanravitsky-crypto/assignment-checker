"""website/new/model.js is pure logic; its tests run in Node (tests/new_ui/model_test.js)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="needs Node.js")

ROOT = Path(__file__).resolve().parents[2]


def test_model_js_passes_its_node_tests():
    r = subprocess.run([NODE, str(ROOT / "tests" / "new_ui" / "model_test.js")], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", timeout=120, check=False)
    assert r.returncode == 0, r.stdout + r.stderr


def test_api_js_passes_its_node_tests():
    r = subprocess.run([NODE, str(ROOT / "tests" / "new_ui" / "api_test.js")], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", timeout=120, check=False)
    assert r.returncode == 0, r.stdout + r.stderr
