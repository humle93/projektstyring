"""Gendan en backup af SQLite-databasen (Fase 1.4).

En backup er først en garanti, når den er gendannet mindst én gang. Denne vej
tager den samme fil, ``scripts/backup.sh`` lægger i den synkroniserede mappe,
kontrollerer den og sætter den tilbage som den levende database.

Rækkefølgen er valgt, så en afbrudt gendannelse ikke koster data:

1. backup-filen inspiceres (integritet, skema, indhold) — intet røres endnu,
2. den nuværende database kopieres til ``pre-restore-<tid>.db`` med SQLites
   backup-API, så også writes der kun ligger i WAL-filen er med,
3. backup-filen kopieres til en temp-fil ved siden af databasen og
   integritetskontrolleres igen,
4. gamle ``-wal``/``-shm``-filer fjernes, så de ikke lægges oven på den
   gendannede database, og temp-filen omdøbes atomisk med ``os.replace``,
5. den gendannede database åbnes og tælles igennem.

Backend skal være stoppet under gendannelsen; ellers kan den holde en gammel
forbindelse til den udskiftede fil.

Kør:
    python -m app.restore --backup STI
    python -m app.restore --backup STI --db STI --dry-run
"""
import argparse
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import db as database

PRE_RESTORE_RE = re.compile(r"^pre-restore-\d{8}-\d{6}\.db$")
COUNTED_TABLES = ("users", "sessions", "projects", "tasks", "time_logs")
REQUIRED_TABLES = ("users", "projects", "time_logs")


def _open_readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def _integrity(path: Path) -> str:
    """Returnér ``ok`` eller kast en fejl, hvis filen ikke er en intakt SQLite-database."""
    conn = _open_readonly(path)
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
    finally:
        conn.close()
    if not row or row[0] != "ok":
        raise sqlite3.DatabaseError(
            f"Backup-kopien er ikke intakt: {row[0] if row else 'intet svar'}")
    return "ok"


def inspect(backup_path: "str | Path") -> dict:
    """Kontrollér en backup og returnér dens indhold. Rører intet på disken."""
    backup = Path(backup_path).expanduser()
    if not backup.is_file():
        raise FileNotFoundError(f"Backup-filen findes ikke: {backup}")
    _integrity(backup)
    conn = _open_readonly(backup)
    try:
        tables = {row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        missing = [t for t in REQUIRED_TABLES if t not in tables]
        if missing:
            raise ValueError(
                "Filen er ikke en projektstyring-database (mangler: "
                + ", ".join(missing) + ")")
        version = 0
        if "schema_migrations" in tables:
            version = int(conn.execute(
                "SELECT MAX(version) FROM schema_migrations").fetchone()[0] or 0)
        counts = {}
        for table in COUNTED_TABLES:
            if table in tables:
                counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        conn.close()
    return {
        "backup": backup,
        "size": backup.stat().st_size,
        "schema_version": version,
        "counts": counts,
    }


def _copy_consistent(source: Path, target: Path, keep_wal_content: bool) -> Path:
    """Kopiér ``source`` med SQLites backup-API og skriv ``target`` atomisk."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".pre-restore-", suffix=".db", dir=target.parent)
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        src = _open_readonly(source) if not keep_wal_content else sqlite3.connect(source)
        try:
            copy = sqlite3.connect(tmp)
            try:
                src.backup(copy)
            finally:
                copy.close()
        finally:
            src.close()
        _integrity(tmp)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


def _stamp(now: "datetime | None") -> str:
    now = now or datetime.now(timezone.utc)
    return f"{now:%Y%m%d-%H%M%S}"


def _summary(result: dict) -> str:
    counts = result["counts"]
    return (f"schema {result['schema_version']}, "
            f"{counts.get('users', 0)} brugere, "
            f"{counts.get('projects', 0)} projekter, "
            f"{counts.get('time_logs', 0)} tidslogs")


def restore_backup(backup_path: "str | Path", db_path: "str | Path | None" = None,
                   dry_run: bool = False, force: bool = False,
                   keep_pre_restore: bool = True,
                   now: "datetime | None" = None) -> dict:
    """Sæt ``backup_path`` tilbage som den levende database i ``db_path``.

    ``dry_run`` inspicerer og rapporterer uden at skrive noget. ``force`` er
    nødvendig, hvis backuppen har et nyere skema end koden kender.
    """
    target = Path(db_path or database.DB_PATH).expanduser()
    result = inspect(backup_path)
    backup = result["backup"]

    if target.exists() and backup.resolve() == target.resolve():
        raise ValueError("Backup-filen er den levende database — vælg en fil i backups/")
    known = len(database.MIGRATIONS)
    if result["schema_version"] > known:
        if not force:
            raise ValueError(
                f"Backup har skema {result['schema_version']}, men koden kender kun {known} "
                "— opdatér koden, eller brug --force")
        result["forced"] = True

    result.update({"db": target, "dry_run": dry_run,
                   "pre_restore": None, "db_existed": target.is_file()})
    if dry_run:
        return result

    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file() and keep_pre_restore:
        result["pre_restore"] = _copy_consistent(
            target, target.parent / f"pre-restore-{_stamp(now)}.db", keep_wal_content=True)

    fd, tmp_name = tempfile.mkstemp(prefix=".restore-", suffix=".db", dir=target.parent)
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        shutil.copyfile(backup, tmp)
        _integrity(tmp)
        for suffix in ("-wal", "-shm"):
            Path(f"{target}{suffix}").unlink(missing_ok=True)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)

    _integrity(target)
    final = inspect(target)
    result.update({"size": final["size"], "schema_version": final["schema_version"],
                   "counts": final["counts"]})
    result["db"] = target
    result["dry_run"] = False
    return result


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.restore",
        description="Gendan en SQLite-backup som den levende database.")
    parser.add_argument("--backup", required=True,
                        help="Backup-fil, fx ~/Projektstyring/backups/projektstyring-2026-12-05.db")
    parser.add_argument("--db", default=database.DB_PATH,
                        help="Database der skal overskrives (standard: PS_DB_PATH)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Vis hvad der ville ske — intet skrives")
    parser.add_argument("--force", action="store_true",
                        help="Gendan også en backup med nyere skema end koden kender")
    parser.add_argument("--no-pre-restore", action="store_true",
                        help="Spring pre-restore-kopien over (kan ikke fortrydes)")
    return parser


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = restore_backup(args.backup, args.db, dry_run=args.dry_run,
                                force=args.force,
                                keep_pre_restore=not args.no_pre_restore)
    except (FileNotFoundError, sqlite3.Error, OSError, ValueError) as exc:
        print(f"Gendannelse fejlede: {exc}", file=sys.stderr)
        return 1
    print(f"Backup:   {result['backup']} ({_summary(result)})")
    if result["dry_run"]:
        print(f"Dry-run:  intet er ændret. Ville gemme en pre-restore-kopi og "
              f"erstatte {result['db']}.")
        return 0
    if result["pre_restore"]:
        print(f"Pre-restore: {result['pre_restore']}")
    print(f"Gendannet: {result['db']} ({_summary(result)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
