# Kravspecifikation (Requirements): Projektstyring

**Defineret:** 2026-12-10
**Kerneværdi:** Én kilde til sandhed for arbejdstid pr. projekt og opgave på telefon og web, uden tab af data.

Ét krav pr. række i [`ROADMAP.md`](../ROADMAP.md) (38 i alt). `[x]` = ✅ på `main` målt 10/12 2026.
Ejer-markering: **[ejer]** = kræver en ressource eller beslutning kun Henning har.

## v1 Krav

### Drive-sync og backup (Phase 1 ↔ ROADMAP Fase 1)

- [x] **SYNC-01**: Drive-mappen `Projektstyring` findes.
- [ ] **SYNC-02** [ejer]: `./scripts/sync.sh check` går grønt mod `gdrive:Projektstyring` med Hennings OAuth.
- [x] **SYNC-03**: `scripts/sync.sh` med stier, logning, retry og lås.
- [ ] **SYNC-04**: `check`/`push`/`pull`/`DRY_RUN`/fejlsti er dækket af en automatiseret test på `main`.
- [x] **SYNC-05**: `pull` gemmer slettede/overskrevne lokale filer i `local-trash/`.
- [ ] **SYNC-06**: Automatisk kørsel installeres med ét testet script (cron / Termux `crond`).
- [ ] **SYNC-07**: Daglig SQLite-backup (backup-API) ind i synk-mappen + testet gendan-vej.

### GitHub og integration (Phase 2 ↔ ROADMAP Fase 2)

- [x] **GIT-01**: README med opsætningsguide.
- [x] **GIT-02**: Første commit `Init`.
- [x] **GIT-03**: Offentligt repo `humle93/projektstyring`.
- [x] **GIT-04**: Koden pushet til `main`.
- [ ] **GIT-05** [ejer]: Branch-beskyttelse på `main` kræver »Backend tests« og »Android auto-build«.
- [ ] **GIT-06**: Backend-suiten er grøn uanset kørselsdato (ingen faste datoer uden for `days`-vinduet).
- [ ] **GIT-07**: PR fra `feat/fase3-tidslog-rapporter-tailwind-migreringer` med grøn CI.
- [ ] **GIT-08** [ejer-ok]: Branchen merget til `main`, og `ROADMAP.md` målt igen.

### Web-dashboard (Phase 3 ↔ ROADMAP 3.1)

- [ ] **WEB-01**: Responsivt dashboard (telefon/tablet/desktop) med test.
- [ ] **WEB-02**: Én aktiv timer pr. bruger håndhævet af databasen; ur-korrektion.
- [ ] **WEB-03**: Login, førstegangsopsætning, sessioner og login-lås gennemtestet.
- [ ] **WEB-04**: Opgavetavle (todo/doing/done) og tidslog pr. opgave med tests.
- [ ] **WEB-05**: Manuel oprettelse/rettelse af tidslog.
- [ ] **WEB-06**: Timerapport pr. projekt pr. uge/måned + CSV.
- [ ] **WEB-07**: Tailwind bygget lokalt (ingen CDN).

### Backend og drift (Phase 4 ↔ ROADMAP 3.2)

- [x] **API-01**: FastAPI REST-API med `/docs`.
- [x] **API-02**: SQLite-skema for brugere, sessioner, projekter, opgaver, tidslogs.
- [x] **API-03**: Automatiske tests + CI.
- [x] **API-04**: Verificeret mod rigtig uvicorn-server.
- [ ] **API-05** [ejer]: Kørsel i Termux på telefonen.
- [ ] **API-06** [ejer]: Autostart ved boot (Termux:Boot) bevist ved genstart.
- [ ] **API-07** [ejer]: Adgang udefra via Tailscale bevist med `check-remote.sh`.
- [ ] **API-08**: Migrations-mekanisme for skemaændringer.

### SocialPilot Android (Phase 5 ↔ ROADMAP 3.3)

- [x] **APP-01**: Kotlin + Compose-projekt.
- [ ] **APP-02** [ejer]: Login, projekter, opgaver og timer-bjælke verificeret mod serveren fra telefonen.
- [x] **APP-03**: Auto-build af APK/AAB i Actions.
- [ ] **APP-04** [ejer]: APK installeret og testet mod Termux-serveren.
- [ ] **APP-05**: Timer-notifikation (foreground service) — kode + test, derefter set på telefonen.
- [ ] **APP-06**: Offline-kø for start/stop — kode + test, derefter bevist i flytilstand.
- [ ] **APP-07** [ejer]: Release-signering med keystore i GitHub Secrets.
- [ ] **APP-08** [ejer]: Beslutning om arkivering af `humle93/socialpilot-android`.

## Traceability

| Krav | Fase | Status (`main` 10/12) |
|---|---|---|
| SYNC-01, 03, 05 | Phase 1 | Complete |
| SYNC-04, 06, 07 | Phase 1 | Done on branch, pending merge |
| SYNC-02 | Phase 1 | Blocked (ejer) |
| GIT-01–04 | Phase 2 | Complete |
| GIT-05 | Phase 2 | Blocked (ejer) |
| GIT-06, 07 | Phase 2 | Pending (agent) |
| GIT-08 | Phase 2 | Pending (ejer-ok) |
| WEB-01–04, 06, 07 | Phase 3 | Done on branch, pending merge |
| WEB-05 | Phase 3 | On branch, tests red (GIT-06) |
| API-01–04 | Phase 4 | Complete |
| API-08 | Phase 4 | Done on branch, pending merge |
| API-05–07 | Phase 4 | Blocked (ejer: telefon/tailnet) |
| APP-01, 03 | Phase 5 | Complete |
| APP-05, 06 | Phase 5 | Code on branch; telefon mangler |
| APP-02, 04, 07, 08 | Phase 5 | Blocked (ejer) |

**Dækning:** 38 krav · 38 kortlagt til faser · 0 ikke-sporbare · 13 opfyldt på `main` (34,2 %).

---
*Krav defineret: 2026-12-10*
