# Arkitektur — Projektstyring

Dokumentet beskriver den samlede arkitektur for Fase 1–3: infrastruktur, backend, web-dashboard,
Android-app og CI/CD. API-detaljer findes i [api-spec.md](api-spec.md).

## 1. Komponentoversigt

```mermaid
flowchart LR
    subgraph Klienter
        B[Browser<br/>Tailwind-dashboard]
        A[SocialPilot<br/>Kotlin + Jetpack Compose]
    end

    subgraph Termux / server
        API[FastAPI<br/>uvicorn :8000]
        DB[(SQLite<br/>WAL)]
    end

    subgraph Cloud
        G[Google Drive<br/>Projektstyring/]
        GH[GitHub<br/>humle93/projektstyring]
        CI[GitHub Actions<br/>backend-tests + APK/AAB]
    end

    B -- "REST /api, Bearer-token" --> API
    A -- "REST /api, Bearer-token" --> API
    API <--> DB
    API -- "serverer frontend/index.html" --> B
    API <-. "rclone push/pull/bisync" .-> G
    GH -- "push til main" --> CI
    CI -- "artifacts: APK/AAB" --> A
```

| Komponent | Ansvar | Teknologi |
|---|---|---|
| `frontend/index.html` | Dashboard, login, opgavetavle, live timere, tidslog og rapporter | Tailwind (lokalt bygget i `frontend/tailwind.css`), vanilla JS |
| `backend/app/main.py` | REST-API, forretningslogik, statistik | FastAPI, Pydantic |
| `backend/app/schemas.py` | Pydantic-modeller for hvert JSON-svar — feltnavnene i `/openapi.json` | Pydantic |
| `backend/app/auth.py` | Passwords (PBKDF2) og sessioner | stdlib `hashlib`, `secrets` |
| `backend/app/db.py` | Skema, migreringer og forbindelser | `sqlite3`, WAL |
| `android/` | Mobil klient mod samme API | Kotlin, Compose, `HttpURLConnection` |
| `android/…/TimerService.kt` | Vedvarende timer-notifikation, så timeren ses uden appen åben | `NotificationCompat`, `NotificationChannel`, foreground service (`specialUse`) |
| `android/…/OfflineQueue.kt`, `TimerSync.kt` | Gemmer start/stop uden forbindelse og afspiller dem mod API'et | `SharedPreferences`, FIFO-tekstformat |
| `scripts/sync.sh` | Backup/synkronisering til Drive | rclone |
| `.github/workflows/` | Tests og app-builds | GitHub Actions |

## 2. Datamodel

```mermaid
erDiagram
    users ||--o{ sessions : "har"
    users ||--o{ projects : "ejer"
    projects ||--o{ tasks : "indeholder"
    projects ||--o{ time_logs : "registrerer tid på"
    tasks ||--o{ time_logs : "kan knyttes til"
    users ||--o{ time_logs : "logger"

    users {
        int id PK
        text username UK
        text password_hash
        text created_at
    }
    sessions {
        text token PK
        int user_id FK
        text expires_at
    }
    login_attempts {
        text username PK
        int failures
        text first_at
        text last_at
    }
    projects {
        int id PK
        int owner_id FK
        text name
        text color
        int archived
    }
    tasks {
        int id PK
        int project_id FK
        text title
        text status "todo | doing | done"
        text due_date
    }
    time_logs {
        int id PK
        int user_id FK
        int project_id FK
        int task_id FK
        text started_at
        text stopped_at
        text note
    }
```

Alt ejerskab er scoped til `user_id`: hver forespørgsel på projekter, opgaver og tidslogs filtrerer
på den indloggede bruger, så to konti ikke kan se hinandens data.

### Skema og migreringer

`SCHEMA` opretter de tabeller, der altid findes, og `MIGRATIONS` indeholder nummererede ændringer,
der køres **én gang** pr. database. Hver kørsel registreres i `schema_migrations` (version, navn,
tidspunkt), så en gammel database opgraderes uden at miste rækker, og gentagne opstarter ikke gør
noget. `GET /api/health` viser `schema_version`. En ny ændring tilføjes som en ny funktion med
`@migration(<næste nummer>, "kort navn")` — den må ikke ændre tidligere migreringer.

## 3. Autentificering og sessioner

1. Første besøg: `GET /api/auth/setup` returnerer `needs_setup: true`, og dashboardet viser "Opret konto".
2. `POST /api/auth/register` opretter brugeren og returnerer et sessionstoken. Derefter er registrering
   lukket, medmindre `PS_ALLOW_REGISTER=1`.
