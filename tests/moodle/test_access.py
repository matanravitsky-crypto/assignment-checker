"""The permissions list (moodle/access.py): who is on it, who may change it, and what each role is allowed."""
from __future__ import annotations

import json

import pytest

from moodle import access, paths

ADMIN, EDITOR, VIEWER, STRANGER = "admin@post.bgu.ac.il", "editor@post.bgu.ac.il", "viewer@post.bgu.ac.il", "x@post.bgu.ac.il"
LA, DM = "Linear Algebra", "Discrete Mathematics"


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("BODEK_LOCK_DIR", str(tmp_path / "locks"))
    return tmp_path / "data"


@pytest.fixture
def team(root):
    access.init(root, ADMIN, "מנהל")
    access.add(root, ADMIN, EDITOR, "עורכת", "editor", courses=[LA], can=["grade", "review"])
    access.add(root, ADMIN, VIEWER, "צופה", "viewer", courses=[LA])
    return root


# ---------- no list, first admin ----------
def test_without_a_list_nothing_is_enabled(root):
    assert not access.enabled(root)
    assert access.read(root) == []
    assert access.person(root, ADMIN) is None


def test_init_makes_the_first_admin_and_only_once(root):
    first = access.init(root, "  Admin@Post.BGU.ac.il ", "מנהל")
    assert first["email"] == ADMIN and first["role"] == "admin" and first["added_by"] == access.SETUP
    assert access.enabled(root)
    assert (root / paths.ACCESS / paths.PERMISSIONS).is_file()
    with pytest.raises(access.AccessError):
        access.init(root, STRANGER)
    assert [p["email"] for p in access.read(root)] == [ADMIN]


@pytest.mark.parametrize("bad", ["", "not an email", "a@b", "@post.bgu.ac.il", None, "a b@post.bgu.ac.il"])
def test_an_invalid_email_is_refused(root, bad):
    with pytest.raises(access.AccessError):
        access.init(root, bad)
    assert not access.enabled(root)


# ---------- only an admin changes the list ----------
@pytest.mark.parametrize("by", [EDITOR, VIEWER, STRANGER, "", None, "setup"])
def test_only_an_admin_changes_the_list(team, by):  # "setup" as text is nobody; only the constant itself is the command line
    before = access.read(team)
    for attempt in (lambda: access.add(team, by, "new@post.bgu.ac.il", role="editor"),
                    lambda: access.change(team, by, VIEWER, role="admin"),
                    lambda: access.change(team, by, by or VIEWER, role="admin"),
                    lambda: access.remove(team, by, EDITOR),
                    lambda: access.forget_account(team, by, EDITOR)):
        with pytest.raises(access.AccessError):
            attempt()
    assert access.read(team) == before


def test_add_change_remove(team):
    assert access.person(team, EDITOR)["can"] == ["grade", "review"]
    assert access.person(team, VIEWER)["sees"] == ["progress", "stats"]  # the default of a new viewer
    with pytest.raises(access.AccessError):
        access.add(team, ADMIN, EDITOR, role="viewer")  # already on the list

    access.change(team, ADMIN, VIEWER, sees=["works"], courses=[LA, DM])
    v = access.person(team, VIEWER)
    assert v["sees"] == ["progress", "works"] and v["courses"] == [DM, LA]

    access.change(team, ADMIN, VIEWER, role="editor")  # the viewer's settings do not follow to the new role
    v = access.person(team, VIEWER)
    assert v["role"] == "editor" and "sees" not in v and "can" not in v and v["courses"] == [DM, LA]

    access.remove(team, ADMIN, VIEWER)
    assert access.person(team, VIEWER) is None
    with pytest.raises(access.AccessError):
        access.remove(team, ADMIN, VIEWER)


@pytest.mark.parametrize("fields", [{"role": "owner"}, {"can": ["delete"]}, {"sees": ["names"]}, {"can": "grade"},
                                    {"courses": "Linear Algebra"}, {"sub": "1"}, {"added_by": "me"}])
def test_an_unknown_role_or_setting_is_refused(team, fields):
    before = access.read(team)
    with pytest.raises(access.AccessError):
        access.change(team, ADMIN, EDITOR, **fields)
    assert access.read(team) == before


# ---------- there is always an admin ----------
def test_the_last_admin_cannot_be_removed_or_demoted(team):
    with pytest.raises(access.AccessError):
        access.remove(team, ADMIN, ADMIN)
    with pytest.raises(access.AccessError):
        access.change(team, ADMIN, ADMIN, role="editor")
    assert access.person(team, ADMIN)["role"] == "admin"


