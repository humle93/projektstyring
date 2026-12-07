"""Fase 1.2: sync.sh mod en rclone-stub, der opfører sig som rigtig rclone.

Scriptet er det, der er under versionskontrol; stubben udfører de samme handlinger
(lst/sync/bisync med --backup-dir og --dry-run) på et lokalt "drev", så testene
beviser filbevægelserne — også at slettede filer havner i local-trash.
"""
import fcntl
import json
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "sync.sh"

RCLONE = r'''#!/usr/bin/env python3
import os, shutil, sys
from pathlib import Path

log = os.environ["RCLONE_LOG"]
Path(log).open("a", encoding="utf-8").write(" ".join(sys.argv[1:]) + "\n")
if os.environ.get("RCLONE_FAIL") == "1":
    sys.exit(3)

args = sys.argv[1:]
command, rest = args[0], args[1:]
backup = None
if "--backup-dir" in rest:
    index = rest.index("--backup-dir")
    backup = Path(rest[index + 1])
    del rest[index:index + 2]
paths = [a for a in rest if not a.startswith("--")]
dry_run = "--dry-run" in args


def resolve(spec):
    if ":" in spec:
        _, _, relative = spec.partition(":")
        return Path(os.environ["FAKE_DRIVE"]) / relative
    return Path(spec)


def mirror(source, target, backup_dir):
    source, target = Path(source), Path(target)
    target.mkdir(parents=True, exist_ok=True)
    wanted = set()
    for item in sorted(source.rglob("*")):
        relative = item.relative_to(source)
        wanted.add(relative)
        if item.is_dir():
            (target / relative).mkdir(parents=True, exist_ok=True)
        else:
            (target / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target / relative)
    for item in sorted(target.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        relative = item.relative_to(target)
        if relative in wanted:
            continue
        if backup_dir:
            (backup_dir / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(item), str(backup_dir / relative))
        elif item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
        else:
            item.unlink()


if command == "lsd":
    folder = resolve(paths[0])
    if not folder.is_dir():
        sys.exit(3)
    print(folder)
elif command in ("sync", "bisync"):
    source, target = resolve(paths[0]), resolve(paths[1])
    if not source.exists():
        sys.exit(3)
    if command == "sync" and not dry_run:
        mirror(source, target, backup)
    elif command == "bisync" and not dry_run:
        mirror(source, target, None)
        mirror(target, source, None)
sys.exit(0)
'''


def _env(tmp_path, fail=0):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    stub = bin_dir / "rclone"
    stub.write_text(RCLONE, encoding="utf-8")
    stub.chmod(0o755)
    drive = tmp_path / "drev" / "Projektstyring"
    drive.mkdir(parents=True)
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "HOME": str(tmp_path),
        "LOCAL_DIR": str(tmp_path / "Projektstyring"),
        "REMOTE": "fake:Projektstyring",
        "LOG_DIR": str(tmp_path / "state"),
        "MAX_RETRIES": "1",
        "RETRY_WAIT": "0",
        "RCLONE_LOG": str(tmp_path / "rclone.log"),
        "FAKE_DRIVE": str(tmp_path / "drev"),
        "RCLONE_FAIL": str(fail),
    }
    return env, drive


def _run(env, *args):
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=env)


def _status(tmp_path):
    return json.loads((tmp_path / "state" / "last_status.json").read_text(encoding="utf-8"))


def _calls(tmp_path):
    log = tmp_path / "rclone.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def test_check_reports_the_remote_as_reachable(tmp_path):
    env, _ = _env(tmp_path)

    r = _run(env, "check")

    assert r.returncode == 0, r.stdout + r.stderr
    assert "Forbindelse OK" in r.stdout
    assert _status(tmp_path) == {**_status(tmp_path), "status": "ok", "mode": "check"}


def test_check_fails_with_a_reconnect_hint_when_the_remote_is_missing(tmp_path):
    env, drive = _env(tmp_path)
    drive.rmdir()

    r = _run(env, "check")

    assert r.returncode == 1
    assert "rclone config reconnect gdrive:" in r.stdout
    assert _status(tmp_path)["status"] == "fail"
    assert _status(tmp_path)["mode"] == "check"


def test_push_copies_files_and_keeps_old_versions_in_the_remote_backup(tmp_path):
    env, drive = _env(tmp_path)
    local = Path(env["LOCAL_DIR"])
    local.mkdir(parents=True)
    (local / "noter.txt").write_text("hej", encoding="utf-8")

    r = _run(env, "push")

    assert r.returncode == 0, r.stdout + r.stderr
    assert (drive / "noter.txt").read_text(encoding="utf-8") == "hej"
    call = next(c for c in _calls(tmp_path) if c.startswith("sync "))
    assert str(local) in call and "fake:Projektstyring" in call
    assert "--backup-dir fake:Projektstyring_backup/" in call


def test_dry_run_shows_the_sync_without_copying_anything(tmp_path):
    env, drive = _env(tmp_path)
    local = Path(env["LOCAL_DIR"])
    local.mkdir(parents=True)
    (local / "noter.txt").write_text("hej", encoding="utf-8")
    env["DRY_RUN"] = "1"

    r = _run(env, "push")

    assert r.returncode == 0, r.stdout + r.stderr
    assert list(drive.iterdir()) == []
    call = next(c for c in _calls(tmp_path) if c.startswith("sync "))
    assert "--dry-run" in call


def test_pull_mirrors_the_drive_and_moves_locally_deleted_files_to_trash(tmp_path):
    env, drive = _env(tmp_path)
    local = Path(env["LOCAL_DIR"])
    local.mkdir(parents=True)
    (local / "gammel.txt").write_text("findes kun lokalt", encoding="utf-8")
    (drive / "fra-drevet.txt").write_text("fra drevet", encoding="utf-8")

    r = _run(env, "pull")

    assert r.returncode == 0, r.stdout + r.stderr
    assert sorted(p.name for p in local.iterdir()) == ["fra-drevet.txt"]
    trash = list((tmp_path / "state" / "local-trash").rglob("gammel.txt"))
    assert len(trash) == 1 and trash[0].read_text(encoding="utf-8") == "findes kun lokalt"


def test_a_missing_rclone_is_reported_instead_of_half_running(tmp_path):
    env, _ = _env(tmp_path)
    env["PATH"] = "/usr/bin:/bin"  # uden stubben

    r = _run(env, "check")

    assert r.returncode == 127
    assert "rclone er ikke installeret" in r.stdout
    # Scriptet stopper, før det rører noget: ingen statusfil at forveksle med en kørt sync.
    assert not (tmp_path / "state" / "last_status.json").exists()


def test_unknown_mode_stops_before_calling_rclone(tmp_path):
    env, _ = _env(tmp_path)

    r = _run(env, "hop")

    assert r.returncode == 2
    assert "Ukendt mode: hop" in r.stdout
    assert _calls(tmp_path) == []


def test_a_running_sync_is_not_started_twice(tmp_path):
    env, _ = _env(tmp_path)
    Path(env["LOG_DIR"]).mkdir(parents=True)
    lock = Path(env["LOG_DIR"]) / "sync.lock"
    with lock.open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)

        r = _run(env, "check")

    assert r.returncode == 0
    assert "springer over" in r.stdout
    assert _calls(tmp_path) == []
