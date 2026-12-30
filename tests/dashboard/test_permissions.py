"""The server's gate (dashboard/permissions.py, web_server._gate): with a permissions list, every address asks who is
calling and what they may do; without one the server works as before."""
from __future__ import annotations

import base64
import json
import re
import time
from pathlib import Path

import pytest

from dashboard import actions, auth, permissions, web_server
from moodle import access, paths
from tests.dashboard import auth_key as K
from tests.dashboard.helpers import BODY, COURSE, HDR, HW, call, hw, mark
from tests.dashboard.new_rubric.helpers import Render, rubric_of, set_points
from tests.layout import DISCRETE_ID, PERIOD
from tests.dashboard.test_auth import AUD, jwks, token

# The permissions list holds a course by its NAME (it holds in every semester); requests, files and the site say the
# course ID ("2026-2027/A/Linear Algebra"): NAME for access.add/change, ID in paths and parameters.
LA, DM = paths.course_name(COURSE), "Discrete Mathematics"
DMID = DISCRETE_ID
UP = "../../.."   # from a course folder up to the data folder
ADMIN, EDITOR, VIEWER, OTHER = "admin@post.bgu.ac.il", "editor@post.bgu.ac.il", "viewer@post.bgu.ac.il", "dm@post.bgu.ac.il"
LA_FILE = f"{COURSE}/{HW}/{paths.TO_GRADE}/0001.pdf"


@pytest.fixture(autouse=True)
def fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("BODEK_LOCK_DIR", str(tmp_path / "locks"))
    monkeypatch.setattr(web_server, "_sessions", auth.Sessions())


@pytest.fixture
def team(root):
    """The lecturer is the admin; an editor of Linear Algebra who grades and reviews; a viewer of Linear Algebra with
    the defaults; and an editor of Discrete Mathematics only."""
    access.init(root, ADMIN, "מנהל")
    access.add(root, ADMIN, EDITOR, "עורכת", "editor", courses=[LA], can=["grade", "review"])
    access.add(root, ADMIN, VIEWER, "צופה", "viewer", courses=[LA])
    access.add(root, ADMIN, OTHER, "דיסקרטית", "editor", courses=[DM])
    return root


def as_(email):
    return {**HDR, permissions.HEADER: web_server._sessions.open(email)[0]}


def get(server, path, who=None):
    return call(server, "GET", path, headers=as_(who) if who else HDR)


def post(server, path, body, who=None):
    return call(server, "POST", path, body, headers=as_(who) if who else HDR)


def q(path, **extra):
    from urllib.parse import urlencode
    return path + "?" + urlencode({"course": COURSE, "assignment": HW, **extra})


# ---------- no list: as before ----------
def test_without_a_list_the_server_works_as_before(root, server):
    assert get(server, "/api/health")[1]["access"] is False
    status, st = get(server, "/api/state")
    assert status == 200 and hw(st)["subs"]
    assert get(server, "/api/file?path=" + LA_FILE.replace(" ", "%20"))[0] == 200
    assert get(server, "/api/auth")[1] == {"on": False, "clientId": auth.client_id(), "me": None, "problem": None, "conflicts": []}
    assert post(server, "/api/auth/login", {"credential": token()})[0] == 409


# ---------- a list: nobody in without signing in ----------
def test_without_signing_in_only_the_sign_in_screen_is_served(team, server):
    assert get(server, "/api/health")[1]["access"] is True
    assert get(server, "/index.html")[0] == 200 and get(server, "/app.js")[0] == 200
    auth_view = get(server, "/api/auth")[1]
    assert auth_view["on"] is True and auth_view["me"] is None
    for path in ["/api/state", "/api/changes", "/api/stats", q("/api/claims"), q("/api/pages", number="0001"),
                 "/api/file?path=" + LA_FILE.replace(" ", "%20"), "/api/sync/courses", "/api/integrity", "/api/nothing"]:
        status, body = get(server, path)
        assert status == 401 and body["signIn"] is True, path
    for path in ["/api/pull", "/api/grade", "/api/review", "/api/refresh", "/api/integrity/fix", "/api/me"]:
        assert post(server, path, BODY)[0] == 401, path
    for bad in ["", "x", "a" * 43]:
        assert call(server, "GET", "/api/state", headers={**HDR, permissions.HEADER: bad})[0] == 401


# ---------- who may call what ----------
YES, NO = True, False
#            method  path                     admin editor viewer   (editor: Linear Algebra, grade + review; viewer: defaults)
MATRIX = [("GET", "/api/state",               YES, YES, YES),
          ("GET", "/api/changes",             YES, YES, YES),
          ("GET", "/api/stats",               YES, YES, YES),
          ("GET", q("/api/report"),           YES, YES, NO),
          ("GET", q("/api/report/file"),      YES, YES, NO),
          ("GET", q("/api/pages", number="0001"), YES, YES, NO),
          ("GET", q("/api/page", number="0001", page="0"), YES, YES, NO),
          ("GET", q("/api/grade-log", number="0001"), YES, YES, NO),
          ("GET", q("/api/reference"),        YES, YES, NO),
          ("GET", "/api/file?path=" + LA_FILE.replace(" ", "%20"), YES, YES, NO),
          ("GET", q("/api/claims"),           YES, YES, NO),
          ("GET", "/api/grade",               YES, YES, NO),
          ("GET", "/api/pull",                YES, YES, NO),
          ("GET", "/api/upload",              YES, YES, NO),
          ("GET", "/api/integrity",           YES, YES, NO),
          ("GET", "/api/sync/courses",        YES, NO, NO),
          ("GET", "/api/sync/list?course=Linear%20Algebra", YES, NO, NO),
          ("GET", "/api/nothing",             YES, NO, NO),
          ("POST", "/api/refresh",            YES, YES, YES),
          ("POST", "/api/grade",              YES, YES, NO),
          ("POST", "/api/claims",             YES, YES, NO),
          ("POST", "/api/review",             YES, YES, NO),
          ("POST", "/api/tasks",              YES, YES, NO),
          ("POST", "/api/pull",               YES, NO, NO),
          ("POST", "/api/return",             YES, NO, NO),
          ("POST", "/api/upload/prepare",     YES, NO, NO),
          ("POST", "/api/upload/start",       YES, NO, NO),
          ("POST", "/api/grades/start",       YES, NO, NO),
          ("POST", "/api/official-key",       YES, NO, NO),
          ("POST", "/api/reference",          YES, NO, NO),
          ("POST", "/api/report",             YES, NO, NO),
          ("POST", "/api/report/edits",       YES, NO, NO),
          ("POST", "/api/integrity/fix",      YES, NO, NO),
          ("POST", "/api/nothing",            YES, NO, NO)]


@pytest.mark.parametrize("method,path,admin,editor,viewer", MATRIX, ids=[f"{m} {p.split('?')[0]}" for m, p, *_ in MATRIX])
def test_each_role_reaches_only_what_it_may(team, server, method, path, admin, editor, viewer):
    for who, may in ((ADMIN, admin), (EDITOR, editor), (VIEWER, viewer)):
        # a POST with a course and no assignment: whoever passes the gate gets "missing" (400/404), and nothing runs
        status, body = get(server, path, who) if method == "GET" else post(server, path, {"course": COURSE}, who)
        if may:
            assert status not in (401, 403), (who, status, body)
        else:
            assert status == 403 and "הרשאה" in body["error"], (who, status, body)


def test_another_course_is_closed(team, server):
    assert get(server, q("/api/claims"), OTHER)[0] == 403
    assert get(server, q("/api/pages", number="0001"), OTHER)[0] == 403
    assert get(server, "/api/file?path=" + LA_FILE.replace(" ", "%20"), OTHER)[0] == 403
    assert get(server, "/api/file?path=/" + LA_FILE.replace(" ", "%20"), OTHER)[0] == 403
    for path in ["/api/grade", "/api/claims", "/api/review", "/api/pull"]:
        assert post(server, path, BODY, OTHER)[0] == 403, path
    assert post(server, "/api/claims", {"course": DMID}, OTHER)[0] != 403


def test_a_path_that_climbs_into_another_course_is_refused(team, server):
    climb = "/api/file?path=" + f"{DMID}/{UP}/{LA_FILE}".replace(" ", "%20")
    assert get(server, climb, ADMIN)[0] == 200             # the admin may; the file exists
    assert get(server, climb, OTHER)[0] == 403             # the editor of the other course may not
    for course, assignment in [(f"{DMID}/{UP}/{COURSE}", HW), (DMID, f"{UP}/{COURSE}/{HW}"), (f"{DMID}\\..\\..\\..\\{COURSE}", HW),
                               (".", f"{COURSE}/{HW}"), ("", f"{COURSE}/{HW}"), (f"/{COURSE}", HW), ("..", HW)]:
        from urllib.parse import urlencode
        path = "/api/pages?" + urlencode({"course": course, "assignment": assignment, "number": "0001"})
        assert get(server, path, OTHER)[0] == 403, (course, assignment)
        assert post(server, "/api/review", {"course": course, "assignment": assignment, "number": "0001"}, OTHER)[0] == 403
    for odd in [[COURSE], {"a": 1}, 5, True]:
        assert post(server, "/api/review", {"course": odd, "assignment": HW, "number": "0001"}, OTHER)[0] == 403
        assert post(server, "/api/review", {"course": COURSE, "assignment": odd, "number": "0001"}, EDITOR)[0] == 403


def test_course_of():
    f = permissions.course_of
    assert f("/api/state", {}) is None
    assert f("/api/claims", {"course": COURSE, "assignment": HW}) == LA
    assert f("/api/claims", {"course": COURSE}) == LA
    assert f("/api/claims", {"course": DMID, "assignment": f"{UP}/{COURSE}/x"}) == LA
    assert f("/api/claims", {"course": f"{DMID}/{UP}/../x"}) == permissions.NO_COURSE
    assert f("/api/claims", {"course": "2026-2027/A"}) == permissions.NO_COURSE   # a semester is not a course
    assert f("/api/claims", {"course": "2026-2027"}) == permissions.NO_COURSE
    assert f("/api/file", {"path": f"{COURSE}/{HW}/x.pdf"}) == LA
    assert f("/api/file", {"path": f"{DMID}/{UP}/{COURSE}/x.pdf"}) == LA
    assert f("/api/file", {"path": "../x"}) == permissions.NO_COURSE
    assert f("/api/file", {}) == permissions.NO_COURSE


