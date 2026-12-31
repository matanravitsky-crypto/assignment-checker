"""Signing in (dashboard/auth.py): Google's signed token is checked, and only someone on the permissions list gets in."""
from __future__ import annotations

import base64
import hashlib
import json

import pytest

from dashboard import auth
from moodle import access, paths
from tests.dashboard import auth_key as K

AUD = "test-client.apps.googleusercontent.com"
NOW = 1_800_000_100
KEYS = {K.KID: (K.N, K.E)}
ADMIN, EDITOR = "admin@post.bgu.ac.il", "editor@post.bgu.ac.il"
_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


def b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def sign(signed: bytes, d: int = K.D, n: int = K.N) -> bytes:
    """RS256 as Google signs it, with the test key."""
    k = (n.bit_length() + 7) // 8
    digest = hashlib.sha256(signed).digest()
    em = b"\x00\x01" + b"\xff" * (k - 3 - len(_PREFIX) - len(digest)) + b"\x00" + _PREFIX + digest
    return pow(int.from_bytes(em, "big"), d, n).to_bytes(k, "big")


def token(head: dict | None = None, d: int = K.D, **claims) -> str:
    """A token "from Google" for the admin, valid at NOW. `claims` replace fields; a value of ... removes the field."""
    body = {"iss": "https://accounts.google.com", "aud": AUD, "sub": "1000001", "email": ADMIN, "email_verified": True,
            "hd": "post.bgu.ac.il", "name": "Test Admin", "iat": NOW - 100, "exp": NOW + 3500, **claims}
    body = {k: v for k, v in body.items() if v is not ...}
    signed = b64(json.dumps({"alg": "RS256", "kid": K.KID, **(head or {})}).encode()) + "." + b64(json.dumps(body).encode())
    return signed + "." + b64(sign(signed.encode(), d))


def check(tok, **kw):
    return auth.verify(tok, KEYS, **{"audience": AUD, "now": NOW, **kw})


def refused(tok, reason, **kw):
    with pytest.raises(auth.AuthError) as e:
        check(tok, **kw)
    assert e.value.reason == reason, e.value.reason


# ---------- the signature ----------
def test_a_token_signed_by_openssl_is_accepted():
    """The signature check agrees with OpenSSL, an implementation that is not ours."""
    who = check(K.OPENSSL_TOKEN)
    assert who == {"email": ADMIN, "sub": "1000001", "name": "Test Admin", "hd": "post.bgu.ac.il"}


def test_a_token_signed_here_is_accepted():
    assert check(token())["email"] == ADMIN
    assert check(token(iss="accounts.google.com"))["email"] == ADMIN
    assert check(token(email="  Admin@Post.BGU.ac.il "))["email"] == ADMIN


def test_changing_one_letter_breaks_it():
    head, body, sig = K.OPENSSL_TOKEN.split(".")
    claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    claims["email"] = "someone.else@post.bgu.ac.il"       # the same signature over another address
    refused(f"{head}.{b64(json.dumps(claims).encode())}.{sig}", "bad_token")
    flipped = sig[:-2] + ("A" if sig[-2] != "A" else "B") + sig[-1]
    refused(f"{head}.{body}.{flipped}", "bad_token")
    refused(f"{head}.{body}.", "bad_token")
    refused(f"{head}.{body}.{b64(bytes(256))}", "bad_token")
    refused(f"{head}.{body}.{b64(K.N.to_bytes(256, 'big'))}", "bad_token")   # a "signature" as large as the key


def test_a_token_signed_with_another_key_is_refused():
    refused(token(d=K.D ^ 2), "bad_token")                 # not Google's private key
    refused(token(head={"kid": "some-other-key"}), "unknown_key")
    refused(token(head={"kid": None}), "unknown_key")


@pytest.mark.parametrize("alg", ["none", "HS256", "RS512", "PS256", "", None])
def test_only_rs256(alg):
    refused(token(head={"alg": alg}), "bad_token")
    head = b64(json.dumps({"alg": alg, "kid": K.KID}).encode())
    body = K.OPENSSL_TOKEN.split(".")[1]
    refused(f"{head}.{body}.", "bad_token")                 # "alg: none" with no signature at all


def test_a_weak_or_odd_key_is_refused():
    small_n = (1 << 1023) + 1
    assert not auth._signature_ok(b"x", bytes(128), small_n, 65537)   # a 1024-bit key
    signed = b"a.b"
    assert auth._signature_ok(signed, sign(signed), K.N, K.E)
    assert not auth._signature_ok(signed, sign(signed), K.N, 1)        # e = 1 would accept the block itself
    assert not auth._signature_ok(signed, sign(signed), K.N, 2)
    assert not auth._signature_ok(signed, b"\x00" + sign(signed), K.N, K.E)
    assert not auth._signature_ok(signed + b" ", sign(signed), K.N, K.E)


