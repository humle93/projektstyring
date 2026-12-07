"""Fase 3.2: Termux:Boot-scriptet skal starte backend og crond uden en terminal.

Testene kører installeren og det genererede script som rigtige processer med
stubbe for `python` (backend), `python3` (health-probe) og
`termux-wake-lock`/`crond`, så de beviser boot-flowet — ikke kun at der blev
skrevet en fil. Health-stubben svarer med koderne i `HEALTH_CODES` i
rækkefølge (den sidste gentages), så ventetiden på et grønt `/api/health` kan
måles.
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
exit "${WAKE_RC:-0}"
"""

CROND = """#!/usr/bin/env bash
echo "crond $*" >> "${STUB_LOG:?}"
exit "${CROND_RC:-0}"
"""

PYTHON_STUB = """#!/usr/bin/env bash
echo "python $*" >> "${PY_LOG:?}"
sleep 30
"""

# Health-probe: svarer med næste kode fra køen og noterer hvert kald, så testen
# kan se, at boot-scriptet faktisk ventede og spurgte igen.
PYTHON3_STUB = """#!/usr/bin/env bash
codes="${HEALTH_CODES:?}"
state="${HEALTH_STATE:?}"
calls=$(cat "$state" 2>/dev/null || echo 0)
calls=$((calls + 1))
echo "$calls" > "$state"
echo "python3 probe $calls" >> "${PY3_LOG:?}"
total=$(wc -l < "$codes" | tr -d ' ')
if [[ "$calls" -ge "$total" ]]; then
  sed -n "${total}p" "$codes"
else
  sed -n "${calls}p" "$codes"
fi
"""


def _env(tmp_path, codes=("200",), health_timeout="10", tools=None, wake_rc=0, crond_rc=0):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    bodies = {"termux-wake-lock": WAKE_LOG, "crond": CROND, "python": PYTHON_STUB, "python3": PYTHON3_STUB}
    for name in (bodies if tools is None else tools):
        path = bin_dir / name
        path.write_text(bodies[name], encoding="utf-8")
        path.chmod(0o755)
    codes_file = tmp_path / "health-codes"
    codes_file.write_text("\n".join(codes) + "\n", encoding="utf-8")
    return {
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "HOME": str(tmp_path),
        "STUB_LOG": str(tmp_path / "stubs.log"),
        "PY_LOG": str(tmp_path / "python.log"),
        "PY3_LOG": str(tmp_path / "python3.log"),
        "HEALTH_CODES": str(codes_file),
        "HEALTH_STATE": str(tmp_path / "health-calls"),
        "PS_BOOT_HEALTH_TIMEOUT": health_timeout,
        "WAKE_RC": str(wake_rc),
        "CROND_RC": str(crond_rc),
    }


def _run(env, *args):
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=env)


def _target(tmp_path):
    return tmp_path / ".termux" / "boot" / "projektstyring.sh"


def _state(tmp_path):
    return tmp_path / ".local" / "state" / "projektstyring"


def _boot_log(tmp_path):
    return (_state(tmp_path) / "boot.log").read_text(encoding="utf-8")


def _probes(tmp_path):
    log = tmp_path / "python3.log"
    return log.read_text(encoding="utf-8").strip().splitlines() if log.exists() else []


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
    assert "/api/health" in body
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
    assert "api/health" in r.stdout and "klart" not in r.stdout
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
    assert "api/health" in help_run.stdout and "set -euo" not in help_run.stdout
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

        boot_log = _boot_log(tmp_path)
        assert "wake-lock: sat" in boot_log
        assert "crond: startet" in boot_log
        assert "server: startet" in boot_log
        assert "server: klar (/api/health svarede 200)" in boot_log
        assert "crond" in (tmp_path / "stubs.log").read_text(encoding="utf-8")

        # Anden kørsel (fx boot igen) må ikke starte endnu en server
        second = subprocess.run(["bash", str(_target(tmp_path))], capture_output=True, text=True, env=env)
        assert second.returncode == 0, second.stderr
        time.sleep(0.2)
        assert len((tmp_path / "python.log").read_text(encoding="utf-8").strip().splitlines()) == 1
        assert "kører allerede" in _boot_log(tmp_path)
    finally:
        pidfile = _state(tmp_path) / "server.pid"
        if pidfile.exists():
            try:
                os.kill(int(pidfile.read_text(encoding="utf-8").strip()), signal.SIGTERM)
            except (ValueError, ProcessLookupError):
                pass


def test_boot_venter_paa_groent_health_foer_den_melder_klar(tmp_path):
    # Først 503 (fx mens migreringerne kører), så 200: boot skal spørge igen.
    env = _env(tmp_path, codes=("503", "503", "200"))
    assert _run(env).returncode == 0

    r = subprocess.run(["bash", str(_target(tmp_path))], capture_output=True, text=True, env=env)

    assert r.returncode == 0, r.stderr
    assert len(_probes(tmp_path)) == 3
    boot_log = _boot_log(tmp_path)
    assert "server: startet" in boot_log
    assert "server: klar (/api/health svarede 200)" in boot_log


def test_boot_melder_fejl_naar_health_aldrig_bliver_groen(tmp_path):
    env = _env(tmp_path, codes=("503",), health_timeout="2")
    assert _run(env).returncode == 0

    r = subprocess.run(["bash", str(_target(tmp_path))], capture_output=True, text=True, env=env)

    assert r.returncode == 1
    boot_log = _boot_log(tmp_path)
    assert "server: startet" in boot_log
    assert "ikke klar" in boot_log
    assert "'503'" in boot_log and "efter 2s" in boot_log
    assert "server: klar" not in boot_log
    assert len(_probes(tmp_path)) >= 2  # den ventede og spurgte igen
    assert (_state(tmp_path) / "server.pid").exists()


