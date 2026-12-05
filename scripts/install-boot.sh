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
# crond (til cron-linjerne fra install-cron.sh) og backend, hvis den ikke kører,
# og venter derefter på et grønt /api/health (PS_BOOT_HEALTH_TIMEOUT sekunder,
# standard 30), før det melder backend klar. Er svaret ikke 200, afsluttes med
# exit 1, og grunden står i boot.log/server.log.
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
      sed -n '2,14p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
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

# Vent på et grønt readiness-svar, før boot melder backend klar: /api/health
# svarer 200 først, når databasen kan læses og skemaet matcher koden (503
# ellers), så et halvstartet eller gendannet backend ikke meldes som kørende.
PORT="${PORT:-8000}"
HEALTH_TIMEOUT="${PS_BOOT_HEALTH_TIMEOUT:-30}"
HEALTH_URL="http://127.0.0.1:$PORT/api/health"

health_code() {
  if command -v python3 >/dev/null 2>&1; then
    python3 - "$HEALTH_URL" <<'PY' 2>/dev/null || printf '000'
import sys, urllib.error, urllib.request
try:
    with urllib.request.urlopen(sys.argv[1], timeout=3) as response:
        print(response.status)
except urllib.error.HTTPError as error:
    print(error.code)
except Exception:
    print("000")
PY
  else
    printf '000'
  fi
}

code="$(health_code)"
deadline=$((SECONDS + HEALTH_TIMEOUT))
while [[ "$code" != "200" ]] && (( SECONDS < deadline )); do
  sleep 1
  code="$(health_code)"
done

if [[ "$code" == "200" ]]; then
  log "server: klar (/api/health svarede 200)"
else
  log "server: /api/health svarede '$code' efter ${HEALTH_TIMEOUT}s — backend er ikke klar (se server.log)"
  exit 1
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
Ved næste boot starter den wake-lock, crond og backend og venter på et grønt
/api/health, før den melder serveren klar (log i
~/.local/state/projektstyring/boot.log og server.log).

Kræver Termux:Boot fra F-Droid, åbnet én gang — ellers kører filen ikke.
MSG
