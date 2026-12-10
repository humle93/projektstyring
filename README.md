# Projektstyring

Samlet projektstyrings-setup: tidsregistrering, projekter og opgaver — på web og Android, med backup til Google Drive.

| Del | Mappe | Stak |
|---|---|---|
| Drive-sync (Fase 1) | `scripts/sync.sh` | rclone → `gdrive:Projektstyring` |
| Backend (Fase 3.2) | `backend/` | FastAPI + SQLite, kører i Termux |
| Web-dashboard (Fase 3.1) | `frontend/` | Tailwind, live projekt-timere, login |
| Android-app (Fase 3.3) | `android/` | SocialPilot — Kotlin + Jetpack Compose |
| CI/CD | `.github/workflows/` | Auto-build af APK/AAB + backend-tests ved push til `main` |

Status og næste skridt: se [ROADMAP.md](ROADMAP.md) (målt 10/12 2026); GSD-faser, krav og tilstand i [`.planning/`](.planning/ROADMAP.md). Arkitektur og API: se [docs/architecture.md](docs/architecture.md) og [docs/api-spec.md](docs/api-spec.md).

## 1. Drive-synkronisering

```bash
./scripts/sync.sh check          # svarer til: rclone lsd gdrive:Projektstyring
DRY_RUN=1 ./scripts/sync.sh push # se hvad der ville blive kopieret
./scripts/sync.sh push           # lokal -> Drive (overskrevne filer gemmes i Projektstyring_backup/)
./scripts/sync.sh bisync --resync   # første tovejs-sync, derefter uden --resync
```

Stier sættes med `LOCAL_DIR` og `REMOTE`. `pull` spejler Drive, så lokale filer der ikke findes på Drive fjernes — de gemmes dog i `~/.local/state/projektstyring/local-trash/<tid>` og kan gendannes. Log: `~/.local/state/projektstyring/sync-<dato>.log`, seneste status i `last_status.json`. Scriptet venter og prøver igen med stigende pause ved afbrudt forbindelse og forhindrer dobbeltkørsel med en lås.

### Automatisk kørsel (cron / Termux `crond`)

```bash
./scripts/install-cron.sh            # hver time: sync push; kl. 03:15: backup + sync push
./scripts/install-cron.sh --dry-run  # vis hvad der ville blive installeret
./scripts/install-cron.sh --remove   # fjern kun projektstyring-linjerne
```

Scriptet er idempotent, rører ikke andre cron-linjer og markerer sine egne med `# projektstyring`.
I Termux kræver det `pkg install cronie` og en kørende `crond`; på Debian/Ubuntu `sudo apt install cron`.
Hver linje kalder ét job i `scripts/run-scheduled.sh`:

```
0 * * * * /sti/til/projektstyring/scripts/run-scheduled.sh sync
15 3 * * * /sti/til/projektstyring/scripts/run-scheduled.sh daily
```

`sync` sender ændringerne til Drive; `daily` tager først en SQLite-backup og sender den med i samme
push. Jobbet skriver til `~/.local/state/projektstyring/scheduled-<dato>.log` og efterlader sin seneste
kørsel i `last_scheduled.json` (`status`, `job`, `message`, `time`) — så kan man bagefter se, om et
klokkeslæt faktisk kørte, også når det kørte uden terminal. Backup- og sync-scripts kaldes med `bash`,
så de virker uanset filernes eksekverings-bit.

### Daglig SQLite-backup

Den levende database må ikke synkroniseres (WAL-filen er ikke konsistent under skrivning).
`scripts/backup.sh` tager i stedet en konsistent kopi med SQLites backup-API og lægger den i
`$LOCAL_DIR/backups/projektstyring-<dato>.db` (standard `~/Projektstyring/backups`), som næste
`push` sender til Drive. Der gemmes 14 dage (`PS_BACKUP_KEEP`), kopien skrives atomisk, og andre
filer i mappen røres ikke.

```bash
./scripts/backup.sh                       # PS_DB_PATH -> ~/Projektstyring/backups
./scripts/backup.sh --db STI --dest MAPPE --keep 7
```

### Gendan en backup

`scripts/restore.sh` sætter en backup tilbage som den levende database. Filen inspiceres først
(`integrity_check`, skema og antal brugere/projekter/tidslogs), den nuværende database gemmes som
`pre-restore-<tid>.db` ved siden af, og først derefter omdøbes den kontrollerede kopi atomisk på
plads — en afbrudt gendannelse koster derfor ikke data. Gamle `-wal`/`-shm`-filer fjernes, så de ikke
lægges oven på den gendannede database. Stop backend først.

