# Projektstyring (`humle93/projektstyring`)

## What This Is

**Projektstyring** er Hennings samlede setup til tidsregistrering, projekter og opgaver — på web og
Android, med backup til Google Drive. Repoet indeholder en FastAPI + SQLite-backend (`backend/`), der også
kører i Termux på telefonen, et Tailwind-dashboard (`frontend/`), SocialPilot-appen i Kotlin + Jetpack
Compose (`android/`), rclone-synkronisering (`scripts/`) og CI (`.github/workflows/`).

## Core Value

Én kilde til sandhed for arbejdstid pr. projekt og opgave, som kan bruges fra telefon og browser uden
cloud-abonnement, og hvis data aldrig går tabt: SQLite lokalt, backup-kopier til Drive, aldrig den levende
db-fil i synk.

## Business Context

- **Bruger:** Henning (én administrator; registrering lukkes efter første konto).
- **Drift:** Backend i Termux på Hennings telefon, adgang udefra via Tailscale frem for åbne porte.
- **Afløser:** `android/` erstatter det udfasede `humle93/socialpilot-android`.
- **Kilde:** *Projektstyring Masterplan* (Google Drive → Projektstyring). Detaljeret opgavestatus:
  [`ROADMAP.md`](../ROADMAP.md).

## Requirements

### Validated (på `main`, målt 10/12 2026)

- ✓ Repo, README og CI oprettet; backend-tests og Android-build grønne i Actions (16/11).
- ✓ FastAPI REST-API v0.1.0 med SQLite (brugere, sessioner, projekter, opgaver, tidslogs); `pytest` 1 passed.
- ✓ `scripts/sync.sh` med logning, retry, lås og gendannelig `pull` (`local-trash/`).
- ✓ Kotlin/Compose-skelet for SocialPilot med APK/AAB-build i CI.

### Active

Se [`REQUIREMENTS.md`](REQUIREMENTS.md) — 38 krav, ét pr. række i `ROADMAP.md`.

### Out of Scope

- Flere brugere/teams — designet er én administrator.
- Cloud-hosting af backend — telefonen + Tailscale er valgt.
- Videreudvikling i `humle93/socialpilot-android`.

## Context

- **Kode uden for `main`:** branchen `feat/fase3-tidslog-rapporter-tailwind-migreringer` (52 commits,
  3.–8. dec., `9b0554d`) indeholder Fase 1.3/1.4, hele 3.1, migreringer, boot/Tailscale-scripts samt
  notifikation og offline-kø i appen. Den er ikke merget og har ingen PR. Suiten der: 172 passed, 2 failed
  (dato-tidsbombe i `test_timelogs.py`).
- **Ejer-ressourcer der ikke findes i sandkassen:** Google-OAuth til `gdrive:`, telefonen, tailnet,
  release-keystore og admin-adgang til repo-indstillinger.

## Constraints

- `PS_DB_PATH` skal ligge uden for den rclone-synkroniserede mappe (AGENTS.md regel 1).
- Ingen keystore, passwords eller tokens i repoet (regel 3).
- `cd backend && python -m pytest` skal være grøn før backend-ændringer regnes for færdige (regel 6).
- Dansk sprog, tekniske termer på engelsk (regel 7).

## Key Decisions

| Beslutning | Begrundelse | Resultat |
|---|---|---|
| SQLite + FastAPI, kørbar i Termux | Ingen server-udgift, data på telefonen | ✓ Kører i CI |
| Synk kun backup-kopier til Drive | En overskrivning midt i en transaktion korrumperer db'en | ✓ Regel 1 |
| Ny Android-app i dette repo | Samlet CI og API-kontrakt | ✓ Regel 2 |
| Roadmappens status måles på `main`, branch vises separat | Ikke-merget kode er ikke leveret | ✓ 10/12 |
| GSD-planlægning kun i `.planning/` | Ingen spejlmapper; `ROADMAP.md` forbliver detaljekilden | ✓ 10/12 |

---
*Sidst opdateret: 2026-12-10*
