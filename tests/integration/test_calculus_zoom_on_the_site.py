"""The site grades an assignment with a sheet of its own (calculus) with the zoom pass (31.12)."""
from types import SimpleNamespace

from dashboard import actions
from grading import grade, locate


def test_the_site_runs_the_zoom_pass_for_a_sheet_of_its_own_and_for_no_other(tmp_path, monkeypatch):
    # 31.12: start_grading passes an ask of its own, so grade_assignment never built the zoom pass
    got = {}

    def grade_assignment(a_dir, todo, **kw):
        got.update(kw)
        return actions.grading.GradeReport(total=len(todo))

    monkeypatch.setattr(actions, "find_assignment", lambda *a: SimpleNamespace(dir=tmp_path))
    monkeypatch.setattr(actions.grading, "require_rubric", lambda c: None)
    monkeypatch.setattr(actions.grading, "claude_ask", lambda *a: "zoom" if a else "grade")
    monkeypatch.setattr(grade, "claude_ask", lambda *a: "zoom" if a else "grade")
    monkeypatch.setattr(locate, "enabled", lambda: True)
    monkeypatch.setattr(actions.grading, "grade_assignment", grade_assignment)
    monkeypatch.setattr(actions, "_job", actions.GradeJob())
    for sheet, zoom in (("calculus", "zoom"), ("", None)):
        got.clear()
        monkeypatch.setattr(actions.grading, "load_context", lambda *a, **k: SimpleNamespace(sheet=sheet))
        actions.start_grading(tmp_path, "c", "a", ["0001"], wait=True)
        assert got["ask"] == "grade" and got.get("locate_ask") == zoom