# ---------- what the answers hide ----------
def test_state_shows_only_the_persons_courses(team, server):
    full = get(server, "/api/state", ADMIN)[1]
    assert {c["folder"] for c in full["courses"]} == {COURSE, DMID}
    mine = get(server, "/api/state", EDITOR)[1]
    assert [c["folder"] for c in mine["courses"]] == [COURSE]
    assert all(a.get("courseFolder", COURSE) == COURSE for a in mine["assignments"]) and hw(mine)["subs"][0]["files"]
    other = get(server, "/api/state", OTHER)[1]
    assert [c["folder"] for c in other["courses"]] == [DMID]
    assert not any(a.get("folder") == HW for a in other["assignments"])
    assert HW not in str(other) and "0001.pdf" not in str(other)


def test_unchanged_assignments_are_filtered_too(team, server):
    full = get(server, "/api/state", ADMIN)[1]
    have = ",".join(f"{a['id']}:{a['sig']}" for a in full["assignments"] if "sig" in a)
    la_ids = {a["id"] for a in full["assignments"] if a.get("courseFolder") == COURSE}
    assert la_ids and have
    again = get(server, "/api/state?have=" + have, ADMIN)[1]
    assert any(a.get("same") for a in again["assignments"])   # the admin gets the unchanged one back as "same"
    again = get(server, "/api/state?have=" + have, OTHER)[1]
    assert not la_ids & {a["id"] for a in again["assignments"]}


def test_a_viewer_gets_counts_without_the_works(team, server):
    mark(team, "0001")
    st = get(server, "/api/state", VIEWER)[1]
    subs = hw(st)["subs"]
    assert len(subs) == 3 and {s["status"] for s in subs}          # how many, and in which state
    assert all(s["files"] == [] and s["score"] is None and s["feedback"] is None and s["gradedBy"] is None for s in subs)
    assert hw(st)["hidden"] is True and hw(st)["log"] == []
    assert "usage" not in st and "grading" not in st
    access.change(team, ADMIN, VIEWER, sees=["works"])             # the admin opens the works to this viewer
    st = get(server, "/api/state", VIEWER)[1]
    assert hw(st)["subs"][0]["files"] and "hidden" not in hw(st)
    assert get(server, q("/api/pages", number="0001"), VIEWER)[0] == 200
    assert post(server, "/api/review", BODY, VIEWER)[0] == 403     # and still cannot change anything


def test_a_job_on_another_course_is_not_named(team, server, monkeypatch):
    """What runs on this computer (a grading, an upload, a copying check) names its assignment: not to someone of
    another course."""
    from dashboard import actions
    monkeypatch.setattr(actions, "_copy", actions.CopyJob(COURSE, HW, running=True, started_at="2026-12-17T10:00:00"))
    for who, shown in ((ADMIN, True), (EDITOR, True), (OTHER, False)):
        st = get(server, "/api/state", who)[1]
        alone = get(server, "/api/copying", who)[1]
        assert (HW in str(st)) is shown and (HW in str(alone)) is shown, who
        assert st["copyCheck"]["running"] is shown and alone["running"] is shown
        assert set(alone) == set(actions.copying_status())  # the same shape, so the site reads it as "nothing runs"
    assert permissions.job(access.person(team, OTHER), {"course": DMID, "assignment": "x", "running": True})["running"] is True
    assert permissions.job(None, {"course": COURSE}) == {"course": COURSE}


def test_refresh_is_filtered_like_state(team, server):
    got = post(server, "/api/refresh", {}, OTHER)[1]
    assert [c["folder"] for c in got["state"]["courses"]] == [DMID]


def test_stats_only_when_set_and_only_the_persons_courses(team, server):
    assert all(r["course"] == COURSE for r in get(server, "/api/stats", VIEWER)[1])
    assert all(r["course"] == DMID for r in get(server, "/api/stats", OTHER)[1])
    assert get(server, f"/api/stats?course={COURSE.replace(' ', '%20')}", OTHER)[0] == 403
    access.change(team, ADMIN, VIEWER, sees=[])
    assert get(server, "/api/stats", VIEWER)[0] == 403
    assert all(r["course"] == DMID for r in get(server, "/api/integrity", OTHER)[1])


def test_what_the_site_is_told_about_me(team, server):
    me = get(server, "/api/auth", EDITOR)[1]["me"]
    assert me == {"email": EDITOR, "name": "עורכת", "role": "editor", "courses": [LA], "manages": False,
                  "can": ["grade", "review"], "sees": ["progress", "stats", "reports", "works"]}
    assert get(server, "/api/auth", VIEWER)[1]["me"]["sees"] == ["progress", "stats"]
    assert get(server, "/api/auth", VIEWER)[1]["me"]["can"] == []
    admin = get(server, "/api/auth", ADMIN)[1]["me"]
    assert admin["role"] == "admin" and admin["courses"] is None and admin["can"] == list(access.EDITOR_CAN)


# ---------- the session key ----------
def test_the_key_in_the_address_works_for_get_only(team, server):
    key = web_server._sessions.open(EDITOR)[0]
    assert call(server, "GET", f"/api/file?path={LA_FILE.replace(' ', '%20')}&{permissions.QUERY}={key}", headers=HDR)[0] == 200
    assert call(server, "POST", f"/api/claims?{permissions.QUERY}={key}", {"course": COURSE}, headers=HDR)[0] == 401
    assert call(server, "POST", "/api/claims", {"course": COURSE, permissions.QUERY: key}, headers=HDR)[0] == 401


def test_someone_removed_or_signed_out_is_out_at_once(team, server):
    h = as_(EDITOR)
    assert call(server, "GET", "/api/state", headers=h)[0] == 200
    access.remove(team, ADMIN, EDITOR)
    assert call(server, "GET", "/api/state", headers=h)[0] == 401
    h = as_(VIEWER)
    assert call(server, "POST", "/api/auth/logout", {}, headers=h)[1] == {"ok": True}
    assert call(server, "GET", "/api/state", headers=h)[0] == 401


def test_a_demoted_editor_loses_the_action_at_the_next_request(team, server):
    h = as_(EDITOR)
    assert call(server, "POST", "/api/claims", {"course": COURSE}, headers=h)[0] != 403
    access.change(team, ADMIN, EDITOR, can=["review"])
    assert call(server, "POST", "/api/claims", {"course": COURSE}, headers=h)[0] == 403


def test_a_damaged_list_locks_everyone(team, server):
    h = as_(ADMIN)
    access.file(team).write_text("{broken", encoding="utf-8")
    status, body = call(server, "GET", "/api/state", headers=h)
    assert status == 503 and body["locked"] is True
    assert call(server, "POST", "/api/pull", BODY, headers=h)[0] == 503
    assert get(server, "/api/health")[0] == 200 and get(server, "/index.html")[0] == 200
    view = get(server, "/api/auth")[1]
    assert view["on"] is True and view["me"] is None and "לא תקין" in view["problem"]
    assert post(server, "/api/auth/login", {"credential": token()})[0] == 401


# ---------- signing in through the server ----------
@pytest.fixture
def google(monkeypatch, tmp_path):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", AUD)
    monkeypatch.setattr(web_server, "_keys", auth.GoogleKeys(tmp_path / "keys.json", jwks))
    now = time.time()
    return lambda **claims: token(**{"iat": now - 10, "exp": now + 3000, **claims})


def test_sign_in_with_googles_token_then_work(team, server, google):
    assert get(server, "/api/auth")[1]["clientId"] == AUD
    status, got = post(server, "/api/auth/login", {"credential": google()})
    assert status == 200 and got["me"]["role"] == "admin" and got["until"] > time.time() + 11 * 3600
    h = {**HDR, permissions.HEADER: got["key"]}
    assert call(server, "GET", "/api/state", headers=h)[0] == 200
    assert call(server, "GET", "/api/auth", headers=h)[1]["me"]["email"] == ADMIN


@pytest.mark.parametrize("claims,reason", [({"email": "student@post.bgu.ac.il", "sub": "9"}, "not_listed"),
                                           ({"aud": "another-app"}, "not_for_us"), ({"exp": 5}, "expired"),
                                           ({"hd": "gmail.com"}, "other_account"), ({"d": K.D ^ 2}, "bad_token")])
def test_sign_in_that_is_refused(team, server, google, claims, reason, monkeypatch):
    monkeypatch.setenv("SIGN_IN_DOMAINS", "post.bgu.ac.il,bgu.ac.il")   # the setting that keeps private accounts out
    status, got = post(server, "/api/auth/login", {"credential": google(**claims)})
    assert status == 401 and got["reason"] == reason and "key" not in got
    assert web_server._sessions._open == {}


@pytest.mark.parametrize("body", [{}, {"credential": None}, {"credential": ADMIN}, {"credential": 5}, []])
def test_sign_in_with_no_token(team, server, google, body):
    assert post(server, "/api/auth/login", body)[0] == 401


# ---------- the table covers the server ----------
def test_every_address_of_the_server_is_in_the_table():
    """An address added to web_server.py and forgotten in permissions.py is the admin's only; this says so loudly."""
    source = (Path(web_server.__file__)).read_text(encoding="utf-8")
    found = set(re.findall(r'"(/api/[a-z][a-z/.\-]*[a-z])"', source))
    found |= {web_server.SYNC_PREFIX + name for name in re.findall(r'SYNC_PREFIX \+ "([a-z.]+)"', source)}
    # the pasted upload script's addresses (moodle/console_upload.js): main shipped next and zip without them, so with a
    # list on they were the admin's only and the script got 401 (result and worksheet are answered before the gate)
    script = {web_server.SCRIPT_PREFIX + name for name in re.findall(r'SCRIPT_PREFIX \+ "([a-z.]+)"', source)}
    assert script == {web_server.SCRIPT_PREFIX + n for n in ("next", "zip", "result", "worksheet")}, script
    found |= script
    known = set(permissions.GET) | set(permissions.POST)
    assert found - known == set(), f"לא מוגדר ב-dashboard/permissions.py: {sorted(found - known)}"
    assert len(found) > 40


