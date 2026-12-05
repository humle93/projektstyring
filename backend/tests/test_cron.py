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
