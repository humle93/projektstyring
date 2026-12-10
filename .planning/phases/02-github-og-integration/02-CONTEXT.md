# Phase 2: GitHub og integration af feature-branch - Context

**Indsamlet:** 2026-12-10
**Status:** 7 af 8 krav leveret og verificeret på `main` (`cfeff58`); kun GitHub branch-beskyttelse (`GIT-05`) afventer ejerens repo-admin handling (`02-01-PLAN.md` klar)

<domain>
## Faseafgrænsning

Samle alt færdigudviklet arbejde fra feature-branchen `feat/fase3-tidslog-rapporter-tailwind-migreringer` (52 commits) på `main` med dato-uafhængig grøn backend-testsuite (`pytest`), grøn GitHub Actions CI for både backend og Android, retvisende fremgangsmåling i `ROADMAP.md` og aktiv branch-beskyttelse på `main`.

**Uden for scope:**
- Release-keystore signering af Android AAB (Phase 5, `APP-07`).
- Arkivering af det udfasede `humle93/socialpilot-android`-repo (Phase 5, `APP-08`).

</domain>

<decisions>
## Implementeringsbeslutninger

- **D-01 (Tidsbombe rettet i tests, ikke i produktionskode):** De 2 fejlende tests i `backend/tests/test_timelogs.py` skyldtes den faste dato `2026-12-01` mod `GET /api/timelogs`' bevidste 7-dages standardvindue. Rettet i `7250cb2` med relative UTC-datoer (i går), så alle `174` tests passerer uanset kørselsdato (`GIT-06`).
- **D-02 (Merge commit frem for squash på PR #1):** [PR #1](https://github.com/humle93/projektstyring/pull/1) blev merget til `main` med merge commit `cfeff58` efter grøn CI (»Backend tests« og »Android auto-build«), så historikken over de 52 feature-commits bevares (`GIT-07`, `GIT-08`).
- **D-03 (`main` som eneste tællende statuskilde):** `ROADMAP.md` tæller udelukkende målt tilstand på `main` (`27 af 38 = 71,1 %` efter merge mod `13 af 38 = 34,2 %` før merge).
- **D-04 (Ejer-gate for branch-beskyttelse `GIT-05`):** `gh api repos/humle93/projektstyring/branches/main/protection` svarer fortsat `404 Branch not protected`, fordi administration af branch protection rules kræver ejerens GitHub-adminrettigheder.

</decisions>

<specifics>
## Målt baseline på `main` (`cfeff58` / `51dc0a4`, 2026-12-10)

| Krav | Beskrivelse | Status på `main` | Bevis |
|---|---|---|---|
| `GIT-01` | README med opsætningsguide | ✅ Leveret | `README.md` |
| `GIT-02` | Første commit `Init` | ✅ Leveret | Git-historik |
| `GIT-03` | Offentligt repo `humle93/projektstyring` | ✅ Leveret | GitHub `humle93/projektstyring` |
| `GIT-04` | Koden pushet til `main` | ✅ Leveret | `origin/main` |
| `GIT-05` | Branch-beskyttelse på `main` kræver grøn backend- og Android-CI | ⬜ Ejer-gate | GitHub Settings → Branches (`404` målt 10/12) |
| `GIT-06` | Dato-uafhængig grøn backend-suite (`pytest`) | ✅ Leveret | Commit `7250cb2` (`174 passed`) |
| `GIT-07` | PR fra feature-branch med grøn CI | ✅ Leveret | PR #1 (`Backend tests` ✅, `Android auto-build` ✅) |
| `GIT-08` | Branchen merget til `main` og `ROADMAP.md` genmålt | ✅ Leveret | Merge commit `cfeff58`, `27/38 = 71,1 %` |

</specifics>

<canonical_refs>
## Kanoniske referencer

- `AGENTS.md` — Regel 6 (`cd backend && python -m pytest` før ændringer regnes for færdige) og CI/CD-oversigt.
- `ROADMAP.md` — Fase 2 (2.1–2.4) og målt før/efter-tabel fra PR #1.
- `.planning/REQUIREMENTS.md` — `GIT-01` til `GIT-08`.
- `.github/workflows/` — Backend tests og Android auto-build workflows.

</canonical_refs>