def test_a_block_with_extra_bytes_after_the_hash_is_refused():
    """The classic forgery against sloppy checks (e = 3): a short padding and garbage after the hash."""
    k = 256
    digest = hashlib.sha256(b"a.b").digest()
    em = b"\x00\x01" + b"\xff" * 8 + b"\x00" + _PREFIX + digest
    em += b"\x00" * (k - len(em))
    forged = pow(int.from_bytes(em, "big"), K.D, K.N).to_bytes(k, "big")  # even signed with the real key
    assert not auth._signature_ok(b"a.b", forged, K.N, K.E)


@pytest.mark.parametrize("junk", ["", "abc", "a.b", "a.b.c.d", "....", None, 5, "é.é.é", "a b.c.d", "x" * 9000 + ".a.b",
                                  b64(b"[]") + "." + b64(b"{}") + ".AAAA", b64(b"{}") + "." + b64(b"5") + ".AAAA"])
def test_junk_is_refused_and_nothing_crashes(junk):
    refused(junk, "bad_token")


# ---------- what the token says ----------
def test_a_token_given_to_another_site_is_refused():
    refused(token(aud="another-app.apps.googleusercontent.com"), "not_for_us")
    refused(token(aud=[AUD]), "not_for_us")
    refused(token(aud=...), "not_for_us")
    refused(token(iss="https://accounts.google.com.evil.example"), "not_for_us")
    refused(token(iss=...), "not_for_us")


def test_no_client_id_no_sign_in():
    refused(token(), "not_configured", audience="")
    refused(token(aud=""), "not_configured", audience="")


def test_an_expired_token_is_refused():
    refused(token(exp=NOW - 61), "expired")
    assert check(token(exp=NOW - 59))                      # a minute of clock difference is allowed
    refused(token(exp=...), "expired")
    refused(token(exp="tomorrow"), "expired")
    refused(token(exp=True), "expired")
    refused(token(iat=NOW + 600), "expired")               # "issued" ten minutes from now
    refused(K.OPENSSL_TOKEN, "expired", now=1_800_003_600 + 61)


def test_an_unverified_address_is_refused():
    refused(token(email_verified=False), "unverified")
    refused(token(email_verified="true"), "unverified")    # the word, not the fact
    refused(token(email_verified=...), "unverified")
    refused(token(email=...), "unverified")
    refused(token(email="not an address"), "unverified")
    refused(token(sub=...), "unverified")
    refused(token(sub=""), "unverified")


UNI = ("post.bgu.ac.il", "bgu.ac.il")


def test_any_google_account_unless_the_setting_names_organisations():
    assert check(token(hd=...))                            # a private Google account (part of the team is on Gmail)
    assert check(token(hd="bgu.ac.il"))
    refused(token(hd=...), "other_account", allowed_domains=UNI)
    refused(token(hd="gmail.com"), "other_account", allowed_domains=UNI)
    refused(token(hd="post.bgu.ac.il.evil.example"), "other_account", allowed_domains=UNI)
    assert check(token(hd="POST.bgu.ac.il"), allowed_domains=UNI)
    refused(token(hd="bgu.ac.il"), "other_account", allowed_domains=("post.bgu.ac.il",))


# ---------- Google's keys ----------
def jwks(kid=K.KID):
    return {"keys": [{"kty": "RSA", "alg": "RS256", "use": "sig", "kid": kid,
                      "n": b64(K.N.to_bytes(256, "big")), "e": b64(K.E.to_bytes(3, "big"))},
                     {"kty": "EC", "kid": "not-rsa"}, {"kty": "RSA", "kid": "broken", "n": "!!", "e": "AQAB"}, "junk"]}


def test_keys_are_fetched_kept_and_read_again(tmp_path):
    calls = []
    fetch = lambda: calls.append(1) or jwks()
    keys = auth.GoogleKeys(tmp_path / "keys.json", fetch)
    assert keys.get(K.KID, now=NOW) == KEYS and calls == [1]
    assert keys.get(K.KID, now=NOW + 3600) == KEYS and calls == [1]            # known and fresh: Google is not asked
    again = auth.GoogleKeys(tmp_path / "keys.json", lambda: pytest.fail("asked Google"))
    assert again.get(K.KID, now=NOW + 3600) == KEYS                             # after a restart: from the file
    assert keys.get(K.KID, now=NOW + 25 * 3600) == KEYS and calls == [1, 1]     # a day old: refreshed


