---
phase: 03-web-dashboard
plan: 01
status: complete
completed: 2026-12-10
commits:
  - 7250cb2
  - cfeff58
requirements_completed:
  - WEB-01
  - WEB-02
  - WEB-03
  - WEB-04
  - WEB-05
  - WEB-06
  - WEB-07
---

# Phase 3 Plan 01 Summary: Web-dashboard (`WEB-01..07`)

Alle **7 af 7** krav til web-dashboardet er færdigkodet, testet og merget til `main` via [PR #1](https://github.com/humle93/projektstyring/pull/1) (merge commit `cfeff58` den 2026-12-10, efter dato-uafhængig rettelse af `test_timelogs.py` i `7250cb2`).

## Leverancer

- **Responsivt offline-klart UI (`WEB-01`, `WEB-07`):** `frontend/index.html` og lokalt bygget `frontend/tailwind.css` uden `cdn.tailwindcss.com`, dækket af `backend/tests/test_frontend.py`.
- **Én aktiv timer & ur-korrektion (`WEB-02`):** SQLite-invariant (migrering 2) forhindrer flere samtidige aktive timere pr. bruger, og klienten kompenserer for ur-afvigelse mod serveren (`backend/tests/test_active_timer.py`).
- **Autentificering & login-lås (`WEB-03`):** Førstegangsopsætning (hvorefter registrering er lukket jf. `AGENTS.md` regel 5), cookies/sessioner og brute-force login-lås (`backend/tests/test_auth.py`).
- **Opgavetavle & manuel tidslog (`WEB-04`, `WEB-05`):** Kanban-status (`todo`/`doing`/`done`), tidslog pr. opgave (`backend/tests/test_tasks.py`) og manuel oprettelse/redigering via `POST`/`PATCH /api/timelogs` (`backend/tests/test_timelogs.py`, 9 tests).
- **Rapporter & CSV-eksport (`WEB-06`):** Uge- og månedsrapporter pr. projekt samt `GET /api/reports/hours.csv` (`text/csv`, `backend/tests/test_reports.py`).

## Verifikation

- `cd backend && python -m pytest -q` på `main`: **`174 passed`**.
- GitHub Actions på `cfeff58` (`main`): **»Backend tests« ✅** og **»Android auto-build« ✅**.
