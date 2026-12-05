"""Fase 1.4: gendan-vejen — en backup er først bevist, når den er sat tilbage."""
import hashlib
import os
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app import db
from app.backup import create_backup
from app.restore import PRE_RESTORE_RE, inspect, restore_backup

BACKEND = Path(__file__).resolve().parents[1]
WRAPPER = BACKEND.parent / "scripts" / "restore.sh"


def _digest(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _pre_restore_files(directory: Path) -> list[Path]:
    return sorted(p for p in Path(directory).iterdir() if PRE_RESTORE_RE.match(p.name))


def _projects(path: Path) -> list[str]:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return [row[0] for row in conn.execute("SELECT name FROM projects ORDER BY name")]
    finally:
        conn.close()


def test_inspect_reports_integrity_schema_and_counts(client, auth, project, tmp_path):
    backup = create_backup(db.DB_PATH, tmp_path / "backups")

    info = inspect(backup)

    assert info["schema_version"] == len(db.MIGRATIONS)
    assert info["counts"]["users"] == 1
    assert info["counts"]["projects"] == 1
    assert info["size"] == backup.stat().st_size


def test_dry_run_reports_content_and_changes_nothing(client, auth, project, tmp_path):
    backup = create_backup(db.DB_PATH, tmp_path / "backups")
    client.post("/api/projects", json={"name": "Nyt projekt"}, headers=auth)
    before = (_digest(db.DB_PATH), os.stat(db.DB_PATH).st_mtime_ns)

    result = restore_backup(backup, db.DB_PATH, dry_run=True)

    assert result["dry_run"] is True
    assert result["counts"]["projects"] == 1
    assert result["pre_restore"] is None
    assert (_digest(db.DB_PATH), os.stat(db.DB_PATH).st_mtime_ns) == before
    assert _pre_restore_files(tmp_path) == []


def test_restore_brings_a_deleted_project_back(client, auth, project, tmp_path):
    backup = create_backup(db.DB_PATH, tmp_path / "backups")
    assert client.delete(f"/api/projects/{project['id']}", headers=auth).status_code == 204
    assert client.get("/api/projects", headers=auth).json() == []

    result = restore_backup(backup, db.DB_PATH)

    names = [p["name"] for p in client.get("/api/projects", headers=auth).json()]
    assert names == [project["name"]]
    assert result["counts"]["projects"] == 1
    assert result["schema_version"] == len(db.MIGRATIONS)


def test_pre_restore_copy_holds_the_state_that_was_replaced(client, auth, project, tmp_path):
    backup = create_backup(db.DB_PATH, tmp_path / "backups")
    client.delete(f"/api/projects/{project['id']}", headers=auth)

    result = restore_backup(backup, db.DB_PATH, now=datetime(2026, 12, 5, 12, 34, 56, tzinfo=timezone.utc))

    pre = result["pre_restore"]
    assert pre == tmp_path / "pre-restore-20261205-123456.db"
    assert pre.is_file()
    assert PRE_RESTORE_RE.match(pre.name)
    assert _projects(pre) == []  # den slettede tilstand, ikke backup-indholdet
    assert _projects(db.DB_PATH) == [project["name"]]


def test_no_pre_restore_flag_skips_the_copy(client, auth, project, tmp_path):
    backup = create_backup(db.DB_PATH, tmp_path / "backups")

    result = restore_backup(backup, db.DB_PATH, keep_pre_restore=False)

    assert result["pre_restore"] is None
    assert _pre_restore_files(tmp_path) == []


def test_stale_wal_is_removed_and_never_applied(client, auth, project, tmp_path):
    backup = create_backup(db.DB_PATH, tmp_path / "backups")
    wal = Path(f"{db.DB_PATH}-wal")
    shm = Path(f"{db.DB_PATH}-shm")
    wal.write_bytes(b"gammel wal")
    shm.write_bytes(b"gammel shm")

    restore_backup(backup, db.DB_PATH, keep_pre_restore=False)

    # SQLite må gerne genskabe tomme -wal/-shm, men det gamle indhold må ikke
    # være der: så ville det være lagt oven på den gendannede database.
    assert _projects(db.DB_PATH) == [project["name"]]
    for stale in (wal, shm):
        if stale.exists():
            assert b"gammel" not in stale.read_bytes()


def test_corrupt_backup_is_rejected_and_live_database_untouched(client, auth, project, tmp_path):
    create_backup(db.DB_PATH, tmp_path / "backups")
    corrupt = tmp_path / "backups" / "projektstyring-2020-01-01.db"
    corrupt.write_bytes(b"dette er ikke en sqlite-database" * 40)
    before = _digest(db.DB_PATH)

    with pytest.raises(sqlite3.DatabaseError):
        restore_backup(corrupt, db.DB_PATH)

    assert _digest(db.DB_PATH) == before
    assert _pre_restore_files(tmp_path) == []


def test_foreign_sqlite_file_is_rejected(client, auth, project, tmp_path):
    alien = tmp_path / "anden.db"
    conn = sqlite3.connect(alien)
    try:
        conn.execute("CREATE TABLE noter(text TEXT)")
        conn.commit()
    finally:
        conn.close()
    before = _digest(db.DB_PATH)

    with pytest.raises(ValueError, match="projektstyring"):
        restore_backup(alien, db.DB_PATH)

    assert _digest(db.DB_PATH) == before


def test_backup_with_newer_schema_requires_force(client, auth, project, tmp_path):
    backup = create_backup(db.DB_PATH, tmp_path / "backups")
    conn = sqlite3.connect(backup)
    try:
        conn.execute("INSERT INTO schema_migrations(version, name) VALUES (999, 'fra-fremtiden')")
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="skema 999"):
        restore_backup(backup, db.DB_PATH)

    result = restore_backup(backup, db.DB_PATH, force=True)

    assert result["forced"] is True
    assert result["schema_version"] == 999
    assert _projects(db.DB_PATH) == [project["name"]]


