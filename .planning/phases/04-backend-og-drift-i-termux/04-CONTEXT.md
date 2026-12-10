# Phase 4: Backend og drift i Termux - Context

**Indsamlet:** 2026-12-10
**Status:** 5 af 8 krav leveret på `main` (`cfeff58`); resterende 3 driftskrav (`API-05..07`) afventer ejerens fysiske telefon med Termux, Termux:Boot og Tailscale (`04-01-PLAN.md` klar)

<domain>
## Faseafgrænsning

Køre FastAPI + SQLite-backenden stabilt som lokal server i Termux på ejerens Android-telefon, sikre automatisk opstart efter genstart via Termux:Boot og verificere krypteret fjernadgang over Tailscale uden åbne router-porte.

**Uden for scope:**
- Google Drive-synk og daglig SQLite-backup til Drive (Phase 1).
- Native Android-app installation og release-signering (Phase 5).

</domain>

<decisions>
## Implementeringsbeslutninger

- **D-01 (Wake-lock og kontrolleret opstart i `backend/run.sh`):** `backend/run.sh` aktiverer `termux-wake-lock` (når tilgængelig i Termux) og starter `uvicorn` med `PS_DB_PATH` placeret uden for enhver rclone-synkroniseret mappe (`AGENTS.md` regel 1; dækket af `backend/tests/test_run_sh.py`).
- **D-02 (Idempotent Termux:Boot-installation):** `scripts/install-boot.sh` installerer boot-scriptet til `~/.termux/boot/` med healthcheck mod `/api/health` og logning til `boot.log` (`server: klar (/api/health svarede 200)`), testet offline i `backend/tests/test_boot.py`.
- **D-03 (Zero-port-forward fjernadgang via Tailscale):** Ingen offentlige porte åbnes; adgang fra laptop/web og Android-klient sker over Hennings private Tailscale-tailnet og verificeres med `scripts/check-remote.sh` (`backend/tests/test_remote.py`).
- **D-04 (Skema-migreringer før serverstart):** `schema_migrations` kører automatisk og idempotent ved opstart (`API-08`, verificeret i `backend/tests/test_migrations.py`).

</decisions>

<specifics>
## Målt baseline på `main` (`cfeff58` / `51dc0a4`, 2026-12-10)

| Krav | Beskrivelse | Status på `main` | Bevis |
|---|---|---|---|
| `API-01` | FastAPI REST-API med `/docs` | ✅ Leveret | v0.2.0 på `main` |
| `API-02` | SQLite-skema (brugere, sessioner, projekter, opgaver, tidslogs) | ✅ Leveret | `backend/app/` + `pytest` |
| `API-03` | Automatiske tests + CI | ✅ Leveret | `174 passed`, grøn »Backend tests« på `cfeff58` |
| `API-04` | Verificeret mod rigtig `uvicorn`-server | ✅ Leveret | `ROADMAP.md` 3.2 |
| `API-05` | Kørsel i Termux på telefonen (`backend/run.sh`, `termux-wake-lock`) | 🟡 Ejer-gate | Script + `test_run_sh.py` klar; mangler fysisk telefon |
| `API-06` | Autostart ved boot (`Termux:Boot`) bevist ved genstart | 🟡 Ejer-gate | `scripts/install-boot.sh` + `test_boot.py` klar; mangler genstart på telefon |
| `API-07` | Adgang udefra via Tailscale bevist med `scripts/check-remote.sh` | 🟡 Ejer-gate | `scripts/check-remote.sh` + `test_remote.py` klar; mangler Hennings tailnet |
| `API-08` | Simpel migrations-mekanisme (`schema_migrations`) | ✅ Leveret | `backend/tests/test_migrations.py` (PR #1 `cfeff58`) |

</specifics>

<canonical_refs>
## Kanoniske referencer

- `AGENTS.md` — Regel 1 (`PS_DB_PATH` uden for rclone-mappe), Regel 5 (`PS_ALLOW_REGISTER`) og Regel 6 (`pytest`).
- `ROADMAP.md` — Sektion `3.2 Backend` (`5 af 8` ✅, `3` 🟡 klar til telefon-test).
- `.planning/REQUIREMENTS.md` — `API-01` til `API-08`.
- `backend/run.sh`, `scripts/install-boot.sh`, `scripts/check-remote.sh`.
- `backend/tests/test_migrations.py`, `backend/tests/test_run_sh.py`, `backend/tests/test_boot.py`, `backend/tests/test_remote.py`.

</canonical_refs>