```bash
./scripts/restore.sh --backup ~/Projektstyring/backups/projektstyring-2026-12-05.db --dry-run
./scripts/restore.sh --backup ~/Projektstyring/backups/projektstyring-2026-12-05.db
```

`--dry-run` viser indholdet uden at skrive noget. En backup med nyere skema end koden afvises, med
mindre man giver `--force`; `--no-pre-restore` springer sikkerhedskopien over.

## 2. Backend + dashboard

```bash
cd backend
pip install -r requirements.txt
./run.sh                 # http://localhost:8000 — dashboardet serveres på samme port
```

**Termux (Android):**
```bash
pkg install python python-pydantic git
pip install fastapi uvicorn
git clone https://github.com/humle93/projektstyring && cd projektstyring/backend && ./run.sh
```
`python-pydantic` fra Termux-repoet undgår at bygge pydantic-core (Rust) på telefonen. Hold den kørende med `termux-wake-lock`.

### Lokalt sundhedstjek

```bash
./scripts/doctor.sh     # 0 = sundt setup, 1 = noget skal rettes
```

Ét kort svar på, om setuppet på maskinen eller telefonen er sundt: python og backend-afhængigheder,
databasefilens placering og `PRAGMA integrity_check`, skema-version mod koden, at `backup.sh` og
`restore.sh` findes og er kørbare, og at der ligger backups tilbage (den nyeste bliver også
integritetskontrolleret). Hvert problem skrives med den kommando, der retter det — fx
`pip install -r backend/requirements.txt`, `./backend/run.sh` eller
`./scripts/restore.sh --backup <fil>`. `PS_DB_PATH` og `PS_BACKUP_DIR` bestemmer, hvad der tjekkes.

### Readiness uden login

`GET /api/health` svarer kun `200`, når databasen kan læses og skemaet matcher koden; ellers `503`
med `ok: false` og en dansk forklaring i `database` (filen er væk, er ikke en database, kan ikke
åbnes, er tom, eller skemaet er ældre eller nyere end koden). Det er samme svar, `check-remote.sh`
og boot-scriptet bruger, så en halvstartet eller gendannet backend bliver ikke meldt grøn — heller
ikke bag Tailscale.

### Autostart ved boot (Termux:Boot)

Efter en genstart af telefonen kan backend, cron og wake-lock starte af sig selv:

```bash
./scripts/install-boot.sh            # læg ~/.termux/boot/projektstyring.sh
./scripts/install-boot.sh --dry-run  # vis scriptet, der ville blive lagt
./scripts/install-boot.sh --remove   # fjern kun vores fil
```

Scriptet starter `termux-wake-lock`, `crond` (så cron-linjerne fra `install-cron.sh` faktisk kører)
og `backend/run.sh` — sidstnævnte kun, hvis `~/.local/state/projektstyring/server.pid` stadig lever,
så to boots ikke giver to servere. Hvad der skete ved boot står i
`~/.local/state/projektstyring/boot.log` og serverens output i `server.log`.

Efter starten — og når serveren allerede kører — venter scriptet på et grønt `GET /api/health`
på `127.0.0.1:$PORT`, før det skriver `server: klar` i `boot.log`: `200` betyder, at databasen
kan læses og skemaet matcher koden. Kommer der ikke `200` inden for `PS_BOOT_HEALTH_TIMEOUT`
sekunder (standard 30), logges den faktiske statuskode, og boot-scriptet afslutter med exit 1,
så et halvstartet eller gendannet backend ikke bliver meldt som kørende. `PORT` bestemmer, hvilken
port der tjekkes (standard 8000).

Det kræver **Termux:Boot** fra F-Droid, åbnet én gang — Android kører kun filer i `~/.termux/boot`,
hvis appen er installeret og har fået lov.

### Adgang udefra med Tailscale

Tailscale giver telefonen og de andre enheder en privat adresse i samme tailnet, så backend kan nås
uden at åbne porte i routeren.

På telefonen:

```bash
pkg install tailscale curl      # tailscaled + curl til kontrollen
tailscaled &                    # eller start Tailscale-appen og log ind
tailscale up                    # log ind; MagicDNS skal være slået til i admin-konsollen
./scripts/install-boot.sh       # starter backend (og crond) ved boot
./scripts/check-remote.sh       # 0 = alt grønt
```

Kontrollen går gennem de fem led, en fjernadgang kræver, og stopper ved det første, der mangler:

