"""The page of website/new/: its logic (model/), its talk to the server (api.js), what is written in its screens and how its
files are put together. The tests are modules like the page itself and run in Node: every *_test.mjs of this folder."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="needs Node.js")

ROOT = Path(__file__).resolve().parents[2]



HERE = Path(__file__).resolve().parent
FILES = sorted(p.relative_to(HERE).as_posix() for p in HERE.rglob("*_test.mjs"))


def test_every_file_of_the_logic_has_its_tests():
    model = ROOT / "website" / "new" / "model"
    written = {p.relative_to(model).with_suffix("").as_posix() for p in model.rglob("*.js")} - {"index"}
    tested = {f.removeprefix("model/").removesuffix("_test.mjs") for f in FILES if f.startswith("model/")}
    assert tested == written, "a file of model/ and its tests have the same name: model/x.js, tests/new_ui/model/x_test.mjs"


@pytest.mark.parametrize("file", FILES)
def test_the_page_passes_its_node_tests(file):
    r = subprocess.run([NODE, str(HERE / file)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120, check=False)
    assert r.returncode == 0 and "all passed" in r.stdout, "\n".join(x for x in r.stdout.splitlines() if not x.startswith("ok  ")) + r.stderr
