"""Live projekt-timere: én aktiv timer pr. bruger, håndhævet i databasen."""
import sqlite3

import pytest

from app import db


def _user_and_project(conn):
    cur = conn.execute("INSERT INTO users(username,password_hash) VALUES ('henning','x')")
    user_id = cur.lastrowid
    cur = conn.execute("INSERT INTO projects(owner_id,name) VALUES (?, 'Steamgears')", (user_id,))
    return user_id, cur.lastrowid


def _open_log(conn, user_id, project_id, started="2026-12-03T09:00:00+00:00"):
    return conn.execute("INSERT INTO time_logs(user_id,project_id,started_at) VALUES (?,?,?)",
                        (user_id, project_id, started))


def test_new_timer_closes_the_previous_one_in_the_database():
    db.init_db()
    with db.get_conn() as conn:
        user_id, project_id = _user_and_project(conn)
        _open_log(conn, user_id, project_id, "2026-12-03T09:00:00+00:00")
        _open_log(conn, user_id, project_id, "2026-12-03T10:00:00+00:00")

    with db.get_conn() as conn:
        rows = conn.execute("SELECT started_at, stopped_at FROM time_logs ORDER BY id").fetchall()
    assert [row["stopped_at"] for row in rows] == ["2026-12-03T10:00:00+00:00", None]


def test_unique_index_blocks_a_second_open_timer():
    db.init_db()
    with db.get_conn() as conn:
        user_id, project_id = _user_and_project(conn)
        _open_log(conn, user_id, project_id)
        closed = conn.execute(
            "INSERT INTO time_logs(user_id,project_id,started_at,stopped_at) VALUES (?,?,?,?)",
            (user_id, project_id, "2026-12-03T08:00:00+00:00", "2026-12-03T08:30:00+00:00")).lastrowid

    conn = db.connect()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE time_logs SET stopped_at=NULL WHERE id=?", (closed,))
    finally:
        conn.close()

    with db.get_conn() as conn:
        assert conn.execute("SELECT COUNT(*) FROM time_logs WHERE stopped_at IS NULL").fetchone()[0] == 1


def test_each_user_keeps_their_own_active_timer():
    db.init_db()
    with db.get_conn() as conn:
        user_id, project_id = _user_and_project(conn)
        _open_log(conn, user_id, project_id)
        other = conn.execute("INSERT INTO users(username,password_hash) VALUES ('mette','x')").lastrowid
        _open_log(conn, other, project_id, "2026-12-03T09:30:00+00:00")

    with db.get_conn() as conn:
        open_rows = conn.execute("SELECT COUNT(*) FROM time_logs WHERE stopped_at IS NULL").fetchone()[0]
    assert open_rows == 2  # invarianten gælder pr. bruger, ikke globalt


def test_migration_closes_duplicate_open_timers_in_an_old_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "legacy.db"))
    conn = db.connect()
    conn.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
                            password_hash TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now')));
        CREATE TABLE projects (id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL, name TEXT NOT NULL,
                               description TEXT DEFAULT '', color TEXT DEFAULT '#6366f1',
                               archived INTEGER DEFAULT 0, created_at TEXT DEFAULT (datetime('now')));
        CREATE TABLE tasks (id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL, title TEXT NOT NULL,
                            status TEXT DEFAULT 'todo', due_date TEXT,
                            created_at TEXT DEFAULT (datetime('now')), updated_at TEXT DEFAULT (datetime('now')));
        CREATE TABLE time_logs (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, project_id INTEGER NOT NULL,
                                task_id INTEGER, started_at TEXT NOT NULL, stopped_at TEXT, note TEXT DEFAULT '');
        INSERT INTO users(username,password_hash) VALUES ('henning','x');
        INSERT INTO projects(owner_id,name) VALUES (1,'Gammelt projekt');
        INSERT INTO time_logs(user_id,project_id,started_at) VALUES (1,1,'2026-01-01T08:00:00+00:00');
        INSERT INTO time_logs(user_id,project_id,started_at) VALUES (1,1,'2026-01-01T09:00:00+00:00');
    """)
    conn.commit()
    conn.close()
    assert db.schema_version() == 0  # ingen schema_migrations endnu

    db.init_db()

    with db.get_conn() as conn:
        open_rows = conn.execute("SELECT started_at FROM time_logs WHERE stopped_at IS NULL").fetchall()
        closed = conn.execute("SELECT started_at, stopped_at FROM time_logs WHERE stopped_at IS NOT NULL").fetchall()
        objects = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master")}
    assert [row["started_at"] for row in open_rows] == ["2026-01-01T09:00:00+00:00"]  # nyeste beholdes
    assert [row["started_at"] for row in closed] == ["2026-01-01T08:00:00+00:00"]
    assert closed[0]["stopped_at"] == closed[0]["started_at"]  # lukket uden negativ varighed
    assert {"uniq_active_timer_per_user", "stop_previous_timer"} <= objects
    assert db.schema_version() == len(db.MIGRATIONS)


def test_two_starts_leave_exactly_one_open_timer(client, auth, project):
    for _ in range(2):
        r = client.post("/api/timers/start", json={"project_id": project["id"]}, headers=auth)
        assert r.status_code == 201

    with db.get_conn() as conn:
        open_rows = conn.execute("SELECT COUNT(*) FROM time_logs WHERE stopped_at IS NULL").fetchone()[0]
        total = conn.execute("SELECT COUNT(*) FROM time_logs").fetchone()[0]
    assert (open_rows, total) == (1, 2)

    active = client.get("/api/timers/active", headers=auth).json()
    assert active["active"]["project_id"] == project["id"]
    assert active["server_time"]  # klienten korrigerer for ur-forskel med denne