def test_every_address_of_the_new_interface_is_in_the_table():
    """/api/new/* is dispatched by its prefix (web_server → dashboard/new_api.py, and from there /api/new/rubric* and
    /api/new/tex* to dashboard/new_rubric.py), so the scan above does not see its addresses: each one those two files
    answer must be in BOTH tables (a GET-only address is listed in POST too, and answers 404 there), or it is the
    admin's only. Later tasks add their addresses to new_rubric.py and to both tables."""
    from dashboard import new_api, new_rubric
    found = set()
    for module in (new_api, new_rubric):
        found |= set(re.findall(r'"(/api/new/[a-z][a-z/\-]*[a-z])"', Path(module.__file__).read_text(encoding="utf-8")))
    assert {"/api/new/rubric/build", "/api/new/rubric/stop"} <= found
    assert {"/api/new/reviewed", "/api/new/course-settings", "/api/new/regrade", "/api/new/details",
            "/api/new/course-settings/understand", "/api/new/material", "/api/new/marked", "/api/new/rubric", "/api/new/tex",
            "/api/new/rubric/table", "/api/new/rubric/open", "/api/new/rubric/render", "/api/new/rubric/step",
            "/api/new/rubric/approve", "/api/new/rubric/discard", "/api/new/rubric/dilemmas"} <= found
    assert found - set(permissions.GET) == set() and found - set(permissions.POST) == set()


def test_every_need_in_the_table_is_a_known_one():
    known = {permissions.OPEN, permissions.SIGNED, permissions.STAFF, permissions.MANAGE, permissions.ADMIN,
             permissions.COURSE_MANAGE, *(f"can:{c}" for c in access.EDITOR_CAN), *(f"sees:{s}" for s in access.VIEWER_SEES)}
    assert set(permissions.GET.values()) | set(permissions.POST.values()) <= known
    assert permissions.need("GET", "/api/brand-new") == permissions.ADMIN
    assert permissions.need("POST", "/api/brand-new") == permissions.ADMIN
    assert permissions.need("GET", "/index.html") == permissions.OPEN


def test_the_browser_may_send_the_session_header(team, server):
    import http.client
    conn = http.client.HTTPConnection("127.0.0.1", server, timeout=30)
    conn.request("OPTIONS", "/api/state", headers={"Host": f"localhost:{server}", "Origin": web_server.SITE_ORIGINS[0]})
    r = conn.getresponse()
    r.read()
    assert r.status == 204 and permissions.HEADER in r.getheader("Access-Control-Allow-Headers")


# ---------- the admin's page (step 5) ----------
NEW = "new@post.bgu.ac.il"


def test_only_the_admin_reads_and_changes_the_list(team, server):
    for who in (None, EDITOR, VIEWER, OTHER):
        assert get(server, "/api/access", who)[0] in (401, 403)
        assert post(server, "/api/access", {"action": "add", "email": NEW, "role": "admin"}, who)[0] in (401, 403)
    assert access.person(team, NEW) is None
    code, view = get(server, "/api/access", ADMIN)
    assert code == 200 and {p["email"] for p in view["people"]} == {ADMIN, EDITOR, VIEWER, OTHER}
    assert view["courses"] == sorted([LA, DM])   # names, each once (a course comes back every semester)
    assert "sub" not in str(view["people"])


def test_the_admin_adds_changes_and_removes(team, server):
    code, view = post(server, "/api/access", {"action": "add", "email": NEW, "name": "חדש", "role": "viewer", "courses": [DM], "sees": ["stats", "works"]}, ADMIN)
    assert code == 200 and access.person(team, NEW)["sees"] == ["progress", "stats", "works"]
    assert get(server, "/api/pages?course=" + DMID.replace(" ", "+") + "&assignment=x&number=0001", NEW)[0] != 403
    assert post(server, "/api/access", {"action": "change", "email": NEW, "role": "editor", "courses": None, "can": ["pull"]}, ADMIN)[0] == 200
    assert access.person(team, NEW)["can"] == ["pull"] and "courses" not in access.person(team, NEW)
    code, view = post(server, "/api/access", {"action": "remove", "email": NEW}, ADMIN)
    assert code == 200 and access.person(team, NEW) is None and get(server, "/api/state", NEW)[0] == 401
    assert [e["action"] for e in view["log"][:3]] == ["remove", "change", "add"]


@pytest.mark.parametrize("body", [
    {"action": "add", "email": "not an email"}, {"action": "add", "email": EDITOR}, {"action": "add", "email": NEW, "role": "boss"},
    {"action": "add", "email": NEW, "role": "editor", "can": ["everything"]}, {"action": "remove", "email": ADMIN},
    {"action": "change", "email": ADMIN, "role": "viewer"}, {"action": "transfer", "email": NEW}, {"action": "nothing", "email": EDITOR},
    {"action": "change", "email": EDITOR, "name": ["x"], "courses": "all"}, {"email": EDITOR}, {"action": "add", "email": NEW, "courses": ["../x"]},
])
def test_a_change_that_is_not_possible_changes_nothing(team, server, body):
    before = access.read(team)
    code, out = post(server, "/api/access", body, ADMIN)
    assert code == 422 and out["error"]
    assert access.read(team) == before


def test_transfer_through_the_site(team, server):
    old = as_(ADMIN)
    assert post(server, "/api/access", {"action": "transfer", "email": EDITOR}, ADMIN)[0] == 200
    assert call(server, "GET", "/api/access", headers=old)[0] == 403       # the same session, an editor from now on
    assert call(server, "POST", "/api/access", {"action": "remove", "email": VIEWER}, headers=old)[0] == 403
    assert get(server, "/api/access", EDITOR)[0] == 200
    assert call(server, "GET", "/api/state", headers=old)[0] == 200


def test_without_a_list_nobody_changes_one_through_the_site(root, server):
    assert post(server, "/api/access", {"action": "add", "email": NEW, "role": "admin"})[0] == 409
    assert not access.enabled(root)


# ---------- first setup (step 7) ----------
def test_the_setup_command(root, monkeypatch, capsys):
    from dashboard.__main__ import main
    monkeypatch.setenv("ASSIGNMENT_CHECKER_ROOT", str(root.parent))
    monkeypatch.setattr("dashboard.__main__.cfg.load_env", lambda: None)
    monkeypatch.setattr("dashboard.__main__.shared_folder.find_root", lambda: root)
    assert main(["access"]) == 0 and "פתוח" in capsys.readouterr().out
    monkeypatch.setattr(auth, "CLIENT_ID", "")
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    assert main(["access", "init", ADMIN]) == 2 and not access.enabled(root)   # nobody could sign in: no list is made
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "x.apps.googleusercontent.com")
    assert main(["access", "init", "not an email"]) == 2 and not access.enabled(root)
    assert main(["access", "init", ADMIN, "--name", "המרצה"]) == 0
    assert access.person(root, ADMIN)["role"] == "admin"
    assert main(["access", "init", EDITOR]) == 2 and access.person(root, EDITOR) is None  # a second init is refused
    capsys.readouterr()
    assert main(["access"]) == 0 and "1 אדמינים" in capsys.readouterr().out


# ---------- a course manager: gives permissions in their own courses only ----------
MANAGER, GRADER = "manager@post.bgu.ac.il", "grader@post.bgu.ac.il"


@pytest.fixture
def managed(team):
    access.add(team, ADMIN, MANAGER, "מנהלת קורס", "manager", courses=[LA])
    return team


def test_a_course_manager_works_in_the_course_and_not_outside_it(managed, server):
    me = get(server, "/api/auth", MANAGER)[1]["me"]
    assert me["role"] == "manager" and me["manages"] and me["can"] == list(access.EDITOR_CAN) and me["courses"] == [LA]
    assert get(server, q("/api/claims"), MANAGER)[0] == 200
    assert post(server, "/api/claims", {"course": DMID, "assignment": HW}, MANAGER)[0] == 403
    assert post(server, "/api/integrity/fix", {"course": COURSE, "assignment": HW}, MANAGER)[0] == 403
    assert post(server, "/api/courses", {"name": "Calculus 1", "title": "חדו\"א 1"}, MANAGER)[0] == 403


def test_a_grader_does_everything_in_the_course_but_gives_no_permissions(managed, server):
    access.add(managed, ADMIN, GRADER, "בודק", "editor", courses=[LA])
    me = get(server, "/api/auth", GRADER)[1]["me"]
    assert me["can"] == list(access.EDITOR_CAN) and me["manages"] is False
    assert get(server, "/api/access", GRADER)[0] == 403
    assert post(server, "/api/access", {"action": "add", "email": "x@post.bgu.ac.il", "role": "editor", "courses": [LA]}, GRADER)[0] == 403


def test_a_course_manager_sees_only_the_graders_of_the_course(managed, server):
    status, view = get(server, "/api/access", MANAGER)
    assert status == 200 and view["full"] is False and view["log"] == [] and view["courses"] == [LA]
    assert [p["email"] for p in view["people"]] == [EDITOR]      # not the admin, the viewer, the other course, herself
    assert "can" not in view["people"][0]


def test_a_course_manager_adds_and_removes_graders_of_the_course(managed, server):
    add = {"action": "add", "email": GRADER, "name": "בודק", "role": "editor", "courses": [LA]}
    status, view = post(server, "/api/access", add, MANAGER)
    assert status == 200 and GRADER in [p["email"] for p in view["people"]]
    assert access.person(managed, GRADER) | {"added_at": ""} == {"email": GRADER, "name": "בודק", "role": "editor",
                                                               "courses": [LA], "added_by": MANAGER, "added_at": ""}
    assert post(server, "/api/access", {"action": "remove", "email": GRADER}, MANAGER)[0] == 200
    assert access.person(managed, GRADER) is None


@pytest.mark.parametrize("body", [
    {"action": "add", "email": GRADER, "role": "manager", "courses": [LA]},      # only graders
    {"action": "add", "email": GRADER, "role": "admin"},
    {"action": "add", "email": GRADER, "role": "editor", "courses": [DM]},           # only her own course
    {"action": "add", "email": GRADER, "role": "editor"},                            # not every course
    {"action": "add", "email": GRADER, "role": "editor", "courses": [LA, DM]},
    {"action": "change", "email": EDITOR, "role": "manager"},
    {"action": "change", "email": EDITOR, "can": ["pull"]},
    {"action": "change", "email": EDITOR, "courses": None},
    {"action": "change", "email": EDITOR, "courses": []},
    {"action": "change", "email": ADMIN, "name": "x"},
    {"action": "change", "email": OTHER, "name": "x"},                              # a grader of another course
    {"action": "remove", "email": OTHER},
    {"action": "remove", "email": ADMIN},
    {"action": "remove", "email": VIEWER},
    {"action": "transfer", "email": EDITOR},
    {"action": "forget", "email": EDITOR},
])
def test_what_a_course_manager_may_not_change(managed, server, body):
    before = access.read(managed)
    assert post(server, "/api/access", body, MANAGER)[0] == 422
    assert access.read(managed) == before


