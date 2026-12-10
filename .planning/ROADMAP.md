# Roadmap: Projektstyring (`humle93/projektstyring`)

## Overblik

GSD-faserne her er et lag oven på [`ROADMAP.md`](../ROADMAP.md), som er **detaljekilden**: hver opgave,
dens status på `main` og på feature-branchen, og beviset. Denne fil gentager ikke rækkerne — den samler dem i
faser med mål, afhængigheder og succeskriterier. Procenterne tæller ✅-rækker i `ROADMAP.md` (status-kolonnen
for `main`) og kan genberegnes derfra.

Den vigtigste kendsgerning pr. 10/12 2026: **52 commits med færdigt arbejde ligger på en ikke-merget branch**
(`feat/fase3-tidslog-rapporter-tailwind-migreringer`). Phase 2 (integration) er derfor kritisk sti — den
flytter 10 rækker til ✅ på `main` uden ny funktionalitet.

## Phases

**Fasenummerering:** Phase 1–2 ↔ ROADMAP Fase 1–2; Phase 3–5 ↔ ROADMAP 3.1–3.3. Decimalfaser (fx 2.1) til
akutte indskud.

- [ ] **Phase 1: Drive-sync og backup** — 3 af 7 på `main` (6 af 7 på branch)
- [ ] **Phase 2: GitHub og integration af feature-branch** — 4 af 8 · *kritisk sti*
- [ ] **Phase 3: Web-dashboard** — 0 af 7 på `main` (6 af 7 på branch)
- [ ] **Phase 4: Backend og drift i Termux** [ejer] — 4 af 8 på `main` (5 af 8 på branch)
- [ ] **Phase 5: SocialPilot Android** [ejer] — 2 af 8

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

### Phase 2: GitHub og integration af feature-branch
**Goal**: Alt færdigt arbejde står på `main` bag en grøn, beskyttet CI.
**Depends on**: Ingen.
**Requirements**: GIT-01 … GIT-08
**Ejer vs. agent**: Agent — GIT-06 (ret dato-tidsbomben i `test_timelogs.py`) og GIT-07 (PR + grøn CI). Ejer — ok til merge (GIT-08) og branch-beskyttelse (GIT-05).
**Success Criteria**:
  1. `cd backend && python -m pytest -q` er grøn på `main` (i dag: 1 passed på `main`, 172 passed / 2 failed på branchen).
  2. »Backend tests« og »Android auto-build« er grønne på merge-committen i `main`.
  3. `gh api repos/humle93/projektstyring/branches/main/protection` svarer 200 med begge tjek som påkrævede.
  4. `ROADMAP.md` er målt igen efter merge, og fremgangstabellen stemmer med status-kolonnen.

### Phase 3: Web-dashboard
**Goal**: Et responsivt, offline-venligt dashboard med timere, opgavetavle, manuel tidslog og rapporter.
**Depends on**: Phase 2 (alt er bygget på branchen).
**Requirements**: WEB-01 … WEB-07
**Ejer vs. agent**: Agent.
**Success Criteria**:
  1. `test_frontend.py`, `test_active_timer.py`, `test_auth.py`, `test_tasks.py`, `test_timelogs.py`, `test_reports.py` er grønne på `main`.
  2. `frontend/index.html` refererer ikke `cdn.tailwindcss.com`.
  3. `GET /api/reports/hours.csv` returnerer `text/csv` med timer pr. projekt.

### Phase 4: Backend og drift i Termux [ejer]
**Goal**: Backend kører stabilt på telefonen, starter ved boot og kan nås via Tailscale uden åbne porte.
**Depends on**: Phase 2 (migreringer, boot- og remote-scripts ligger på branchen).
**Requirements**: API-01 … API-08
**Ejer vs. agent**: Agent — merge (Phase 2). Ejer — telefon med Termux/Termux:Boot og tailnet.
**Success Criteria**:
  1. `test_migrations.py`, `test_run_sh.py`, `test_boot.py`, `test_remote.py` er grønne på `main`.
  2. Efter genstart af telefonen viser `boot.log` »server: klar (/api/health svarede 200)«.
  3. `scripts/check-remote.sh` returnerer 0 fra en anden enhed på tailnettet.

### Phase 5: SocialPilot Android [ejer]
**Goal**: Appen er installeret, viser en løbende timer-notifikation, tåler offline og er release-signeret.
**Depends on**: Phase 2 (notifikation/offline-kø på branchen) og Phase 4 (server på telefonen).
**Requirements**: APP-01 … APP-08
**Ejer vs. agent**: Agent — merge og signeringsopsætning i `build.gradle.kts`, når secrets findes. Ejer — telefon, keystore i Secrets, arkiveringsbeslutning.
**Success Criteria**:
  1. APK fra Actions er installeret, og login + timer start/stop virker mod Termux-serveren.
  2. Timer-notifikationen er synlig med appen lukket; start/stop i flytilstand synkes ved næste forbindelse.
  3. Release-AAB i Actions er signeret med release-keystore fra Secrets (ikke debug-nøglen).
  4. `humle93/socialpilot-android` er arkiveret eller bevidst bevaret (beslutning noteret i `ROADMAP.md`).

## Progress

**Eksekveringsrækkefølge:** 2 → (1, 3, 4 parallelt) → 5. Ejer-blokeringer kan løses når som helst.

| Phase | ✅ på `main` | På branch | Status | Ejer-blokering |
|---|---|---|---|---|
| 1. Drive-sync og backup | 3/7 | 6/7 | In progress | rclone-OAuth (SYNC-02) |
| 2. GitHub og integration | 4/8 | 4/8 | In progress — næste | ok til merge, branch-beskyttelse |
| 3. Web-dashboard | 0/7 | 6/7 | Awaiting merge | — |
| 4. Backend og drift | 4/8 | 5/8 | In progress | telefon, tailnet |
| 5. SocialPilot Android | 2/8 | 2/8 | In progress | telefon, keystore, arkivering |
| **I alt** | **13/38 = 34,2 %** | **23/38 = 60,5 %** | | |

Grundlag: ✅-rækker i `ROADMAP.md` pr. sektion (7 + 8 + 7 + 8 + 8 = 38). 0 af 5 faser er færdige.

---
*Sidst opdateret: 2026-12-10*
