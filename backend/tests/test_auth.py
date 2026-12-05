"""Login, førstegangsopsætning og sessioner — den fulde auth-cyklus."""
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app import auth, db
from app.main import app


def _register(client, username="henning", password="hemmelig123"):
    return client.post("/api/auth/register", json={"username": username, "password": password})


def _session_row(token):
    with db.get_conn() as conn:
        return conn.execute(
            "SELECT s.user_id, s.expires_at, u.username FROM sessions s"
            " JOIN users u ON u.id = s.user_id WHERE s.token = ?", (token,)).fetchone()


def _insert_session(token, user_id, expires_at):
    with db.get_conn() as conn:
        conn.execute("INSERT INTO sessions(token,user_id,expires_at) VALUES (?,?,?)",
                     (token, user_id, expires_at))


def _first_user_id(client):
    _register(client)
    with db.get_conn() as conn:
        return conn.execute("SELECT id FROM users LIMIT 1").fetchone()["id"]


def test_setup_is_needed_until_the_first_account_exists(client):
    assert client.get("/api/auth/setup").json()["needs_setup"] is True
    assert _register(client).status_code == 201
    assert client.get("/api/auth/setup").json()["needs_setup"] is False


def test_second_account_is_closed_until_registration_is_opened(client, monkeypatch):
    assert _register(client).status_code == 201
    assert _register(client, "mette").status_code == 403
    monkeypatch.setenv("PS_ALLOW_REGISTER", "1")
    assert _register(client, "mette").status_code == 201


def test_registration_validates_username_and_password(client):
    assert _register(client, "ab").status_code == 422
    assert _register(client, "henning", "kort").status_code == 422
    assert client.get("/api/auth/setup").json()["needs_setup"] is True  # intet oprettet


def test_login_persists_a_session_with_expiry_in_the_database(client):
    assert _register(client).status_code == 201
    r = client.post("/api/auth/login", json={"username": "henning", "password": "hemmelig123"})
    assert r.status_code == 200
    row = _session_row(r.json()["token"])
    assert row["username"] == "henning"
    left = datetime.fromisoformat(row["expires_at"]) - datetime.now(timezone.utc)
    assert timedelta(days=auth.SESSION_DAYS - 1) < left <= timedelta(days=auth.SESSION_DAYS)


def test_passwords_are_stored_as_pbkdf2_hashes(client):
    assert _register(client).status_code == 201
    with db.get_conn() as conn:
        stored = conn.execute("SELECT password_hash FROM users").fetchone()["password_hash"]
    assert stored.startswith(f"pbkdf2${auth.ITERATIONS}$")
    assert "hemmelig123" not in stored
    assert auth.verify_password("hemmelig123", stored) is True
    assert auth.verify_password("forkert123", stored) is False
    assert client.post("/api/auth/login", json={"username": "henning", "password": "forkert123"}).status_code == 401


def test_valid_session_authorises_calls_and_survives_a_client_restart(client, auth):
    assert client.get("/api/auth/me", headers=auth).status_code == 200
    assert client.post("/api/projects", json={"name": "Steamgears"}, headers=auth).status_code == 201
    with TestClient(app) as restarted:
        assert restarted.get("/api/auth/me", headers=auth).status_code == 200