def test_a_grader_of_two_courses_keeps_the_other_course(managed, server):
    access.change(managed, ADMIN, EDITOR, courses=[LA, DM])
    row = next(p for p in get(server, "/api/access", MANAGER)[1]["people"] if p["email"] == EDITOR)
    assert row["courses"] == [LA] and row["elsewhere"] is True       # the other course's name is not shown
    assert post(server, "/api/access", {"action": "remove", "email": EDITOR}, MANAGER)[0] == 422
    assert post(server, "/api/access", {"action": "change", "email": EDITOR, "name": "x"}, MANAGER)[0] == 422
    assert post(server, "/api/access", {"action": "change", "email": EDITOR, "courses": []}, MANAGER)[0] == 200
    assert access.person(managed, EDITOR)["courses"] == [DM]              # out of her course, still in the other


def test_a_manager_adding_a_grader_of_another_course_adds_the_course(managed, server):
    assert post(server, "/api/access", {"action": "add", "email": OTHER, "role": "editor", "courses": [LA]}, MANAGER)[0] == 200
    assert access.person(managed, OTHER)["courses"] == sorted([LA, DM]) and access.person(managed, OTHER)["name"] == "דיסקרטית"


# ---------- a new course (the admin) ----------
def test_the_admin_adds_a_course_with_its_manager(team, server):
    status, view = post(server, "/api/courses", {"name": "Calculus 1", "title": "חדו\"א 1", "manager": "calc@post.bgu.ac.il"}, ADMIN)
    made = view["made"]
    assert status == 200 and (made["folder"], made["title"]) == ("Calculus 1", "חדו\"א 1") and "Calculus 1" in view["courses"]
    assert made["course"] == f"{PERIOD}/Calculus 1"           # opened in the last semester that has courses
    assert (team / PERIOD / "Calculus 1" / paths.COURSE_INFO).is_file() and (team / PERIOD / "Calculus 1" / "Assignment 1").is_dir()
    who = access.person(team, "calc@post.bgu.ac.il")
    assert who["role"] == "manager" and who["courses"] == ["Calculus 1"]
    course = next(c for c in get(server, "/api/state", ADMIN)[1]["courses"] if c["folder"] == f"{PERIOD}/Calculus 1")
    assert course["name"] == "חדו\"א 1"
    assert f"{PERIOD}/Calculus 1" not in [c["folder"] for c in get(server, "/api/state", EDITOR)[1]["courses"]]


@pytest.mark.parametrize("body", [
    {"name": "Linear Algebra", "title": "x"}, {"name": "linear algebra", "title": "x"}, {"name": "Access", "title": "x"},
    {"name": "../x", "title": "x"}, {"name": "a/b", "title": "x"}, {"name": "קורס", "title": "x"}, {"name": "Calculus 1"},
    {"name": "Calculus 1", "title": "x", "manager": EDITOR},   # already a grader: the admin changes the role first
    {"name": "Calculus 1", "title": "x", "manager": "not an email"},
])
def test_a_course_that_cannot_be_added_changes_nothing(team, server, body):
    folders = sorted(p.relative_to(team).as_posix() for p in team.rglob("*") if p.is_dir())
    assert post(server, "/api/courses", body, ADMIN)[0] == 422
    assert sorted(p.relative_to(team).as_posix() for p in team.rglob("*") if p.is_dir()) == folders


def test_no_course_is_added_without_a_list(root, server):
    assert post(server, "/api/courses", {"name": "Calculus 1", "title": "x"})[0] == 409
    assert not (root / PERIOD / "Calculus 1").exists()


# ---------- the team from the command line: an email and a role each ----------
def test_people_and_courses_are_added_from_the_command_line(root, monkeypatch, capsys):
    from dashboard.__main__ import main
    monkeypatch.setattr("dashboard.__main__.cfg.load_env", lambda: None)
    monkeypatch.setattr("dashboard.__main__.shared_folder.find_root", lambda: root)
    assert main(["access", "add", GRADER]) == 2 and not access.enabled(root)          # never before init
    assert main(["access", "init", ADMIN, "--name", "המרצה"]) == 0
    assert main(["access", "add", MANAGER, "--role", "manager", "--name", "מנהלת", "--course", LA]) == 0
    assert main(["access", "add", GRADER, "--course", LA, "--course", DM]) == 0   # a grader is the default
    assert main(["access", "add", "second@bgu.ac.il", "--role", "admin", "--course", LA]) == 0
    assert main(["access", "add", GRADER]) == 2                                       # already there
    assert main(["access", "add", "x@post.bgu.ac.il", "--course", "No Such Course"]) == 2
    assert main(["access", "add", "someone@gmail.com x"]) == 2
    assert access.person(root, MANAGER) | {"added_at": ""} == {"email": MANAGER, "name": "מנהלת", "role": "manager",
                                                             "courses": [LA], "added_by": "setup", "added_at": ""}
    assert access.person(root, GRADER)["role"] == "editor" and access.person(root, GRADER)["courses"] == sorted([LA, DM])
    assert "courses" not in access.person(root, "second@bgu.ac.il") and access.person(root, "x@post.bgu.ac.il") is None
    assert main(["access", "course", "Calculus 1", "--title", 'חדו"א 1', "--manager", MANAGER]) == 0
    assert access.person(root, MANAGER)["courses"] == sorted(["Calculus 1", LA])
    assert main(["access", "course", "Calculus 1", "--title", "x"]) == 2
    assert main(["access", "remove", GRADER]) == 0 and access.person(root, GRADER) is None
    assert [e["by"] for e in access.history(root)][-1] == "setup"
    capsys.readouterr()
    assert main(["access"]) == 0 and "2 אדמינים, 1 מנהלי קורס" in capsys.readouterr().out


def test_the_site_cannot_pose_as_the_command_line(team, server):
    """`by` is always the signed-in person's email; "setup" in a request's body changes nothing."""
    body = {"action": "add", "email": "x@post.bgu.ac.il", "role": "admin", "by": "setup"}
    assert post(server, "/api/access", body, EDITOR)[0] == 403
    assert post(server, "/api/access", body)[0] == 401
    with pytest.raises(access.AccessError):
        access.add(team, "setup", "x@post.bgu.ac.il")            # an equal string is not the constant itself


# ---------- the new interface (website/new, dashboard/new_api.py) ----------
def nq(path, course=COURSE, **extra):
    from urllib.parse import urlencode
    return path + "?" + urlencode({"course": course, **extra})


REVIEWED = {"course": COURSE, "assignment": HW, "numbers": ["0001"], "seen": True}
SETTINGS = {"course": COURSE, "settings": {"level": "strict"}}


def _nothing_new_written(root, *courses):
    for course in courses or (COURSE, DMID):
        assert not (root / course / paths.COURSE_SETTINGS).exists(), course
    assert not (root / COURSE / HW / paths.REVIEWED).exists()


def test_the_new_interface_needs_a_sign_in(team, server):
    for path in [nq("/api/new/reviewed", assignment=HW), nq("/api/new/course-settings")]:
        status, body = get(server, path)
        assert status == 401 and body["signIn"] is True, path
    assert post(server, "/api/new/reviewed", REVIEWED)[0] == 401
    assert post(server, "/api/new/course-settings", SETTINGS)[0] == 401
    _nothing_new_written(team)


#              method  path                                    admin editor viewer manager  (editor: grade + review)
NEW_MATRIX = [("GET",  nq("/api/new/reviewed", assignment=HW), YES, YES, NO, YES),
              ("POST", "/api/new/reviewed",                    YES, YES, NO, YES),
              ("POST", "/api/new/reviewed-sections",           YES, YES, NO, YES),
              ("GET",  nq("/api/new/course-settings"),         YES, YES, YES, YES),
              ("POST", "/api/new/course-settings",             YES, NO, NO, YES)]


@pytest.mark.parametrize("method,path,admin,editor,viewer,manager", NEW_MATRIX, ids=[f"{m} {p.split('?')[0]}" for m, p, *_ in NEW_MATRIX])
def test_each_role_reaches_only_what_it_may_in_the_new_interface(managed, server, method, path, admin, editor, viewer, manager):
    body = {**REVIEWED, "number": "0001", "sections": ["2א"]} if "reviewed" in path else SETTINGS
    for who, may in ((ADMIN, admin), (EDITOR, editor), (VIEWER, viewer), (MANAGER, manager)):
        status, got = get(server, path, who) if method == "GET" else post(server, path, body, who)
        if may:
            assert status == 200, (who, status, got)
        else:
            assert status == 403 and "הרשאה" in got["error"], (who, status, got)


UNDERSTAND = {"course": COURSE, "text": "לא לתת ציון, רק הערות."}
#                   admin editor viewer manager: like saving the course's settings (can:rubric)
UNDERSTAND_MATRIX = (YES, NO, NO, YES)


def test_asking_claude_about_the_free_text_is_for_who_may_save_the_settings(managed, server, monkeypatch):
    from dashboard import new_understand
    asked = []
    monkeypatch.setattr(new_understand, "ask", lambda text, run=None: asked.append(text) or {"items": []})
    for who, may in zip((ADMIN, EDITOR, VIEWER, MANAGER), UNDERSTAND_MATRIX):
        status, got = post(server, "/api/new/course-settings/understand", UNDERSTAND, who)
        if may:
            assert status == 200 and got == {"items": []}, (who, status, got)
        else:
            assert status == 403 and "הרשאה" in got["error"], (who, status, got)
    assert len(asked) == UNDERSTAND_MATRIX.count(YES)   # a refused person never reaches Claude
    assert post(server, "/api/new/course-settings/understand", {**UNDERSTAND, "course": DMID}, MANAGER)[0] == 403
    assert post(server, "/api/new/course-settings/understand", UNDERSTAND, OTHER)[0] == 403
    assert len(asked) == UNDERSTAND_MATRIX.count(YES)
    _nothing_new_written(managed)


