# Roadmap — Projektstyring

Baseret på *Projektstyring Masterplan* (Google Drive → Projektstyring). Opdateret 3. dec. 2026 (v0.2.0).

✅ færdig · 🟡 i gang / klar til test · ⬜ ikke startet

**v0.2.0 (2. dec. 2026):** de fire sidste kodeopgaver i Fase 3 er bygget og testet — manuel
tidslog, rapporter med CSV, lokalt bygget Tailwind og en migreringsmekanisme. Hele
testsuiten er grøn (`cd backend && python -m pytest -q`). Det, der stadig står åbent,
kræver telefonen, rclone-adgang eller et valg om branch-beskyttelse. Den daglige SQLite-backup
(1.4) er bygget og testet, live projekt-timere (3.1) håndhæves nu af databasen, login/sessioner
(3.1) er gennemtestet, og dashboardet er responsivt.

**7. dec. 2026:** alle åbne rækker er gennemgået ved at prøve dem. Fire dele er nu bevist i sandkassen
og markeret ✅ (sync-scriptet mod rigtig rclone, manuel test automatiseret, periodisk cron-kørsel med
en rigtig cron-daemon, og `run.sh` startet som Termux gør det). Hver række, der stadig er åben,
angiver nu præcis hvilken ressource der mangler — credentials, telefonen fysisk eller en
GitHub-indstilling — i stedet for en samlet »blokeret«. Suiten er 174 tests.

**7. dec. 2026 (anden runde):** de resterende 🟡-rækker blev gennemgået på samme måde — ved at køre
dem, ikke ved at antage. Boot-scriptet er nu også bevist i et rent miljø og uden Termux-værktøjer, og
Android-kæden (offline-kø → sync → notifikation) er bundet af en wiring-test, fordi enhedstestene hver
for sig ikke kunne se, at appen holdt op med at bruge dem. Hver åben række navngiver nu præcis én
manglende ekstern ressource.

## Fase 1 — Rclone & Google Drive
| | Opgave | Status |
|---|---|---|
| 1.1 | Drive-mappen `Projektstyring` oprettet | ✅ |
| 1.1 | `rclone lsd gdrive:Projektstyring` verificeret på lokal maskine | ⬜ kræver Hennings rclone-remote: et Google-OAuth-token for `gdrive:` i `~/.config/rclone/rclone.conf` (`rclone config reconnect gdrive:`), derefter `./scripts/sync.sh check` · selve `check`-stien er bevist i sandkassen med rigtig rclone 1.76 mod et lokalt `alias`-remote og er automatiseret i `backend/tests/test_sync.py` |
| 1.2 | Sync-script med stier, logning, fejlhåndtering ved afbrudt forbindelse | ✅ `scripts/sync.sh` |
| 1.2 | Manuel test af `check`, `push`, `pull`, `DRY_RUN` og fejlsti | ✅ kørt 7. dec. 2026 med rigtig rclone 1.76 mod et lokalt remote: `check` → 0 med `last_status.json` = ok, `push` kopierer filen, `DRY_RUN` kopierer intet, `pull` spejler og flytter den lokalt slettede fil til `local-trash/`, ukendt remote → exit 1 med status fail, ukendt mode → exit 2 · automatiseret i `backend/tests/test_sync.py`, som kører det rigtige script mod en rclone-double på PATH og tjekker filbevægelserne, `--backup-dir`, `--dry-run`, exit 127 uden rclone og at låsen forhindrer dobbeltkørsel · 8 tests · Google-auth er 1.1's række |
| 1.2 | `pull` gemmer slettede/overskrevne lokale filer i `local-trash/` | ✅ |
| 1.3 | Automatisk kørsel (cron / Termux `crond`) | ✅ `scripts/install-cron.sh` installerer time-sync og daglig backup+sync idempotent, med `--dry-run`, `--remove` og dansk hjælp til manglende cron · 8 tests i `backend/tests/test_cron.py`; hver linje kalder `scripts/run-scheduled.sh sync|daily`, som logger til `scheduled-<dato>.log`, skriver `last_scheduled.json`, stopper dagjobbet hvis backuppen fejler og er testet end to end mod rigtig SQLite + rclone-stub (backup+push, fejlstop, exit-koder) · 8 tests i `backend/tests/test_scheduled.py`; periodisk kørsel er bevist i sandkassen 7. dec. 2026 med en rigtig cron-daemon: supercronic læste den installerede linje og kørte jobbet kl. 12:59 og 13:00, grøn hver gang (backup, push og `last_scheduled.json`) · `test_cron.py` kører nu også den installerede linje i crones minimale miljø (`sh -c`, `cwd=/`, ingen shell-rc, ingen venv på PATH) · busybox `crond` kan startes i sandkassen, men kan ikke sætte grupper i dens user-namespace (EPERM) og udfører derfor ingen job — telefonens `crond`/cronie startes af Termux:Boot-linjen nedenfor |
| 1.4 | Daglig backup-kopi af SQLite (`sqlite3 db ".backup ..."`) ind i den synkroniserede mappe — aldrig den levende db-fil | ✅ `backend/app/backup.py` + `scripts/backup.sh` (SQLite backup-API, atomisk, 14 dages retention) · 9 tests i `backend/tests/test_backup.py`; gendannelse: `backend/app/restore.py` + `scripts/restore.sh` inspicerer backuppen, gemmer den nuværende database som `pre-restore-<tid>.db`, fjerner gamle `-wal`/`-shm` og omdøber en kontrolleret kopi atomisk på plads (`--dry-run`, `--force`, `--no-pre-restore`) · 16 tests i `backend/tests/test_restore.py`, inkl. at API'et svarer og kan skrive efter gendannelsen |

