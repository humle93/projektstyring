# AGENTS.md — projektstyring

Samlet projektstyrings-setup: tidsregistrering, projekter og opgaver — på web og Android,
med backup til Google Drive.

| Del | Mappe | Stak |
|---|---|---|
| Drive-sync | `scripts/sync.sh` | rclone → `gdrive:Projektstyring` |
| Backend | `backend/` | FastAPI + SQLite, kører også i Termux |
| Web-dashboard | `frontend/` | Tailwind, live projekt-timere, login |
| Android-app | `android/` | Kotlin + Jetpack Compose (afløser `humle93/socialpilot-android`) |
| CI/CD | `.github/workflows/` | Auto-build af APK/AAB + backend-tests ved push til `main` |

Status og næste skridt: [`ROADMAP.md`](ROADMAP.md). Arkitektur og API:
[`docs/architecture.md`](docs/architecture.md), [`docs/api-spec.md`](docs/api-spec.md).

## Regler

1. **`PS_DB_PATH` (SQLite-filen) skal ligge UDEN for den rclone-synkroniserede mappe.**
   Synk kun backup-kopier af databasen, aldrig den aktive fil — en overskrivning fra Drive
   midt i en transaktion korrumperer den.
2. Android-appen under `android/` er den kanoniske fortsættelse af det udfasede
   `humle93/socialpilot-android` — byg videre her, ikke i det gamle repo.
3. Release-builds signeres med debug-nøglen, indtil en rigtig keystore er lagt i GitHub
   Secrets — commit aldrig en keystore eller dens password i repoet.
4. `rclone pull` spejler Drive og fjerner lokale filer der ikke findes der (de havner i
   `~/.local/state/projektstyring/local-trash/<tid>` og kan gendannes) — kør aldrig `pull`
   uden at vide hvilken retning man synker.
5. Registrering er lukket efter første admin-oprettelse (`PS_ALLOW_REGISTER=1` åbner den
   midlertidigt) — åbn den ikke i produktion uden at lukke den igen bagefter.
6. Tests: `cd backend && python -m pytest` før en ændring i backend regnes for færdig.
7. Sproget er dansk, tekniske termer på engelsk.
