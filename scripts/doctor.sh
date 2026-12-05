#!/usr/bin/env bash
# Lokalt sundhedstjek — afhængigheder, database, skema, scripts og backups.
#
# Brug:
#   ./scripts/doctor.sh     # 0 = sundt setup, 1 = noget skal rettes
#
# Scriptet læser PS_DB_PATH og PS_BACKUP_DIR (som backup.sh/restore.sh), så det
# kan pege på telefonens database og backup-mappe uden argumenter.
set -euo pipefail
cd "$(dirname "$0")/../backend"
exec "${PYTHON:-python3}" -m app.doctor "$@"