3. Adgangskoder hashes med PBKDF2-HMAC-SHA256 (260.000 iterationer, 16-byte salt) — ingen native
   bcrypt-afhængighed, hvilket er vigtigt i Termux.
4. Sessioner ligger i `sessions` med udløb (`PS_SESSION_DAYS`, standard 30 dage). Klienten sender
   `Authorization: Bearer <token>`; udløbne eller ukendte tokens giver `401`.
5. Log ud sletter sessionen server-side (`POST /api/auth/logout`).
6. Login låses i `PS_LOGIN_WINDOW_MINUTES` (standard 15) efter `PS_LOGIN_MAX_ATTEMPTS` (standard 5)
   fejlede forsøg på samme brugernavn: `429` med `Retry-After` og en dansk besked. Tælleren ligger i
   `login_attempts` (migrering 3), gælder også ukendte brugernavne — så et 429 ikke afslører, om kontoen
   findes — og ryddes ved et vellykket login.
7. Udløbne sessioner ryddes ved opstart, ved hvert nyt login og når et udløbet token bruges, så
   `sessions` ikke vokser med gamle rækker.

## 4. Timer-flow

- Der kan kun være én aktiv timer pr. bruger. Start af en ny timer stopper automatisk den forrige.
- Invarianten håndhæves også i databasen: migrering 2 opretter triggeren `stop_previous_timer`
  (lukker den forrige åbne række ved INSERT) og det unikke delvise indeks
  `uniq_active_timer_per_user`, så to samtidige kald ikke kan efterlade to åbne timere.
- `started_at` sættes af serveren; klienten korrigerer for ur-forskel via `server_time` i svaret, så
  nedtællingen er ens på web og telefon.
- Start på en opgave i `todo` flytter den til `doing`.
- Stop sætter `stopped_at`; varighed beregnes som forskel mellem de to tidsstempler, så en genstartet
  klient ikke mister tid.
- En glemt timer rettes bagefter med `POST /api/timelogs` (ny, afsluttet række) eller
  `PATCH /api/timelogs/{id}` (ret start/slut/note). Begge normaliserer til UTC og afviser et
  omvendt interval.

## 5. Synkronisering og backup (Fase 1)

```mermaid
flowchart TD
    L[Lokal projektmappe] -->|"sync.sh push"| R[gdrive:Projektstyring]
    R -->|"sync.sh pull (spejling)"| L
    L <-->|"sync.sh bisync"| R
    R --> RB[Projektstyring_backup/]
    L --> LT[local-trash/ ved pull]
```

- `check` svarer til `rclone lsd gdrive:Projektstyring` og fejler tydeligt ved manglende auth/netværk.
- `push`/`pull` er envejs spejling; overskrevne filer havner i backup-mapper, så de kan gendannes.
- `bisync` kræver `--resync` første gang og bruges til reel tovejs-synkronisering.
- Lås (`flock`) forhindrer samtidige kørsler; gentagelser sker med eksponentiel pause.
- `.git`, `node_modules`, `__pycache__` og `*.tmp` udelades.
- Cron-linjerne kalder ét job: `scripts/run-scheduled.sh sync|daily`. `daily` tager backup først og
  stopper uden at synkronisere, hvis backup fejler; begge skriver `scheduled-<dato>.log` og
  `last_scheduled.json` (status, job, besked, tid), så en kørsel uden terminal kan verificeres.
  Ukendt job → exit 2, fejlet job → exit 1.
- **SQLite-filen synkroniseres ikke levende.** WAL-filen er ikke konsistent under skrivning.
  `scripts/backup.sh` (`backend/app/backup.py`) tager en kopi med SQLites backup-API — samme
  mekanisme som `sqlite3 db ".backup ..."` — skriver den atomisk til `backups/` i `LOCAL_DIR` og
  beholder de nyeste 14 (`PS_BACKUP_KEEP`). Kun filer, scriptet selv har lavet, slettes.
- `scripts/restore.sh` (`backend/app/restore.py`) er modstykket: backup-filen inspiceres
  (`integrity_check`, skema og tabeltællinger), den nuværende database gemmes som
  `pre-restore-<tid>.db`, gamle `-wal`/`-shm`-filer fjernes, og en kontrolleret temp-kopi
  omdøbes atomisk på plads. `--dry-run` skriver intet, og en backup med nyere skema end
  koden afvises uden `--force`.

## 6. Drift i Termux

