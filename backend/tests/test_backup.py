"""Fase 1.4: daglig SQLite-backup uden at røre den levende database."""
import hashlib
import os
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app import db
from app.backup import BACKUP_RE, backup_name, create_backup, prune

BACKEND = Path(__file__).resolve().parents[1]
WRAPPER = BACKEND.parent / "scripts" / "backup.sh"


def _digest(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _insert_user(conn, name: str) -> None:
    conn.execute("INSERT INTO users(username,password_hash) VALUES (?, 'x')", (name,))


def test_backup_is_valid_sqlite_copy_with_data_and_schema(tmp_path):
    db.init_db()
    with db.get_conn() as conn:
        _insert_user(conn, "henning")

    target = create_backup(db.DB_PATH, tmp_path / "backups")

    assert BACKUP_RE.match(target.name)
    copy = sqlite3.connect(target)
    try:
        assert copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert copy.execute("SELECT username FROM users").fetchall() == [("henning",)]
        assert copy.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] == len(db.MIGRATIONS)
    finally:
        copy.close()


def test_live_database_file_is_never_modified(tmp_path):
    db.init_db()
    with db.get_conn() as conn:
        _insert_user(conn, "henning")
    before = (_digest(db.DB_PATH), os.stat(db.DB_PATH).st_mtime_ns)

    create_backup(db.DB_PATH, tmp_path)

    assert (_digest(db.DB_PATH), os.stat(db.DB_PATH).st_mtime_ns) == before


def test_backup_includes_writes_that_only_live_in_wal(tmp_path):
    db.init_db()
    writer = db.connect()  # WAL-forbindelse holdes åben, så noget kun ligger i -wal
    try:
        _insert_user(writer, "fra-wal")
        writer.commit()
        target = create_backup(db.DB_PATH, tmp_path)
    finally:
        writer.close()

    copy = sqlite3.connect(target)
    try:
        assert copy.execute("SELECT COUNT(*) FROM users WHERE username='fra-wal'").fetchone()[0] == 1
    finally:
        copy.close()


def test_second_run_same_day_overwrites_instead_of_piling_up(tmp_path):
    db.init_db()
    with db.get_conn() as conn:
        _insert_user(conn, "henning")
    same_day = datetime(2026, 12, 3, 3, 15, tzinfo=timezone.utc)
    first = create_backup(db.DB_PATH, tmp_path, now=same_day)
    with db.get_conn() as conn:
        _insert_user(conn, "senere")
    second = create_backup(db.DB_PATH, tmp_path, now=same_day)

    assert first == second
    assert [p.name for p in tmp_path.iterdir() if BACKUP_RE.match(p.name)] == [second.name]
    copy = sqlite3.connect(second)
    try:
        assert copy.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2
    finally:
        copy.close()


def test_prune_keeps_newest_and_leaves_foreign_files_alone(tmp_path):
    dest = tmp_path / "backups"  # egen mappe: conftest lægger test.db i tmp_path
    dest.mkdir()
    for day in range(1, 6):
        (dest / f"projektstyring-2026-11-0{day}.db").write_bytes(b"gammel")
    note = dest / "notat.txt"
    note.write_text("behold mig", encoding="utf-8")

    removed = prune(dest, keep=2)

    assert sorted(p.name for p in dest.iterdir()) == [
        "notat.txt", "projektstyring-2026-11-04.db", "projektstyring-2026-11-05.db"]
    assert len(removed) == 3
    assert note.read_text(encoding="utf-8") == "behold mig"


def test_missing_database_fails_and_leaves_no_file(tmp_path):
    missing = tmp_path / "findes-ikke.db"
    with pytest.raises(FileNotFoundError, match="findes ikke"):
        create_backup(missing, tmp_path / "backups")
    assert not (tmp_path / "backups").exists()


def test_cli_writes_backup_and_reports_path(tmp_path):
    db.init_db()
    dest = tmp_path / "cli-backups"
    result = subprocess.run(
        [sys.executable, "-m", "app.backup", "--db", str(db.DB_PATH), "--dest", str(dest)],
        cwd=BACKEND, capture_output=True, text=True)

    assert result.returncode == 0, result.stderr
    assert Path(result.stdout.strip()).is_file()
    assert BACKUP_RE.match(Path(result.stdout.strip()).name)


def test_cli_exits_nonzero_for_missing_database(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "app.backup", "--db", str(tmp_path / "nej.db"),
         "--dest", str(tmp_path / "backups")],
        cwd=BACKEND, capture_output=True, text=True)

    assert result.returncode == 1
    assert "Backup fejlede" in result.stderr
    assert not (tmp_path / "backups").exists()


def test_shell_wrapper_runs_backup_from_any_directory(tmp_path):
    db.init_db()
    dest = tmp_path / "wrapper-backups"
    result = subprocess.run(
        ["bash", str(WRAPPER), "--db", str(db.DB_PATH), "--dest", str(dest)],
        cwd=Path("/"), capture_output=True, text=True,
        env={**os.environ, "PYTHON": sys.executable})

    assert result.returncode == 0, result.stderr
    assert [p.name for p in dest.iterdir() if BACKUP_RE.match(p.name)]
