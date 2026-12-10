#!/usr/bin/env bash
# Fase 1.3 — den kommando cron-linjerne kalder. Ét job pr. kørsel, med log og status.
#
#   ./scripts/run-scheduled.sh sync    # hver time: sync.sh push
#   ./scripts/run-scheduled.sh daily   # kl. 03:15: backup.sh + sync.sh push
#
# Miljø: PS_DB_PATH (databasen der tages backup af), LOCAL_DIR/REMOTE (sync),
# LOG_DIR (log og status, standard ~/.local/state/projektstyring).
# Exit: 0 = jobbet lykkedes, 1 = jobbet fejlede, 2 = ukendt job.
set -uo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="${LOG_DIR:-$HOME/.local/state/projektstyring}"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/scheduled-$(date +%Y-%m-%d).log"
STATUS_FILE="$LOG_DIR/last_scheduled.json"
JOB="${1:-}"

log() { printf '%s [%s] %s\n' "$(date '+%F %T')" "$1" "$2" | tee -a "$LOG_FILE"; }

write_status() {  # $1=ok|fail  $2=job  $3=besked
  printf '{"status":"%s","job":"%s","message":"%s","time":"%s"}\n' \
    "$1" "$2" "$3" "$(date -Iseconds)" > "$STATUS_FILE"
}

case "$JOB" in
  sync|daily) ;;
  *)
    printf 'Ukendt job: %s (brug sync eller daily)\n' "${JOB:-<tomt>}" >&2
    exit 2
    ;;
esac

started=$(date +%s)
log INFO "Start: job=$JOB"

# Backup først: dagens kopi skal med i den efterfølgende push
if [[ "$JOB" == "daily" ]]; then
  if ! bash "$REPO_DIR/scripts/backup.sh"; then
    log ERROR "Backup fejlede — springer sync over"
    write_status fail "$JOB" "backup fejlede"
    exit 1
  fi
fi

if ! bash "$REPO_DIR/scripts/sync.sh" push; then
  log ERROR "Sync fejlede"
  write_status fail "$JOB" "sync fejlede"
  exit 1
fi

duration=$(( $(date +%s) - started ))
log INFO "Færdig: job=$JOB på ${duration}s"
write_status ok "$JOB" "færdig på ${duration}s"
exit 0