def test_missing_unknown_and_foreign_tokens_are_rejected(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/projects").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer findes-ikke"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401


def test_expired_session_is_rejected_but_a_live_one_still_works(client):
    user_id = _first_user_id(client)
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    _insert_session("udloebet-token", user_id, past)
    live = auth.create_session(user_id)

    assert client.get("/api/auth/me", headers={"Authorization": "Bearer udloebet-token"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {live}"}).status_code == 200


def test_expired_sessions_are_purged_when_a_new_session_starts(client):
    user_id = _first_user_id(client)
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    _insert_session("gammel-token", user_id, past)

    auth.create_session(user_id)

    with db.get_conn() as conn:
        assert conn.execute("SELECT COUNT(*) FROM sessions WHERE token='gammel-token'").fetchone()[0] == 0


def test_logout_deletes_the_session_and_the_token_stops_working(client):
    user_id = _first_user_id(client)
    token = auth.create_session(user_id)
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    assert client.post("/api/auth/logout", headers=headers).status_code == 204

    assert _session_row(token) is None
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def _login(client, username="henning", password="hemmelig123"):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_login_is_locked_after_the_configured_number_of_failures(client, monkeypatch):
    monkeypatch.setattr(auth, "LOGIN_MAX_ATTEMPTS", 3)
    assert _register(client).status_code == 201

    for _ in range(3):
        assert _login(client, password="forkert123").status_code == 401

    locked = _login(client, password="forkert123")
    assert locked.status_code == 429
    assert "For mange loginforsøg" in locked.json()["detail"]
    assert int(locked.headers["retry-after"]) > 0
    # Også den rigtige adgangskode afvises, så længe låsen varer.
    assert _login(client).status_code == 429


def test_a_successful_login_clears_the_failure_count(client, monkeypatch):
    monkeypatch.setattr(auth, "LOGIN_MAX_ATTEMPTS", 3)
    assert _register(client).status_code == 201

    for _ in range(2):
        assert _login(client, password="forkert123").status_code == 401
    assert _login(client).status_code == 200

    with db.get_conn() as conn:
        assert conn.execute("SELECT COUNT(*) FROM login_attempts").fetchone()[0] == 0

    # Tælleren starter forfra, så to nye fejl låser ikke.
    for _ in range(2):
        assert _login(client, password="forkert123").status_code == 401
    assert _login(client).status_code == 200


def test_failures_outside_the_window_do_not_lock_the_account(client, monkeypatch):
    monkeypatch.setattr(auth, "LOGIN_MAX_ATTEMPTS", 2)
    assert _register(client).status_code == 201
    old = (datetime.now(timezone.utc) - timedelta(minutes=auth.LOGIN_WINDOW_MINUTES + 1)).isoformat()
    with db.get_conn() as conn:
        conn.execute("INSERT INTO login_attempts(username,failures,first_at,last_at) VALUES (?,?,?,?)",
                     ("henning", 5, old, old))

    assert _login(client, password="forkert123").status_code == 401  # ikke låst

    with db.get_conn() as conn:
        assert conn.execute("SELECT failures FROM login_attempts WHERE username='henning'").fetchone()[0] == 1


def test_a_lock_lifts_when_the_window_has_passed(client, monkeypatch):
    monkeypatch.setattr(auth, "LOGIN_MAX_ATTEMPTS", 2)
    assert _register(client).status_code == 201
    for _ in range(2):
        assert _login(client, password="forkert123").status_code == 401
    assert _login(client).status_code == 429

    old = (datetime.now(timezone.utc) - timedelta(minutes=auth.LOGIN_WINDOW_MINUTES + 1)).isoformat()
    with db.get_conn() as conn:
        conn.execute("UPDATE login_attempts SET first_at=?, last_at=? WHERE username='henning'", (old, old))

    assert _login(client).status_code == 200


def test_unknown_usernames_are_limited_the_same_way(client, monkeypatch):
    """Et 429 må ikke afsløre, om brugernavnet findes."""
    monkeypatch.setattr(auth, "LOGIN_MAX_ATTEMPTS", 2)
    assert _register(client).status_code == 201
    for _ in range(2):
        assert _login(client, "findes-ikke", "forkert123").status_code == 401
    assert _login(client, "findes-ikke", "forkert123").status_code == 429
    # Den rigtige konto er ikke påvirket af den anden tæller.
    assert _login(client).status_code == 200


def test_expired_sessions_can_be_purged_without_a_new_login(client):
    user_id = _first_user_id(client)
    live = auth.create_session(user_id)
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    _insert_session("udloebet-1", user_id, past)
    _insert_session("udloebet-2", user_id, past)

    assert auth.purge_expired_sessions() == 2
    assert auth.purge_expired_sessions() == 0
    assert _session_row("udloebet-1") is None and _session_row("udloebet-2") is None
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {live}"}).status_code == 200


def test_an_expired_token_is_deleted_when_it_is_used(client):
    user_id = _first_user_id(client)
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    _insert_session("udloebet-token", user_id, past)

    assert client.get("/api/auth/me", headers={"Authorization": "Bearer udloebet-token"}).status_code == 401
    assert _session_row("udloebet-token") is None


def test_startup_purges_expired_sessions(client):
    user_id = _first_user_id(client)
    past = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    _insert_session("fra-sidste-opstart", user_id, past)

    with TestClient(app):
        pass

    assert _session_row("fra-sidste-opstart") is None