| Exit | Betydning |
|---|---|
| 0 | Alt grønt — backend svarer på tailnet-adressen |
| 2 | Ukendt argument |
| 10 | `tailscale` findes ikke i PATH |
| 11 | `tailscale status` svarer ikke, eller `BackendState` er ikke `Running` |
| 12 | Enheden har ingen tailnet-IPv4 (ikke logget ind) |
| 13 | MagicDNS-navnet slår ikke op til tailnet-IP'en |
| 14 | Backendens port svarer ikke på tailnet-IP'en (lytter den på `0.0.0.0`?) |

Porten tjekkes på **tailnet-IP'en** (`http://<tailnet-ip>:8000/api/health`), ikke localhost, så et
grønt svar betyder, at en anden enhed i tailnettet kan nå dashboardet. Findes `curl` ikke, falder
kontrollen tilbage til et rent TCP-tjek via `python3` (kun forbindelsen, ikke HTTP-svaret); mangler
begge, eller svarer forbindelsen ikke, er exit 14. `--json` giver maskinlæsbar status (fx til en
cron-linje), og `PORT`/`TIMEOUT` ændrer port og tålmodighed pr. kald.

Første besøg opretter administrator-kontoen; derefter er registrering lukket (`PS_ALLOW_REGISTER=1` åbner den igen).

Login låses i `PS_LOGIN_WINDOW_MINUTES` minutter efter `PS_LOGIN_MAX_ATTEMPTS` fejlede forsøg på samme
brugernavn: `POST /api/auth/login` svarer `429` med `Retry-After` og en dansk besked, og tælleren ryddes
ved et vellykket login. Tælleren gælder også ukendte brugernavne, så svaret ikke afslører, om kontoen
findes. Udløbne sessioner ryddes ved opstart, ved hvert nyt login og når et udløbet token bruges.

| Miljøvariabel | Standard | |
|---|---|---|
| `PS_DB_PATH` | `backend/projektstyring.db` | SQLite-fil — læg den UDEN for den synkroniserede mappe; synk kun backup-kopier |
| `PS_SESSION_DAYS` | `30` | Login-varighed |
| `PS_LOGIN_MAX_ATTEMPTS` | `5` | Fejlede forsøg pr. brugernavn før login låses |
| `PS_LOGIN_WINDOW_MINUTES` | `15` | Vinduet tælleren gælder i, og varigheden af låsen |
| `PS_CORS_ORIGINS` | tom | Kommasepareret, hvis frontend hostes andetsteds |
| `PS_DB_PATH` (migreringer) | — | Skemaet opgraderes automatisk ved opstart; `schema_migrations` viser versionen |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | |

Dashboardet bruger et **lokalt bygget** Tailwind (`frontend/tailwind.css`), så det virker uden
internet. Layoutet er responsivt: ét kolonneskema på telefon, sidepanel fra 768 px (`md`) og tre
opgavekolonner fra 1024 px (`lg`); rapporttabellen scrolles vandret og tidslogrækker ombryder på
smalle skærme. Den byggede fil ligger i repoet; skal du bruge nye klasser i `index.html`, så kør:

```bash
cd frontend && npm install && npm run build:css
```

`docs/api-spec.md` er også en kontrakt: `backend/tests/test_api_spec.py` læser hver
`METODE /sti`-overskrift og sammenligner med `/openapi.json` — begge veje — samt de dokumenterede
statuskoder, query-parametre og login-krav. Svarene er Pydantic-modeller i
`backend/app/schemas.py`, så `/openapi.json` også beskriver felterne: `backend/tests/test_api_fields.py`
sammenligner hvert `Svar:`-eksempel med skemaet felt for felt og kræver, at ingen rute dropper en
kolonne, som databasen returnerer.

API-dokumentation: `http://<server>:8000/docs`. Tests: `cd backend && python -m pytest`.

## 3. SocialPilot Android-app

Byg lokalt med Android Studio (åbn `android/`), eller hent APK fra GitHub Actions → seneste kørsel → Artifacts. Ved første start angives server-URL, fx `http://192.168.1.10:8000`.

Den kørende timer vises som en vedvarende notifikation (`TimerService`, foreground service), så den kan
ses uden at appen er åben — Android 13+ spørger om notifikations-tilladelse ved første start. Uden
forbindelse til serveren gemmes start/stop lokalt i en offline-kø og sendes automatisk, næste gang appen
kan nå serveren; blev både start og stop køet, registreres de som ét tidsinterval med de tidspunkter, du
faktisk arbejdede. Køen ryddes ved log ud, så den ikke sendes til en anden konto.

Unit-testene for notifikationsindhold og offline-kø kører uden telefon:
`cd android && gradle testDebugUnitTest` (CI gør det samme).

Release-builds signeres med debug-nøglen, indtil en keystore lægges i GitHub Secrets.
