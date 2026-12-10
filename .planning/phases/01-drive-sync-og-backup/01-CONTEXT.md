# Phase 1: Drive-sync og backup - Context

**Indsamlet:** 2026-12-10
**Status:** 6 af 7 krav leveret og verificeret på `main` (`cfeff58`); sidste krav (`SYNC-02`) afventer ejerens `rclone`-OAuth og telefon-cron (`01-01-PLAN.md` klar)

<domain>
## Faseafgrænsning

Sikre pålidelig, automatisk synkronisering mellem lokal arbejdsmappe og `gdrive:Projektstyring` via `scripts/sync.sh`, sikker håndtering af slettede/overskrevne filer ved `pull`, og daglig konsistent SQLite-backup via SQLites backup-API uden risiko for databasekorruption.

**Uden for scope:**
- Synkronisering af den aktive SQLite-databasefil (`PS_DB_PATH` skal altid ligge uden for rclone-mappen jf. `AGENTS.md` regel 1).
- Backend-autostart via Termux:Boot og Tailscale-adgang (Phase 4).

</domain>

<decisions>
## Implementeringsbeslutninger

### Database- og synkroniseringssikkerhed
- **D-01 (`PS_DB_PATH` uden for rclone-mappen):** Jf. `AGENTS.md` regel 1 synkroniseres den aktive SQLite-fil aldrig direkte mod Google Drive. Kun konsistente snapshots oprettet af `backend/app/backup.py` (`sqlite3` backup-API via `scripts/backup.sh`) skrives ind i den synkroniserede backup-undermappe, og gendannelse sker kontrolleret via `scripts/restore.sh`.
- **D-02 (`pull`-sikkerhedsnet i `local-trash/`):** Jf. `AGENTS.md` regel 4 bruger `scripts/sync.sh pull` `--backup-dir` til `~/.local/state/projektstyring/local-trash/<tid>`, så lokale filer der mangler eller overskrives fra Drive altid kan gendannes (`SYNC-05`, dækket af `backend/tests/test_sync.py`).
- **D-03 (Lås, retry og status-telemetri):** `scripts/sync.sh` beskytter mod parallelle kørsler med låsefil, logger fejlstier, understøtter `DRY_RUN=1` og skriver maskinlæsbar status til `last_status.json`, mens `scripts/run-scheduled.sh` og `scripts/install-cron.sh` håndterer timevis synk og daglig backup (`SYNC-03`, `SYNC-04`, `SYNC-06`, `SYNC-07`).
- **D-04 (Ejer-gate på Google OAuth og live remote):** Hennings Google Drive OAuth-token kan og må ikke opbevares i repoet eller i en cloud-sandkasse. Den resterende lukning af `SYNC-02` kræver derfor Hennings `rclone config reconnect gdrive:` lokalt/på telefonen efterfulgt af `./scripts/sync.sh check`, første `./scripts/sync.sh push` og installation af cronjobbet med `./scripts/install-cron.sh`.

</decisions>

<specifics>
## Målt baseline på `main` (`cfeff58` / `51dc0a4`, 2026-12-10)

| Krav | Beskrivelse | Status på `main` | Bevis |
|---|---|---|---|
| `SYNC-01` | Drive-mappen `Projektstyring` oprettet | ✅ Leveret | `ROADMAP.md` 1.1 |
| `SYNC-02` | `./scripts/sync.sh check` grøn mod `gdrive:Projektstyring` med Hennings OAuth | ⬜ Ejer-gate | Kræver `rclone config reconnect gdrive:` |
| `SYNC-03` | `scripts/sync.sh` med stier, logning, retry og lås | ✅ Leveret | `scripts/sync.sh` |
| `SYNC-04` | Automatiserede tests for `check`/`push`/`pull`/`DRY_RUN`/fejlsti | ✅ Leveret | `backend/tests/test_sync.py` (8 tests, PR #1 `cfeff58`) |
| `SYNC-05` | `pull` gemmer slettede/overskrevne lokale filer i `local-trash/` | ✅ Leveret | `--backup-dir` i `scripts/sync.sh` + `test_sync.py` |
| `SYNC-06` | Automatisk kørsel via cron / Termux `crond` | ✅ Leveret | `scripts/install-cron.sh`, `scripts/run-scheduled.sh`, `test_cron.py`, `test_scheduled.py` |
| `SYNC-07` | Daglig SQLite-backup ind i synk-mappen + gendan-vej | ✅ Leveret | `backend/app/backup.py`, `scripts/backup.sh`, `scripts/restore.sh`, `test_backup.py`, `test_restore.py` |

</specifics>

<canonical_refs>
## Kanoniske referencer

- `AGENTS.md` — Regel 1 (`PS_DB_PATH` uden for rclone-mappen) og Regel 4 (`rclone pull` sikkerhedsnet i `local-trash/`).
- `ROADMAP.md` — Fase 1 (1.1–1.4) detaljestatus på `main`.
- `.planning/REQUIREMENTS.md` — `SYNC-01` til `SYNC-07`.
- `scripts/sync.sh`, `scripts/backup.sh`, `scripts/restore.sh`, `scripts/install-cron.sh`, `scripts/run-scheduled.sh`.
- `backend/tests/test_sync.py`, `backend/tests/test_backup.py`, `backend/tests/test_restore.py`, `backend/tests/test_cron.py`, `backend/tests/test_scheduled.py`.

</canonical_refs>
