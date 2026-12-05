#!/usr/bin/env bash
# Fase 3.2 — autostart ved boot via Termux:Boot.
#
# Brug:
#   ./scripts/install-boot.sh            # læg ~/.termux/boot/projektstyring.sh
#   ./scripts/install-boot.sh --dry-run  # vis det script, der ville blive lagt
#   ./scripts/install-boot.sh --remove   # fjern kun vores fil
#
# Termux:Boot (F-Droid) skal være installeret og åbnet én gang, før Android
# kører filer i ~/.termux/boot ved telefonens boot. Scriptet starter wake-lock,
# crond (til cron-linjerne fra install-cron.sh) og backend, hvis den ikke kører.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BOOT_DIR="${HOME:?HOME mangler}/.termux/boot"
TARGET="$BOOT_DIR/projektstyring.sh"

mode="install"
dry_run=0
for arg in "$@"; do
  case "$arg" in
    --remove) mode="remove" ;;
    --dry-run) dry_run=1 ;;
    -h|--help)
      sed -n '2,12p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      printf 'Ukendt argument: %s (brug --help)\n' "$arg" >&2
      exit 2
      ;;
  esac
done

if [[ "$REPO_DIR" == *" "* ]]; then
  printf 'Stien indeholder mellemrum, og boot-scriptet kan ikke håndtere det: %s\nFlyt repoet.\n' "$REPO_DIR" >&2
  exit 1
fi

# __REPO__ erstattes med den absolutte sti; alt andet i skabelonen er bogstaveligt.
render() {
  sed "s|__REPO__|$REPO_DIR|g" <<'EOS'
#!/usr/bin/env bash
# Startet af Termux:Boot ved telefonens boot — genereret af scripts/install-boot.sh.
# Ret installeren og kør den igen i stedet for at rette denne fil.
set -uo pipefail

REPO='__REPO__'
STATE="$HOME/.local/state/projektstyring"
mkdir -p "$STATE"
log() { printf '%s %s\n' "$(date '+%F %T')" "$1" >> "$STATE/boot.log"; }
log "boot: repo=$REPO"

# Uden wake-lock kan Android dræbe processen, når skærmen slukkes.
if command -v termux-wake-lock >/dev/null 2>&1; then
  termux-wake-lock && log "wake-lock: sat" || log "wake-lock: fejlede"
else
  log "wake-lock: findes ikke (kun Termux)"
fi

# Cron-linjerne fra install-cron.sh kræver en kørende crond.
if command -v crond >/dev/null 2>&1; then
  if crond >> "$STATE/crond.log" 2>&1; then
    log "crond: startet"
  else
    log "crond: kørte muligvis allerede"
  fi
else
  log "crond: findes ikke (pkg install cronie)"
fi

# Backend: start kun, hvis den ikke allerede svarer fra en tidligere kørsel.
# Ingen subshell omkring starten — ellers peger server.pid på subshellen, og
# den holder terminalens/forælderens stdout åben, så et kald kan hænge.
PIDFILE="$STATE/server.pid"
if [[ -f "$PIDFILE" ]] && kill -0 "$(cat "$PIDFILE" 2>/dev/null)" 2>/dev/null; then
  log "server: kører allerede (pid $(cat "$PIDFILE"))"
else
  cd "$REPO/backend" || { log "server: $REPO/backend findes ikke"; exit 1; }
  nohup bash ./run.sh </dev/null >> "$STATE/server.log" 2>&1 &
  echo $! > "$PIDFILE"
  log "server: startet (pid $!)"
fi
EOS
}

if [[ "$mode" == "remove" ]]; then
  if [[ -f "$TARGET" ]]; then
    rm -f "$TARGET"
    printf 'Fjernet: %s\n' "$TARGET"
  else
    printf 'Der er intet at fjerne: %s\n' "$TARGET"
  fi
  exit 0
fi

if [[ "$dry_run" == "1" ]]; then
  render
  exit 0
fi

mkdir -p "$BOOT_DIR"
tmp="$(mktemp "$BOOT_DIR/.projektstyring.XXXXXX")"
render > "$tmp"
chmod 755 "$tmp"
mv "$tmp" "$TARGET"

printf 'Installeret: %s\n' "$TARGET"
cat <<'MSG'
Ved næste boot starter den wake-lock, crond og backend (log i
~/.local/state/projektstyring/boot.log og server.log).

Kræver Termux:Boot fra F-Droid, åbnet én gang — ellers kører filen ikke.
MSG
