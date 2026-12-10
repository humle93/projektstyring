---
phase: 01-drive-sync-og-backup
verified: 2026-12-10T15:00:00Z
status: human_needed
score: 6/7 must-haves verified
human_verification:
  - test: "Forny Hennings Google Drive OAuth (`rclone config reconnect gdrive:`) og kør `./scripts/sync.sh check` + `./scripts/install-cron.sh`"
    expected: "`./scripts/sync.sh check` returnerer 0 mod `gdrive:Projektstyring`, `last_status.json` viser `ok`, og `last_scheduled.json` viser grøn kørsel inden for 24 timer"
    why_human: "Kræver Hennings personlige Google OAuth-session og fysisk målmaskine/Termux-telefon"
---

# VERIFICATION — Phase 1: Drive-sync og backup

Verificeret 2026-12-10 på `main` efter merge af PR #1 (`cfeff58` / `51dc0a4`). **6 af 7 krav (`85,7 %`) er opfyldt og automatisk testet på `main`**; det sidste punkt (`SYNC-02`) afventer ejerens live `rclone`-OAuth.

## Verificerede krav (`6/7` PASS)

1. **`SYNC-01` (`PASS`):** Drive-mappen `Projektstyring` er oprettet (`ROADMAP.md` 1.1).
2. **`SYNC-03` (`PASS`):** `scripts/sync.sh` implementerer stier, logning, låsefil mod samtidige kørsler og fejlhåndtering ved afbrudt forbindelse.
3. **`SYNC-04` (`PASS`):** `backend/tests/test_sync.py` (8 automatiserede tests på `main`) verificerer `check`, `push`, `pull`, `DRY_RUN` og fejlsti mod lokalt test-remote.
4. **`SYNC-05` (`PASS`):** `scripts/sync.sh pull` bruger `--backup-dir` til `~/.local/state/projektstyring/local-trash/<tid>`, så slettede eller overskrevne lokale filer bevares (`AGENTS.md` regel 4, dækket af `test_sync.py`).
5. **`SYNC-06` (`PASS`):** `scripts/install-cron.sh` og `scripts/run-scheduled.sh` installerer og afvikler timevis synk og daglig backup (verificeret i `backend/tests/test_cron.py` og `backend/tests/test_scheduled.py`).
6. **`SYNC-07` (`PASS`):** `backend/app/backup.py`, `scripts/backup.sh` og `scripts/restore.sh` tager konsistente SQLite-snapshots ind i synk-mappen uden nogensinde at synke den aktive `PS_DB_PATH` (`AGENTS.md` regel 1, verificeret i `backend/tests/test_backup.py` og `backend/tests/test_restore.py`).

## Afventer ejer (`1/7` HUMAN_NEEDED)

- **`SYNC-02` (`HUMAN_NEEDED`):** Live verifikation mod Hennings Google Drive (`rclone config reconnect gdrive:` → `./scripts/sync.sh check` + første `push` og `install-cron.sh`, planlagt i [`01-01-PLAN.md`](01-01-PLAN.md)).
