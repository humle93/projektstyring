#!/usr/bin/env bash
# Fase 1.4 — daglig SQLite-backup ind i den synkroniserede mappe.
#
# Brug:
#   ./scripts/backup.sh                       # PS_DB_PATH -> ~/Projektstyring/backups
#   ./scripts/backup.sh --db STI --dest MAPPE --keep 7
#
# Den levende database kopieres aldrig som fil; SQLites backup-API tager en
# konsistent kopi, ogsaa i WAL-tilstand. Koer `scripts/sync.sh push` bagefter.
set -euo pipefail
cd "$(dirname "$0")/../backend"
exec "${PYTHON:-python3}" -m app.backup "$@"
