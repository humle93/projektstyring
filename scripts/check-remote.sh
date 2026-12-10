#!/usr/bin/env bash
# Fase 3.2 — kontrollér at backend faktisk kan nås udefra via Tailscale.
#
# Brug:
#   ./scripts/check-remote.sh           # menneskelig status pr. kontrol
#   ./scripts/check-remote.sh --json    # samme resultat som JSON på stdout
#
# Miljø: TS (tailscale-binær, standard `tailscale`), PORT (standard 8000),
# TIMEOUT (sekunder pr. kald, standard 5).
#
# Exit: 0 alt grønt · 2 ukendt argument · 10 tailscale mangler ·
#       11 tailscaled/backend kører ikke · 12 ingen tailnet-IPv4 ·
#       13 MagicDNS-navnet slår ikke op til tailnet-IP'en ·
#       14 backendens port svarer ikke på tailnet-IP'en.
set -uo pipefail

TS="${TS:-tailscale}"
PORT="${PORT:-8000}"
TIMEOUT="${TIMEOUT:-5}"

json=0
for arg in "$@"; do
  case "$arg" in
    --json) json=1 ;;
    -h|--help)
      sed -n '2,16p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      printf 'Ukendt argument: %s (brug --help)\n' "$arg" >&2
      exit 2
      ;;
  esac
done

names=()
states=()
messages=()
ip=""
name=""

add() { names+=("$1"); states+=("$2"); messages+=("$3"); }

finish() {  # $1 = exit-kode
  local code="$1" i
  if [[ "$json" == "1" ]]; then
    local ok="true"
    for i in "${!states[@]}"; do [[ "${states[$i]}" == "ok" ]] || ok="false"; done
    printf '{"ok":%s,"port":%s,"ip":"%s","name":"%s","checks":[' "$ok" "$PORT" "$ip" "$name"
    for i in "${!names[@]}"; do
      local msg="${messages[$i]//\\/}"
      msg="${msg//\"/}"
      [[ "$i" -gt 0 ]] && printf ','
      printf '{"navn":"%s","status":"%s","besked":"%s"}' "${names[$i]}" "${states[$i]}" "$msg"
    done
    printf ']}\n'
  else
    for i in "${!names[@]}"; do
      if [[ "${states[$i]}" == "ok" ]]; then
        printf 'OK    %-10s %s\n' "${names[$i]}" "${messages[$i]}"
      else
        printf 'FEJL  %-10s %s\n' "${names[$i]}" "${messages[$i]}"
      fi
    done
    if [[ "$code" == "0" ]]; then
      printf 'Fjernadgang virker: http://%s:%s\n' "$name" "$PORT"
    else
      printf 'Fjernadgang mangler stadig (exit %s) — se linjen med FEJL.\n' "$code"
    fi
  fi
  exit "$code"
}

# 1. Er tailscale-klienten installeret?
if ! command -v "$TS" >/dev/null 2>&1; then
  add "tailscale" "fejl" "$TS findes ikke i PATH (pkg install tailscale / installer Tailscale-appen)"
  finish 10
fi
add "tailscale" "ok" "$TS fundet"

# 2. Kører daemonen/backenden, og hvad hedder enheden i tailnettet?
if ! status_json="$(timeout "$TIMEOUT" "$TS" status --json 2>/dev/null)"; then
  add "daemon" "fejl" "$TS status svarede ikke inden ${TIMEOUT}s (kører tailscaled?)"
  finish 11
fi
state="$(printf '%s' "$status_json" | grep -o '"BackendState": *"[^"]*"' | head -n1 | sed 's/.*"\([^"]*\)"$/\1/')"
if [[ "$state" != "Running" ]]; then
  add "daemon" "fejl" "BackendState=${state:-ukendt} (skal være Running; åbn Tailscale og log ind)"
  finish 11
fi
add "daemon" "ok" "BackendState=Running"

name="$(printf '%s' "$status_json" | grep -o '"DNSName": *"[^"]*"' | head -n1 | sed 's/.*"\([^"]*\)"$/\1/')"
name="${name%.}"

# 3. Har enheden en tailnet-IPv4?
if ! raw_ip="$(timeout "$TIMEOUT" "$TS" ip -4 2>/dev/null)"; then
  add "ip" "fejl" "$TS ip -4 kunne ikke køres"
  finish 12
fi
ip="$(printf '%s\n' "$raw_ip" | head -n1 | tr -d '[:space:]')"
if [[ ! "$ip" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
  add "ip" "fejl" "ingen tailnet-IPv4 (fik '${ip}'; er enheden logget ind i tailnettet?)"
  finish 12
fi
add "ip" "ok" "$ip"

# 4. Slår MagicDNS-navnet op til netop den IP?
if [[ -z "$name" ]]; then
  add "magicdns" "fejl" "intet DNSName i status (MagicDNS er slået fra i tailnettet)"
  finish 13
fi
if command -v getent >/dev/null 2>&1; then
  resolved="$(timeout "$TIMEOUT" getent hosts "$name" 2>/dev/null | awk 'NR==1{print $1}')"
else
  resolved="$(timeout "$TIMEOUT" python3 -c 'import socket,sys; print(socket.gethostbyname(sys.argv[1]))' "$name" 2>/dev/null || true)"
fi
if [[ "$resolved" != "$ip" ]]; then
  add "magicdns" "fejl" "$name slår op til '${resolved:-intet}', ikke $ip (MagicDNS/DNS-indstilling på enheden)"
  finish 13
fi
add "magicdns" "ok" "$name -> $ip"

# 5. Svarer backend på tailnet-adressen (ikke kun localhost)?
# curl giver et rigtigt HTTP-svar; uden curl nøjes vi med et rent TCP-tjek via
# python3, så kontrollen ikke fejler på et manglende værktøj alene.
url="http://$ip:$PORT/api/health"
if command -v curl >/dev/null 2>&1; then
  if ! timeout $((TIMEOUT + 2)) curl -fsS --max-time "$TIMEOUT" -o /dev/null "$url" 2>/dev/null; then
    add "port" "fejl" "$url svarer ikke (kører backend, og lytter den på 0.0.0.0:$PORT?)"
    finish 14
  fi
  add "port" "ok" "$url svarer"
elif command -v python3 >/dev/null 2>&1; then
  if ! timeout $((TIMEOUT + 2)) python3 -c 'import socket,sys; socket.create_connection((sys.argv[1], int(sys.argv[2])), timeout=float(sys.argv[3])).close()' "$ip" "$PORT" "$TIMEOUT" 2>/dev/null; then
    add "port" "fejl" "TCP $ip:$PORT svarer ikke (kører backend, og lytter den på 0.0.0.0:$PORT?)"
    finish 14
  fi
  add "port" "ok" "TCP $ip:$PORT svarer (curl findes ikke, så kun forbindelsen er tjekket)"
else
  add "port" "fejl" "hverken curl eller python3 findes (pkg install curl)"
  finish 14
fi

finish 0
