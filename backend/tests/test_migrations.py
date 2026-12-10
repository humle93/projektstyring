"""Simpel migreringsmekanisme: nummererede migreringer, der kun kører én gang."""
from app import db


def test_fresh_database_is_at_latest_version():
    assert db.schema_version() == len(db.MIGRATIONS) == max(v for v, _, _ in db.MIGRATIONS)
    with db.get_conn() as conn:
        names = {row["name"] for row in conn.execute("PRAGMA table_info(time_logs)")}
    assert "updated_at" in names


def test_legacy_database_is_upgraded_without_losing_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "legacy.db"))
    conn = db.connect()
    conn.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
                            password_hash TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now')));
        CREATE TABLE projects (id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL, name TEXT NOT NULL,
                               description TEXT DEFAULT '', color TEXT DEFAULT '#6366f1',
                               archived INTEGER DEFAULT 0, created_at TEXT DEFAULT (datetime('now')));
        CREATE TABLE time_logs (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL,
                                project_id INTEGER NOT NULL, task_id INTEGER,
                                started_at TEXT NOT NULL, stopped_at TEXT, note TEXT DEFAULT '');
        INSERT INTO users(username, password_hash) VALUES ('henning', 'x');
        INSERT INTO projects(owner_id, name) VALUES (1, 'Gammelt projekt');
        INSERT INTO time_logs(user_id, project_id, started_at, stopped_at, note)
            VALUES (1, 1, '2026-01-01T09:00:00+00:00', '2026-01-01T10:00:00+00:00', 'gammel række');
    """)
    conn.commit()
    conn.close()
    assert db.schema_version() == 0  # ingen schema_migrations endnu

    db.init_db()

    with db.get_conn() as conn:
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(time_logs)")}
        row = conn.execute("SELECT note, updated_at FROM time_logs").fetchone()
    assert "updated_at" in columns
    assert row["note"] == "gammel række"
    assert row["updated_at"] == "2026-01-01T10:00:00+00:00"
    assert db.schema_version() == len(db.MIGRATIONS)


def test_migrations_are_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "twice.db"))
    db.init_db()
    with db.get_conn() as conn:
        assert db.migrate(conn) == []  # intet nyt at køre
    with db.get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
    assert count == len(db.MIGRATIONS)