- `backend/run.sh` starter uvicorn på `0.0.0.0:8000`.
- `pkg install python python-pydantic` undgår at kompilere pydantic-core på telefonen.
- `termux-wake-lock` holder processen kørende, når skærmen slukkes.
- `scripts/install-boot.sh` lægger `~/.termux/boot/projektstyring.sh`, som Termux:Boot kører ved
  telefonens boot: wake-lock, `crond` og backend. Backend startes kun, hvis `server.pid` fra en
  tidligere kørsel ikke længere lever; starten sker uden en subshell, så pid-filen peger på selve
  serveren. Derefter (og når serveren allerede kører) venter scriptet på, at `/api/health` på
  `127.0.0.1:$PORT` svarer `200` — readiness, hvor databasen og skemaet er tjekket — og logger først
  da `server: klar`. Uden `200` inden `PS_BOOT_HEALTH_TIMEOUT` sekunder (standard 30) logges
  statuskoden, og scriptet afslutter med exit 1, så et halvstartet backend ikke meldes kørende.
  Forløbet logges i `boot.log`/`server.log` under `~/.local/state/projektstyring`.
- `scripts/check-remote.sh` verificerer fjernadgangen i fem trin — `tailscale` i PATH, daemonens
  `BackendState`, tailnet-IPv4, at MagicDNS-navnet slår op til netop den IP, og at `/api/health` svarer
  på tailnet-adressen (ikke localhost). Hvert led har sin egen exit-kode (10–14), `--json` giver
  maskinlæsbar status, og alle kald har timeout, så en hængende daemon ikke blokerer.
- `GET /api/health` er readiness uden login: `200` kun når databasen kan læses og skemaet matcher
  `MIGRATIONS`; ellers `503` med `ok: false` og en dansk `database`-tekst. `db.health_status()` skelner
  mellem filen væk/tom, korrupt/ikke åbnbar og skema før eller efter koden, så et halvstartet eller
  gendannet system ikke meldes grønt af `check-remote.sh`.
- `scripts/doctor.sh` (`backend/app/doctor.py`) samler den lokale kontrol i ét kald:
  python og backend-afhængigheder, databasefilens `integrity_check`, skema-version mod
  `MIGRATIONS`, at `backup.sh`/`restore.sh` er kørbare, og at der findes en intakt backup.
  Exit 0 = sundt, 1 = mindst ét punkt med en præcis dansk rettelse.
- Adgang fra andre enheder sker på telefonens LAN-IP (`http://192.168.x.x:8000`); appen spørger
  efter server-URL ved første start.
- Skal tjenesten nås udefra, anbefales Tailscale frem for at åbne porte i routeren.

## 7. CI/CD

| Workflow | Trigger | Handling |
|---|---|---|
| `backend.yml` | push/PR med ændringer i `backend/**`, `frontend/**` eller `docs/api-spec.md` | `pip install -r requirements.txt` + `pytest` |
| `android.yml` | push/PR med ændringer i `android/**` | `testDebugUnitTest assembleDebug assembleRelease bundleRelease`, upload af APK/AAB |

Release-builds signeres med debug-nøglen, indtil en rigtig keystore lægges i GitHub Secrets.
`versionCode`/`versionName` udledes af `GITHUB_RUN_NUMBER`.

### API-kontrakt
`backend/tests/test_api_spec.py` holder `docs/api-spec.md` og `/openapi.json` i takt: hver
`### METODE /sti`-overskrift skal findes i skemaet og omvendt, de dokumenterede statuskoder skal
være erklæret på ruten (`/api/health` erklærer fx `503`, som den faktisk svarer), dokumenterede
query-parametre skal findes, og login-kravet skal matche »undtagen …«-linjen i specen. Ruterne
svarer med modellerne i `backend/app/schemas.py` (`response_model`), så FastAPI validerer hvert svar
og skriver felterne i skemaet; `backend/tests/test_api_fields.py` sammenligner hvert
`Svar:`-eksempel med skemaet felt for felt (også lister og indlejrede objekter), kræver at hver rute
dokumenterer sin svar-krop, og at svaret indeholder præcis de kolonner, databasen returnerer — så et
felt ikke kan forsvinde lydløst i en model. CSV-ruten erklærer `text/csv` i stedet for et tomt
JSON-skema.

## 8. Sikkerhedsnoter

- Ingen hemmeligheder i repoet; database, logs og keystores er gitignored.
- Al trafik i LAN'et er HTTP (`usesCleartextTraffic` i Android-manifestet). Brug Tailscale/VPN eller
  HTTPS-terminering, hvis trafikken skal over internettet.
- Sessionstokens opbevares i `localStorage` (web) og `SharedPreferences` (Android) — acceptabelt til
  et privat LAN-setup, men bør flyttes til sikker storage ved offentlig eksponering.
