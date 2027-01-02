"""A long run keeps the computer awake and waits for the files OneDrive has not brought yet (31.12.2026)."""
import ctypes
import os
import threading

import pytest

from grading import awake, grade as grading
from tests.grading.test_grade import FakeClaude, asg, root  # noqa: F401


@pytest.fixture
def cloud(monkeypatch):
    """number of failed reads left per file name; a read of such a file raises as Windows does for a file it cannot bring."""
    left, real = {}, awake._read

    def read(f):
        if left.get(f.name, 0) > 0:
            left[f.name] -= 1
            raise OSError(22, "The cloud operation was unsuccessful")
        real(f)
    monkeypatch.setattr(awake, "_read", read)
    return left


def test_a_file_that_comes_late_is_waited_for(tmp_path, cloud):
    f = tmp_path / "0001.pdf"
    f.write_bytes(b"x")
    cloud["0001.pdf"] = 3
    waited = []
    assert awake.missing([f], waited.append) == [] and waited == list(awake.WAITS_S[:3])


def test_one_that_never_comes_is_named_and_a_stop_ends_the_wait(tmp_path, cloud):
    f = tmp_path / "0001.pdf"
    f.write_bytes(b"x")
    cloud["0001.pdf"] = 99
    waited = []
    assert awake.missing([f], waited.append) == ["0001.pdf"] and waited == list(awake.WAITS_S)
    waited.clear()
    assert awake.missing([f], lambda s: waited.append(s) or True) == ["0001.pdf"] and len(waited) == 1
    assert awake.missing([tmp_path / "gone.pdf"], waited.append) == [] and len(waited) == 1


def test_a_run_grades_a_late_file_and_says_what_happened_to_one_that_never_came(root, cloud, monkeypatch):  # noqa: F811
    monkeypatch.setattr(awake.missing, "__defaults__", (None, (0, 0)))
    a = asg(root)
    cloud.update({"0001.pdf": 2, "0002.pdf": 99})
    rep = grading.grade_assignment(a.dir, ask=FakeClaude(), parallel=1)
    assert "0001" in rep.graded and list(rep.failed) == ["0002"]
    assert "OneDrive" in rep.failed["0002"] and "0002" in grading.pending(a.dir)


def test_a_run_stopped_while_it_waits_does_not_mark_the_work_as_failed(root, cloud):  # noqa: F811
    a, stop = asg(root), threading.Event()
    cloud.update({f"{i:04d}.pdf": 99 for i in range(1, 9)})
    threading.Timer(0.5, stop.set).start()
    rep = grading.grade_assignment(a.dir, ask=FakeClaude(), parallel=1, stop=stop)
    assert not rep.failed and len(rep.stopped) == rep.total


@pytest.mark.skipif(os.name != "nt", reason="Windows' own request")
def test_the_computer_is_kept_awake_only_during_the_run(monkeypatch):
    asked = []

    class Kernel:
        def SetThreadExecutionState(self, flags):
            asked.append(flags)
    monkeypatch.setattr(ctypes, "windll", type("W", (), {"kernel32": Kernel()})())
    with pytest.raises(ValueError), awake.stay_awake():
        assert asked == [0x80000001]
        raise ValueError
    assert asked == [0x80000001, 0x80000000]