def test_a_refused_write_of_the_new_interface_writes_nothing(team, server):
    access.change(team, ADMIN, VIEWER, sees=["works"])        # the admin opens the works to the viewer
    assert get(server, nq("/api/new/reviewed", assignment=HW), VIEWER)[0] == 200
    assert post(server, "/api/new/reviewed", REVIEWED, VIEWER)[0] == 403   # and still "עברתי" is not theirs to mark
    for who in (EDITOR, VIEWER):    # the editor grades and reviews, with no "rubric": the course's settings are not theirs
        assert post(server, "/api/new/course-settings", SETTINGS, who)[0] == 403
    _nothing_new_written(team)
    status, got = post(server, "/api/new/reviewed", REVIEWED, EDITOR)
    assert status == 200 and got["mine"] == ["0001"]


def test_the_new_interface_keeps_to_the_persons_courses(managed, server):
    """An editor of Discrete Mathematics only (every action there) neither reads nor writes the settings or "עברתי" of
    Linear Algebra, also by a path that climbs out of its own course; its own course is open to it."""
    assert get(server, nq("/api/new/course-settings"), OTHER)[0] == 403
    assert get(server, nq("/api/new/reviewed", assignment=HW), OTHER)[0] == 403
    assert post(server, "/api/new/course-settings", SETTINGS, OTHER)[0] == 403
    assert post(server, "/api/new/reviewed", REVIEWED, OTHER)[0] == 403
    for course, assignment in [(f"{DMID}/{UP}/{COURSE}", HW), (DMID, f"{UP}/{COURSE}/{HW}"), ("", f"{COURSE}/{HW}"), (f"/{COURSE}", HW)]:
        assert post(server, "/api/new/reviewed", {**REVIEWED, "course": course, "assignment": assignment}, OTHER)[0] == 403
        assert get(server, nq("/api/new/reviewed", course=course, assignment=assignment), OTHER)[0] == 403
    for course in (f"{DMID}/../{LA}", f"{DMID}\\..\\{LA}", f"{DMID}/{UP}/{COURSE}", [COURSE], {"a": 1}):
        assert post(server, "/api/new/course-settings", {**SETTINGS, "course": course}, OTHER)[0] == 403
    assert get(server, nq("/api/new/course-settings", course=f"{DMID}/../{LA}"), OTHER)[0] == 403
    _nothing_new_written(managed)
    # the manager of Linear Algebra saves its settings, and not those of the other course
    assert post(server, "/api/new/course-settings", {**SETTINGS, "course": DMID}, MANAGER)[0] == 403
    assert get(server, nq("/api/new/course-settings", course=DMID), MANAGER)[0] == 403
    assert post(server, "/api/new/course-settings", SETTINGS, MANAGER)[0] == 200
    # and the editor of Discrete Mathematics, its own course's
    assert get(server, nq("/api/new/course-settings", course=DMID), OTHER)[0] == 200
    assert post(server, "/api/new/course-settings", {**SETTINGS, "course": DMID}, OTHER)[0] == 200
    assert (managed / DMID / paths.COURSE_SETTINGS).is_dir()


def test_course_settings_cannot_be_reached_through_an_assignment_that_climbs(managed, server):
    """The gate takes the course of course + "/" + assignment after "..", while the course settings act on `course`
    alone: {"course": DM, "assignment": "../Linear Algebra"} was gated as Linear Algebra and read or wrote Discrete
    Mathematics' settings for a manager of Linear Algebra only. Any `assignment` there is refused now (400)."""
    for trick in ({"assignment": f"../{LA}"}, {"assignment": f"{UP}/{COURSE}"}):  # both gated as Linear Algebra
        status, got = post(server, "/api/new/course-settings", {**SETTINGS, "course": DMID, **trick}, MANAGER)
        assert status == 400 and got["error"], (trick, status, got)
        status, got = get(server, nq("/api/new/course-settings", course=DMID, **trick), MANAGER)
        assert status == 400 and got["error"], (trick, status, got)
    assert not (managed / DMID / paths.COURSE_SETTINGS).exists()
    for extra in ({"assignment": HW}, {"assignment": ""}, {"assignment": None}):  # any assignment key, even its own course's
        assert post(server, "/api/new/course-settings", {**SETTINGS, **extra}, MANAGER)[0] == 400, extra
    assert get(server, nq("/api/new/course-settings", assignment=HW), MANAGER)[0] == 400
    assert not (managed / COURSE / paths.COURSE_SETTINGS).exists()
    # its own course with no assignment, as /new asks, still works
    assert get(server, nq("/api/new/course-settings"), MANAGER)[0] == 200
    assert post(server, "/api/new/course-settings", SETTINGS, MANAGER)[0] == 200


def test_reviewed_refuses_an_assignment_that_climbs_to_another_course(managed, server):
    """/api/new/reviewed acts on course + assignment, and _assignment refuses any "..", separator or drive in either,
    so the same trick reaches nothing there, for a person whose own course is the one the climb is gated as."""
    root = managed
    (root / DMID / HW).mkdir(parents=True, exist_ok=True)
    (root / DMID / HW / paths.INFO).write_text("{}", encoding="utf-8")
    for course, assignment in [(DMID, f"../{LA}/{HW}"), (DMID, f"..\\{LA}\\{HW}"), (f"{DMID}/../{LA}", HW),
                               (DMID, f"{UP}/{COURSE}/{HW}"), (COURSE, f"{HW}/../../{DM}/{HW}"), (COURSE, f"../{DM}/{HW}")]:
        body = {**REVIEWED, "course": course, "assignment": assignment}
        status, got = post(server, "/api/new/reviewed", body, EDITOR)
        assert status in (403, 404), (course, assignment, status, got)
        status, got = get(server, nq("/api/new/reviewed", course=course, assignment=assignment), EDITOR)
        assert status in (403, 404), (course, assignment, status, got)
    assert not (root / DMID / HW / paths.REVIEWED).exists()
    assert not (root / COURSE / HW / paths.REVIEWED).exists()


def test_course_of_the_new_interface():
    """The gate names a course by its NAME (paths.course_name), the way the permissions list holds it."""
    f = permissions.course_of
    assert f("/api/new/course-settings", {"course": COURSE}) == LA
    assert f("/api/new/course-settings", {"course": COURSE, "settings": {"level": "strict"}}) == LA
    assert f("/api/new/reviewed", {"course": COURSE, "assignment": HW, "numbers": ["0001"], "seen": True}) == LA
    assert f("/api/new/course-settings", {"course": f"{DMID}/../{LA}"}) == LA
    assert f("/api/new/course-settings", {"course": f"{COURSE}/{UP}/{OTHER_DMID}"}) == DM
    assert f("/api/new/course-settings", {"course": [COURSE]}) == permissions.NO_COURSE


def test_without_a_list_the_new_interface_works_as_before(root, server):
    assert get(server, nq("/api/new/course-settings"))[0] == 200
    assert post(server, "/api/new/course-settings", SETTINGS)[0] == 200
    assert post(server, "/api/new/reviewed", REVIEWED)[0] == 200


# ---------- the new interface in the semesters (#201): a permission is a course NAME, valid in every semester ----------
OTHER_PERIOD = "2025-2026/B"
OTHER_LAID, OTHER_DMID = f"{OTHER_PERIOD}/{LA}", f"{OTHER_PERIOD}/{DM}"


@pytest.fixture
def semesters(managed):
    """Linear Algebra and Discrete Mathematics in this semester and in an earlier one, each with an assignment."""
    for course in (DMID, OTHER_LAID, OTHER_DMID):
        (managed / course / HW).mkdir(parents=True, exist_ok=True)
        (managed / course / HW / paths.INFO).write_text("{}", encoding="utf-8")
    return managed


def _spellings(target: str, root: Path) -> list[str]:
    """Ways to write the course id `target` that the server's gate or the disk would still take as that folder, and
    ways that a gate which only resolved ".." would take for Linear Algebra while they climb out of `target`."""
    year, sem, name = target.split("/")
    back = target.replace("/", "\\")
    return [target, f"/{target}", f"{target}/", f"{target}//", target.replace("/", "//"), back, f"\\{back}",
            f"{COURSE}/{UP}/{target}", f"{COURSE}\\..\\..\\..\\{back}", f"{year}/{sem}/{name.upper()}",
            f"{year}/{sem}/{name.lower()}", f"{year}/{sem.lower()}/{name}", f"{year}/{sem}/{name}.", f"{year}/{sem}/{name} ",
            str(root / target), (root / target).as_posix(), f"{target}/../{LA}", f"{back}\\..\\{LA}",
            f"{target}/{UP}/{COURSE}", f"{target}/./../{LA}"]


def test_a_person_of_one_course_reaches_no_other_course_in_any_semester_by_any_spelling(semesters, server):
    """A manager and an editor of Linear Algebra only: Discrete Mathematics, in this semester and in another one, by
    any spelling of its id (climbing with "../" or "..\\", absolute, another case, extra slashes, a trailing dot) or
    through Linear Algebra, is refused: by the gate when it names Discrete Mathematics (403), by new_api when the
    gate would call it Linear Algebra (404), and nothing is written in any course."""
    root = semesters
    for target in (DMID, OTHER_DMID):
        for spelled in _spellings(target, root):
            gate = permissions.course_of("/api/new/course-settings", {"course": spelled})
            want = 404 if gate == LA else 403
            status, got = get(server, nq("/api/new/course-settings", course=spelled), MANAGER)
            assert status == want, (spelled, gate, status, got)
            status, got = post(server, "/api/new/course-settings", {**SETTINGS, "course": spelled}, MANAGER)
            assert status == want, (spelled, gate, status, got)
            for who in (EDITOR, MANAGER):
                status, got = post(server, "/api/new/reviewed", {**REVIEWED, "course": spelled}, who)
                assert status == want, (who, spelled, gate, status, got)
                status, got = get(server, nq("/api/new/reviewed", course=spelled, assignment=HW), who)
                assert status == want, (who, spelled, gate, status, got)
        # the climb in the assignment: out of Linear Algebra into the other course (gate: 403), and out of the other
        # course into Linear Algebra (the gate lets it by, new_api refuses an assignment that is not a plain name)
        for course, assignment, want in [(COURSE, f"{UP}/{target}/{HW}", 403), (COURSE, f"..\\..\\..\\{target.replace('/', chr(92))}\\{HW}", 403),
                                         (target, f"{UP}/{COURSE}/{HW}", 404), (target, f"../{LA}/{HW}", 404)]:
            body = {**REVIEWED, "course": course, "assignment": assignment}
            assert post(server, "/api/new/reviewed", body, EDITOR)[0] == want, (course, assignment)
            assert get(server, nq("/api/new/reviewed", course=course, assignment=assignment), EDITOR)[0] == want, (course, assignment)
            status, _ = post(server, "/api/new/course-settings", {**SETTINGS, "course": course, "assignment": assignment}, MANAGER)
            assert status in (400, 403), (course, assignment, status)  # never the other course's settings
    for course in (COURSE, DMID, OTHER_LAID, OTHER_DMID):
        assert not (root / course / paths.COURSE_SETTINGS).exists(), course
        assert not (root / course / HW / paths.REVIEWED).exists(), course
    assert not (root / paths.COURSE_SETTINGS).exists() and not (root / paths.REVIEWED).exists()