def test_handing_the_admin_role_over(team):
    access.change(team, ADMIN, EDITOR, role="admin")      # the new admin
    access.change(team, EDITOR, ADMIN, role="viewer")     # who then lowers the old one
    assert access.person(team, EDITOR)["role"] == "admin"
    assert access.person(team, ADMIN)["role"] == "viewer"
    with pytest.raises(access.AccessError):
        access.add(team, ADMIN, "new@post.bgu.ac.il")     # the old admin no longer changes the list
    access.remove(team, EDITOR, ADMIN)
    assert [p["email"] for p in access.read(team)] == [EDITOR, VIEWER]


# ---------- what each role is allowed ----------
def test_admin_is_allowed_everything(team):
    a = access.person(team, ADMIN)
    for need in ["signed", "admin", "can:pull", "can:return", "sees:works", "something new"]:
        assert access.allows(a, need) and access.allows(a, need, DM)


def test_editor_only_its_actions_and_its_courses(team):
    e = access.person(team, EDITOR)
    assert access.allows(e, "can:grade", LA) and access.allows(e, "can:review", LA)
    assert not access.allows(e, "can:pull", LA) and not access.allows(e, "can:return", LA)
    assert not access.allows(e, "can:grade", DM) and not access.sees_course(e, DM)
    assert all(access.allows(e, f"sees:{s}", LA) for s in access.VIEWER_SEES)  # an editor sees all of its courses
    assert not access.allows(e, "sees:works", DM)
    assert not access.allows(e, "admin") and not access.allows(e, "something new")


def test_editor_without_settings_does_everything_in_every_course(team):
    access.add(team, ADMIN, "full@post.bgu.ac.il", role="editor")
    e = access.person(team, "full@post.bgu.ac.il")
    assert all(access.allows(e, f"can:{c}", course) for c in access.EDITOR_CAN for course in (LA, DM))
    assert not access.allows(e, "admin")


def test_viewer_only_looks_and_only_at_what_was_set(team):
    v = access.person(team, VIEWER)
    assert access.allows(v, "sees:progress", LA) and access.allows(v, "sees:stats", LA)
    assert not access.allows(v, "sees:reports", LA) and not access.allows(v, "sees:works", LA)
    assert not access.allows(v, "sees:progress", DM)
    assert not any(access.allows(v, f"can:{c}", LA) for c in access.EDITOR_CAN)
    assert not access.allows(v, "admin")
    access.change(team, ADMIN, VIEWER, sees=[])  # nothing chosen: progress stays
    assert access.person(team, VIEWER)["sees"] == ["progress"]


def test_someone_not_on_the_list_is_allowed_nothing(team):
    assert access.person(team, STRANGER) is None
    for need in ["signed", "sees:progress", "can:grade", "admin"]:
        assert not access.allows(None, need)
        assert not access.allows({"role": "boss"}, need)


# ---------- a damaged file locks, it does not open ----------
@pytest.mark.parametrize("text", ["", "{not json", "[]", '{"people": []}', '{"people": "all"}',
                                  '{"people": [{"email": "a@b.co", "role": "editor"}]}',            # no admin
                                  '{"people": [{"email": "a@b.co", "role": "king"}]}',
                                  '{"people": [{"email": "a@b.co", "role": "admin"}, {"email": "A@b.co", "role": "admin"}]}'])
def test_a_damaged_file_locks_everyone(root, text):
    f = access.file(root)
    f.parent.mkdir(parents=True)
    f.write_text(text, encoding="utf-8")
    assert access.enabled(root)
    with pytest.raises(access.Broken):
        access.read(root)
    with pytest.raises(access.Broken):
        access.person(root, "a@b.co")
    with pytest.raises(access.AccessError):
        access.init(root, ADMIN)  # and nobody makes themselves the first admin over it
    assert f.read_text(encoding="utf-8") == text


def test_a_file_edited_by_hand_cannot_give_a_viewer_actions(team):
    f = access.file(team)
    data = json.loads(f.read_text(encoding="utf-8"))
    for p in data["people"]:
        if p["email"] == VIEWER:
            p["can"] = list(access.EDITOR_CAN)
    f.write_text(json.dumps(data), encoding="utf-8")
    v = access.person(team, VIEWER)
    assert "can" not in v and not access.allows(v, "can:grade", LA)


# ---------- the account behind the address ----------
def test_the_first_sign_in_binds_the_account(team):
    assert access.bind(team, EDITOR, "google-1")
    assert access.bind(team, EDITOR, "google-1")
    assert not access.bind(team, EDITOR, "google-2")   # the same address, another account
    assert not access.bind(team, STRANGER, "google-3")
    assert not access.bind(team, EDITOR, "")
    access.change(team, ADMIN, EDITOR, can=["pull"])   # a change keeps the account
    assert not access.bind(team, EDITOR, "google-2")
    access.forget_account(team, ADMIN, EDITOR)         # the admin confirms the address moved
    assert access.bind(team, EDITOR, "google-2")


