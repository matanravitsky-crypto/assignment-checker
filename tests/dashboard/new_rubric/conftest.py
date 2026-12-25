"""The rubric screen's fixtures: a draft of the test assignment, a fake Claude, a PDF build that needs no TeX."""
from __future__ import annotations

import json
import threading

import pytest

from dashboard import new_jobs, new_rubric_jobs
from moodle import paths
from rubric import draft
from tests.dashboard.helpers import COURSE, HW
from tests.dashboard.new_rubric.helpers import Render, _md_for, _pdf, rubric_of, set_points


@pytest.fixture(autouse=True)
def empty_registry():
    new_jobs._jobs.clear()
    new_jobs._ids.clear()
    yield
    for job in list(new_jobs._jobs.values()):
        job.stop.set()
    new_jobs._jobs.clear()
    new_jobs._ids.clear()


@pytest.fixture
def a_dir(root):
    return root / COURSE / HW


@pytest.fixture
def draft_for_hw(tmp_path, a_dir):
    """A draft folder for the test assignment: its labels, a rendered Rubric.md and a PDF."""
    info = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    labels = ["דף קבוצות 11", "דף קבוצות 12", "דף מספרים מרוכבים 6", "דף מספרים מרוכבים 7", "דף מספרים מרוכבים 8"]
    d = tmp_path / "draft"
    d.mkdir()
    r = {"course": "x", "max_grade": 100, "questions": [{"n": l, "points": 20, "sections": [
        {"letter": "א", "points": 20, "title": "t", "answer": "a", "steps": [{"desc": "s", "points": 20}], "errors": []}]} for l in labels]}
    (d / "rubric.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    (d / "Rubric.md").write_text(_md_for({l: 20 for l in labels}), encoding="utf-8")
    _pdf(d / "Rubric.pdf")
    (d / "Rubric PDF changelog.md").write_text("סבב 1: נבנה\n", encoding="utf-8")
    assert info["questions"]
    return d


@pytest.fixture
def render(monkeypatch):
    from rubric import pdf
    fake = Render()
    monkeypatch.setattr(pdf, "render", fake)
    return fake


@pytest.fixture
def hw_draft(a_dir, render):
    """A built draft for the test assignment (the details give each label 20 points), rendered from its rubric.json."""
    set_points(a_dir)
    r = rubric_of()
    sha = draft.save_rubric(a_dir, r)
    render(r, draft.draft_dir(a_dir))
    draft.write_state(a_dir, kind="built", step="approve", by="מתן", opened_at="2026-12-23T09:00:00", rendered_from=sha)
    return r


@pytest.fixture
def patch_script(monkeypatch):
    """The dashboard tests start no process (conftest), so apply_patches.py runs in this one: the skill's own `apply` and
    validator on the same file the real run reads and writes (the test server's tests/new_ui/serve.py does the same; a dashboard
    test cannot import it, test_modularity). tests/rubric/test_patches.py runs the real script."""
    import subprocess
    from pathlib import Path
    from rubric import skill
    real = skill.run_script

    def run(name, *args, **kw):
        if name != "apply_patches":
            return real(name, *args, **kw)
        src, pfile = Path(args[0]), Path(args[1])
        r = json.loads(src.read_text(encoding="utf-8-sig"))
        try:
            lines = skill.load("apply_patches").apply(r, json.loads(pfile.read_text(encoding="utf-8")))
        except SystemExit as e:
            return subprocess.CompletedProcess(args, 1, "", str(e.code))
        bad = skill.load("validate_rubric").problems(r)
        if bad:
            return subprocess.CompletedProcess(args, 1, "\n".join(bad), "לא נכתב: המחוון אחרי התיקונים לא עובר את הבדיקה")
        src.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        return subprocess.CompletedProcess(args, 0, "\n".join(lines) + "\nOK", "")
    monkeypatch.setattr(skill, "run_script", run)


@pytest.fixture
def fake_claude(monkeypatch):
    """new_rubric_jobs.role is what a build job calls: the fake of tests/fakes.py, which records the thread of every call and waits
    at `hold` (a threading.Event) while it is cleared, so a test can look at a build that is in the middle."""
    from tests import fakes

    class Fake:
        calls: list = []
        threads: set = set()
        hold = threading.Event()
        fail = None

        def __call__(self, prompt, inputs, schema, **kw):
            self.threads.add(threading.get_ident())
            self.calls.append(sorted(schema.get("properties", {})))
            self.hold.wait(20)
            if self.fail is not None:
                raise self.fail
            return fakes.fake_role(prompt, inputs, schema, **kw)
    fake = Fake()
    fake.calls, fake.threads, fake.hold = [], set(), threading.Event()
    fake.hold.set()
    monkeypatch.setattr(new_rubric_jobs, "role", fake)
    return fake


@pytest.fixture
def fake_round(monkeypatch):
    """The same fake Claude of a build (new_rubric_jobs.role), recording the threads, with `hold` to look at a round in the middle."""
    from tests import fakes

    class Fake:
        threads: set = set()
        calls: list = []
        hold = threading.Event()

        def __call__(self, prompt, inputs, schema, **kw):
            self.threads.add(threading.get_ident())
            self.calls.append(sorted(schema.get("properties", {})))
            self.hold.wait(20)
            return fakes.fake_role(prompt, inputs, schema, **kw)
    fake = Fake()
    fake.threads, fake.calls, fake.hold = set(), [], threading.Event()
    fake.hold.set()
    monkeypatch.setattr(new_rubric_jobs, "role", fake)
    return fake


@pytest.fixture
def importable(a_dir):
    set_points(a_dir)
    return a_dir
