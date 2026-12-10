"""Doctor: ét lokalt svar på, om setuppet er sundt — og hvad der skal rettes."""
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

from app import db
from app.backup import create_backup

BACKEND = Path(__file__).resolve().parents[1]
WRAPPER = BACKEND.parent / "scripts" / "doctor.sh"


def _run(db_path, backup_dir, cwd=Path("/"), env_extra=None):
    env = {**os.environ, "PYTHON": sys.executable,
           "PS_DB_PATH": str(db_path), "PS_BACKUP_DIR": str(backup_dir)}
    env.pop("PYTHONPATH", None)
    env.update(env_extra or {})
    return subprocess.run(["bash", str(WRAPPER)], cwd=cwd, capture_output=True,
                          text=True, env=env)


def _healthy(tmp_path):
    db.init_db()
    with db.get_conn() as conn:
        conn.execute("INSERT INTO users(username,password_hash) VALUES ('henning','x')")
    backups = tmp_path / "backups"
    create_backup(db.DB_PATH, backups)
    return backups


def test_healthy_setup_exits_zero_and_lists_every_check(tmp_path):
    backups = _healthy(tmp_path)

    result = _run(db.DB_PATH, backups)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "✓ python " in result.stdout
    assert "✓ backend-afhængigheder (fastapi, uvicorn, pydantic)" in result.stdout
    assert "integritet ok" in result.stdout
    assert "scripts/backup.sh og scripts/restore.sh er kørbare" in result.stdout
    assert "nyeste projektstyring-" in result.stdout
    assert "Alt ser sundt ud." in result.stdout
    assert os.access(WRAPPER, os.X_OK)


def test_missing_database_names_the_file_and_the_fix(tmp_path):
    backups = _healthy(tmp_path)

    result = _run(tmp_path / "findes-ikke.db", backups)

    assert result.returncode == 1
    assert "database findes ikke" in result.stdout
    assert "./backend/run.sh" in result.stdout
    assert "problem(er) fundet" in result.stdout
    assert "Traceback" not in result.stdout + result.stderr


def test_corrupt_database_is_reported_with_the_restore_path(tmp_path):
    backups = _healthy(tmp_path)
    corrupt = tmp_path / "oedelagt.db"
    corrupt.write_bytes(b"ikke en sqlite-database" * 40)

    result = _run(corrupt, backups)

    assert result.returncode == 1
    assert "databasen er ikke intakt" in result.stdout
    assert "./scripts/restore.sh --backup" in result.stdout
    assert "Traceback" not in result.stdout + result.stderr


def test_database_without_schema_tables_is_reported(tmp_path):
    backups = _healthy(tmp_path)
    empty = tmp_path / "tom.db"
    conn = sqlite3.connect(empty)
    conn.close()

    result = _run(empty, backups)

    assert result.returncode == 1
    assert "mangler tabellerne users, projects, time_logs" in result.stdout
    assert "./backend/run.sh" in result.stdout


def test_old_schema_tells_you_to_start_the_backend(tmp_path):
    backups = _healthy(tmp_path)
    with db.get_conn() as conn:
        conn.execute("DELETE FROM schema_migrations WHERE version = "
                     "(SELECT MAX(version) FROM schema_migrations)")

    result = _run(db.DB_PATH, backups)

    assert result.returncode == 1
    assert f"skema {len(db.MIGRATIONS) - 1}, koden har {len(db.MIGRATIONS)}" in result.stdout
    assert "så migreringerne kører" in result.stdout


def test_newer_schema_tells_you_to_update_the_code(tmp_path):
    backups = _healthy(tmp_path)
    with db.get_conn() as conn:
        conn.execute("INSERT INTO schema_migrations(version, name) VALUES (999, 'fra-fremtiden')")

    result = _run(db.DB_PATH, backups)

    assert result.returncode == 1
    assert "skema 999, men koden kender kun" in result.stdout
    assert "opdatér koden: git pull" in result.stdout


def test_missing_backup_script_is_named_with_the_chmod_fix(tmp_path):
    backups = _healthy(tmp_path)
    root = tmp_path / "kopi"
    shutil.copytree(BACKEND / "app", root / "backend" / "app",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (root / "scripts").mkdir()
    shutil.copy2(WRAPPER, root / "scripts" / "doctor.sh")

    result = subprocess.run(
        ["bash", str(root / "scripts" / "doctor.sh")], cwd=Path("/"),
        capture_output=True, text=True,
        env={**os.environ, "PYTHON": sys.executable, "PS_DB_PATH": str(db.DB_PATH),
             "PS_BACKUP_DIR": str(backups)})

    assert result.returncode == 1
    assert "scripts/backup.sh mangler" in result.stdout
    assert "scripts/restore.sh mangler" in result.stdout
    assert "chmod 755 scripts/backup.sh scripts/restore.sh" in result.stdout
    assert "integritet ok" in result.stdout  # resten af tjekkene kører stadig


def test_no_backups_is_a_problem_with_the_backup_command(tmp_path):
    empty = tmp_path / "tom-backup"
    empty.mkdir()
    db.init_db()

    result = _run(db.DB_PATH, empty)

    assert result.returncode == 1
    assert f"ingen backups i {empty}" in result.stdout
    assert "kør: ./scripts/backup.sh" in result.stdout


def test_corrupt_newest_backup_is_reported(tmp_path):
    backups = _healthy(tmp_path)
    (backups / "projektstyring-2099-01-01.db").write_bytes(b"oedelagt" * 50)

    result = _run(db.DB_PATH, backups)

    assert result.returncode == 1
    assert "nyeste backup er ikke intakt" in result.stdout
    assert "projektstyring-2099-01-01.db" in result.stdout
    assert "brug en ældre fil" in result.stdout


def test_missing_dependency_is_reported_with_install_command(tmp_path):
    backups = _healthy(tmp_path)
    fake = tmp_path / "fake-modules"
    fake.mkdir()
    (fake / "fastapi.py").write_text('raise ImportError("simuleret")\n', encoding="utf-8")

    result = _run(db.DB_PATH, backups, env_extra={"PYTHONPATH": str(fake)})

    assert result.returncode == 1
    assert "backend-afhængigheder: mangler fastapi" in result.stdout
    assert "pip install -r backend/requirements.txt" in result.stdout
    assert "Traceback" not in result.stdout + result.stderr


def test_help_exits_zero_with_danish_description(tmp_path):
    result = subprocess.run(["bash", str(WRAPPER), "--help"], capture_output=True,
                            text=True, env={**os.environ, "PYTHON": sys.executable})

    assert result.returncode == 0
    assert "Lokalt sundhedstjek" in result.stdout