# ---------- the log, conflicts ----------
def test_every_change_is_logged_without_the_account_number(team):
    access.bind(team, EDITOR, "google-1")
    access.change(team, ADMIN, EDITOR, role="viewer")
    access.remove(team, ADMIN, EDITOR)
    log = access.history(team)
    assert [e["action"] for e in log] == ["init", "add", "add", "first_sign_in", "change", "remove"]
    assert log[4]["by"] == ADMIN and log[4]["before"]["role"] == "editor" and log[4]["after"]["role"] == "viewer"
    assert "google-1" not in json.dumps(log)
    assert sorted(p.name for p in (team / paths.ACCESS / paths.PERMISSIONS_LOG).iterdir()) == \
        [f"{ADMIN}.jsonl", f"{EDITOR}.jsonl", "setup.jsonl"]


def test_onedrive_conflict_copies_are_reported(team):
    assert access.conflicts(team) == []
    (team / paths.ACCESS / "Permissions-DESKTOP-ABC.json").write_text("{}", encoding="utf-8")
    assert access.conflicts(team) == ["Permissions-DESKTOP-ABC.json"]



# ---------- transfer ----------
def test_transfer_moves_the_admin_role_in_one_write(team):
    new = access.transfer(team, ADMIN, EDITOR)
    assert new["role"] == "admin" and "can" not in new and "courses" not in new
    assert access.person(team, ADMIN)["role"] == "editor" and "can" not in access.person(team, ADMIN)
    assert sum(p["role"] == "admin" for p in access.read(team)) == 1
    assert access.history(team)[-1]["action"] == "transfer" and access.history(team)[-1]["by"] == ADMIN
    with pytest.raises(access.AccessError):  # the old admin is an editor now
        access.add(team, ADMIN, "new@post.bgu.ac.il")
    access.transfer(team, EDITOR, ADMIN)     # and only the new admin can give it back
    assert access.person(team, ADMIN)["role"] == "admin"


def test_transfer_is_refused_to_a_stranger_to_oneself_and_by_a_non_admin(team):
    before = access.read(team)
    for by, to in ((ADMIN, STRANGER), (ADMIN, ADMIN), (EDITOR, VIEWER), (STRANGER, STRANGER)):
        with pytest.raises(access.AccessError):
            access.transfer(team, by, to)
    assert access.read(team) == before


# ---------- a course manager (Ori, 2026-12-21: admin, course manager, grader) ----------
def test_a_course_manager_does_everything_in_the_course_and_grants_only_there(team):
    access.add(team, ADMIN, "boss@post.bgu.ac.il", "מנהלת", "manager", courses=["Linear Algebra"])
    boss = access.person(team, "boss@post.bgu.ac.il")
    assert all(access.allows(boss, f"can:{c}", "Linear Algebra") for c in access.EDITOR_CAN)
    assert not access.allows(boss, "can:grade", "Discrete Mathematics") and not access.allows(boss, "admin")
    assert access.manages(boss) and access.manages(boss, "Linear Algebra") and not access.manages(boss, "Discrete Mathematics")
    assert not access.manages(access.person(team, EDITOR)) and access.manages(access.person(team, ADMIN), "x")
    new = access.add(team, "boss@post.bgu.ac.il", "g@post.bgu.ac.il", "בודק", "editor", courses=["Linear Algebra"])
    assert new["role"] == "editor" and new["courses"] == ["Linear Algebra"] and "can" not in new
    assert all(access.allows(new, f"can:{c}", "Linear Algebra") for c in access.EDITOR_CAN)   # a grader does it all
    with pytest.raises(access.AccessError):
        access.add(team, "boss@post.bgu.ac.il", "h@post.bgu.ac.il", "", "editor", courses=["Discrete Mathematics"])
    with pytest.raises(access.AccessError):
        access.add(team, "boss@post.bgu.ac.il", "h@post.bgu.ac.il", "", "manager", courses=["Linear Algebra"])
    with pytest.raises(access.AccessError):
        access.change(team, "boss@post.bgu.ac.il", "g@post.bgu.ac.il", role="admin")
    with pytest.raises(access.AccessError):
        access.transfer(team, "boss@post.bgu.ac.il", "g@post.bgu.ac.il")
    access.remove(team, "boss@post.bgu.ac.il", "g@post.bgu.ac.il")
    assert access.person(team, "g@post.bgu.ac.il") is None
    with pytest.raises(access.AccessError):
        access.remove(team, "boss@post.bgu.ac.il", ADMIN)


def test_two_writes_in_a_row_are_both_read(team):
    for _ in range(20):   # same size, same coarse clock tick: the second must not be read from memory as the first
        access.change(team, ADMIN, EDITOR, name="א")
        assert access.person(team, EDITOR)["name"] == "א"
        access.change(team, ADMIN, EDITOR, name="ב")
        assert access.person(team, EDITOR)["name"] == "ב"