def test_an_unknown_key_asks_google_but_not_in_a_loop(tmp_path):
    calls = []
    keys = auth.GoogleKeys(tmp_path / "keys.json", lambda: calls.append(1) or jwks())
    keys.get(K.KID, now=NOW)
    for i in range(20):                                                         # 20 tokens with an invented key id
        assert "nope" not in keys.get("nope", now=NOW + 1 + i)
    assert len(calls) == 1
    keys.get("nope", now=NOW + auth.KEYS_RETRY_S + 1)
    assert len(calls) == 2


def test_no_network_keeps_the_keys_there_are(tmp_path):
    answers = [jwks()]
    def fetch():
        if answers:
            return answers.pop()
        raise OSError("no network")
    keys = auth.GoogleKeys(tmp_path / "keys.json", fetch)
    assert keys.get(K.KID, now=NOW) == KEYS
    assert keys.get(K.KID, now=NOW + 30 * 3600) == KEYS    # old, and Google does not answer: still these
    empty = auth.GoogleKeys(tmp_path / "none.json", lambda: {"keys": "?"})
    assert empty.get(K.KID, now=NOW) == {}


# ---------- sessions ----------
def test_a_session_lasts_a_day():
    s = auth.Sessions()
    key, until = s.open(ADMIN, now=NOW)
    assert until == NOW + 24 * 3600 and len(key) >= 40
    assert s.who(key, now=NOW + 1) == ADMIN
    assert s.who(key, now=until - 1) == ADMIN
    assert s.who(key, now=until) is None
    assert s.who(key, now=NOW + 1) is None                 # once expired it is gone


def test_only_the_exact_key_opens_a_session():
    s = auth.Sessions()
    key, _ = s.open(ADMIN, now=NOW)
    other, _ = s.open(EDITOR, now=NOW)
    assert key != other and s.who(other, now=NOW) == EDITOR
    for wrong in ["", None, key[:-1], key + "a", key.upper(), 5, ADMIN, auth.Sessions._h(key)]:
        assert s.who(wrong, now=NOW) is None
    assert key not in repr(s._open)                        # only its hash is kept


def test_sign_out_and_removing_someone():
    s = auth.Sessions()
    a1, _ = s.open(ADMIN, now=NOW)
    a2, _ = s.open(ADMIN, now=NOW)
    e, _ = s.open(EDITOR, now=NOW)
    s.close(a1)
    assert s.who(a1, now=NOW) is None and s.who(a2, now=NOW) == ADMIN
    assert s.close_all(ADMIN) == 1
    assert s.who(a2, now=NOW) is None and s.who(e, now=NOW) == EDITOR


def test_an_update_keeps_everyone_signed_in(tmp_path):
    """The server that stops to update hands its sessions to the one that comes up (Matan, 2026-12-31: every update
    signed everyone out, a few times a day). Each still ends when it would have."""
    f, old, new = tmp_path / "work" / auth.HANDOVER_FILE, auth.Sessions(), auth.Sessions()
    key, until = old.open(ADMIN, now=NOW)
    gone, _ = old.open(EDITOR, now=NOW)
    old.close(gone)
    old.hand_over(f, now=NOW + 60)
    assert key not in f.read_text(encoding="utf-8")        # the file opens nothing by itself
    new.take_over(f, now=NOW + 65)
    assert not f.exists()
    assert new.who(key, now=NOW + 70) == ADMIN and new.who(gone, now=NOW + 70) is None
    assert new.who(key, now=until) is None


@pytest.mark.parametrize("text", [None, "", "{", "[]", '{"at": "x", "open": {}}', '{"at": %d, "open": {"h": 5}}' % NOW,
                                  '{"at": %d, "open": {"h": ["a@b", %d]}}' % (NOW - 3600, NOW + 60),
                                  '{"at": %d, "open": {"h": ["a@b", %d]}}' % (NOW, NOW + 90 * 24 * 3600)])
def test_an_old_or_damaged_handover_opens_nothing(tmp_path, text):
    f, s = tmp_path / auth.HANDOVER_FILE, auth.Sessions()
    if text is not None:
        f.write_text(text, encoding="utf-8")
    s.take_over(f, now=NOW)
    assert s._open == {} and not f.exists()


def test_the_number_of_sessions_is_bounded(monkeypatch):
    monkeypatch.setattr(auth, "MAX_SESSIONS", 3)
    s = auth.Sessions()
    keys = [s.open(ADMIN, now=NOW + i)[0] for i in range(5)]
    assert [s.who(k, now=NOW + 10) is not None for k in keys] == [False, False, True, True, True]


# ---------- signing in ----------
@pytest.fixture
def team(tmp_path, monkeypatch):
    monkeypatch.setenv("BODEK_LOCK_DIR", str(tmp_path / "locks"))
    monkeypatch.setenv("GOOGLE_CLIENT_ID", AUD)
    monkeypatch.delenv("SIGN_IN_DOMAINS", raising=False)
    root = tmp_path / "data"
    access.init(root, ADMIN, "מנהל")
    access.add(root, ADMIN, EDITOR, "עורכת", "editor")
    return root


