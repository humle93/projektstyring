"""Fase 1.3: det job, cron-linjen kalder, skal virke uden en telefon.

Testene kører de rigtige scripts (run-scheduled.sh -> backup.sh/sync.sh) mod en
rigtig SQLite-database og en rclone-stub på PATH, så de beviser jobbet — ikke kun
at crontabben blev skrevet. Selve cron-tick'et kræver stadig maskinen/telefonen.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "run-scheduled.sh"
BACKEND = ROOT / "backend"

RCLONE = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "${RCLONE_LOG:?}"
exit "${RCLONE_EXIT:-0}"
"""


def _env(tmp_path, rclone_exit=0):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    shim = bin_dir / "rclone"
    shim.write_text(RCLONE, encoding="utf-8")
    shim.chmod(0o755)
    env = {
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "HOME": str(tmp_path),
        "LOCAL_DIR": str(tmp_path / "Projektstyring"),
        "REMOTE": "fake:Projektstyring",
        "LOG_DIR": str(tmp_path / "state"),
        "PS_DB_PATH": str(tmp_path / "app.db"),
        "PYTHON": sys.executable,
        "RCLONE_LOG": str(tmp_path / "rclone.log"),
        "RCLONE_EXIT": str(rclone_exit),
        "MAX_RETRIES": "1",
        "RETRY_WAIT": "0",
    }
    subprocess.run(
        [sys.executable, "-c", "from app.db import init_db; init_db()"],
        cwd=BACKEND, env=env, check=True, capture_output=True,
    )
    return env


def _run(env, *args):
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=env)


def _rclone_calls(tmp_path):
    log = tmp_path / "rclone.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def _status(tmp_path):
    return json.loads((tmp_path / "state" / "last_scheduled.json").read_text(encoding="utf-8"))


def test_daily_tager_backup_og_sender_den_til_drive(tmp_path):
    env = _env(tmp_path)

    r = _run(env, "daily")

    assert r.returncode == 0, r.stdout + r.stderr
    backups = list((tmp_path / "Projektstyring" / "backups").glob("projektstyring-*.db"))
    assert len(backups) == 1
    assert backups[0].stat().st_size > 0
    calls = _rclone_calls(tmp_path)
    assert any(call.startswith("sync ") for call in calls), calls
    assert any("fake:Projektstyring" in call for call in calls), calls
    status = _status(tmp_path)
    assert status["status"] == "ok"
    assert status["job"] == "daily"
    log_text = next((tmp_path / "state").glob("scheduled-*.log")).read_text(encoding="utf-8")
    assert "Start: job=daily" in log_text


def test_sync_sender_kun_og_laver_ingen_backup(tmp_path):
    env = _env(tmp_path)

    r = _run(env, "sync")

    assert r.returncode == 0, r.stdout + r.stderr
    assert not (tmp_path / "Projektstyring" / "backups").exists()
    calls = _rclone_calls(tmp_path)
    assert sum(1 for call in calls if call.startswith("sync ")) == 1, calls
    status = _status(tmp_path)
    assert status["status"] == "ok"
    assert status["job"] == "sync"


def test_ukendt_job_afvises_uden_at_røre_noget(tmp_path):
    env = _env(tmp_path)

    r = _run(env, "daglig")

    assert r.returncode == 2
    assert "sync eller daily" in r.stderr
    assert _rclone_calls(tmp_path) == []
    assert not (tmp_path / "state" / "last_scheduled.json").exists()


def test_tomt_job_afvises(tmp_path):
    env = _env(tmp_path)

    r = _run(env)

    assert r.returncode == 2
    assert "sync eller daily" in r.stderr


def test_backup_fejl_stopper_foer_sync(tmp_path):
    env = _env(tmp_path)
    env["PS_DB_PATH"] = str(tmp_path / "findes-ikke.db")

    r = _run(env, "daily")

    assert r.returncode == 1
    assert _status(tmp_path)["status"] == "fail"
    assert _status(tmp_path)["message"] == "backup fejlede"
    assert _rclone_calls(tmp_path) == []


def test_sync_fejl_giver_exit_1_og_status_fail(tmp_path):
    env = _env(tmp_path, rclone_exit=1)

    r = _run(env, "sync")

    assert r.returncode == 1
    status = _status(tmp_path)
    assert status["status"] == "fail" and status["message"] == "sync fejlede"


def test_status_filen_viser_seneste_job(tmp_path):
    env = _env(tmp_path)

    _run(env, "sync")
    assert _status(tmp_path)["job"] == "sync"

    _run(env, "daily")
    assert _status(tmp_path)["job"] == "daily"
    assert _status(tmp_path)["status"] == "ok"


def test_loggen_samler_alle_koersler_i_dagens_fil(tmp_path):
    env = _env(tmp_path)

    _run(env, "sync")
    _run(env, "daily")

    log_text = next((tmp_path / "state").glob("scheduled-*.log")).read_text(encoding="utf-8")
    assert log_text.count("Start: job=") == 2
    assert "Start: job=sync" in log_text and "Start: job=daily" in log_text