def test_boot_tjekker_health_naar_serveren_koerer_allerede(tmp_path):
    env = _env(tmp_path, codes=("200",))
    assert _run(env).returncode == 0
    state = _state(tmp_path)
    state.mkdir(parents=True)
    sleep = subprocess.Popen(["sleep", "10"])
    try:
        (state / "server.pid").write_text(f"{sleep.pid}\n", encoding="utf-8")

        r = subprocess.run(["bash", str(_target(tmp_path))], capture_output=True, text=True, env=env)

        assert r.returncode == 0, r.stderr
        assert not (tmp_path / "python.log").exists()  # ingen ny server
        boot_log = _boot_log(tmp_path)
        assert "kører allerede" in boot_log
        assert "server: klar (/api/health svarede 200)" in boot_log
        assert len(_probes(tmp_path)) == 1
    finally:
        sleep.terminate()
        sleep.wait(timeout=5)


def test_boot_health_timeout_begraenser_ventetiden(tmp_path):
    env = _env(tmp_path, codes=("000",), health_timeout="2")
    assert _run(env).returncode == 0

    started = time.time()
    r = subprocess.run(["bash", str(_target(tmp_path))], capture_output=True, text=True, env=env)
    elapsed = time.time() - started

    assert r.returncode == 1
    assert elapsed >= 2
    assert elapsed < 10
    assert "'000'" in _boot_log(tmp_path)
    assert len(_probes(tmp_path)) >= 2


# ---------------------------------------------------------------------------
# Nedgradering: scriptet kører også uden Termux-værktøjerne, og det må ikke
# afhænge af miljøet det startes i. Termux:Boot starter det uden terminal.
# ---------------------------------------------------------------------------

def _run_installed(env, cwd=None):
    target = Path(env["HOME"]) / ".termux" / "boot" / "projektstyring.sh"
    kwargs = {"cwd": cwd} if cwd else {}
    return subprocess.run(["bash", str(target)], capture_output=True, text=True, env=env, **kwargs)


def _stop_server(tmp_path):
    pidfile = _state(tmp_path) / "server.pid"
    if pidfile.exists():
        try:
            os.kill(int(pidfile.read_text(encoding="utf-8").strip()), signal.SIGTERM)
        except (ValueError, ProcessLookupError):
            pass


def _clean_env(env):
    """Kun det scriptet selv må kræve — som en boot uden terminal og uden shell-rc."""
    keys = ("PATH", "HOME", "STUB_LOG", "PY_LOG", "PY3_LOG", "HEALTH_CODES", "HEALTH_STATE",
            "PS_BOOT_HEALTH_TIMEOUT", "WAKE_RC", "CROND_RC")
    return {key: env[key] for key in keys}


def test_boot_koerer_i_et_reent_miljoe(tmp_path):
    env = _env(tmp_path)
    assert _run(env).returncode == 0

    try:
        r = _run_installed(_clean_env(env), cwd="/")

        assert r.returncode == 0, r.stderr
        boot_log = _boot_log(tmp_path)
        assert "wake-lock: sat" in boot_log
        assert "crond: startet" in boot_log
        assert "server: startet" in boot_log
        assert "server: klar (/api/health svarede 200)" in boot_log
        assert "uvicorn app.main:app" in (tmp_path / "python.log").read_text(encoding="utf-8")
    finally:
        _stop_server(tmp_path)


def test_boot_fortsaetter_uden_termux_vaerktoejer(tmp_path):
    # Uden Termux findes hverken termux-wake-lock eller crond. Boot skal logge
    # det og stadig starte backend og vente på grønt /api/health.
    env = _env(tmp_path, tools=("python", "python3"))
    assert _run(env).returncode == 0

    try:
        r = _run_installed(env)

        assert r.returncode == 0, r.stderr
        boot_log = _boot_log(tmp_path)
        assert "wake-lock: findes ikke (kun Termux)" in boot_log
        assert "crond: findes ikke (pkg install cronie)" in boot_log
        assert "server: klar (/api/health svarede 200)" in boot_log
        assert not (tmp_path / "stubs.log").exists()  # hverken wake-lock eller crond blev kaldt
    finally:
        _stop_server(tmp_path)


def test_boot_logger_wake_lock_og_crond_fejl_og_fortsaetter(tmp_path):
    # Wake-lock kan afvises og crond kan allerede køre; ingen af dem må stoppe boot.
    env = _env(tmp_path, wake_rc=1, crond_rc=1)
    assert _run(env).returncode == 0

    try:
        r = _run_installed(env)

        assert r.returncode == 0, r.stderr
        boot_log = _boot_log(tmp_path)
        assert "wake-lock: fejlede" in boot_log
        assert "crond: kørte muligvis allerede" in boot_log
        assert "server: klar (/api/health svarede 200)" in boot_log
    finally:
        _stop_server(tmp_path)


def test_boot_uden_python3_kan_ikke_maale_health(tmp_path):
    # Termux har python3, men en minimal maskine har det måske ikke: uden
    # probe-værktøjet bliver svaret 000, og boot må ikke melde backend klar.
    env = _env(tmp_path, tools=("python",), health_timeout="2")
    assert _run(env).returncode == 0

    try:
        r = _run_installed(env)

        assert r.returncode == 1
        boot_log = _boot_log(tmp_path)
        assert "server: startet" in boot_log
        assert "'000'" in boot_log and "ikke klar" in boot_log
        assert "server: klar" not in boot_log
    finally:
        _stop_server(tmp_path)
