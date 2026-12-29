"""The first read of the shared folder after the system starts (Noa, 2026-12-29: the site looked stuck after an update).
It begins at the start, a page that opens meanwhile waits for it and does not read again, and its files are read several
at once with the same answer."""
from __future__ import annotations

import hashlib
import json
import threading

from dashboard import actions
from moodle import paths
from tests.dashboard.test_dashboard import COURSE, HW, hw


def _checked(a_dir, n=20):
    """n works with notes, a marked file and a row in the upload log; the marked file of the last one changed since."""
    rows = ["number,file,sha256,zip,uploaded_at,by"]
    key = (a_dir / paths.KEY).read_text(encoding="utf-8-sig").splitlines()
    (a_dir / paths.NOTES).mkdir(exist_ok=True)
    (a_dir / paths.MARKED).mkdir(exist_ok=True)
    (a_dir / paths.UPLOAD).mkdir(exist_ok=True)
    for i in range(101, 101 + n):
        num, data = f"{i:04d}", f"marked {i}".encode()
        (a_dir / paths.TO_GRADE / f"{num}.pdf").write_bytes(b"%PDF")
        (a_dir / paths.MARKED / f"{num}.pdf").write_bytes(data)
        (a_dir / paths.NOTES / f"{num}.json").write_text(json.dumps({"comments": [f"c{i}"]}), encoding="utf-8")
        sha = hashlib.sha256(data if i < 100 + n else b"before").hexdigest()
        rows.append(f"{num},{num}.pdf,{sha},z.zip,2026-12-01T10:00:00,x")
        key.append(",".join({"number": num, "anon_file": f"{num}.pdf", "participant_id": str(9000 + i)}.get(c, "x")
                            for c in key[0].split(",")))
    (a_dir / paths.UPLOAD / "Upload log.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    (a_dir / paths.KEY).write_text("\n".join(key) + "\n", encoding="utf-8-sig")


def _fresh():
    actions.forget_views()
    actions._notes.clear()
    actions._hashes.clear()


def _subs(root):
    return hw(actions.state(root))["subs"]


def test_files_read_ahead_give_the_same_answer(root, monkeypatch):
    _checked(root / COURSE / HW)
    _fresh()
    ahead = _subs(root)
    _fresh()
    monkeypatch.setattr(actions, "_read_ahead", lambda *a: None)
    assert ahead == _subs(root)
    mine = {s["id"]: s for s in ahead if s["id"] > "0100"}
    assert mine["0101"]["status"] == "returned" and mine["0101"]["comments"] == ["c101"]
    assert mine["0120"]["status"] == "graded"          # changed since it went up


def test_the_read_ahead_fills_the_caches_and_a_second_one_reads_nothing(root, monkeypatch):
    a_dir = root / COURSE / HW
    _checked(a_dir)
    _fresh()
    from grading import grade
    stats = actions.dir_stats(a_dir / paths.MARKED), actions.dir_stats(a_dir / paths.NOTES)
    actions._read_ahead(a_dir, grade.marked_files(a_dir), *stats)
    assert len(actions._notes) == 20 and len(actions._hashes) == 20
    monkeypatch.setattr(actions, "ThreadPoolExecutor", None)      # would raise if there were anything to read
    actions._read_ahead(a_dir, grade.marked_files(a_dir), *stats)


def test_a_page_that_opens_during_the_first_read_waits_for_it(root, monkeypatch):
    _fresh()
    real, builds, inside, go = actions._assignment_view, [], threading.Event(), threading.Event()

    def slow(*a, **k):
        builds.append(1)
        inside.set()
        assert go.wait(10)
        return real(*a, **k)
    monkeypatch.setattr(actions, "_assignment_view", slow)
    warm = actions.warm_state_soon(root)
    assert inside.wait(10)
    got = []
    page = threading.Thread(target=lambda: got.append(actions.state(root)))
    page.start()
    go.set()
    warm.join(10)
    page.join(10)
    assert got and hw(got[0]) and len(builds) == len(got[0]["assignments"])


def test_a_folder_that_cannot_be_read_does_not_stop_the_start(monkeypatch):
    monkeypatch.setattr(actions, "state", lambda root: 1 / 0)
    t = actions.warm_state_soon(None)
    t.join(5)
    assert not t.is_alive()
