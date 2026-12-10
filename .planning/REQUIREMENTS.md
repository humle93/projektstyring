# Kravspecifikation (Requirements): Projektstyring

**Defineret:** 2026-12-10
**Kerneværdi:** Én kilde til sandhed for arbejdstid pr. projekt og opgave på telefon og web, uden tab af data.

Ét krav pr. række i [`ROADMAP.md`](../ROADMAP.md) (38 i alt). `[x]` = ✅ på `main` målt 10/12 2026 efter merge af PR #1 (`cfeff58`).
Ejer-markering: **[ejer]** = kræver en ressource eller beslutning kun Henning har.

## v1 Krav

### Drive-sync og backup (Phase 1 ↔ ROADMAP Fase 1)

- [x] **SYNC-01**: Drive-mappen `Projektstyring` findes.
- [ ] **SYNC-02** [ejer]: `./scripts/sync.sh check` går grønt mod `gdrive:Projektstyring` med Hennings OAuth.
- [x] **SYNC-03**: `scripts/sync.sh` med stier, logning, retry og lås.
- [x] **SYNC-04**: `check`/`push`/`pull`/`DRY_RUN`/fejlsti er dækket af en automatiseret test på `main`.
- [x] **SYNC-05**: `pull` gemmer slettede/overskrevne lokale filer i `local-trash/`.
- [x] **SYNC-06**: Automatisk kørsel installeres med ét testet script (cron / Termux `crond`).
- [x] **SYNC-07**: Daglig SQLite-backup (backup-API) ind i synk-mappen + testet gendan-vej.

### GitHub og integration (Phase 2 ↔ ROADMAP Fase 2)

- [x] **GIT-01**: README med opsætningsguide.
- [x] **GIT-02**: Første commit `Init`.
- [x] **GIT-03**: Offentligt repo `humle93/projektstyring`.
- [x] **GIT-04**: Koden pushet til `main`.
- [ ] **GIT-05** [ejer]: Branch-beskyttelse på `main` kræver »Backend tests« og »Android auto-build«.
- [x] **GIT-06**: Backend-suiten er grøn uanset kørselsdato (ingen faste datoer uden for `days`-vinduet).
- [x] **GIT-07**: PR fra `feat/fase3-tidslog-rapporter-tailwind-migreringer` med grøn CI.
- [x] **GIT-08** [ejer-ok]: Branchen merget til `main`, og `ROADMAP.md` målt igen.

### Web-dashboard (Phase 3 ↔ ROADMAP 3.1)

- [x] **WEB-01**: Responsivt dashboard (telefon/tablet/desktop) med test.
- [x] **WEB-02**: Én aktiv timer pr. bruger håndhævet af databasen; ur-korrektion.
- [x] **WEB-03**: Login, førstegangsopsætning, sessioner og login-lås gennemtestet.
- [x] **WEB-04**: Opgavetavle (todo/doing/done) og tidslog pr. opgave med tests.
- [x] **WEB-05**: Manuel oprettelse/rettelse af tidslog.
- [x] **WEB-06**: Timerapport pr. projekt pr. uge/måned + CSV.
- [x] **WEB-07**: Tailwind bygget lokalt (ingen CDN).

### Backend og drift (Phase 4 ↔ ROADMAP 3.2)

- [x] **API-01**: FastAPI REST-API med `/docs`.
- [x] **API-02**: SQLite-skema for brugere, sessioner, projekter, opgaver, tidslogs.
- [x] **API-03**: Automatiske tests + CI.
- [x] **API-04**: Verificeret mod rigtig uvicorn-server.
- [ ] **API-05** [ejer]: Kørsel i Termux på telefonen.
- [ ] **API-06** [ejer]: Autostart ved boot (Termux:Boot) bevist ved genstart.
- [ ] **API-07** [ejer]: Adgang udefra via Tailscale bevist med `check-remote.sh`.
- [x] **API-08**: Migrations-mekanisme for skemaændringer.

### SocialPilot Android (Phase 5 ↔ ROADMAP 3.3)

- [x] **APP-01**: Kotlin + Compose-projekt.
- [ ] **APP-02** [ejer]: Login, projekter, opgaver og timer-bjælke verificeret mod serveren fra telefonen.
- [x] **APP-03**: Auto-build af APK/AAB i Actions.
- [ ] **APP-04** [ejer]: APK installeret og testet mod Termux-serveren.
- [ ] **APP-05**: Timer-notifikation (foreground service) — kode + test, derefter set på telefonen.
- [ ] **APP-06**: Offline-kø for start/stop — kode + test, derefter bevist i flytilstand.
- [ ] **APP-07** [ejer]: Release-signering med keystore i GitHub Secrets.
- [x] **APP-08** [ejer]: Beslutning om arkivering af `humle93/socialpilot-android` — arkiveret på GitHub 10/12 (`archived=true`).

## Traceability

| Krav | Fase | Status (`main` 10/12, efter PR #1) |
|---|---|---|
| SYNC-01, 03–07 | Phase 1 | Complete (04, 06, 07 via PR #1) |
| SYNC-02 | Phase 1 | Blocked (ejer) |
| GIT-01–04 | Phase 2 | Complete |
| GIT-05 | Phase 2 | Blocked (ejer) |
| GIT-06–08 | Phase 2 | Complete (`7250cb2`, PR #1, merge `cfeff58`) |
| WEB-01–07 | Phase 3 | Complete (PR #1) |
| API-01–04 | Phase 4 | Complete |
| API-08 | Phase 4 | Complete (PR #1) |
| API-05–07 | Phase 4 | Blocked (ejer: telefon/tailnet) |
| APP-01, 03, 08 | Phase 5 | Complete (`APP-08` arkiveret på GitHub 10/12, `archived=true`) |
| APP-05, 06 | Phase 5 | Kode + tests på `main`; telefon mangler (ejer) |
| APP-02, 04, 07 | Phase 5 | Blocked (ejer) |

**Dækning:** 38 krav · 38 kortlagt til faser · 0 ikke-sporbare · 28 opfyldt på `main` = 28/38 = 73,7 % (før merge: 13/38 = 34,2 %; efter PR #1 før arkivering: 27/38 = 71,1 %). Regnestykke: SYNC 6 + GIT 7 + WEB 7 + API 5 + APP 3 = 28 (resterende: 10 ejer-rækker).

---
*Krav defineret: 2026-12-10*
