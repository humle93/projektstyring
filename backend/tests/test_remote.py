"""Fase 3.2: check-remote.sh skal bevise fjernadgang — og fejle ærligt.

Testene lægger stub-binærer for `tailscale`, `getent`, `curl` og `python3` i PATH
og kører det rigtige script som proces, så både den grønne vej, hver fejlvej,
exit-koderne, TCP-fallback'en uden curl og timeouten bliver dækket.
"""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check-remote.sh"
BASH = shutil.which("bash") or "bash"

TAILSCALE = """#!/usr/bin/env bash
case "$*" in
  "status --json")
    [[ "${TS_MODE:-ok}" == "hang" ]] && sleep 30
    [[ "${TS_MODE:-ok}" == "fail" ]] && exit 1
    printf '{"BackendState":"%s","Self":{"DNSName":"%s"}}\\n' "${TS_STATE:-Running}" "${TS_NAME:-telefon.tail1234.ts.net.}"
    ;;
  "ip -4")
    printf '%s\\n' "${TS_IP-100.101.102.103}"
    ;;
  *) exit 3 ;;
esac
"""

GETENT = """#!/usr/bin/env bash
[[ "${DNS_MODE:-ok}" == "fail" ]] && exit 2
printf '%s %s\\n' "${DNS_IP:-100.101.102.103}" "$2"
"""

CURL = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "${CURL_LOG:?}"
[[ "${CURL_EXIT:-0}" == "0" ]] || exit "${CURL_EXIT}"
exit 0
"""

PYTHON3 = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "${PY3_LOG:?}"
[[ "${PY3_EXIT:-0}" == "0" ]] || exit "${PY3_EXIT}"
exit 0
"""

BASE_PATH = "/usr/bin:/bin"


def _stub(bin_dir, name, body):
    path = bin_dir / name
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)


def _env(tmp_path, with_tailscale=True):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    if with_tailscale:
        _stub(bin_dir, "tailscale", TAILSCALE)
    _stub(bin_dir, "getent", GETENT)
    _stub(bin_dir, "curl", CURL)
    env = {
        "PATH": f"{bin_dir}:{BASE_PATH}",
        "HOME": str(tmp_path),
        "CURL_LOG": str(tmp_path / "curl.log"),
        "PY3_LOG": str(tmp_path / "py3.log"),
    }
    return env


def _run(env, *args):
    return subprocess.run([BASH, str(SCRIPT), *args], capture_output=True, text=True, env=env)


def _minbin(tmp_path, with_python3=True):
    """PATH uden curl: kun de værktøjer scriptet selv bruger (og evt. en python3-stub)."""
    minbin = tmp_path / "minbin"
    minbin.mkdir(exist_ok=True)
    for tool in ("sed", "grep", "head", "tr", "awk", "timeout", "env", "bash", "sleep"):
        (minbin / tool).symlink_to(f"/usr/bin/{tool}")
    for stub in ("tailscale", "getent"):
        (minbin / stub).write_text((tmp_path / "bin" / stub).read_text(encoding="utf-8"), encoding="utf-8")
        (minbin / stub).chmod(0o755)
    if with_python3:
        (minbin / "python3").write_text(PYTHON3, encoding="utf-8")
        (minbin / "python3").chmod(0o755)
    return minbin


def _curl_calls(tmp_path):
    log = tmp_path / "curl.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def test_groen_vej_rapporterer_alle_fem_kontroller(tmp_path):
    env = _env(tmp_path)

    r = _run(env)

    assert r.returncode == 0, r.stdout + r.stderr
    for navn in ("tailscale", "daemon", "ip", "magicdns", "port"):
        assert f"OK    {navn}" in r.stdout, r.stdout
    assert "Fjernadgang virker: http://telefon.tail1234.ts.net:8000" in r.stdout
    # Porten blev prøvet på tailnet-IP'en, ikke localhost
    assert _curl_calls(tmp_path) == ["-fsS --max-time 5 -o /dev/null http://100.101.102.103:8000/api/health"]


def test_json_er_maskinlaesbart_og_indeholder_kontrollerne(tmp_path):
    env = _env(tmp_path)

    r = _run(env, "--json")

    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(r.stdout)
    assert data == {
        "ok": True,
        "port": 8000,
        "ip": "100.101.102.103",
        "name": "telefon.tail1234.ts.net",
        "checks": [
            {"navn": "tailscale", "status": "ok", "besked": "tailscale fundet"},
            {"navn": "daemon", "status": "ok", "besked": "BackendState=Running"},
            {"navn": "ip", "status": "ok", "besked": "100.101.102.103"},
            {"navn": "magicdns", "status": "ok", "besked": "telefon.tail1234.ts.net -> 100.101.102.103"},
            {"navn": "port", "status": "ok", "besked": "http://100.101.102.103:8000/api/health svarer"},
        ],
    }


