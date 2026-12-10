# Phase 3: Web-dashboard - Context

**Indsamlet:** 2026-12-10
**Status:** 100 % gennemført, merget i PR #1 (`cfeff58`) og verificeret på `main` (`7 af 7` krav `WEB-01..07`)

<domain>
## Faseafgrænsning

Levere et responsivt, offline-dueligt web-dashboard (`frontend/` serveret af `backend/`) med sikker brugerautentificering, live projekt-timere med én-aktiv-timer databasegaranti, opgavetavle (`todo`/`doing`/`done`), manuel oprettelse og redigering af tidslogs samt uge-/månedsrapporter med CSV-eksport.

**Uden for scope:**
- Fysisk drift af FastAPI-serveren i Termux og Tailscale-netværksadgang (Phase 4).
- Native Android-klient og foreground timer-notifikation (Phase 5).

</domain>

<decisions>
## Implementeringsbeslutninger

- **D-01 (Lokalt bygget Tailwind uden CDN):** `frontend/tailwind.css` er kompileret lokalt i repoet, og `frontend/index.html` har ingen afhængighed af `cdn.tailwindcss.com`, så dashboardet fungerer offline på lokalt netværk/Tailscale (`WEB-07`).
- **D-02 (Database-håndhævet aktiv timer + ur-korrektion):** Skema-migrering 2 håndhæver i SQLite, at en bruger højst kan have én aktiv timer ad gangen, og frontend korrigerer visningen for forskel mod serverens ur (`WEB-02`).
- **D-03 (Lukket registrering efter første admin + login-lås):** Førstegangsopsætning opretter admin-brugeren og lukker derefter åben registrering (medmindre `PS_ALLOW_REGISTER=1` sættes eksplicit jf. `AGENTS.md` regel 5), suppleret med sessionsstyring og brute-force login-lås (`WEB-03`).
- **D-04 (Opgavetavle + manuel tidslog):** Opgaver styres gennem `todo`/`doing`/`done` knyttet til tidsregistreringer (`WEB-04`), og glemte eller skæve registreringer kan oprettes/rettes manuelt via `POST`/`PATCH /api/timelogs` (`WEB-05`).
- **D-05 (Aggregerede rapporter + CSV-eksport):** Timer summeres pr. projekt pr. uge og måned med direkte download som `text/csv` via `GET /api/reports/hours.csv` (`WEB-06`).

</decisions>

<specifics>
## Verificerede leverancer på `main` (`cfeff58`, 2026-12-10)

| Krav | Leverance | Verifikationstest |
|---|---|---|
| `WEB-01` | Responsivt dashboard (mobil/tablet/desktop) | `backend/tests/test_frontend.py` |
| `WEB-02` | Én aktiv timer pr. bruger (SQLite-invariant) + ur-korrektion | `backend/tests/test_active_timer.py` |
| `WEB-03` | Login, førstegangsopsætning, sessioner og login-lås | `backend/tests/test_auth.py` |
| `WEB-04` | Opgavetavle (`todo`/`doing`/`done`) og tidslog pr. opgave | `backend/tests/test_tasks.py` |
| `WEB-05` | Manuel oprettelse og redigering af tidslog (`POST`/`PATCH /api/timelogs`) | `backend/tests/test_timelogs.py` (9 tests, dato-uafhængig i `7250cb2`) |
| `WEB-06` | Timerapport pr. projekt pr. uge/måned + CSV (`/api/reports/hours.csv`) | `backend/tests/test_reports.py` |
| `WEB-07` | Lokalt bygget `frontend/tailwind.css` uden CDN | `backend/tests/test_frontend.py` + statisk HTML-kontrol |

</specifics>

<canonical_refs>
## Kanoniske referencer

- `AGENTS.md` — Regel 5 (registrering lukket efter første admin) og Regel 6 (`pytest`).
- `ROADMAP.md` — Sektion `3.1 Frontend` (`7 af 7` ✅ på `main`).
- `.planning/REQUIREMENTS.md` — `WEB-01` til `WEB-07`.
- `frontend/index.html`, `frontend/tailwind.css`, `backend/app/`.

</canonical_refs>