def test_missing_backup_fails_without_touching_the_database(client, auth, project, tmp_path):
    before = _digest(db.DB_PATH)

    with pytest.raises(FileNotFoundError, match="findes ikke"):
        restore_backup(tmp_path / "findes-ikke.db", db.DB_PATH)

    assert _digest(db.DB_PATH) == before


def test_live_database_cannot_be_used_as_its_own_backup(client, auth, project):
    with pytest.raises(ValueError, match="levende database"):
        restore_backup(db.DB_PATH, db.DB_PATH)


def test_restore_into_a_fresh_path_creates_the_database(client, auth, project, tmp_path):
    backup = create_backup(db.DB_PATH, tmp_path / "backups")
    target = tmp_path / "ny-mappe" / "gendannet.db"

    result = restore_backup(backup, target)

    assert target.is_file()
    assert result["counts"]["projects"] == 1
    assert _projects(target) == [project["name"]]


def test_restored_database_is_writable_by_the_api(client, auth, project, tmp_path):
    backup = create_backup(db.DB_PATH, tmp_path / "backups")
    client.delete(f"/api/projects/{project['id']}", headers=auth)

    restore_backup(backup, db.DB_PATH)

    created = client.post("/api/projects", json={"name": "Efter gendannelse"}, headers=auth)
    assert created.status_code == 201
    assert client.get("/api/health").json()["schema_version"] == len(db.MIGRATIONS)


def test_cli_dry_run_then_restore(client, auth, project, tmp_path):
    backup = create_backup(db.DB_PATH, tmp_path / "backups")
    client.delete(f"/api/projects/{project['id']}", headers=auth)
    before = _digest(db.DB_PATH)

    dry = subprocess.run(
        [sys.executable, "-m", "app.restore", "--backup", str(backup), "--db", str(db.DB_PATH),
         "--dry-run"], cwd=BACKEND, capture_output=True, text=True)
    assert dry.returncode == 0, dry.stderr
    assert "Dry-run:" in dry.stdout
    assert "1 projekter" in dry.stdout
    assert _digest(db.DB_PATH) == before

    real = subprocess.run(
        [sys.executable, "-m", "app.restore", "--backup", str(backup), "--db", str(db.DB_PATH)],
        cwd=BACKEND, capture_output=True, text=True)
    assert real.returncode == 0, real.stderr
    assert "Gendannet:" in real.stdout
    assert "Pre-restore:" in real.stdout
    assert _projects(db.DB_PATH) == [project["name"]]


def test_cli_exits_nonzero_for_a_missing_backup(client, auth, tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "app.restore", "--backup", str(tmp_path / "nej.db"),
         "--db", str(db.DB_PATH)], cwd=BACKEND, capture_output=True, text=True)

    assert result.returncode == 1
    assert "Gendannelse fejlede" in result.stderr


def test_shell_wrapper_restores_from_any_directory(client, auth, project, tmp_path):
    backup = create_backup(db.DB_PATH, tmp_path / "backups")
    result = subprocess.run(
        ["bash", str(WRAPPER), "--backup", str(backup), "--db", str(db.DB_PATH), "--dry-run"],
        cwd=Path("/"), capture_output=True, text=True,
        env={**os.environ, "PYTHON": sys.executable})

    assert result.returncode == 0, result.stderr
    assert "Dry-run:" in result.stdout
    assert os.access(WRAPPER, os.X_OK)