def test_manglende_tailscale_giver_exit_10(tmp_path):
    env = _env(tmp_path, with_tailscale=False)

    r = _run(env)

    assert r.returncode == 10, r.stdout + r.stderr
    assert "FEJL  tailscale" in r.stdout
    assert "findes ikke i PATH" in r.stdout


def test_daemon_som_ikke_svarer_giver_exit_11(tmp_path):
    env = _env(tmp_path)
    env["TS_MODE"] = "fail"

    r = _run(env)

    assert r.returncode == 11
    assert "tailscale status svarede ikke" in r.stdout


def test_backend_state_ikke_running_giver_exit_11(tmp_path):
    env = _env(tmp_path)
    env["TS_STATE"] = "Stopped"

    r = _run(env)

    assert r.returncode == 11
    assert "BackendState=Stopped" in r.stdout


def test_haengende_daemon_kaldes_af_med_timeout(tmp_path):
    env = _env(tmp_path)
    env["TS_MODE"] = "hang"
    env["TIMEOUT"] = "1"

    started = time.time()
    r = _run(env)
    elapsed = time.time() - started

    assert r.returncode == 11, r.stdout + r.stderr
    assert elapsed < 8, f"scriptet hang i {elapsed:.1f}s"
    assert "svarede ikke inden 1s" in r.stdout


def test_ingen_tailnet_ip_giver_exit_12(tmp_path):
    env = _env(tmp_path)
    env["TS_IP"] = ""

    r = _run(env)

    assert r.returncode == 12
    assert "ingen tailnet-IPv4" in r.stdout


def test_magicdns_der_ikke_slaar_op_giver_exit_13(tmp_path):
    env = _env(tmp_path)
    env["DNS_MODE"] = "fail"

    r = _run(env)

    assert r.returncode == 13
    assert "slår op til 'intet', ikke 100.101.102.103" in r.stdout


def test_magicdns_der_peger_forkert_giver_exit_13(tmp_path):
    env = _env(tmp_path)
    env["DNS_IP"] = "100.64.0.9"

    r = _run(env, "--json")

    assert r.returncode == 13
    data = json.loads(r.stdout)
    assert data["ok"] is False
    assert data["checks"][-1]["navn"] == "magicdns"
    assert data["checks"][-1]["status"] == "fejl"


def test_port_der_ikke_svarer_giver_exit_14(tmp_path):
    env = _env(tmp_path)
    env["CURL_EXIT"] = "7"

    r = _run(env)

    assert r.returncode == 14
    assert "http://100.101.102.103:8000/api/health svarer ikke" in r.stdout


def test_uden_curl_falder_tilbage_til_tcp_tjek(tmp_path):
    env = _env(tmp_path)
    env["PATH"] = str(_minbin(tmp_path))

    r = _run(env)

    assert r.returncode == 0, r.stdout + r.stderr
    assert "TCP 100.101.102.103:8000 svarer" in r.stdout
    assert "Fjernadgang virker" in r.stdout
    call = (tmp_path / "py3.log").read_text(encoding="utf-8")
    assert "socket.create_connection" in call
    assert call.rstrip().endswith("100.101.102.103 8000 5"), call


def test_tcp_fallback_der_ikke_svarer_giver_exit_14(tmp_path):
    env = _env(tmp_path)
    env["PATH"] = str(_minbin(tmp_path))
    env["PY3_EXIT"] = "1"

    r = _run(env)

    assert r.returncode == 14, r.stdout + r.stderr
    assert "TCP 100.101.102.103:8000 svarer ikke" in r.stdout


def test_hverken_curl_eller_python_giver_exit_14(tmp_path):
    env = _env(tmp_path)
    env["PATH"] = str(_minbin(tmp_path, with_python3=False))

    r = _run(env)

    assert r.returncode == 14, r.stdout + r.stderr
    assert "hverken curl eller python3" in r.stdout


def test_help_og_ukendt_argument(tmp_path):
    env = _env(tmp_path)

    help_run = _run(env, "--help")
    assert help_run.returncode == 0
    assert "exit" in help_run.stdout.lower() or "Exit:" in help_run.stdout
    assert "--json" in help_run.stdout
    assert _run(env, "--findes-ikke").returncode == 2