## Fase 2 — GitHub Repository
| | Opgave | Status |
|---|---|---|
| 2.1 | `git init`, README med beskrivelse og opsætningsguide | ✅ |
| 2.2 | Første commit `Init` | ✅ |
| 2.2 | Opret repo [`humle93/projektstyring`](https://github.com/humle93/projektstyring) (offentligt) | ✅ |
| 2.2 | Koden pushet til `main` | ✅ 25 filer, fuld historik |
| 2.3 | Branch-beskyttelse på `main` (kræv grøn CI) | ⬜ kræver GitHub-indstilling med admin: Settings → Branches → kræv status-tjekkene »Backend tests« og »Android auto-build« · API'et svarer `protected: false`, `protection.enabled: false` og nul rulesets for `main` (målt 7. dec. 2026), så beskyttelsen er ikke slået til · kan ikke gøres herfra uden Hennings godkendelse, fordi det ændrer repoets indstillinger |

## Fase 3 — Projektstyrings-dashboard

### 3.1 Frontend
| Opgave | Status |
|---|---|
| Responsivt Tailwind-dashboard | ✅ viewport-meta og breakpoints ved 640/768/1024 px: ét kolonneskema på telefon, sidepanel fra `md`, tre opgavekolonner fra `lg`, statskort på tablet; rapporttabellen scroller vandret i stedet for at klippe, og tidslog-, projekt- og formularrækker ombryder · `frontend/tailwind.css` regenereret med `npm run build:css` og dækker hver klasse i markup · 8 tests i `backend/tests/test_frontend.py` |
| Live projekt-timere (én aktiv ad gangen, korrigeret for serverens ur) | ✅ `server_time` i timer-svarene + ur-korrektion i dashboardet; højst én åben tidslog pr. bruger håndhæves af databasen (trigger + unikt indeks, migrering 2) · 5 tests i `backend/tests/test_active_timer.py` |
| Login, førstegangsopsætning, sessioner | ✅ `POST /api/auth/register`, `login` og `logout` samt `GET /api/auth/setup`/`me`; PBKDF2-SHA256 (260.000 iterationer), sessioner i `sessions` med udløb (`PS_SESSION_DAYS`), ukendt eller udløbet token → `401`, logout sletter rækken; login låses i `PS_LOGIN_WINDOW_MINUTES` efter `PS_LOGIN_MAX_ATTEMPTS` fejlede forsøg (`429` + `Retry-After`, tæller i `login_attempts`, migrering 3, også for ukendte brugernavne), og udløbne sessioner ryddes ved opstart, ved nyt login og når et udløbet token bruges · 18 tests i `backend/tests/test_auth.py` |
| Opgavetavle (at gøre / i gang / færdig) og tidslog | ✅ `GET`/`POST /api/projects/{id}/tasks` og `PATCH`/`DELETE /api/tasks/{id}`; status er låst til `todo`, `doing` og `done` både i API'et (`422` ellers) og i databasen (`CHECK`), boardet sorterer `doing` → `todo` → `done`; en timer på en opgave flytter den fra `todo` til `doing`; tidslog gemmes med projekt og opgave, afviser opgave fra et andet projekt (`400`) og beholder loggen med `task_id = NULL`, hvis opgaven slettes · 10 tests i `backend/tests/test_tasks.py` |
| Rediger/tilføj tidslog manuelt (glemt at starte timer) | ✅ `POST`/`PATCH /api/timelogs`, »+ Tilføj tid« og »Ret« i dashboardet · 9 tests i `backend/tests/test_timelogs.py` |
| Rapporter: timer pr. projekt pr. uge/måned, CSV-eksport | ✅ `/api/reports/hours?period=week|month` og `/api/reports/hours.csv`, tabel under projektet · 6 tests i `backend/tests/test_reports.py` |
| Tailwind bygget lokalt i stedet for CDN (virker offline) | ✅ `frontend/tailwind.css` bygges med `npm run build:css` og serveres af appen; ingen CDN-reference · 8 tests i `backend/tests/test_frontend.py` |

### 3.2 Backend
| Opgave | Status |
|---|---|
| FastAPI REST-API (`/docs`) | ✅ |
| SQLite: brugere, sessioner, projekter, opgaver, tidslogs | ✅ |
| Automatiske tests + CI | ✅ grøn i Actions |
| Verificeret med rigtig uvicorn-server (login, projekt, opgave, timer start/stop, 401) | ✅ |
| Kørsel i Termux (`run.sh`, `termux-wake-lock`) | 🟡 `backend/run.sh` (755) er bevist i sandkassen: `backend/tests/test_run_sh.py` starter `./run.sh` som proces med `python` på PATH som i Termux — fra både `backend/` og `/` — og venter på grønt `/api/health`, med databasen oprettet på `PS_DB_PATH`; wake-lock sættes af boot-scriptet og er dækket i `backend/tests/test_boot.py` (sat, afvist og helt uden Termux) · 2 tests · mangler kun: telefonen fysisk (kørsel i Termux) |
| Autostart ved boot (Termux:Boot) | 🟡 `scripts/install-boot.sh` lægger `~/.termux/boot/projektstyring.sh` (755) med `--dry-run` og `--remove`; ved boot sætter den wake-lock, starter `crond` og starter backend, hvis `server.pid` ikke længere lever — uden subshell, så pid-filen peger på serveren selv; forløbet logges i `boot.log`/`server.log` · 14 tests i `backend/tests/test_boot.py` kører den installerede fil som proces: dobbelt boot starter ikke to servere, den kører i et rent miljø (kun PATH/HOME, `cwd=/`) som Termux:Boot gør, og uden `termux-wake-lock`, `crond` eller `python3` logger den nedgraderingen og fortsætter — også når wake-lock afvises eller crond allerede kører; hver gren er vist rød ved bevidst drift · `backend/run.sh` var `100644` og kunne ikke køres som `./run.sh` — nu 755 · mangler kun: telefonen fysisk ved genstart (Termux:Boot installeret og åbnet) |
| Boot melder først backend klar efter grønt `/api/health` | ✅ Det genererede boot-script venter efter start — og når serveren allerede kører — på `GET /api/health` på `127.0.0.1:$PORT` og skriver først `server: klar (/api/health svarede 200)` i `boot.log`, når svaret er `200`, altså når databasen kan læses og skemaet matcher koden. Et `503` (halvstartet eller gendannet backend) prøves igen, indtil `PS_BOOT_HEALTH_TIMEOUT` (standard 30 s) løber ud; derefter logges statuskoden, og scriptet afslutter med exit 1 · 4 tests i `backend/tests/test_boot.py` (venter til `200` efter `503`, vedvarende `503` giver exit 1, allerede kørende server tjekkes også, og ventetiden stopper ved timeout) |
| Adgang udefra (Tailscale e.l.) uden at åbne porte | 🟡 `scripts/check-remote.sh` kontrollerer de fem led en fjernadgang kræver: `tailscale` i PATH, daemonens `BackendState`, tailnet-IPv4, at MagicDNS-navnet slår op til netop den IP, og at `/api/health` svarer på tailnet-adressen — ikke localhost; hvert led har sin exit-kode (10–14), `--json` giver maskinlæsbar status, og alle kald har timeout, så en hængende daemon ikke blokerer; uden `curl` falder port-tjekket tilbage til et rent TCP-tjek via `python3` · 14 tests i `backend/tests/test_remote.py` kører scriptet som proces med stubbe for `tailscale`/`getent`/`curl`/`python3` (grøn vej, hver fejlvej, TCP-fallback, timeout) · mangler kun: et Tailscale-tailnet (konto og en anden enhed, der kan åbne adressen udefra) |
| Simpel migrations-mekanisme til skemaændringer | ✅ `schema_migrations` + `MIGRATIONS` i `backend/app/db.py`, køres ved opstart · 3 tests i `backend/tests/test_migrations.py` |
| Lokalt sundhedstjek (doctor) | ✅ `scripts/doctor.sh` + `backend/app/doctor.py` tjekker på ét kald, om setuppet er sundt: python og backend-afhængigheder, at databasefilen findes og er intakt (`PRAGMA integrity_check`), skema-version mod koden, at `backup.sh`/`restore.sh` er kørbare, og at nyeste backup er intakt; hvert problem får en præcis dansk rettelse, exit 0 = sundt og 1 = fejl · 11 tests i `backend/tests/test_doctor.py` (sund vej, manglende/korrupt database, skema for gammelt og for nyt, manglende script, ingen/korrupt backup, manglende afhængighed) |
| Helse-endpoint med databasetjek | ✅ `GET /api/health` kræver ingen login og er nu et readiness-tjek: `200` med `ok`, `time`, `schema_version`, `expected_schema_version` og `database: "ok"` — eller `503` med `ok: false` og en dansk besked, når filen er væk, ikke er en database, ikke kan åbnes, er tom, eller skemaet er ældre/nyere end koden · 7 tests i `backend/tests/test_health.py` (sund vej, hver fejlvej og grøn igen efter migrering) · `check-remote.sh` bruger statuskoden, så en halvstartet backend ikke meldes grøn |
| API-spec og OpenAPI holdes i takt af en kontrakttest | ✅ `backend/tests/test_api_spec.py` læser hver `### METODE /sti`-overskrift i `docs/api-spec.md` og sammenligner med `/openapi.json`: hver dokumenteret rute findes i skemaet, skemaet har ingen udokumenterede ruter, de dokumenterede statuskoder (fx `201`, `204`, `503`) er erklæret på ruten, dokumenterede query-parametre findes, og login-kravet matcher »undtagen …«-linjen i specen · 6 tests; `backend.yml` kører også, når `docs/api-spec.md` ændres, så en dokumentationsændring alene ikke kan glide uden om kontrakten · JSON-felterne blev dækket af rækken nedenfor |
| Kontrakttest på feltniveau: svar-modeller og spec-eksempler | ✅ `backend/app/schemas.py` giver hvert JSON-svar en Pydantic-model, og ruterne bruger `response_model`, så `/openapi.json` beskriver hvert felt; `/api/health` erklærer `HealthOut` for både `200` og `503`, og CSV-ruten erklærer `text/csv` i stedet for et tomt JSON-skema. `backend/tests/test_api_fields.py` sammenligner hvert `Svar:`-eksempel i `docs/api-spec.md` med skemaet felt for felt (også lister og indlejrede objekter), kræver at hver rute dokumenterer sin svar-krop, og at svaret indeholder præcis de kolonner, databasen returnerer — så et felt hverken kan opstå eller forsvinde lydløst · 4 tests (hele suiten var 152, da rækken blev skrevet — den aktuelle total står i introen) · bevidst drift i begge retninger (felt kun i skemaet, felt kun i eksemplet) gør testen rød |

### 3.3 SocialPilot Android-app
| Opgave | Status |
|---|---|
| Nyt Kotlin + Jetpack Compose-projekt fra bunden | ✅ |
| Login, projekter, opgaver, timer-bjælke mod FastAPI | 🟡 `ApiClient` kalder login, projekter, opgaver, timer start/stop og opsummering mod FastAPI, og `MainViewModel` holder login, valgt projekt og timer-bjælken i `UiState`; `android.yml` bygger appen ved hvert push, og `backend/tests/test_android_wiring.py` kræver, at `ApiClient` stadig er den `TimerSender`, køen afspilles mod · mangler kun: telefonen fysisk (APK installeret mod Termux-serveren) |
| GitHub Actions: auto-build af APK/AAB ved push til `main` | ✅ [første grønne build](https://github.com/humle93/projektstyring/actions) |
| Installation på telefon og test mod Termux-server | ⬜ kræver telefonen fysisk (APK installeret på telefonen med Termux-serveren) |
| Timer-notifikation (foreground service) så den ses uden app åben | 🟡 `TimerService` viser projekt, opgave og løbende tid som vedvarende notifikation (kanal `timer`, opdateres hvert sekund, åbner appen ved tryk); startes/stoppes fra `MainViewModel` efter serverens aktive timer, og Android 13+ beder om `POST_NOTIFICATIONS` · 8 tests i `android/app/src/test/…/TimerNotificationTest.kt` (indhold, formatering, clock-skew) og 7 wiring-tests i `backend/tests/test_android_wiring.py` (manifestets service og tilladelser, kanal og id, `startForeground` + `notify`, og at `MainViewModel` starter/stopper tjenesten efter den aktive timer — fjernes kaldet, bliver testen rød) · mangler kun: telefonen fysisk (notifikationen synlig uden app åben) |
| Offline-kø: start/stop gemmes lokalt og synkes senere | 🟡 `OfflineQueue` gemmer handlinger i `SharedPreferences` med tidsstempel, og `TimerSync` afspiller dem ved næste vellykkede opkald: start+stop sendes som ét `POST /api/timelogs` med de oprindelige tider, enlig start/stop som `/api/timers/*`, netværksfejl lader resten ligge, og 4xx droppes så køen ikke låser · 13 tests i `OfflineQueueTest.kt` og `TimerSyncTest.kt` plus wiring-testen i `backend/tests/test_android_wiring.py`, der kræver, at `IOException` stadig lægger handlingen i køen med tidspunktet, at `refresh()` afspiller den, og at logout rydder køen før tokenet — hver af dem er vist rød ved bevidst drift · mangler kun: telefonen fysisk (flytilstand) |
| Release-signering med rigtig keystore i GitHub Secrets | ⬜ kræver Hennings keystore (`.jks` med passwords) — uden den kan release-signeringsvejen hverken bygges eller testes, og en keystore hører ikke i repoet; release signeres indtil da med debug-nøglen (`android/app/build.gradle.kts` linje 20–23) |
| Arkivér gamle `humle93/socialpilot-android` | ⬜ kræver Hennings beslutning (arkivering af det gamle repo, som ikke kan fortrydes herfra) |

## Næste skridt

1. **Lokal maskine:** GitHub-historikken er oprettet herfra og afviger fra den lokale. Kør ét af følgende
   for at synkronisere (filerne er identiske):
   ```bash
   git remote add origin https://github.com/humle93/projektstyring.git
   git fetch origin && git reset --hard origin/main     # behold GitHub-historikken
   # eller: git push -u origin main --force            # behold din lokale historik
   ```
2. `rclone config reconnect gdrive:` og derefter `./scripts/sync.sh check` + første `push`.
3. Start backend i Termux (`backend/run.sh`) og installér APK'en fra Actions → Artifacts.
4. Slå branch-beskyttelse til på `main`, når den lokale historik er afklaret.