def test_a_person_of_one_course_reaches_it_in_every_semester(semesters, server):
    """The permissions list holds "Linear Algebra", so its people work in Linear Algebra of every semester, each
    semester's own folder; the editor of Discrete Mathematics the same in theirs, and not in Linear Algebra."""
    root = semesters
    assert get(server, nq("/api/new/course-settings", course=OTHER_LAID), VIEWER)[0] == 200   # signed in, of the course
    assert get(server, nq("/api/new/course-settings", course=OTHER_DMID), VIEWER)[0] == 403
    status, got = post(server, "/api/new/course-settings", {**SETTINGS, "course": OTHER_LAID}, MANAGER)
    assert status == 200 and got["level"] == "strict", got
    assert (root / OTHER_LAID / paths.COURSE_SETTINGS).is_dir() and not (root / COURSE / paths.COURSE_SETTINGS).exists()
    assert get(server, nq("/api/new/course-settings", course=COURSE), MANAGER)[1]["level"] == "normal"  # per semester
    status, got = post(server, "/api/new/reviewed", {**REVIEWED, "course": OTHER_LAID}, EDITOR)
    assert status == 200 and got["mine"] == ["0001"], got
    assert get(server, nq("/api/new/reviewed", course=OTHER_LAID, assignment=HW), EDITOR)[1]["mine"] == ["0001"]
    assert (root / OTHER_LAID / HW / paths.REVIEWED).is_dir() and not (root / COURSE / HW / paths.REVIEWED).exists()
    assert post(server, "/api/new/course-settings", {**SETTINGS, "course": OTHER_DMID}, OTHER)[0] == 200
    assert post(server, "/api/new/reviewed", {**REVIEWED, "course": OTHER_DMID}, OTHER)[0] == 200
    for course in (COURSE, OTHER_LAID):
        assert post(server, "/api/new/reviewed", {**REVIEWED, "course": course, "numbers": ["0002"]}, OTHER)[0] == 403
        assert post(server, "/api/new/course-settings", {**SETTINGS, "course": course, "settings": {"level": "lenient"}}, OTHER)[0] == 403
    assert get(server, nq("/api/new/course-settings", course=OTHER_LAID), MANAGER)[1]["level"] == "strict"


# ---------- regrade (F4, F6): one work or the manual queue, "can:grade" ----------
def _one_page_pdf_b64():
    import base64
    import pymupdf
    d = pymupdf.open()
    d.new_page().insert_text((72, 72), "page 1")
    return base64.b64encode(d.tobytes()).decode()


ONE_PAGE_SHEET = {"kind": "sheet", "fileName": "s.pdf", "data": _one_page_pdf_b64(), "sheet": 1, "topic": "Sets"}
IMPORT_BODY = {"name": "rubric.md", "data": base64.b64encode("# מחוון\n".encode("utf-8")).decode(), "confirm": True, "restart": True}
SEEDED_REMARK = "בודקת-1"       # the id of the first remark `rubric_draft` writes (file name "בודקת", the first remark in it)
# (method, path, extra body besides the course and the assignment): the routes that name an assignment; Tasks 11 and 12 add theirs
NEW_ROUTES = [("GET", "/api/new/regrade", None), ("POST", "/api/new/regrade", {"ids": ["0001"]}),
              ("GET", "/api/new/details", None), ("POST", "/api/new/details", {"rules": ["x"]}),
              ("GET", "/api/new/material", None), ("POST", "/api/new/material", ONE_PAGE_SHEET),
              ("GET", "/api/new/rubric", None), ("GET", "/api/new/tex", None),
              ("POST", "/api/new/tex/check", {}), ("POST", "/api/new/tex/install", {"yes": True}),
              ("GET", "/api/new/rubric/table", None), ("POST", "/api/new/rubric/table", {"rubric": rubric_of()}),
              ("POST", "/api/new/rubric/open", {}), ("POST", "/api/new/rubric/render", {}),
              ("POST", "/api/new/rubric/step", {"step": "approve"}), ("POST", "/api/new/rubric/approve", {}),
              ("POST", "/api/new/rubric/discard", {"yes": True}),
              ("GET", "/api/new/rubric/dilemmas", None),
              ("POST", "/api/new/rubric/dilemmas", {"action": "add", "q": "דף קבוצות 11", "text": "שאלה של בודק"}),
              ("POST", "/api/new/rubric/build", {"y": 5, "confirm": True}), ("POST", "/api/new/rubric/stop", {}),
              ("POST", "/api/new/rubric/remark", {"text": "ההורדה גבוהה מדי", "q": "דף קבוצות 11"}),
              ("POST", "/api/new/rubric/remark-remove", {"id": SEEDED_REMARK}),
              ("POST", "/api/new/rubric/round", {"ids": [SEEDED_REMARK], "confirm": True}),
              ("POST", "/api/new/rubric/patches", {"round": 1, "accept": [0]}),
              ("POST", "/api/new/rubric/import", IMPORT_BODY), ("POST", "/api/new/rubric/import-text", {"markdown": "# מחוון\n"}),
              ("GET", "/api/new/rubric/samples", None), ("POST", "/api/new/rubric/samples", {"confirm": True}),
              ("POST", "/api/new/rubric/publish", {}),
              ("POST", "/api/new/rubric/calibrate", {"confirm": True}),
              ("GET", "/api/new/rubric/stale", None),
              ("GET", "/api/new/rubric/learned", None), ("POST", "/api/new/rubric/learned", {"id": "dilemma:none:d0", "action": "dismiss"})]
COURSE_ONLY = {"/api/new/rubric/learned"}     # like the course settings: a course's, so a request that names an assignment is refused (400)
#               method  path                                    admin editor viewer manager  (an allowed POST starts a run: 202)
NEW_MATRIX_2 = [("GET",  nq("/api/new/regrade", assignment=HW), YES, YES, NO, YES),
                ("POST", "/api/new/regrade",                    YES, YES, NO, YES),
                ("GET",  nq("/api/new/details", assignment=HW), YES, YES, YES, YES),   # signed in, of the course
                ("POST", "/api/new/details",                    YES, NO, NO, YES),     # can:rubric
                ("GET",  nq("/api/new/material", assignment=HW), YES, YES, YES, YES),  # signed in, of the course
                ("POST", "/api/new/material",                   YES, NO, NO, YES),     # can:rubric
                ("GET",  nq("/api/new/rubric", assignment=HW),  YES, YES, YES, YES),   # signed in, of the course
                ("GET",  nq("/api/new/tex", assignment=HW),     YES, NO, NO, YES),     # can:rubric (this computer's MiKTeX)
                ("POST", "/api/new/tex/check",                  YES, NO, NO, YES),     # can:rubric
                ("POST", "/api/new/tex/install",                YES, NO, NO, YES),     # can:rubric
                ("GET",  nq("/api/new/rubric/table", assignment=HW), YES, NO, NO, YES),   # can:rubric
                ("POST", "/api/new/rubric/table",               YES, NO, NO, YES),     # can:rubric
                ("POST", "/api/new/rubric/open",                YES, NO, NO, YES),
                ("POST", "/api/new/rubric/render",              YES, NO, NO, YES),
                ("POST", "/api/new/rubric/step",                YES, NO, NO, YES),
                ("POST", "/api/new/rubric/approve",             YES, NO, NO, YES),
                ("POST", "/api/new/rubric/discard",             YES, NO, NO, YES),
                ("GET",  nq("/api/new/rubric/dilemmas", assignment=HW), YES, NO, NO, YES),   # can:rubric
                ("POST", "/api/new/rubric/dilemmas",            YES, NO, NO, YES),
                ("POST", "/api/new/rubric/build",               YES, NO, NO, YES),     # can:rubric (the build itself is a fake: see `started`)
                ("POST", "/api/new/rubric/stop",                YES, NO, NO, YES),
                ("POST", "/api/new/rubric/remark",              YES, YES, NO, YES),    # can:review: a person who edits a grade may mark the edit
                ("POST", "/api/new/rubric/remark-remove",       YES, NO, NO, YES),     # can:rubric
                ("POST", "/api/new/rubric/round",               YES, NO, NO, YES),     # can:rubric (the round itself is a fake: see `started`)
                ("POST", "/api/new/rubric/patches",            YES, NO, NO, YES),
                ("POST", "/api/new/rubric/import",             YES, NO, NO, YES),     # can:rubric (the transcription itself is a fake: see `started`)
                ("POST", "/api/new/rubric/import-text",        YES, NO, NO, YES),
                ("GET",  nq("/api/new/rubric/samples", assignment=HW), YES, NO, NO, YES),   # can:rubric (the results of the sample run)
                ("POST", "/api/new/rubric/samples",            YES, NO, NO, YES),    # can:rubric (the run itself is a fake: see `started`)
                ("POST", "/api/new/rubric/publish",            YES, NO, NO, YES),    # can:rubric (the build itself is a fake: see `started`)
                ("POST", "/api/new/rubric/calibrate",          YES, NO, NO, YES),    # can:rubric (the round itself is a fake: see `started`)
                ("GET",  nq("/api/new/rubric/stale", assignment=HW), YES, YES, NO, YES),   # can:grade (reads only: the works a regrade would take)
                ("GET",  nq("/api/new/rubric/learned"),        YES, NO, NO, YES),     # can:rubric (a course's proposals: no assignment)
                ("POST", "/api/new/rubric/learned",            YES, NO, NO, YES)]     # COURSE_MANAGE: the admin or a manager of this course (a dismiss of an id nobody proposed writes nothing)