@pytest.fixture
def google(tmp_path):
    return auth.GoogleKeys(tmp_path / "keys.json", jwks)


def log(root):
    d = root / paths.ACCESS / paths.SIGN_IN_LOG
    return [json.loads(line) for p in sorted(d.glob("*.jsonl")) for line in p.read_text(encoding="utf-8").splitlines()]


def test_someone_on_the_list_signs_in(team, google):
    s = auth.Sessions()
    got = auth.sign_in(team, token(), google, s, now=NOW)
    assert got["person"]["email"] == ADMIN and got["person"]["role"] == "admin" and got["until"] == NOW + 24 * 3600
    assert auth.current(team, got["key"], s, now=NOW + 5)["role"] == "admin"
    assert auth.current(team, "another key", s, now=NOW + 5) is None
    assert access.person(team, ADMIN)["sub"] == "1000001"  # the account is bound at the first sign-in
    assert [(e["action"], e.get("who")) for e in log(team)] == [("signed_in", ADMIN)]


def test_a_real_google_account_that_is_not_on_the_list_stays_out(team, google):
    s = auth.Sessions()
    with pytest.raises(auth.AuthError) as e:
        auth.sign_in(team, token(email="student@post.bgu.ac.il", sub="77"), google, s, now=NOW)
    assert e.value.reason == "not_listed" and s._open == {}
    entry, = log(team)
    assert entry["action"] == "refused" and entry["reason"] == "not_listed"
    assert "student" not in json.dumps(entry)              # a student's address is not written to the shared folder


def test_knowing_the_address_is_not_enough(team, google):
    s = auth.Sessions()
    for attempt in [ADMIN, json.dumps({"email": ADMIN}), token(d=K.D ^ 2), token(aud="another-app"), token(exp=NOW - 100),
                    token(email_verified=False)]:
        with pytest.raises(auth.AuthError):
            auth.sign_in(team, attempt, google, s, now=NOW)
    assert s._open == {} and "sub" not in access.person(team, ADMIN)
    assert all(e["action"] == "refused" for e in log(team)) and len(log(team)) == 6


def test_the_same_address_on_another_google_account_stays_out(team, google):
    s = auth.Sessions()
    auth.sign_in(team, token(), google, s, now=NOW)
    with pytest.raises(auth.AuthError) as e:
        auth.sign_in(team, token(sub="2000002"), google, s, now=NOW)
    assert e.value.reason == "other_account_same_address"
    access.forget_account(team, ADMIN, ADMIN)              # the admin confirms the new account
    assert auth.sign_in(team, token(sub="2000002"), google, s, now=NOW)["person"]["email"] == ADMIN


def test_someone_removed_is_out_at_the_next_request(team, google):
    s = auth.Sessions()
    key = auth.sign_in(team, token(email=EDITOR, sub="5"), google, s, now=NOW)["key"]
    assert auth.current(team, key, s, now=NOW + 1)["role"] == "editor"
    access.change(team, ADMIN, EDITOR, role="viewer")
    assert auth.current(team, key, s, now=NOW + 2)["role"] == "viewer"   # the role is read from the list every time
    access.remove(team, ADMIN, EDITOR)
    assert auth.current(team, key, s, now=NOW + 3) is None
    assert s.who(key, now=NOW + 3) is None                               # and the session was closed


def test_a_damaged_list_locks_sign_in_too(team, google):
    s = auth.Sessions()
    key = auth.sign_in(team, token(), google, s, now=NOW)["key"]
    access.file(team).write_text("{broken", encoding="utf-8")
    with pytest.raises(auth.AuthError) as e:
        auth.sign_in(team, token(), google, s, now=NOW)
    assert e.value.reason == "broken_list"
    with pytest.raises(access.Broken):
        auth.current(team, key, s, now=NOW + 1)


def test_without_a_client_id_nobody_signs_in(team, google, monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID")
    monkeypatch.setattr(auth, "CLIENT_ID", "")              # a system whose Google registration is missing
    assert auth.client_id() == ""
    with pytest.raises(auth.AuthError) as e:
        auth.sign_in(team, token(), google, auth.Sessions(), now=NOW)
    assert e.value.reason == "not_configured"


def test_the_domains_setting(team, google, monkeypatch):
    monkeypatch.setenv("SIGN_IN_DOMAINS", "example.ac.il")
    assert auth.domains() == ("example.ac.il",)
    with pytest.raises(auth.AuthError) as e:
        auth.sign_in(team, token(), google, auth.Sessions(), now=NOW)
    assert e.value.reason == "other_account"
