---
phase: 03-web-dashboard
verified: 2026-12-10T16:14:00Z
status: passed
score: 7/7 must-haves verified
---

# VERIFICATION — Phase 3: Web-dashboard

Verificeret 2026-12-10 på `main` efter merge af [PR #1](https://github.com/humle93/projektstyring/pull/1) (`cfeff58` / `51dc0a4`). **7 af 7 krav (`100 %`) er opfyldt og automatisk verificeret.**

## Resultater (`7/7` PASS)

1. **`WEB-01` (`PASS`):** Responsivt Tailwind-dashboard til mobil, tablet og desktop er verificeret i `backend/tests/test_frontend.py`.
2. **`WEB-02` (`PASS`):** Én aktiv timer pr. bruger håndhæves af SQLite-skemaet (migrering 2) med ur-korrektion mod serveren (`backend/tests/test_active_timer.py`).
3. **`WEB-03` (`PASS`):** Login, førstegangsopsætning (registrering lukket efter første admin jf. `AGENTS.md` regel 5), sessionsstyring og brute-force login-lås passerer `backend/tests/test_auth.py`.
4. **`WEB-04` (`PASS`):** Opgavetavle (`todo`/`doing`/`done`) og tidsregistrering pr. opgave passerer `backend/tests/test_tasks.py`.
5. **`WEB-05` (`PASS`):** Manuel oprettelse og redigering af tidslogs (`POST`/`PATCH /api/timelogs`) passerer alle 9 tests i `backend/tests/test_timelogs.py` uanset kørselsdato (relative UTC-datoer i `7250cb2`).
6. **`WEB-06` (`PASS`):** Uge- og månedsrapporter pr. projekt samt CSV-eksport (`GET /api/reports/hours.csv` → `text/csv`) passerer `backend/tests/test_reports.py`.
7. **`WEB-07` (`PASS`):** `frontend/tailwind.css` er bygget lokalt, og `frontend/index.html` har `0` referencer til `cdn.tailwindcss.com`.

## Samlet testbevis

- Lokal kørsel i `backend/` (`python -m pytest -q`): **`174 passed`** (`0 failed`).
- GitHub Actions CI på merge commit `cfeff58` (`main`): **»Backend tests« ✅** og **»Android auto-build« ✅**.