POST_BODY = {path: extra for method, path, extra in NEW_ROUTES if method == "POST"}


@pytest.fixture
def started(monkeypatch):
    got = []
    monkeypatch.setattr(actions, "start_grading", lambda *a, **k: got.append((a, k)) or {"running": True})
    # the MiKTeX check and install of this computer are fakes that end at once, and the job is waited for, so the next
    # person of the matrix finds no job running (a real one would answer 409)
    from dashboard import new_jobs
    from rubric import tex
    real_start = new_jobs.start

    def start_and_wait(*a, **k):
        job = real_start(*a, **k)
        for _ in range(1000):
            if not job.running:
                break
            time.sleep(0.005)
        return job
    monkeypatch.setattr(tex, "check", lambda *a, **k: {"found": False, "checked": False, "ok": False, "message": ""})
    monkeypatch.setattr(tex, "install", lambda job: {"ok": True})
    monkeypatch.setattr(new_jobs, "start", start_and_wait)
    # a build of this computer: its materials are "ready" and it builds nothing (the engine is tested in tests/rubric)
    from rubric import build
    monkeypatch.setattr(build, "materials", lambda a_dir: {"ready": {"submissions": 9}})
    monkeypatch.setattr(build, "missing", lambda m: [])
    monkeypatch.setattr(build, "run", lambda *a, **k: {"report": []})
    # a round and the ticking of its patches of this computer: the engine is tested in tests/rubric
    from rubric import rounds
    monkeypatch.setattr(rounds, "run_round", lambda *a, **k: {"n": 1})
    monkeypatch.setattr(rounds, "accept", lambda *a, **k: {"lines": [], "round": {}})
    # a calibration round of this computer: enough graded works, and the engine is tested in tests/rubric
    from rubric import calibration
    monkeypatch.setattr(calibration, "eligible", lambda a_dir: {"graded": 50, "needed": 0, "ok": True})
    monkeypatch.setattr(calibration, "run_calibration", lambda *a, **k: {"n": 1})
    from dashboard import new_rubric_skill
    monkeypatch.setattr(new_rubric_skill, "is_approved", lambda a_dir: True)       # the approval of the rubric is tested in new_rubric/test_skill.py
    # an import of this computer: the file is really saved (and a draft set aside), the transcription and the text save are fakes
    from rubric import importing
    monkeypatch.setattr(importing, "run_import", lambda *a, **k: {"unmatched": []})
    monkeypatch.setattr(importing, "save_text", lambda *a, **k: {"unmatched": [], "problems": []})
    # five sample works graded by the draft on this computer: the engine is tested in tests/rubric
    from rubric import samples
    monkeypatch.setattr(samples, "run_samples", lambda *a, **k: {"numbers": [], "failed": {}, "stopped": False})
    # the grading skill of this computer: a fake build (it is tested in tests/dashboard/new_rubric/test_skill.py) that the screen may start
    monkeypatch.setattr(new_rubric_skill, "can_publish", lambda a_dir: None)
    monkeypatch.setattr(new_rubric_skill, "publish", lambda a_dir, by: {"skill": "grade-fake", "version": 1, "installed": "installed"})
    return got


@pytest.fixture
def rubric_draft(managed, monkeypatch):
    """A built draft of the test assignment (the five labels at 20 points) with a PDF build that needs no TeX, so the table
    editor's routes have something to work on: an allowed person gets 200 or 202, never an answer of a missing draft."""
    from dashboard import new_jobs
    from rubric import draft, pdf
    new_jobs._jobs.clear()
    new_jobs._ids.clear()
    a_dir = managed / COURSE / HW
    set_points(a_dir)
    render = Render()
    monkeypatch.setattr(pdf, "render", render)
    r = rubric_of()
    sha = draft.save_rubric(a_dir, r)
    render(r, draft.draft_dir(a_dir))
    draft.write_state(a_dir, kind="built", step="approve", by="מתן", rendered_from=sha)
    from rubric import remarks
    assert remarks.add(a_dir, "בודקת", "ההורדה גבוהה", q="דף קבוצות 11", letter="א")["id"] == SEEDED_REMARK
    yield
    new_jobs._jobs.clear()               # the approve job of the matrix must not show up as a job of that assignment in another test
    new_jobs._ids.clear()


@pytest.mark.parametrize("method,path,admin,editor,viewer,manager", NEW_MATRIX_2,
                         ids=[f"{m} {p.split('?')[0]}" for m, p, *_ in NEW_MATRIX_2])
def test_each_role_reaches_only_what_it_may_in_the_new_routes(managed, server, started, rubric_draft, method, path, admin, editor, viewer, manager):
    for who, may in ((ADMIN, admin), (EDITOR, editor), (VIEWER, viewer), (MANAGER, manager)):
        mine = {} if path.split("?")[0] in COURSE_ONLY else {"assignment": HW}
        status, got = (get(server, path, who) if method == "GET"
                       else post(server, path, {"course": COURSE, **mine, **POST_BODY[path]}, who))
        if may:
            assert status in (200, 202), (who, status, got)
        else:
            assert status in (401, 403) and "הרשאה" in got["error"], (who, status, got)
    # the admin, the editor and the manager started a regrade; the viewer not, and the details start nothing
    assert len(started) == (3 if (method, path) == ("POST", "/api/new/regrade") else 0)


