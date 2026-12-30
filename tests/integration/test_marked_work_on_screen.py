"""The review screen of the new interface shows a work as the student gets it: the pages of the marked PDF, and where every
note stands on them, also after a person moved one (dashboard/new_marked.py, grading/grade_edit.py)."""
from __future__ import annotations

from urllib.parse import quote

import pymupdf

from dashboard import actions
from grading import grade as grading
from moodle import paths
from tests.grading.test_grade import COURSE, HW, no_real_claude, root  # noqa: F401  (fixtures)
from tests.grading.test_grade_edit import FULL, graded
from tests.integration.test_grading_in_the_dashboard import call, server  # noqa: F401  (fixtures)
from tests.integration.test_manual_review_screen import get_raw

Q = f"course={quote(COURSE)}&assignment={quote(HW)}&number=0001"


def info(server) -> dict:
    st, out = call(server, "GET", f"/api/new/marked?{Q}")
    assert st == 200, out
    return out


def save(server, marks: list) -> dict:
    st, out = call(server, "POST", "/api/review", {"course": COURSE, "assignment": HW, "number": "0001", "points": FULL,
                                                   "comments": [], "feedback": "", "marks": marks})
    assert st == 200, out
    return out


def test_the_pages_are_the_ones_of_the_marked_file(root, server):
    a = graded(root)
    got = info(server)
    with pymupdf.open(a.dir / paths.MARKED / "0001.pdf") as doc:
        assert len(got["sizes"]) == doc.page_count and got["first"] == 1       # the grade page, then the work
        want = doc[1].get_pixmap(dpi=actions.PAGE_DPI).tobytes("jpeg", jpg_quality=80)
    st, cache, page = get_raw(server, f"/api/new/marked-page?{Q}&page=2&v={got['v']}")
    assert st == 200 and page == want and "immutable" in cache
    assert get_raw(server, f"/api/new/marked-page?{Q}&page=2&v=old")[1] == "no-store"
    assert get_raw(server, f"/api/new/marked-page?{Q}&page=99&v={got['v']}")[0] == 404
    # the spots are the ones the grading wrote, of a file nobody saved yet
    (mark,) = grading.read_notes(a.dir, "0001")["marks"]
    assert got["spots"] == {"0": mark["note"]} and got["moves"] is True and got["boxes"] is True


def test_after_a_save_the_new_file_and_the_new_spots_are_shown(root, server):
    a = graded(root)
    before = info(server)
    (m,) = grading.read_notes(a.dir, "0001")["marks"]
    box = {k: m[k] for k in ("x0", "y0", "x1", "y1")}
    out = save(server, [{"i": 0, **box, "was": list(box.values()), "at": [1040, 700, 1380, 760]}])
    assert out["marks_moved"] == 1 and out["sub"]["marks"][0]["at"] == [1040, 700, 1380, 760]
    after = info(server)
    assert after["v"] != before["v"]
    share = after["shares"][m["page"]]
    assert 0.6 < share < 0.8                                                    # the page got a margin for it
    x0, y0, x1, _ = after["spots"]["0"]
    assert x0 >= share * 1000 and abs(x1 - 1380 * share) < 8 and abs(y0 - 700) < 8
    # the file on the disk may be replaced while its pages were read: nothing holds it open
    (a.dir / paths.MARKED / "0001.pdf").unlink()
    assert info(server)["sizes"] == [] and get_raw(server, f"/api/new/marked-page?{Q}&page=1")[0] == 404


def test_a_work_saved_before_the_places_were_written_shows_no_spots(root, server):
    a = graded(root)
    save(server, [])
    path = grading.notes_path(a.dir, "0001")
    import json
    note = json.loads(path.read_text(encoding="utf-8"))
    assert info(server)["spots"]
    note.pop("drawn_at")
    path.write_text(json.dumps(note, ensure_ascii=False), encoding="utf-8")
    assert info(server)["spots"] == {}


def test_what_is_not_a_work_is_refused(root, server):
    graded(root)
    base = f"/api/new/marked?course={quote(COURSE)}&assignment={quote(HW)}"
    assert call(server, "GET", f"{base}&number=9999")[0] == 404
    assert call(server, "GET", f"{base}&number=../1")[0] == 400
    assert call(server, "GET", base)[0] == 400
    assert call(server, "GET", f"/api/new/marked?course={quote(COURSE)}&assignment=..&number=0001")[0] == 404
    assert get_raw(server, f"/api/new/marked-page?course={quote(COURSE)}&assignment={quote(HW)}&number=../1&page=1")[0] == 404
