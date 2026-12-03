"""Daglig backup af SQLite-databasen (Fase 1.4).

Den levende database kopieres aldrig som fil: SQLites online backup-API tager en
konsistent kopi, ogsaa naar databasen koerer i WAL-tilstand og der skrives samtidig.
Kopien laegges i den synkroniserede mappe (samme sted som ``scripts/sync.sh``
arbejder), saa naeste ``push`` sender den til Drive.

Koer:
    python -m app.backup
    python -m app.backup --db STI --dest MAPPE --keep 7
"""
import argparse
import os
import re
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .db import DB_PATH

DEFAULT_KEEP = 14
BACKUP_RE = re.compile(r"^projektstyring-\d{4}-\d{2}-\d{2}\.db$")


def default_dest_dir() -> Path:
    """Backup-mappe: ``PS_BACKUP_DIR``, ellers ``backups/`` i den synkroniserede ``LOCAL_DIR``."""
    explicit = os.environ.get("PS_BACKUP_DIR")
    if explicit:
        return Path(explicit).expanduser()
    local_dir = os.environ.get("LOCAL_DIR")
    if local_dir:
        return Path(local_dir).expanduser() / "backups"
    return Path.home() / "Projektstyring" / "backups"


def backup_name(now: "datetime | None" = None) -> str:
    """Filnavn for dagens backup — én pr. dag, saa en ny koersel samme dag overskriver."""
    now = now or datetime.now(timezone.utc)
    return f"projektstyring-{now:%Y-%m-%d}.db"


def prune(dest_dir: "str | Path", keep: int = DEFAULT_KEEP) -> list[Path]:
    """Slet de aeldste backups, saa der hoejst ligger ``keep``. Andre filer roeres ikke."""
    if keep < 1:
        raise ValueError("keep skal vaere mindst 1")
    dest = Path(dest_dir)
    if not dest.is_dir():
        return []
    backups = sorted((p for p in dest.iterdir() if p.is_file() and BACKUP_RE.match(p.name)),
                     reverse=True)
    removed = []
    for old in backups[keep:]:
        old.unlink()
        removed.append(old)
    return removed


def create_backup(db_path: "str | Path", dest_dir: "str | Path", keep: int = DEFAULT_KEEP,
                  now: "datetime | None" = None) -> Path:
    """Tag en konsistent kopi af ``db_path`` og laeg den i ``dest_dir``. Returnerer filen."""
    db = Path(db_path).expanduser()
    dest = Path(dest_dir).expanduser()
    if not db.is_file():
        raise FileNotFoundError(f"Databasen findes ikke: {db}")
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / backup_name(now)
    fd, tmp_name = tempfile.mkstemp(prefix=".backup-", suffix=".db", dir=dest)
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        source = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            copy = sqlite3.connect(tmp)
            try:
                source.backup(copy)  # konsistent oejebliksbillede, ogsaa under skrivning
                check = copy.execute("PRAGMA integrity_check").fetchone()
                if not check or check[0] != "ok":
                    raise sqlite3.DatabaseError(f"Backup-kopien er ikke intakt: {check}")
            finally:
                copy.close()
        finally:
            source.close()
        os.replace(tmp, target)  # atomisk: en halv kopi bliver aldrig liggende
    finally:
        tmp.unlink(missing_ok=True)
    prune(dest, keep)
    return target


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.backup",
        description="Tag en konsistent SQLite-backup ind i den synkroniserede mappe.")
    parser.add_argument("--db", default=DB_PATH,
                        help="Database der skal kopieres (standard: PS_DB_PATH)")
    parser.add_argument("--dest", default=str(default_dest_dir()),
                        help="Mappe til backup-filen (standard: PS_BACKUP_DIR eller LOCAL_DIR/backups)")
    parser.add_argument("--keep", type=int,
                        default=int(os.environ.get("PS_BACKUP_KEEP", DEFAULT_KEEP)),
                        help=f"Antal daglige backups der gemmes (standard: {DEFAULT_KEEP})")
    return parser


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    try:
        target = create_backup(args.db, args.dest, args.keep)
    except (FileNotFoundError, sqlite3.Error, OSError, ValueError) as exc:
        print(f"Backup fejlede: {exc}", file=sys.stderr)
        return 1
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
