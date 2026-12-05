"""The manual review screen through the server: the page sizes that keep the page from jumping, a mark a person moved,
and the question with the lecturer's solution for every part of the rubric."""
from __future__ import annotations

from urllib.parse import quote

from dashboard import actions
from grading import grade as grading
from tests.grading.test_grade import COURSE, HW, LABELS, no_real_claude, root  # noqa: F401  (fixtures)
from tests.grading.test_grade_edit import FULL, graded
from tests.integration.test_grading_in_the_dashboard import call, server  # noqa: F401  (fixtures)

Q = f"course={quote(COURSE)}&assignment={quote(HW)}"


def test_pages_come_with_their_sizes(root, server):
    graded(root)
    st, out = call(server, "GET", f"/api/pages?{Q}&number=0001")
    assert st == 200 and out["pages"] == len(out["sizes"]) >= 1
    assert all(len(s) == 2 and s[0] > 0 and s[1] > 0 for s in out["sizes"])


def test_a_moved_mark_goes_through_the_server_into_the_notes_and_the_state(root, server):
    a = graded(root)
    body = {"course": COURSE, "assignment": HW, "number": "0001", "points": FULL, "comments": [], "feedback": "",
            "reason": "הסימון לא במקום", "marks": [{"i": 0, "x0": 150, "y0": 300, "x1": 700, "y1": 380}]}
    st, out = call(server, "POST", "/api/review", body)
    assert st == 200 and out["marks_moved"] == 1
    mark = grading.read_notes(a.dir, "0001")["marks"][0]
    assert (mark["x0"], mark["y0"], mark["x1"], mark["y1"], mark["fixed"]) == (150, 300, 700, 380, True)
    # the site gets the new place, with the part and the points of every mark
    (sub,) = [s for s in actions.state(root)["assignments"][0]["subs"] if s["id"] == "0001"]
    assert sub["marks"][0]["x0"] == 150 and {"part", "deduct", "text", "page"} <= set(sub["marks"][0])
    st, out = call(server, "POST", "/api/review", {**body, "marks": [{"i": 9, "x0": 1, "y0": 1, "x1": 50, "y1": 50}]})
    assert st == 422 and grading.read_notes(a.dir, "0001")["marks"][0]["x0"] == 150


def test_the_reference_has_an_entry_for_every_rubric_part_even_with_no_sheet(root, server):
    graded(root)
    st, out = call(server, "GET", f"/api/reference?{Q}")
    assert st == 200 and [q["label"] for q in out["questions"]] == list(LABELS)
    assert all(set(q) == {"label", "stem", "question", "solutions", "final", "answer", "outline", "source", "edits"} for q in out["questions"])
    assert call(server, "GET", "/api/reference?course=x")[0] == 400
    assert call(server, "GET", f"/api/reference?course={quote(COURSE)}&assignment=..")[0] == 404


def test_the_team_can_write_its_own_wording_of_a_solution_and_go_back_to_the_lecturers(root, server):
    st, out = call(server, "GET", f"/api/reference?{Q}")
    label = out["questions"][0]["label"]
    assert st == 200 and out["questions"][0]["edits"] == {}
    body = {"course": COURSE, "assignment": HW, "label": label, "field": "solution", "text": "פתרון אחר: $x=1$\nשורה שנייה"}
    st, out = call(server, "POST", "/api/reference", body)
    mine = out["questions"][0]["edits"]["solution"]
    assert st == 200 and mine["text"] == "פתרון אחר: $x=1$\nשורה שנייה" and mine["at"]
    assert call(server, "GET", f"/api/reference?{Q}")[1]["questions"][0]["edits"]["solution"]["text"] == mine["text"]   # נשמר בתיקייה
    assert call(server, "POST", "/api/reference", {**body, "field": "grade"})[0] == 422        # רק השאלה, התשובה והפתרון
    assert call(server, "POST", "/api/reference", {**body, "label": "אין סעיף כזה"})[0] == 422
    assert call(server, "POST", "/api/reference", {**body, "text": 7})[0] == 422
    assert call(server, "POST", "/api/reference", {"course": COURSE})[0] == 400
    st, out = call(server, "POST", "/api/reference", {**body, "text": ""})                      # ריק: חוזרים לנוסח המרצה
    assert st == 200 and out["questions"][0]["edits"] == {}
