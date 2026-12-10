"""Lokalt sundhedstjek af projektstyring (drift).

Samler de ting, der ellers skal tjekkes i hånden — især på telefonen: python og
backend-afhængigheder, databasefilen (findes, er intakt, har skemaet) samt at
backup/restore-scripts og de nyeste backups er på plads. Kort dansk output; exit
0 når alt er sundt, 1 når mindst ét punkt kræver en handling.

Modulet importerer kun standardbiblioteket og ``backup``/``db``, så det kan
svare, også når fastapi eller uvicorn mangler.

Kør:
    ./scripts/doctor.sh
"""
import argparse
import importlib
import os
import sqlite3
import sys
from pathlib import Path

from . import db as database
from .backup import BACKUP_RE, default_dest_dir

REQUIRED_MODULES = ("fastapi", "uvicorn", "pydantic")
REQUIRED_TABLES = ("users", "projects", "time_logs")
MIN_PYTHON = (3, 9)
ROOT = Path(__file__).resolve().parents[2]


def _open_readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def _integrity(path: Path) -> str:
    conn = _open_readonly(path)
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
    finally:
        conn.close()
    return row[0] if row else "intet svar"


def check_python() -> tuple:
    version = (f"{sys.version_info.major}.{sys.version_info.minor}."
               f"{sys.version_info.micro}")
    text = f"python {version} ({sys.executable})"
    if sys.version_info[:2] < MIN_PYTHON:
        return False, text, f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ kræves"
    return True, text, None


def check_dependencies() -> tuple:
    missing = []
    for name in REQUIRED_MODULES:
        try:
            importlib.import_module(name)
        except Exception:  # ImportError — eller en halv installation
            missing.append(name)
    if missing:
        return (False, "backend-afhængigheder: mangler " + ", ".join(missing),
                "pip install -r backend/requirements.txt")
    return True, "backend-afhængigheder (" + ", ".join(REQUIRED_MODULES) + ")", None


def check_database(path: "str | Path | None" = None) -> tuple:
    db_path = Path(path or database.DB_PATH).expanduser()
    if not db_path.is_file():
        return (False, f"database findes ikke: {db_path}",
                "start backend én gang (./backend/run.sh), eller sæt PS_DB_PATH")
    try:
        integrity = _integrity(db_path)
    except sqlite3.DatabaseError as exc:
        return (False, f"databasen er ikke intakt: {db_path} ({exc})",
                "gendan en backup: ./scripts/restore.sh --backup <fil>")
    if integrity != "ok":
        return (False, f"databasen er ikke intakt: {db_path} ({integrity})",
                "gendan en backup: ./scripts/restore.sh --backup <fil>")
    conn = _open_readonly(db_path)
    try:
        tables = {row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        missing = [t for t in REQUIRED_TABLES if t not in tables]
        if missing:
            return (False, f"databasen mangler tabellerne {', '.join(missing)}: {db_path}",
                    "start backend (./backend/run.sh), så skemaet oprettes")
        version = 0
        if "schema_migrations" in tables:
            version = int(conn.execute(
                "SELECT MAX(version) FROM schema_migrations").fetchone()[0] or 0)
    finally:
        conn.close()
    expected = len(database.MIGRATIONS)
    if version < expected:
        return (False, f"skema {version}, koden har {expected}: {db_path}",
                "start backend (./backend/run.sh), så migreringerne kører")
    if version > expected:
        return (False, f"skema {version}, men koden kender kun {expected}: {db_path}",
                "opdatér koden: git pull")
    return True, f"database {db_path} (integritet ok, skema {version})", None


def check_scripts(root: "str | Path | None" = None) -> tuple:
    base = Path(root or ROOT)
    broken = []
    for name in ("backup.sh", "restore.sh"):
        script = base / "scripts" / name
        if not script.is_file():
            broken.append(f"scripts/{name} mangler")
        elif not os.access(script, os.X_OK):
            broken.append(f"scripts/{name} er ikke kørbar")
    if broken:
        return (False, "; ".join(broken),
                "hent filen med git pull, eller gør den kørbar: "
                "chmod 755 scripts/backup.sh scripts/restore.sh")
    return True, "scripts/backup.sh og scripts/restore.sh er kørbare", None


def check_backups(dest: "str | Path | None" = None) -> tuple:
    directory = Path(dest or default_dest_dir()).expanduser()
    files = []
    if directory.is_dir():
        files = sorted((p for p in directory.iterdir()
                        if p.is_file() and BACKUP_RE.match(p.name)), reverse=True)
    if not files:
        return False, f"ingen backups i {directory}", "kør: ./scripts/backup.sh"
    newest = files[0]
    try:
        integrity = _integrity(newest)
    except sqlite3.DatabaseError as exc:
        integrity = str(exc)
    if integrity != "ok":
        return (False, f"nyeste backup er ikke intakt: {newest} ({integrity})",
                "brug en ældre fil: ./scripts/restore.sh --backup <fil>")
    return (True, f"{len(files)} backup(s) i {directory}, nyeste {newest.name} (intakt)",
            None)


CHECKS = (check_python, check_dependencies, check_database, check_scripts, check_backups)


def run() -> int:
    print("Projektstyring — lokalt sundhedstjek")
    problems = 0
    for check in CHECKS:
        ok, text, fix = check()
        print(("  ✓ " if ok else "  ✗ ") + text + ("" if ok else f" — ret: {fix}"))
        if not ok:
            problems += 1
    print()
    if problems:
        print(f"{problems} problem(er) fundet — ret dem ovenfor.")
        return 1
    print("Alt ser sundt ud.")
    return 0


def _parser() -> argparse.ArgumentParser:
    return argparse.ArgumentParser(
        prog="./scripts/doctor.sh",
        description="Lokalt sundhedstjek: afhængigheder, database, skema, "
                    "backup/restore-scripts og backups.")


def main(argv=None) -> int:
    _parser().parse_args(argv)
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
