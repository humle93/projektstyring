"""Helse-endpointet: readiness for database og skema, uden login."""
import os

from app import db


def _delete_database():
    """Fjern databasefilen som en fejlet gendannelse ville gøre det (inkl. WAL-filer)."""
    for suffix in ("", "-wal", "-shm"):
        try:
            os.remove(db.DB_PATH + suffix)
        except FileNotFoundError:
            pass


def test_health_is_ok_for_a_migrated_database_without_login(client):
    r = client.get("/api/health")

    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["database"] == "ok"
    assert body["schema_version"] == len(db.MIGRATIONS) == body["expected_schema_version"]
    assert body["time"]  # klienter og check-remote.sh kan se, hvornår svaret blev givet


def test_health_fails_when_the_database_file_is_gone(client):
    _delete_database()

    r = client.get("/api/health")

    assert r.status_code == 503
    body = r.json()
    assert body["ok"] is False
    assert body["schema_version"] == 0
    assert body["expected_schema_version"] == len(db.MIGRATIONS)
    assert "schema_migrations" in body["database"]


def test_health_fails_when_the_file_is_not_a_database(client, monkeypatch, tmp_path):
    corrupt = tmp_path / "korrupt.db"
    corrupt.write_bytes(b"dette er ikke en sqlite-database\n" * 20)
    monkeypatch.setattr(db, "DB_PATH", str(corrupt))

    r = client.get("/api/health")

    assert r.status_code == 503
    body = r.json()
    assert body["ok"] is False
    assert "kan ikke læses" in body["database"]


def test_health_fails_when_the_database_cannot_be_opened(client, monkeypatch, tmp_path):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "findes-ikke" / "under.db"))

    r = client.get("/api/health")

    assert r.status_code == 503
    assert "kan ikke åbnes" in r.json()["database"]


def test_health_fails_when_the_schema_is_older_than_the_code(client):
    newest = max(version for version, _, _ in db.MIGRATIONS)
    with db.get_conn() as conn:
        conn.execute("DELETE FROM schema_migrations WHERE version = ?", (newest,))

    r = client.get("/api/health")

    assert r.status_code == 503
    body = r.json()
    assert body["schema_version"] == newest - 1
    assert body["expected_schema_version"] == newest
    assert "start backend igen" in body["database"]


def test_health_fails_when_the_database_is_newer_than_the_code(client):
    with db.get_conn() as conn:
        conn.execute("INSERT INTO schema_migrations(version, name) VALUES (999, 'fra nyere kode')")

    r = client.get("/api/health")

    assert r.status_code == 503
    body = r.json()
    assert body["schema_version"] == 999
    assert "kender kun" in body["database"]


def test_health_recovers_once_the_schema_matches_again(client):
    newest = max(version for version, _, _ in db.MIGRATIONS)
    with db.get_conn() as conn:
        conn.execute("DELETE FROM schema_migrations WHERE version = ?", (newest,))
    assert client.get("/api/health").status_code == 503

    db.init_db()  # som et nyt serverstart ville gøre

    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["schema_version"] == newest
