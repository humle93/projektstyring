# Roadmap — Projektstyring

Baseret på *Projektstyring Masterplan* (Google Drive → Projektstyring). **Opdateret 10. dec. 2026**
(forrige udgave: 16. nov. 2026). GSD-planen med faser, krav og tilstand ligger i [`.planning/`](.planning/ROADMAP.md).

✅ færdig · 🟡 i gang / klar til test · ⬜ ikke startet

## Målt tilstand 10. dec. 2026

Status-kolonnen er **`main`**, sådan som den er målt i dag. Kolonnen »På branch« er
`feat/fase3-tidslog-rapporter-tailwind-migreringer` (52 commits, 3.–8. dec., `9b0554d`), som **ikke er
merget** og ikke har en PR. Intet på branchen tæller som færdigt, før det står på `main`.

| Måling (10/12) | `main` (`38ef39a`) | Branch (`9b0554d`) |
|---|---|---|
| `cd backend && python -m pytest -q` | **1 passed** | **172 passed, 2 failed** |
| Seneste CI | grøn 16/11 (push) | grøn 7/12 (workflow_dispatch, `3535a9b`) |
| Commits siden 16/11 | 1 (`AGENTS.md`, 29/11) | 52 |
| Branch-beskyttelse på `main` | ikke slået til (API: `Branch not protected`) | — |

De 2 røde tests på branchen er en **tidsbombe i testene**, ikke en regression: `tests/test_timelogs.py`
opretter tidslogs med den faste dato `2026-12-01`, mens `GET /api/timelogs` som standard kun viser de
seneste 7 dage — fra 9/12 falder loggen uden for vinduet. CI var grøn 7/12, før datoen passerede.

**Fremgang** (rækker med ✅ i tabellerne nedenfor, 38 i alt):

| Fase | `main` | Branch (hvis merget) |
|---|---|---|
| 1 — Rclone & Drive | 3 af 7 | 6 af 7 |
| 2 — GitHub (inkl. 2.4 integration) | 4 af 8 | 4 af 8 |
| 3.1 — Frontend | 0 af 7 | 6 af 7 |
| 3.2 — Backend | 4 af 8 | 5 af 8 |
| 3.3 — Android | 2 af 8 | 2 af 8 |
| **I alt** | **13 af 38 = 34,2 %** | **23 af 38 = 60,5 %** |

Branch-kolonnen tæller kun de rækker, branchens egen roadmap og test-suite viser som ✅ i dag; manuel
tidslog tælles som 🟡, fordi dens tests er røde pr. 10/12. Gennemføres 2.4 (3 rækker), og bliver
manuel tidslog dermed grøn (1 række), bliver det 23 + 3 + 1 = 27 af 38 = 71,1 %.

## Fase 1 — Rclone & Google Drive
| | Opgave | Status (`main`) | På branch |
|---|---|---|---|
| 1.1 | Drive-mappen `Projektstyring` oprettet | ✅ | ✅ |
| 1.1 | `rclone lsd gdrive:Projektstyring` verificeret på lokal maskine | ⬜ **blokeret af ejer:** Hennings rclone-remote (`rclone config reconnect gdrive:`, derefter `./scripts/sync.sh check`) | ⬜ samme blokering; `check`-stien er bevist mod et lokalt remote |
| 1.2 | Sync-script med stier, logning, fejlhåndtering ved afbrudt forbindelse | ✅ `scripts/sync.sh` | ✅ |
| 1.2 | Manuel test af `check`, `push`, `pull`, `DRY_RUN` og fejlsti | 🟡 testet manuelt 16/11 mod lokal remote; ingen automatiseret test på `main` | ✅ `backend/tests/test_sync.py` (8 tests) |
| 1.2 | `pull` gemmer slettede/overskrevne lokale filer i `local-trash/` | ✅ `--backup-dir` i `scripts/sync.sh` | ✅ |
| 1.3 | Automatisk kørsel (cron / Termux `crond`) | ⬜ kun en manuel cron-linje i README | ✅ `scripts/install-cron.sh` + `scripts/run-scheduled.sh` (`test_cron.py`, `test_scheduled.py`) |
| 1.4 | Daglig backup-kopi af SQLite ind i den synkroniserede mappe — aldrig den levende db-fil | ⬜ ingen `backup.py`/`backup.sh` på `main` | ✅ `backend/app/backup.py`, `scripts/backup.sh`, `restore.sh` (`test_backup.py`, `test_restore.py`) |

