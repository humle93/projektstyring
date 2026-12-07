"""3.2: `backend/run.sh` er den kommando Termux starter — den skal virke som ./run.sh.

Testen starter scriptet som en rigtig proces (ikke uvicorn direkte), fra en anden
arbejdsmappe, med `python` på PATH som i Termux, og venter på grønt /api/health.
"""
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "backend" / "run.sh"


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _env(tmp_path, port):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    # Som i Termux heder kommandoen `python`; shim'en exec'er venv'ens interpreter,
    # så sys.prefix (og dermed uvicorn) stadig er venv'ens — et symlink ville pege
    # på systemets python og miste pakkerne.
    shim = bin_dir / "python"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
    shim.chmod(0o755)
    return {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "HOME": str(tmp_path),
        "HOST": "127.0.0.1",
        "PORT": str(port),
        "PS_DB_PATH": str(tmp_path / "app.db"),
    }


def _stop(process):
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=15)


def _wait_for_health(port, process, timeout=30):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        if process.poll() is not None:
            out, err = process.communicate()
            raise AssertionError(f"run.sh stoppede (exit {process.returncode}):\n{out}\n{err}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as response:
                return response.status, json.loads(response.read())
        except Exception as error:  # serveren lytter endnu ikke
            last = error
            time.sleep(0.2)
    raise AssertionError(f"/api/health svarede ikke inden {timeout}s: {last}")


def test_run_sh_starter_serveren_og_svarer_paa_health(tmp_path):
    assert os.access(SCRIPT, os.X_OK), "run.sh skal kunne køres som ./run.sh (755)"
    port = _free_port()
    env = _env(tmp_path, port)

    process = subprocess.Popen(
        ["./run.sh"], cwd=SCRIPT.parent, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True,
    )
    try:
        status, body = _wait_for_health(port, process)
    finally:
        _stop(process)

    assert status == 200
    assert body["ok"] is True and body["database"] == "ok"
    # Databasen blev oprettet på den sti, miljøet pegede på — ikke i repoet.
    assert (tmp_path / "app.db").is_file()


def test_run_sh_virker_fra_en_vilkaarlig_arbejdsmappe(tmp_path):
    port = _free_port()
    env = _env(tmp_path, port)
    env["ORIGINAL_CWD_MARK"] = "1"

    process = subprocess.Popen(
        [str(SCRIPT)], cwd="/", env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True,
    )
    try:
        status, _ = _wait_for_health(port, process)
    finally:
        _stop(process)

    assert status == 200
