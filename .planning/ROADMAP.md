# Roadmap: Projektstyring (`humle93/projektstyring`)

## Overblik

GSD-faserne her er et lag oven på [`ROADMAP.md`](../ROADMAP.md), som er **detaljekilden**: hver opgave,
dens status på `main` og på feature-branchen, og beviset. Denne fil gentager ikke rækkerne — den samler dem i
faser med mål, afhængigheder og succeskriterier. Procenterne tæller ✅-rækker i `ROADMAP.md` (status-kolonnen
for `main`) og kan genberegnes derfra.

Pr. 10/12 2026 (efter merge og arkivering): de 52 commits fra `feat/fase3-tidslog-rapporter-tailwind-migreringer` er merget
til `main` via [PR #1](https://github.com/humle93/projektstyring/pull/1), merge commit `cfeff58`, efter at
dato-tidsbomben i `test_timelogs.py` blev rettet (`7250cb2`), og `humle93/socialpilot-android` er arkiveret på GitHub (`archived=true`). `main` gik fra 13 til 28 af 38 ✅-rækker (`73,7 %`). Alle
10 resterende rækker er ejer-blokerede.

## Phases

**Fasenummerering:** Phase 1–2 ↔ ROADMAP Fase 1–2; Phase 3–5 ↔ ROADMAP 3.1–3.3. Decimalfaser (fx 2.1) til
akutte indskud.

- [ ] **Phase 1: Drive-sync og backup** — 6 af 7 (mangler SYNC-02, ejer)
- [ ] **Phase 2: GitHub og integration af feature-branch** — 7 af 8 (mangler GIT-05, ejer)
- [x] **Phase 3: Web-dashboard** — 7 af 7 (færdig 10/12, PR #1)
- [ ] **Phase 4: Backend og drift i Termux** [ejer] — 5 af 8
- [ ] **Phase 5: SocialPilot Android** [ejer] — 3 af 8

## Phase Details

### Phase 1: Drive-sync og backup
**Goal**: Data synkes timevis til `gdrive:Projektstyring`, og en daglig, konsistent SQLite-backup (aldrig den levende fil) kan gendannes.
**Depends on**: Phase 2 (for SYNC-04/06/07, som ligger på branchen); SYNC-02 kun af ejeren.
**Requirements**: SYNC-01 … SYNC-07
**Ejer vs. agent**: Agent — merge af test/cron/backup (via Phase 2). Ejer — `rclone config reconnect gdrive:` + `./scripts/sync.sh check`.
**Success Criteria** (hvad der skal være SANDT):
  1. `./scripts/sync.sh check` returnerer 0 mod `gdrive:Projektstyring`, og `last_status.json` viser `ok`.
  2. `backend/tests/test_sync.py`, `test_cron.py`, `test_scheduled.py`, `test_backup.py`, `test_restore.py` er grønne på `main`.
  3. `scripts/install-cron.sh` er kørt på telefonen, og `last_scheduled.json` viser en grøn kørsel inden for 24 t.
**Plans**: 1 plan

Plans:
- [ ] [`01-drive-sync-og-backup/01-01-PLAN.md`](phases/01-drive-sync-og-backup/01-01-PLAN.md): Forny Hennings `rclone`-OAuth mod `gdrive:Projektstyring`, kør live `sync.sh check` + backup-push + `install-cron.sh` og luk `SYNC-02` (`autonomous: false`; [`01-VERIFICATION.md`](phases/01-drive-sync-og-backup/01-VERIFICATION.md) `6/7` `human_needed`)

### Phase 2: GitHub og integration af feature-branch
**Goal**: Alt færdigt arbejde står på `main` bag en grøn, beskyttet CI.
**Depends on**: Ingen.
**Requirements**: GIT-01 … GIT-08
**Ejer vs. agent**: Agent — GIT-06 (ret dato-tidsbomben i `test_timelogs.py`) og GIT-07 (PR + grøn CI). Ejer — ok til merge (GIT-08) og branch-beskyttelse (GIT-05).
**Success Criteria**:
  1. `cd backend && python -m pytest -q` er grøn på `main` — ✅ 174 passed på `cfeff58` (10/12).
  2. »Backend tests« og »Android auto-build« er grønne på merge-committen i `main` — ✅ begge grønne på `cfeff58` (10/12).
  3. `gh api repos/humle93/projektstyring/branches/main/protection` svarer 200 med begge tjek som påkrævede — ⬜ ejer (GIT-05).
  4. `ROADMAP.md` er målt igen efter merge, og fremgangstabellen stemmer med status-kolonnen — ✅ 10/12.
**Plans**: 1 plan

Plans:
- [ ] [`02-github-og-integration/02-01-PLAN.md`](phases/02-github-og-integration/02-01-PLAN.md): Aktivér GitHub branch-beskyttelse på `main` (»Backend tests« + »Android auto-build«) og luk `GIT-05` (`autonomous: false`; [`02-VERIFICATION.md`](phases/02-github-og-integration/02-VERIFICATION.md) `7/8` `human_needed`)

### Phase 3: Web-dashboard
**Goal**: Et responsivt, offline-venligt dashboard med timere, opgavetavle, manuel tidslog og rapporter.
**Depends on**: Phase 2 (alt er bygget på branchen).
**Requirements**: WEB-01 … WEB-07
**Ejer vs. agent**: Agent.
**Success Criteria**:
  1. `test_frontend.py`, `test_active_timer.py`, `test_auth.py`, `test_tasks.py`, `test_timelogs.py`, `test_reports.py` er grønne på `main`.
  2. `frontend/index.html` refererer ikke `cdn.tailwindcss.com`.
  3. `GET /api/reports/hours.csv` returnerer `text/csv` med timer pr. projekt.
**Plans**: 1 plan

Plans:
- [x] [`03-web-dashboard/03-01-PLAN.md`](phases/03-web-dashboard/03-01-PLAN.md): Levering og merge af komplet web-dashboard (`WEB-01..07`) via PR #1 `cfeff58` + `174 passed` i `pytest` ([`03-01-SUMMARY.md`](phases/03-web-dashboard/03-01-SUMMARY.md), [`03-VERIFICATION.md`](phases/03-web-dashboard/03-VERIFICATION.md) `passed`)

### Phase 4: Backend og drift i Termux [ejer]
**Goal**: Backend kører stabilt på telefonen, starter ved boot og kan nås via Tailscale uden åbne porte.
**Depends on**: Phase 2 (migreringer, boot- og remote-scripts ligger på branchen).
**Requirements**: API-01 … API-08
**Ejer vs. agent**: Agent — merge (Phase 2). Ejer — telefon med Termux/Termux:Boot og tailnet.
**Success Criteria**:
  1. `test_migrations.py`, `test_run_sh.py`, `test_boot.py`, `test_remote.py` er grønne på `main`.
  2. Efter genstart af telefonen viser `boot.log` »server: klar (/api/health svarede 200)«.
  3. `scripts/check-remote.sh` returnerer 0 fra en anden enhed på tailnettet.
**Plans**: 1 plan

Plans:
- [ ] [`04-backend-og-drift-i-termux/04-01-PLAN.md`](phases/04-backend-og-drift-i-termux/04-01-PLAN.md): Fysisk telefonverifikation i Termux (`run.sh`), Termux:Boot ved genstart (`boot.log`) og Tailscale (`check-remote.sh`) for `API-05..07` (`autonomous: false`)

### Phase 5: SocialPilot Android [ejer]
**Goal**: Appen er installeret, viser en løbende timer-notifikation, tåler offline og er release-signeret.
**Depends on**: Phase 2 (notifikation/offline-kø på branchen) og Phase 4 (server på telefonen).
**Requirements**: APP-01 … APP-08
**Ejer vs. agent**: Agent — merge og signeringsopsætning i `build.gradle.kts`, når secrets findes. Ejer — telefon og keystore i Secrets (`APP-08` arkivering udført ✅ 10/12).
**Success Criteria**:
  1. APK fra Actions er installeret, og login + timer start/stop virker mod Termux-serveren.
  2. Timer-notifikationen er synlig med appen lukket; start/stop i flytilstand synkes ved næste forbindelse.
  3. Release-AAB i Actions er signeret med release-keystore fra Secrets (ikke debug-nøglen).
  4. `humle93/socialpilot-android` er arkiveret eller bevidst bevaret (beslutning noteret i `ROADMAP.md`) — ✅ arkiveret på GitHub 10/12 (`archived=true`).
**Plans**: 1 plan

Plans:
- [ ] [`05-socialpilot-android/05-01-PLAN.md`](phases/05-socialpilot-android/05-01-PLAN.md): Release-keystore i GitHub Secrets (`APP-07`) og fysisk APK-test af login/foreground-timer/offline-kø (`APP-02, 04..06`); `APP-08` arkivering udført ✅ 10/12 (`autonomous: false`)

## Progress

**Eksekveringsrækkefølge:** 2 → (1, 3, 4 parallelt) → 5. Ejer-blokeringer kan løses når som helst.

| Phase | Plans Complete | ✅ på `main` før merge | ✅ på `main` (10/12) | Status | Ejer-blokering |
|---|---|---|---|---|---|
| 1. Drive-sync og backup | 0/1 | 3/7 | 6/7 | Planned / Ejer-blokeret | rclone-OAuth (SYNC-02) |
| 2. GitHub og integration | 0/1 | 4/8 | 7/8 | Planned / Ejer-blokeret | branch-beskyttelse (GIT-05) |
| 3. Web-dashboard | 1/1 | 0/7 | 7/7 | Complete (10/12) | — |
| 4. Backend og drift | 0/1 | 4/8 | 5/8 | Planned / Ejer-blokeret | telefon, tailnet |
| 5. SocialPilot Android | 0/1 | 2/8 | 3/8 | Planned / Ejer-blokeret | telefon, keystore |
| **I alt** | **1/5** | **13/38 = 34,2 %** | **28/38 = 73,7 %** | | |

Grundlag: ✅-rækker i `ROADMAP.md` pr. sektion (nævner 7 + 8 + 7 + 8 + 8 = 38; tæller 6 + 7 + 7 + 5 + 3 = 28) → 28/38 = 73,7 % (resterende: 10 ejer-rækker). 1 af 5 faser er færdig og verificeret (Phase 3, `1/5` planer gennemført).

---
*Sidst opdateret: 2026-12-10*
