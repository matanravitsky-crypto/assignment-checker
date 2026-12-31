"""dashboard/keeper.py: the server comes back at once after it stops to take an update, with the new code, the settings of
now, and everyone still signed in. Any other end is a real end, as before."""
from __future__ import annotations

import sys

import pytest

from dashboard import __main__ as cli, keeper, updater, web_server


def _calls(*codes):
    left, seen = list(codes), []

    def call(cmd, **kw):
        seen.append((cmd, kw))
        code = left.pop(0)
        if isinstance(code, BaseException):
            raise code
        return code
    return call, seen


def test_a_server_that_stops_to_update_starts_again_at_once():
    call, seen = _calls(keeper.RESTART, keeper.RESTART, 0)
    assert keeper.run([], {"PATH": "x"}, call=call) == 0
    assert [c[0] for c in seen] == [[sys.executable, "-m", "dashboard", "serve"]] + \
        [[sys.executable, "-m", "dashboard", "serve", "--no-open"]] * 2  # the browser opens once
    assert all(kw["env"] == {"PATH": "x", keeper.MARK: "1"} and kw["cwd"] == keeper.REPO for _, kw in seen)


@pytest.mark.parametrize("code", [0, 1, -1])
def test_any_other_end_is_an_end(code):
    """A crash goes on to autostart.vbs / the LaunchAgent and the whole start.bat, as it always did."""
    call, seen = _calls(code)
    assert keeper.run(["--no-open"], {}, call=call) == code and len(seen) == 1


def test_ctrl_c_ends_quietly():
    call, _ = _calls(KeyboardInterrupt())
    assert keeper.run([], {}, call=call) == 0


def test_a_new_library_is_installed_before_the_server_starts(tmp_path, monkeypatch):
    monkeypatch.setattr(keeper, "REPO", tmp_path)
    needs = tmp_path / "requirements.txt"
    needs.write_text("a")
    order = []

    def call(cmd, **kw):
        order.append("serve")
        if len(order) == 1:
            return keeper.RESTART       # an update that needs nothing new
        if order.count("serve") == 2:
            needs.write_text("a\nb")
            return keeper.RESTART
        return 0
    keeper.run([], {}, call=call, install=lambda: order.append("install"))
    assert order == ["serve", "serve", "install", "serve"]


def test_the_mark_is_read_once(monkeypatch):
    monkeypatch.setenv(keeper.MARK, "1")
    assert keeper.kept() and not keeper.kept()  # what the server runs does not inherit it


def _serve(monkeypatch, argv, code=0):
    """`python -m dashboard <argv>` with no real server: (exit code, what ran)."""
    ran = {}
    monkeypatch.setattr(web_server, "serve", lambda *a: ran.update(served=a) or code)
    monkeypatch.setattr(keeper, "run", lambda args, env: ran.update(kept=args, env=env) or 0)
    monkeypatch.setattr(keeper, "leave_soon", lambda: ran.update(leaving=True))
    return cli.main(argv), ran


def test_the_usual_port_runs_under_the_keeper(monkeypatch):
    monkeypatch.delenv(keeper.MARK, raising=False)
    monkeypatch.setattr(cli.cfg, "load_env", lambda: monkeypatch.setenv("FROM_ENV_FILE", "as it was at boot"))
    _, ran = _serve(monkeypatch, ["serve", "--no-open"])
    assert ran["kept"] == ["--no-open"] and "served" not in ran
    # .env is read by each server for itself: a name changed in the site since then is not put back at the next update
    assert "FROM_ENV_FILE" not in ran["env"]


def test_under_the_keeper_the_server_itself_runs(monkeypatch):
    monkeypatch.setenv(keeper.MARK, "1")
    code, ran = _serve(monkeypatch, ["serve", "--no-open"], code=keeper.RESTART)
    assert code == keeper.RESTART and ran == {"served": (updater.WATCHED_PORT, False, True), "leaving": True}


def test_a_test_server_on_another_port_has_no_keeper(monkeypatch):
    monkeypatch.delenv(keeper.MARK, raising=False)
    _, ran = _serve(monkeypatch, ["serve", "--port", "8790", "--no-open"])
    assert ran == {"served": (8790, False, False)}
