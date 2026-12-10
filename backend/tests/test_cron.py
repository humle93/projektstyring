"""Fase 1.3: cron-installationen skal være idempotent og kun røre egne linjer."""
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "install-cron.sh"
TAG = "# projektstyring"

SHIM = """#!/usr/bin/env bash
store="${SHIM_STORE:?}"
if [[ "$1" == "-" ]]; then cat > "$store"; exit 0; fi
if [[ "$1" == "-l" ]]; then cat "$store" 2>/dev/null || exit 1; fi
exit 2
"""


def _env(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    shim = bin_dir / "crontab"
    shim.write_text(SHIM, encoding="utf-8")
    shim.chmod(0o755)
    store = tmp_path / "crontab.txt"
    return {"PATH": f"{bin_dir}:{os.environ['PATH']}", "HOME": str(tmp_path), "SHIM_STORE": str(store)}, store


def _run(env, *args):
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=env)


def _ours(store):
    return [line for line in store.read_text(encoding="utf-8").splitlines() if TAG in line]


def test_install_adds_hourly_sync_and_daily_backup(tmp_path):
    env, store = _env(tmp_path)
    store.write_text("# eksisterende\n0 5 * * * echo hej\n", encoding="utf-8")

    r = _run(env)

    assert r.returncode == 0, r.stderr
    lines = store.read_text(encoding="utf-8").splitlines()
    assert lines[:2] == ["# eksisterende", "0 5 * * * echo hej"]  # fremmede linjer urørt
    assert _ours(store) == [
        f"0 * * * * {SCRIPT.parent}/run-scheduled.sh sync {TAG}",
        f"15 3 * * * {SCRIPT.parent}/run-scheduled.sh daily {TAG}",
    ]


def test_install_is_idempotent(tmp_path):
    env, store = _env(tmp_path)
    store.write_text("0 5 * * * echo hej\n", encoding="utf-8")

    _run(env)
    _run(env)
    _run(env)

    assert len(_ours(store)) == 2
    assert store.read_text(encoding="utf-8").count("echo hej") == 1


def test_remove_deletes_only_our_lines(tmp_path):
    env, store = _env(tmp_path)
    store.write_text("0 5 * * * echo hej\n", encoding="utf-8")
    _run(env)

    r = _run(env, "--remove")

    assert r.returncode == 0, r.stderr
    assert _ours(store) == []
    assert store.read_text(encoding="utf-8").strip() == "0 5 * * * echo hej"
    assert _run(env, "--remove").returncode == 0  # kan køres igen


def test_dry_run_changes_nothing(tmp_path):
    env, store = _env(tmp_path)
    store.write_text("0 5 * * * echo hej\n", encoding="utf-8")

    r = _run(env, "--dry-run")

    assert r.returncode == 0, r.stderr
    assert "run-scheduled.sh sync" in r.stdout and "run-scheduled.sh daily" in r.stdout
    assert store.read_text(encoding="utf-8") == "0 5 * * * echo hej\n"


def test_install_works_with_empty_crontab(tmp_path):
    env, store = _env(tmp_path)  # crontab -l fejler, fordi filen ikke findes endnu

    r = _run(env)

    assert r.returncode == 0, r.stderr
    assert len(_ours(store)) == 2


def test_missing_crontab_explains_how_to_install_cron(tmp_path):
    env, _ = _env(tmp_path)
    env["CRONTAB"] = "findes-ikke"  # uafhængigt af om CI-maskinen selv har cron

    r = _run(env)

    assert r.returncode == 1
    assert "cronie" in r.stderr and "crond" in r.stderr
    assert "apt install cron" in r.stderr


def test_usage_errors(tmp_path):
    env, _ = _env(tmp_path)
    assert _run(env, "--help").returncode == 0
    assert "--remove" in _run(env, "--help").stdout
    assert _run(env, "--findes-ikke").returncode == 2


# --- 1.3: den installerede linje skal også køre i croms minimale miljø ---------

import json
import sys

ROOT = SCRIPT.parents[1]
RUN_SCHEDULED = ROOT / "scripts" / "run-scheduled.sh"
BACKEND = ROOT / "backend"

RCLONE_STUB = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "${RCLONE_LOG:?}"
exit 0
"""


def test_den_installerede_linje_koerer_i_crons_minimale_miljoe(tmp_path):
    """Cron starter jobbet med /bin/sh, fra cwd=/, uden shell-rc og uden venv.

    Testen tager den linje, install-cron.sh faktisk skriver, og kører dens
    kommando i netop det miljø — så en afhængighed af brugerens interaktive
    PATH eller arbejdsmappe bliver rød.
    """
    env, store = _env(tmp_path)
    _run(env)
    daily = [line for line in _ours(store) if " daily " in line][0]
    command = " ".join(daily.split()[5:]).replace(f" {TAG}", "")

    bin_dir = tmp_path / "cron-bin"
    bin_dir.mkdir()
    (bin_dir / "rclone").write_text(RCLONE_STUB, encoding="utf-8")
    (bin_dir / "rclone").chmod(0o755)
    db = tmp_path / "app.db"
    subprocess.run(
        [sys.executable, "-c", "from app.db import init_db; init_db()"],
        cwd=BACKEND, env={"PATH": "/usr/bin:/bin", "PS_DB_PATH": str(db)}, check=True,
    )
    cron_env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "HOME": str(tmp_path),
        "SHELL": "/bin/sh",
        "LOGNAME": "termux",
        "LOCAL_DIR": str(tmp_path / "Projektstyring"),
        "REMOTE": "fake:Projektstyring",
        "LOG_DIR": str(tmp_path / "state"),
        "PS_DB_PATH": str(db),
        "PYTHON": sys.executable,
        "RCLONE_LOG": str(tmp_path / "rclone.log"),
        "MAX_RETRIES": "1",
        "RETRY_WAIT": "0",
    }

    r = subprocess.run(["sh", "-c", command], env=cron_env, cwd="/", capture_output=True, text=True)

    assert r.returncode == 0, r.stdout + r.stderr
    status = json.loads((tmp_path / "state" / "last_scheduled.json").read_text(encoding="utf-8"))
    assert status["status"] == "ok" and status["job"] == "daily"
    assert list((tmp_path / "Projektstyring" / "backups").glob("projektstyring-*.db"))
