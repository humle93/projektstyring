#!/usr/bin/env bash
# Fase 1.4 — gendan en backup som den levende database.
#
# Brug:
#   ./scripts/restore.sh --backup ~/Projektstyring/backups/projektstyring-2026-12-05.db
#   ./scripts/restore.sh --backup STI --dry-run
#
# Stop backend først (`backend/run.sh`), så den ikke holder en forbindelse til
# den udskiftede fil. Den nuværende database gemmes som pre-restore-<tid>.db.
set -euo pipefail
cd "$(dirname "$0")/../backend"
exec "${PYTHON:-python3}" -m app.restore "$@"
