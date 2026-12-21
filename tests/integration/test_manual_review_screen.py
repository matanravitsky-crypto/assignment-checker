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


# ---------- a smooth screen: nothing loads twice (2026-12-15) ----------
def get_raw(port, path):
    import http.client
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    conn.request("GET", path, headers={"Host": f"localhost:{port}", "X-Assignment-Checker": "1"})
    r = conn.getresponse()
    return r.status, r.getheader("Cache-Control"), r.read()


def test_a_save_answers_with_the_row_of_that_work_so_the_site_need_not_load_everything(root, server):
    graded(root)
    body = {"course": COURSE, "assignment": HW, "number": "0001", "points": FULL, "comments": [], "feedback": "יפה",
            "reason": "ערעור"}
    st, out = call(server, "POST", "/api/review", body)
    (sub,) = [s for s in actions.state(root)["assignments"][0]["subs"] if s["id"] == "0001"]
    assert st == 200 and out["grade"] == 100 and out["sub"] == sub
    assert sub["score"] == 100 and sub["approved"] and sub["q"] == FULL
    assert actions.sub_view(root, COURSE, HW, "9999") is None


def test_a_drawn_page_is_kept_on_this_computer_and_the_browser_may_keep_it(root, server, monkeypatch):
    from moodle import paths
    graded(root)
    st, info = call(server, "GET", f"/api/pages?{Q}&number=0001")
    v = info["v"]
    st, cache, first = get_raw(server, f"/api/page?{Q}&number=0001&page=1&v={v}")
    assert st == 200 and first[:2] == b"\xff\xd8" and "immutable" in cache and "private" in cache
    # an old site (no v), or a v of the submission as it was: the answer may not be kept
    assert get_raw(server, f"/api/page?{Q}&number=0001&page=1")[1] == "no-store"
    assert get_raw(server, f"/api/page?{Q}&number=0001&page=1&v=other")[1] == "no-store"
    kept = paths.work_dir() / paths.PAGE_CACHE / v
    assert (kept / "1.jpg").read_bytes() == first and root not in kept.parents   # never in the shared folder
    # the second time nothing is built or drawn
    real = grading.submission_pdf
    monkeypatch.setattr(grading, "submission_pdf", lambda files: 1 / 0)
    actions._docs.clear()
    assert get_raw(server, f"/api/page?{Q}&number=0001&page=1&v={v}")[2] == first
    again = call(server, "GET", f"/api/pages?{Q}&number=0001")[1]
    assert {k: again[k] for k in ("pages", "sizes", "v")} == {k: info[k] for k in ("pages", "sizes", "v")} and again["ready"] >= 1
    monkeypatch.setattr(grading, "submission_pdf", real)
    assert get_raw(server, f"/api/page?{Q}&number=0001&page=99")[0] == 404
    # the student's file changed: another v, so no page of the old file is shown
    f = root / COURSE / HW / paths.TO_GRADE / "0001.pdf"
    f.write_bytes((root / COURSE / HW / paths.TO_GRADE / "0002.pdf").read_bytes() + b"\n")
    assert call(server, "GET", f"/api/pages?{Q}&number=0001")[1]["v"] != v


def test_the_state_sends_again_only_an_assignment_that_changed(root, server):
    a = graded(root)
    full = actions.state(root)["assignments"]
    have = {x["id"]: x["sig"] for x in full if x.get("sig")}
    assert have and all(x == {"id": x["id"], "sig": have[x["id"]], "same": True}
                        for x in actions.state(root, have)["assignments"] if x["id"] in have)
    # through the server, as the site asks
    st, out = call(server, "GET", "/api/state?have=" + ",".join(f"{k}:{v}" for k, v in have.items()))
    assert st == 200 and [x.get("same") for x in out["assignments"] if x["id"] in have] == [True] * len(have)
    # a grade changed: that assignment comes whole, with what changed
    grading.save_review(a.dir, "0001", FULL, [], "", by="dana (PC)", reason="ערעור")
    (again,) = [x for x in actions.state(root, have)["assignments"] if x["folder"] == HW]
    assert "same" not in again and again["sig"] != have[again["id"]]
    assert [s["score"] for s in again["subs"] if s["id"] == "0001"] == [100]
    # "סנכרון" reads everything again
    actions.forget_views()
    assert actions._views == {} and actions.state(root)["assignments"][0]["subs"]


def test_after_a_restart_an_unchanged_assignment_comes_from_the_disk_not_built_again(root, monkeypatch):
    """אחרי הפעלה מחדש (הזיכרון ריק) מטלה שלא השתנתה נקראת מהעותק בתיקיית העבודה המקומית, בלי חצי דקה של בנייה."""
    import time
    graded(root)
    first = actions.state(root)
    for _ in range(50):   # העותק נכתב ברקע
        if list((actions.paths.work_dir() / actions.paths.VIEW_CACHE).glob("*.json")):
            break
        time.sleep(0.1)
    actions._views.clear()   # כמו מערכת שעלתה מחדש
    built = []
    real = actions._assignment_view
    monkeypatch.setattr(actions, "_assignment_view", lambda *a, **k: built.append(1) or real(*a, **k))
    again = actions.state(root)
    assert built == [] and again["assignments"] == first["assignments"]
    actions.forget_views()   # "סנכרון": בונה מחדש, גם בלי העותק
    actions.state(root)
    assert built == [1]


def test_warming_ahead_never_builds_in_the_request_and_says_when_pages_are_ready(root, server):
    """חימום (ahead=1) של עבודה שעוד לא נפתחה לא בונה בבקשה עצמה (זה תפס את הנעילה, ומעבר לעבודה הבאה חיכה): השרת
    עונה pending ובונה ברקע, ואחר כך ready אומר כמה עמודים כבר מצוירים."""
    import time
    graded(root)
    st, first = call(server, "GET", f"/api/pages?{Q}&number=0002&ahead=1")
    assert st == 200 and first.get("pending") and first["pages"] == 0
    for _ in range(100):
        st, info = call(server, "GET", f"/api/pages?{Q}&number=0002&ahead=1")
        if not info.get("pending") and info["ready"] == info["pages"] > 0:
            break
        time.sleep(0.1)
    assert not info.get("pending") and info["ready"] == info["pages"] > 0