## Fase 2 — GitHub Repository
| | Opgave | Status (`main`) | På branch |
|---|---|---|---|
| 2.1 | `git init`, README med beskrivelse og opsætningsguide | ✅ | ✅ |
| 2.2 | Første commit `Init` | ✅ | ✅ |
| 2.2 | Opret repo [`humle93/projektstyring`](https://github.com/humle93/projektstyring) (offentligt) | ✅ | ✅ |
| 2.2 | Koden pushet til `main` | ✅ | ✅ |
| 2.3 | Branch-beskyttelse på `main` (kræv grøn CI) | ⬜ **blokeret af ejer:** repo-indstilling (Settings → Branches); målt 10/12: `Branch not protected` | ⬜ |
| 2.4 | Ret tidsbomben i `backend/tests/test_timelogs.py` (relative datoer eller `days=`), så suiten er grøn uanset dato | ⬜ | ⬜ 2 failed pr. 10/12 |
| 2.4 | PR fra `feat/fase3-tidslog-rapporter-tailwind-migreringer` med grøn CI (backend + Android) | ⬜ ingen PR | ⬜ |
| 2.4 | Branchen merget til `main`, og roadmap-statuser løftet efter målt tilstand på `main` | ⬜ **afventer ejerens ok til merge** | ⬜ |

## Fase 3 — Projektstyrings-dashboard

### 3.1 Frontend
| Opgave | Status (`main`) | På branch |
|---|---|---|
| Responsivt Tailwind-dashboard | 🟡 første version (`frontend/index.html`) | ✅ `test_frontend.py` |
| Live projekt-timere (én aktiv ad gangen, korrigeret for serverens ur) | 🟡 håndhæves kun i API'et | ✅ database-invariant (migrering 2), `test_active_timer.py` |
| Login, førstegangsopsætning, sessioner | 🟡 dækket af én flow-test | ✅ inkl. login-lås, `test_auth.py` |
| Opgavetavle (at gøre / i gang / færdig) og tidslog | 🟡 | ✅ `test_tasks.py` |
| Rediger/tilføj tidslog manuelt (glemt at starte timer) | ⬜ ingen `POST`/`PATCH /api/timelogs` på `main` | 🟡 bygget, men `test_timelogs.py` har 2 røde tests pr. 10/12 (se 2.4) |
| Rapporter: timer pr. projekt pr. uge/måned, CSV-eksport | ⬜ | ✅ `/api/reports/hours(.csv)`, `test_reports.py` |
| Tailwind bygget lokalt i stedet for CDN (virker offline) | ⬜ `index.html` henter `cdn.tailwindcss.com` | ✅ `frontend/tailwind.css` |

### 3.2 Backend
| Opgave | Status (`main`) | På branch |
|---|---|---|
| FastAPI REST-API (`/docs`) | ✅ v0.1.0 | ✅ v0.2.0 |
| SQLite: brugere, sessioner, projekter, opgaver, tidslogs | ✅ | ✅ |
| Automatiske tests + CI | ✅ 1 test grøn 10/12; CI grøn 16/11 | ✅ CI grøn 7/12 (174 tests, 2 røde pr. 10/12) |
| Verificeret med rigtig uvicorn-server (login, projekt, opgave, timer start/stop, 401) | ✅ | ✅ |
| Kørsel i Termux (`run.sh`, `termux-wake-lock`) | 🟡 **blokeret af ejer:** telefonen fysisk | 🟡 `test_run_sh.py`; mangler telefonen |
| Autostart ved boot (Termux:Boot) | ⬜ | 🟡 `scripts/install-boot.sh`, `test_boot.py`; mangler telefonen ved genstart |
| Adgang udefra (Tailscale e.l.) uden at åbne porte | ⬜ | 🟡 `scripts/check-remote.sh`, `test_remote.py`; mangler Hennings tailnet |
| Simpel migrations-mekanisme til skemaændringer | ⬜ kun `CREATE TABLE IF NOT EXISTS` | ✅ `schema_migrations`, `test_migrations.py` |

### 3.3 SocialPilot Android-app
| Opgave | Status (`main`) | På branch |
|---|---|---|
| Nyt Kotlin + Jetpack Compose-projekt fra bunden | ✅ | ✅ |
| Login, projekter, opgaver, timer-bjælke mod FastAPI | 🟡 klar til installation | 🟡 mangler telefonen |
| GitHub Actions: auto-build af APK/AAB ved push til `main` | ✅ grøn 16/11 | ✅ grøn 7/12 |
| Installation på telefon og test mod Termux-server | ⬜ **blokeret af ejer:** telefonen fysisk | ⬜ |
| Timer-notifikation (foreground service) så den ses uden app åben | ⬜ | 🟡 `TimerService`, `TimerNotificationTest.kt`; mangler telefonen |
| Offline-kø: start/stop gemmes lokalt og synkes senere | ⬜ | 🟡 `OfflineQueue`/`TimerSync` + tests; mangler telefonen |
| Release-signering med rigtig keystore i GitHub Secrets | ⬜ **blokeret af ejer:** Hennings keystore i Secrets | ⬜ |
| Arkivér gamle `humle93/socialpilot-android` | ⬜ **afventer ejerens beslutning** (kunne ikke læses herfra 10/12) | ⬜ |

## Næste skridt

1. **Agent (efter ejerens ok):** 2.4 — ret tidsbomben i `test_timelogs.py`, åbn PR fra feature-branchen,
   vent på grøn CI og merge til `main`. Det løfter 10 rækker fra 🟡/⬜ til ✅ på `main`.
2. **Ejer:** `rclone config reconnect gdrive:` og derefter `./scripts/sync.sh check` + første `push` (1.1).
3. **Ejer:** slå branch-beskyttelse til på `main` med status-tjekkene »Backend tests« og »Android auto-build« (2.3).
4. **Ejer:** start backend i Termux (`backend/run.sh`) og installér APK'en fra Actions → Artifacts (3.2/3.3).
5. **Ejer:** keystore i GitHub Secrets og beslutning om arkivering af `humle93/socialpilot-android` (3.3).
6. Lokal maskine (fra 16/11, ikke målt siden): hvis den lokale historik stadig afviger fra GitHub,
   `git fetch origin && git reset --hard origin/main`.