def _snapshot(root):
    return {p.relative_to(root).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("method,path,extra", NEW_ROUTES, ids=[f"{m} {p}" for m, p, _ in NEW_ROUTES])
def test_new_routes_keep_to_the_course_in_every_semester(semesters, server, started, method, path, extra):
    root, before = semesters, _snapshot(semesters)

    only = path in COURSE_ONLY

    def ask(course, assignment):
        if only and assignment == HW:        # a course's route: it never carries an assignment (the climbs below do, to be refused)
            assignment = None
        named = {} if assignment is None else {"assignment": assignment}
        if method == "GET":
            return get(server, nq(path, course=course, **named), MANAGER)[0]
        return post(server, path, {"course": course, **named, **extra}, MANAGER)[0]
    for target in (DMID, OTHER_DMID):
        for spelled in _spellings(target, root):
            gate = permissions.course_of(path, {"course": spelled})
            assert ask(spelled, HW) == (404 if gate == LA else 403), (spelled, gate)
        assert ask(COURSE, f"{UP}/{target}/{HW}") == 403
        assert ask(target, f"{UP}/{COURSE}/{HW}") == (400 if only else 404)     # a course's route refuses any assignment key
    assert _snapshot(root) == before and started == []


LEARNED = "/api/new/rubric/learned"
EDITOR2 = "editor2@post.bgu.ac.il"


def _propose(root, course):
    """One course-wide decision in `course`'s assignment HW (a proposal for the course manager); returns its proposal id."""
    from rubric import dilemmas
    a_dir = root / course / HW
    got = dilemmas.add(a_dir, [{"source": "new-grader", "q": "דף קבוצות 11", "section": None, "seen": 2, "text": "שאלה", "options": ["כן", "לא"]}])
    dilemmas.decide(a_dir, got[0]["id"], "לא מורידים על סימון וקטור", "course", "מנהלת")
    return f"dilemma:{HW}:{got[0]['id']}"


def _course_written(root, course):
    return [p for p in (root / course).rglob("*") if p.is_file() and (paths.COURSE_SETTINGS in p.parts or paths.LEARNED_PROPOSALS in p.parts)]


def test_only_a_manager_of_that_course_accepts(semesters, server):
    """The manager of Linear Algebra accepts a learned rule of Linear Algebra in this semester and in an earlier one (the permission
    is the course's NAME), never of Discrete Mathematics in either, by no spelling of its id; an editor with can:rubric (who may
    READ the proposals) is refused, and the admin is not."""
    root = semesters
    access.add(root, ADMIN, EDITOR2, "עורכת מחוון", "editor", courses=[LA], can=["rubric", "grade", "review"])
    ids = {c: _propose(root, c) for c in (COURSE, OTHER_LAID, DMID, OTHER_DMID)}
    accept = lambda course, who, **extra: post(server, LEARNED, {"course": course, "id": ids.get(course, "x"), "action": "accept",
                                                                 "text": "לא מורידים על סימון וקטור", **extra}, who)
    for course in (DMID, OTHER_DMID):
        for who in (MANAGER, EDITOR2, EDITOR, VIEWER):
            status, got = accept(course, who)
            assert status == 403 and "הרשאה" in got["error"], (course, who, status, got)
        for spelled in _spellings(course, root):
            for want_course in (spelled, f"{COURSE}/{UP}/{course}"):
                gate = permissions.course_of(LEARNED, {"course": want_course})
                status, got = post(server, LEARNED, {"course": want_course, "id": ids[course], "action": "accept", "text": "כלל"}, MANAGER)
                assert status == (404 if gate == LA else 403), (want_course, gate, status, got)     # as the sibling test: the gate's course decides
        assert _course_written(root, course) == [], course
    for who in (EDITOR2, EDITOR, VIEWER):                                  # of the course, but not its manager
        for course in (COURSE, OTHER_LAID):
            status, got = accept(course, who)
            assert status == 403 and "הרשאה" in got["error"], (course, who, status, got)
    assert _course_written(root, COURSE) == [] and _course_written(root, OTHER_LAID) == []
    status, got = accept(COURSE, MANAGER)
    assert status == 200 and [x["text"] for x in got["settings"]["learned"]] == ["לא מורידים על סימון וקטור"], got
    assert got["proposals"] == [] and got["skillsBehind"] == []
    status, got = accept(OTHER_LAID, MANAGER)                                # the earlier semester: its own folder
    assert status == 200 and [x["text"] for x in got["settings"]["learned"]] == ["לא מורידים על סימון וקטור"], got
    assert get(server, nq("/api/new/course-settings", course=OTHER_LAID), MANAGER)[1]["learned"][0]["by"]
    assert sorted(p.parent.name for p in _course_written(root, COURSE)) == [paths.COURSE_SETTINGS, paths.LEARNED_PROPOSALS]  # the two files of the accepter
    assert _course_written(root, DMID) == [] and _course_written(root, OTHER_DMID) == []
    # the admin accepts too; the dismiss of a manager is hers and leaves the settings alone
    assert post(server, LEARNED, {"course": DMID, "id": ids[DMID], "action": "dismiss"}, ADMIN)[0] == 200
    assert post(server, LEARNED, {"course": OTHER_DMID, "id": ids[OTHER_DMID], "action": "accept", "text": "כלל"}, ADMIN)[0] == 200
    assert get(server, nq(LEARNED, course=DMID), ADMIN)[1]["proposals"] == []
    assert not (root / DMID / paths.COURSE_SETTINGS).exists()


def test_reading_the_proposals_is_for_who_may_build_a_rubric_of_the_course(semesters, server):
    root = semesters
    access.add(root, ADMIN, EDITOR2, "עורכת מחוון", "editor", courses=[LA], can=["rubric"])
    pid = _propose(root, COURSE)
    for who in (MANAGER, EDITOR2, ADMIN):
        status, got = get(server, nq(LEARNED), who)
        assert status == 200 and [p["id"] for p in got["proposals"]] == [pid] and got["proposals"][0]["from"] == HW, (who, got)
    for who in (EDITOR, VIEWER, OTHER):
        assert get(server, nq(LEARNED), who)[0] == 403
    assert get(server, nq(LEARNED, course=DMID), MANAGER)[0] == 403
    assert get(server, nq(LEARNED, course=OTHER_LAID), MANAGER)[1]["proposals"] == []     # another semester: its own, none yet


def test_the_learned_routes_refuse_an_assignment_key(semesters, server):
    root = semesters
    pid = _propose(root, COURSE)
    for extra in ({"assignment": HW}, {"assignment": ""}, {"assignment": f"../{LA}"}, {"assignment": None}):
        status, got = post(server, LEARNED, {"course": COURSE, "id": pid, "action": "dismiss", **extra}, MANAGER)
        assert status == 400 and got["error"], (extra, status, got)
        status, got = post(server, LEARNED, {"course": DMID, "id": pid, "action": "accept", "text": "כלל", **extra}, MANAGER)
        assert status in (400, 403), (extra, status, got)
    assert get(server, nq(LEARNED, assignment=HW), MANAGER)[0] == 400
    assert get(server, nq(LEARNED, course=DMID, assignment=f"../{LA}"), MANAGER)[0] == 400
    assert _course_written(root, COURSE) == [] and _course_written(root, DMID) == []
    # a bad request is a 400 in Hebrew, never a crash or a write
    for body in ({"course": COURSE, "id": pid, "action": "delete"}, {"course": COURSE, "action": "accept", "text": "כלל"},
                 {"course": COURSE, "id": pid, "action": "accept", "text": "  "}, {"course": COURSE, "id": pid, "action": "accept"},
                 {"course": COURSE, "id": 5, "action": "dismiss"}, {"course": COURSE, "id": "nothing", "action": "accept", "text": "כלל"}):
        status, got = post(server, LEARNED, body, MANAGER)
        assert status == 400 and got["error"], (body, status, got)
    assert _course_written(root, COURSE) == []


def test_without_a_list_the_learned_routes_work_as_before(root, server):
    assert get(server, nq(LEARNED))[0] == 200
    assert post(server, LEARNED, {"course": COURSE, "id": "nothing", "action": "dismiss"})[0] == 200


def test_the_course_manage_need_follows_access_manages(team):
    """`allowed(person, COURSE_MANAGE, course)` is `access.manages(person, course NAME)` when a course is known, False otherwise
    (an admin with no known course is not let through: there is no course to manage)."""
    people = {p["email"]: p for p in access.read(team)}
    manager = {**people[ADMIN], "role": "manager", "courses": [LA]}
    allowed = lambda person, course: permissions.allowed(person, permissions.COURSE_MANAGE, course)
    assert allowed(people[ADMIN], LA) and allowed(people[ADMIN], DM) and allowed(manager, LA) and allowed(manager, COURSE)
    assert not allowed(manager, DM) and not allowed(manager, DMID) and not allowed(people[EDITOR], LA) and not allowed(people[VIEWER], LA)
    for unknown in (None, permissions.NO_COURSE):
        assert not allowed(people[ADMIN], unknown) and not allowed(manager, unknown)
    assert not allowed(None, LA)
    assert permissions.need("GET", LEARNED) == "can:rubric" and permissions.need("POST", LEARNED) == permissions.COURSE_MANAGE
    assert permissions.course_of(LEARNED, {"course": f"{DMID}/../{LA}"}) == LA


def test_details_land_in_the_semester_asked(semesters, server):
    """The manager of Linear Algebra saves the rules of Linear Algebra's assignment in 2025-2026/B: that semester's
    Assignment details.json changes and no other file anywhere in the data folder (this semester's is untouched)."""
    root, before = semesters, _snapshot(semesters)
    status, got = post(server, "/api/new/details", {"course": OTHER_LAID, "assignment": HW, "rules": ["x"]}, MANAGER)
    assert status == 200 and got["rules"] == ["x"] and got["course"] == OTHER_LAID, got
    after = _snapshot(root)
    changed = {p for p in set(before) | set(after) if before.get(p) != after.get(p)}
    assert changed == {f"{OTHER_LAID}/{HW}/{paths.INFO}"}, changed
    assert json.loads((root / OTHER_LAID / HW / paths.INFO).read_text(encoding="utf-8"))["submission_rules"] == ["x"]
    assert "submission_rules" not in json.loads((root / COURSE / HW / paths.INFO).read_text(encoding="utf-8"))
    assert get(server, nq("/api/new/details", course=COURSE, assignment=HW), MANAGER)[1]["rules"] == []
    assert get(server, nq("/api/new/details", course=OTHER_LAID, assignment=HW), VIEWER)[1]["rules"] == ["x"]
    # the editor of Discrete Mathematics (no "rubric" in Linear Algebra, and not of the course) writes neither
    for course in (OTHER_LAID, COURSE):
        assert post(server, "/api/new/details", {"course": course, "assignment": HW, "rules": ["y"]}, OTHER)[0] == 403
    assert _snapshot(root) == after


def test_material_lands_in_the_semester_asked(semesters, server):
    """The manager of Linear Algebra files a sheet for the assignment in 2025-2026/B: only files under that
    assignment's folder change (this semester's folder is untouched)."""
    root, before = semesters, _snapshot(semesters)
    status, got = post(server, "/api/new/material", {"course": OTHER_LAID, "assignment": HW, **ONE_PAGE_SHEET}, MANAGER)
    assert status == 200 and [s["sheet"] for s in got["sheets"]] == [1], got
    after = _snapshot(root)
    changed = {p for p in set(before) | set(after) if before.get(p) != after.get(p)}
    assert changed and all(p.startswith(f"{OTHER_LAID}/{HW}/") for p in changed), changed
    assert get(server, nq("/api/new/material", course=COURSE, assignment=HW), MANAGER)[1]["sheets"] == []
    for course in (OTHER_LAID, COURSE):
        assert post(server, "/api/new/material", {"course": course, "assignment": HW, **ONE_PAGE_SHEET}, OTHER)[0] == 403
    assert _snapshot(root) == after


def test_another_course_and_path_spellings_are_refused(managed, server):
    """The rubric state of another course, in any semester and any spelling, is refused before anything is read: no
    state (no moodleId) comes back. (test_new_routes_keep_to_the_course_in_every_semester runs the same spellings over
    every route, rubric included, and checks that nothing on disk changed; this one reads what comes back.)"""
    root = managed
    (root / DMID / HW).mkdir(parents=True, exist_ok=True)
    (root / DMID / HW / paths.INFO).write_text('{"id": "99000009"}', encoding="utf-8")
    for spelled in _spellings(DMID, root):
        status, got = get(server, nq("/api/new/rubric", course=spelled, assignment=HW), MANAGER)
        assert status in (403, 404) and "moodleId" not in got, (spelled, status)
    for climbing in (f"{UP}/{DMID}/{HW}", f"{UP}\\{DMID}\\{HW}"):
        status, got = get(server, nq("/api/new/rubric", assignment=climbing), MANAGER)
        assert status in (403, 404) and "moodleId" not in got, climbing
    # the one the person may read answers, and the editor of another course gets nothing of it
    assert get(server, nq("/api/new/rubric", assignment=HW), MANAGER)[0] == 200
    assert get(server, nq("/api/new/rubric", assignment=HW), OTHER)[0] == 403


def test_a_reviewer_may_add_a_remark_and_a_viewer_may_not(managed, server):
    """POST /api/new/rubric/remark is `can:review` (the same right as editing a grade, which is where a remark is marked):
    the editor of the course (grade + review) and the manager may; the viewer, a grader who may not review, and an editor of
    another course may not, and what they send writes nothing. Starting a round and ticking its patches are `can:rubric`."""
    access.add(managed, ADMIN, GRADER, "בודק", "editor", courses=[LA], can=["grade"])        # grades, but does not review
    remarks_folder = managed / COURSE / HW / "Pedagogy" if (managed / COURSE / HW / "Pedagogy").is_dir() else managed / COURSE / HW / "פדגוגי"
    remarks_folder = remarks_folder / paths.RUBRIC_NOTES / "Rubric remarks"
    body = {"course": COURSE, "assignment": HW, "text": "ההורדה על סימון גבוהה מדי", "q": "דף קבוצות 11", "letter": "א"}
    for who in (VIEWER, GRADER, OTHER):
        status, got = post(server, "/api/new/rubric/remark", body, who)
        assert status in (401, 403) and "הרשאה" in got["error"], (who, status, got)
        assert not remarks_folder.exists()
    status, got = post(server, "/api/new/rubric/remark", body, EDITOR)
    assert status == 200 and got["remark"]["text"] == body["text"] and got["remarks"]["open"] == [got["remark"]]
    assert [p.name for p in remarks_folder.glob("*.json")] == ["מתן.json"]
    assert post(server, "/api/new/rubric/remark", {**body, "text": "ועוד אחת"}, MANAGER)[0] == 200
    # the remark is seen by whoever may read the rubric state, and the editor still cannot start a round or tick a patch
    assert len(get(server, q("/api/new/rubric"), VIEWER)[1]["remarks"]["open"]) == 2
    ids = [r["id"] for r in get(server, q("/api/new/rubric"), EDITOR)[1]["remarks"]["open"]]
    assert post(server, "/api/new/rubric/round", {"course": COURSE, "assignment": HW, "ids": ids, "confirm": True}, EDITOR)[0] == 403
    assert post(server, "/api/new/rubric/patches", {"course": COURSE, "assignment": HW, "round": 1, "accept": [0]}, EDITOR)[0] == 403
