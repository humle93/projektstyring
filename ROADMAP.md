# Roadmap — Projektstyring

Baseret på *Projektstyring Masterplan* (Google Drive → Projektstyring). **Opdateret 10. dec. 2026**
(forrige udgave: 16. nov. 2026). GSD-planen med faser, krav og tilstand ligger i [`.planning/`](.planning/ROADMAP.md).

✅ færdig · 🟡 i gang / klar til test · ⬜ ikke startet

## Målt tilstand 10. dec. 2026 (efter merge af PR #1)

Status-kolonnen er **`main`**. Feature-branchen `feat/fase3-tidslog-rapporter-tailwind-migreringer`
(52 commits, 3.–8. dec.) er merget via [PR #1](https://github.com/humle93/projektstyring/pull/1) med merge
commit `cfeff58`, så den tidligere kolonne »På branch« er nu `main`-status og er foldet ind i status-kolonnen.

| Måling (10/12) | Før merge: `main` (`25918e7`) | Efter merge: `main` (`cfeff58`) |
|---|---|---|
| `cd backend && python -m pytest -q` | 1 passed (branch: 172 passed, 2 failed) | **174 passed** |
| CI på PR #1 (`3126549`) | — | »Backend tests« ✅ · »Android auto-build« ✅ |
| CI på `main` (push af `cfeff58`) | grøn 16/11 | »Backend tests« ✅ · »Android auto-build« ✅ |
| Branch-beskyttelse på `main` | ikke slået til (API: `Branch not protected`) | uændret (ejer, 2.3) |

De 2 røde tests var en **tidsbombe i testene**, ikke en regression: `tests/test_timelogs.py` brugte den faste
dato `2026-12-01`, mens `GET /api/timelogs` som standard kun viser de seneste 7 dage. Rettet i `7250cb2` med
relative datoer (i går, UTC); koden er uændret. Konflikten i denne fil blev løst til den målte udgave fra
`25918e7`, før statuserne blev løftet.

**Fremgang** (rækker med ✅ i tabellerne nedenfor, 38 i alt):

| Fase | Før merge (`main`) | Efter merge (`main`) |
|---|---|---|
| 1 — Rclone & Drive | 3 af 7 | 6 af 7 |
| 2 — GitHub (inkl. 2.4 integration) | 4 af 8 | 7 af 8 |
| 3.1 — Frontend | 0 af 7 | 7 af 7 |
| 3.2 — Backend | 4 af 8 | 5 af 8 |
| 3.3 — Android | 2 af 8 | 3 af 8 |
| **I alt** | **13 af 38 = 34,2 %** | **28 af 38 = 73,7 %** |

Regnestykke: 6 + 7 + 7 + 5 + 3 = 28 af 38 = 73,7 %. Det er branchens 23 ✅-rækker + 3 rækker i 2.4
(tidsbombe, PR, merge) + manuel tidslog (🟡 → ✅, fordi `test_timelogs.py` nu er grøn) + arkivering af
`humle93/socialpilot-android` (✅ 10/12, `archived=true`) = 28. De 10 resterende rækker er alle
ejer-blokerede (rclone-OAuth, branch-beskyttelse, telefon, tailnet, keystore).

## Fase 1 — Rclone & Google Drive
| | Opgave | Status (`main`, efter merge af PR #1) |
| --- | --- | --- |
| 1.1 | Drive-mappen `Projektstyring` oprettet | ✅ |
| 1.1 | `rclone lsd gdrive:Projektstyring` verificeret på lokal maskine | ⬜ **blokeret af ejer:** Hennings rclone-remote (`rclone config reconnect gdrive:`, derefter `./scripts/sync.sh check`); `check`-stien er bevist mod et lokalt remote |
| 1.2 | Sync-script med stier, logning, fejlhåndtering ved afbrudt forbindelse | ✅ `scripts/sync.sh` |
| 1.2 | Manuel test af `check`, `push`, `pull`, `DRY_RUN` og fejlsti | ✅ `backend/tests/test_sync.py` (8 tests) |
| 1.2 | `pull` gemmer slettede/overskrevne lokale filer i `local-trash/` | ✅ `--backup-dir` i `scripts/sync.sh` |
| 1.3 | Automatisk kørsel (cron / Termux `crond`) | ✅ `scripts/install-cron.sh` + `scripts/run-scheduled.sh` (`test_cron.py`, `test_scheduled.py`) |
| 1.4 | Daglig backup-kopi af SQLite ind i den synkroniserede mappe — aldrig den levende db-fil | ✅ `backend/app/backup.py`, `scripts/backup.sh`, `restore.sh` (`test_backup.py`, `test_restore.py`) |

## Fase 2 — GitHub Repository
| | Opgave | Status (`main`, efter merge af PR #1) |
| --- | --- | --- |
| 2.1 | `git init`, README med beskrivelse og opsætningsguide | ✅ |
| 2.2 | Første commit `Init` | ✅ |
| 2.2 | Opret repo [`humle93/projektstyring`](https://github.com/humle93/projektstyring) (offentligt) | ✅ |
| 2.2 | Koden pushet til `main` | ✅ |
| 2.3 | Branch-beskyttelse på `main` (kræv grøn CI) | ⬜ **blokeret af ejer:** repo-indstilling (Settings → Branches); målt 10/12: `Branch not protected` |
| 2.4 | Ret tidsbomben i `backend/tests/test_timelogs.py` (relative datoer eller `days=`), så suiten er grøn uanset dato | ✅ relative datoer (i går, UTC) i `7250cb2`; `pytest` 174 passed (før: 172 passed, 2 failed) |
| 2.4 | PR fra `feat/fase3-tidslog-rapporter-tailwind-migreringer` med grøn CI (backend + Android) | ✅ [PR #1](https://github.com/humle93/projektstyring/pull/1): »Backend tests« (test) og »Android auto-build« (build) grønne 10/12 |
| 2.4 | Branchen merget til `main`, og roadmap-statuser løftet efter målt tilstand på `main` | ✅ merget med merge commit `cfeff58` 10/12 (ejerens ok); statuser løftet her efter `pytest` på `main` |

## Fase 3 — Projektstyrings-dashboard

### 3.1 Frontend
| Opgave | Status (`main`, efter merge af PR #1) |
| --- | --- |
| Responsivt Tailwind-dashboard | ✅ `test_frontend.py` |
| Live projekt-timere (én aktiv ad gangen, korrigeret for serverens ur) | ✅ database-invariant (migrering 2), `test_active_timer.py` |
| Login, førstegangsopsætning, sessioner | ✅ inkl. login-lås, `test_auth.py` |
| Opgavetavle (at gøre / i gang / færdig) og tidslog | ✅ `test_tasks.py` |
| Rediger/tilføj tidslog manuelt (glemt at starte timer) | ✅ `POST`/`PATCH /api/timelogs`, `test_timelogs.py` grøn (9 tests) efter 2.4 |
| Rapporter: timer pr. projekt pr. uge/måned, CSV-eksport | ✅ `/api/reports/hours(.csv)`, `test_reports.py` |
| Tailwind bygget lokalt i stedet for CDN (virker offline) | ✅ `frontend/tailwind.css` |

### 3.2 Backend
| Opgave | Status (`main`, efter merge af PR #1) |
| --- | --- |
| FastAPI REST-API (`/docs`) | ✅ v0.2.0 |
| SQLite: brugere, sessioner, projekter, opgaver, tidslogs | ✅ |
| Automatiske tests + CI | ✅ `pytest` 174 passed på `main` (`cfeff58`) 10/12; CI »Backend tests« grøn på `cfeff58` |
| Verificeret med rigtig uvicorn-server (login, projekt, opgave, timer start/stop, 401) | ✅ |
| Kørsel i Termux (`run.sh`, `termux-wake-lock`) | 🟡 `test_run_sh.py`; **blokeret af ejer:** telefonen fysisk |
| Autostart ved boot (Termux:Boot) | 🟡 `scripts/install-boot.sh`, `test_boot.py`; mangler telefonen ved genstart |
| Adgang udefra (Tailscale e.l.) uden at åbne porte | 🟡 `scripts/check-remote.sh`, `test_remote.py`; mangler Hennings tailnet |
| Simpel migrations-mekanisme til skemaændringer | ✅ `schema_migrations`, `test_migrations.py` |

### 3.3 SocialPilot Android-app
| Opgave | Status (`main`, efter merge af PR #1) |
| --- | --- |
| Nyt Kotlin + Jetpack Compose-projekt fra bunden | ✅ |
| Login, projekter, opgaver, timer-bjælke mod FastAPI | 🟡 mangler telefonen |
| GitHub Actions: auto-build af APK/AAB ved push til `main` | ✅ grøn på `main` (`cfeff58`) 10/12 |
| Installation på telefon og test mod Termux-server | ⬜ **blokeret af ejer:** telefonen fysisk |
| Timer-notifikation (foreground service) så den ses uden app åben | 🟡 `TimerService`, `TimerNotificationTest.kt`; mangler telefonen |
| Offline-kø: start/stop gemmes lokalt og synkes senere | 🟡 `OfflineQueue`/`TimerSync` + tests; mangler telefonen |
| Release-signering med rigtig keystore i GitHub Secrets | ⬜ **blokeret af ejer:** Hennings keystore i Secrets |
| Arkivér gamle `humle93/socialpilot-android` | ✅ arkiveret på GitHub 10/12 (`archived=true`) |

## Næste skridt

1. **Ejer:** `rclone config reconnect gdrive:` og derefter `./scripts/sync.sh check` + første `push` (1.1).
2. **Ejer:** slå branch-beskyttelse til på `main` med status-tjekkene »Backend tests« og »Android auto-build« (2.3).
3. **Ejer:** start backend i Termux (`backend/run.sh`) og installér APK'en fra Actions → Artifacts (3.2/3.3).
4. **Ejer:** keystore i GitHub Secrets til release-signering af Android-appen (3.3).
5. Lokal maskine (fra 16/11, ikke målt siden): hvis den lokale historik stadig afviger fra GitHub,
   `git fetch origin && git reset --hard origin/main`.
