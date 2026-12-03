#!/usr/bin/env bash
# Fase 1.3 — installer de faste job i brugerens crontab (virker også i Termux med cronie).
#
# Brug:
#   ./scripts/install-cron.sh              # hver time: sync push; kl. 03:15: backup + sync push
#   ./scripts/install-cron.sh --dry-run    # vis den crontab, der ville blive installeret
#   ./scripts/install-cron.sh --remove     # fjern kun projektstyring-linjerne
#
# Scriptet rører ikke andre linjer i crontabben, og det kan køres flere gange uden
# at der kommer dubletter. Linjerne markeres med "# projektstyring".
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SYNC="$REPO_DIR/scripts/sync.sh"
BACKUP="$REPO_DIR/scripts/backup.sh"
TAG="# projektstyring"
CRONTAB="${CRONTAB:-crontab}"

mode="install"
dry_run=0
for arg in "$@"; do
  case "$arg" in
    --remove) mode="remove" ;;
    --dry-run) dry_run=1 ;;
    -h|--help)
      sed -n '2,10p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      printf 'Ukendt argument: %s (brug --help)\n' "$arg" >&2
      exit 2
      ;;
  esac
done

if [[ "$REPO_DIR" == *" "* ]]; then
  printf 'Stien indeholder mellemrum, og cron kan ikke håndtere det: %s\nFlyt repoet.\n' "$REPO_DIR" >&2
  exit 1
fi

if [[ "$dry_run" == "0" ]] && ! command -v "$CRONTAB" >/dev/null 2>&1; then
  cat >&2 <<'MSG'
crontab blev ikke fundet — installer cron først:
  Termux:        pkg install cronie && crond
  Debian/Ubuntu: sudo apt install cron
MSG
  exit 1
fi

current=""
if command -v "$CRONTAB" >/dev/null 2>&1; then
  current="$("$CRONTAB" -l 2>/dev/null || true)"
fi

# Behold alt, der ikke er vores egne linjer (og drop tomme linjer i halen)
kept="$(printf '%s\n' "$current" | grep -vF "$TAG" | sed -e :a -e '/^\n*$/{$d;N;ba' -e '}' || true)"

new="$kept"
if [[ "$mode" == "install" ]]; then
  additions=$(printf '%s\n' \
    "0 * * * * $SYNC push $TAG" \
    "15 3 * * * $BACKUP && $SYNC push $TAG")
  if [[ -n "$new" ]]; then
    new="$new"$'\n'"$additions"
  else
    new="$additions"
  fi
fi

if [[ "$dry_run" == "1" ]]; then
  printf '%s\n' "$new"
  exit 0
fi

printf '%s\n' "$new" | "$CRONTAB" -

if [[ "$mode" == "install" ]]; then
  printf 'Installeret i crontabben:\n  0 * * * *   %s push\n  15 3 * * *  %s && %s push\n' "$SYNC" "$BACKUP" "$SYNC"
else
  printf 'Projektstyring-linjerne er fjernet fra crontabben.\n'
fi
printf 'Kontrollér med: crontab -l\n'
