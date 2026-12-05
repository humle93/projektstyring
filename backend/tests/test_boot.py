"""Fase 3.2: Termux:Boot-scriptet skal starte backend og crond uden en terminal.

Testene kører installeren og det genererede script som rigtige processer med en
stub for `python` (som run.sh exec'er) og stubs for `termux-wake-lock`/`crond`,
så de beviser boot-flowet — ikke kun at der blev skrevet en fil.
"""
import os
import signal
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "install-boot.sh"

WAKE_LOG = """#!/usr/bin/env bash
echo "wake-lock $*" >> "${STUB_LOG:?}"
"""

CROND = """#!/usr/bin/env bash
echo "crond $*" >> "${STUB_LOG:?}"
"""

PYTHON_STUB = """#!/usr/bin/env bash
echo "python $*" >> "${PY_LOG:?}"
sleep 30
"""


def _env(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    for name, body in (("termux-wake-lock", WAKE_LOG), ("crond", CROND), ("python", PYTHON_STUB)):
        path = bin_dir / name
        path.write_text(body, encoding="utf-8")
        path.chmod(0o755)
    return {
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "HOME": str(tmp_path),
        "STUB_LOG": str(tmp_path / "stubs.log"),
        "PY_LOG": str(tmp_path / "python.log"),
    }


def _run(env, *args):
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=env)


def _target(tmp_path):
    return tmp_path / ".termux" / "boot" / "projektstyring.sh"


def _state(tmp_path):
    return tmp_path / ".local" / "state" / "projektstyring"


def _wait_for(predicate, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return False


def test_install_laegger_et_755_script_i_termux_boot(tmp_path):
    env = _env(tmp_path)

    r = _run(env)

    assert r.returncode == 0, r.stderr
    target = _target(tmp_path)
    assert target.is_file()
    assert target.stat().st_mode & 0o777 == 0o755
    body = target.read_text(encoding="utf-8")
    assert f"REPO='{ROOT}'" in body
    assert "bash ./run.sh" in body
    assert "termux-wake-lock" in body and "crond" in body
    assert ".local/state/projektstyring" in body


def test_install_er_idempotent(tmp_path):
    env = _env(tmp_path)

    _run(env)
    first = _target(tmp_path).read_text(encoding="utf-8")
    r = _run(env)

    assert r.returncode == 0, r.stderr
    assert _target(tmp_path).read_text(encoding="utf-8") == first
    assert len(list((tmp_path / ".termux" / "boot").iterdir())) == 1  # ingen temp-filer tilbage


def test_dry_run_skriver_intet(tmp_path):
    env = _env(tmp_path)

    r = _run(env, "--dry-run")

    assert r.returncode == 0, r.stderr
    assert "termux-wake-lock" in r.stdout and f"REPO='{ROOT}'" in r.stdout
    assert not (tmp_path / ".termux").exists()


def test_remove_fjerner_kun_vores_fil(tmp_path):
    env = _env(tmp_path)
    _run(env)
    foreign = tmp_path / ".termux" / "boot" / "andet.sh"
    foreign.write_text("#!/usr/bin/env bash\n", encoding="utf-8")

    r = _run(env, "--remove")

    assert r.returncode == 0, r.stderr
    assert not _target(tmp_path).exists()
    assert foreign.exists()
    assert _run(env, "--remove").returncode == 0  # kan køres igen


def test_help_og_ukendt_argument(tmp_path):
    env = _env(tmp_path)

    help_run = _run(env, "--help")
    assert help_run.returncode == 0
    assert "Termux:Boot" in help_run.stdout and "--remove" in help_run.stdout
    assert _run(env, "--findes-ikke").returncode == 2


def test_boot_scriptet_starter_wake_lock_crond_og_server(tmp_path):
    env = _env(tmp_path)
    assert _run(env).returncode == 0

    try:
        first = subprocess.run(["bash", str(_target(tmp_path))], capture_output=True, text=True, env=env)
        assert first.returncode == 0, first.stderr
        assert _wait_for(lambda: (tmp_path / "python.log").exists())
        pidfile = _state(tmp_path) / "server.pid"
        assert _wait_for(pidfile.exists)
        assert "uvicorn app.main:app" in (tmp_path / "python.log").read_text(encoding="utf-8")

        boot_log = (_state(tmp_path) / "boot.log").read_text(encoding="utf-8")
        assert "wake-lock: sat" in boot_log
        assert "crond: startet" in boot_log
        assert "server: startet" in boot_log
        assert "crond" in (tmp_path / "stubs.log").read_text(encoding="utf-8")

        # Anden kørsel (fx boot igen) må ikke starte endnu en server
        second = subprocess.run(["bash", str(_target(tmp_path))], capture_output=True, text=True, env=env)
        assert second.returncode == 0, second.stderr
        time.sleep(0.2)
        assert len((tmp_path / "python.log").read_text(encoding="utf-8").strip().splitlines()) == 1
        assert "kører allerede" in (_state(tmp_path) / "boot.log").read_text(encoding="utf-8")
    finally:
        pidfile = _state(tmp_path) / "server.pid"
        if pidfile.exists():
            try:
                os.kill(int(pidfile.read_text(encoding="utf-8").strip()), signal.SIGTERM)
            except (ValueError, ProcessLookupError):
                pass
