# Phase 5: SocialPilot Android - Context

**Indsamlet:** 2026-12-10
**Status:** 3 af 8 krav fuldt ✅ på `main` (`APP-01`, `APP-03`, `APP-08` — `humle93/socialpilot-android` arkiveret på GitHub 10/12, `archived=true`) + kode/tests merget for foreground-timer og offline-kø (`APP-05`, `APP-06`); resterende 5 krav afventer kun release-keystore i GitHub Secrets og fysisk APK-test på telefonen (`05-01-PLAN.md` klar)

<domain>
## Faseafgrænsning

Færdiggøre produktionsidriftsættelsen af Android-klienten under `android/` (Kotlin + Jetpack Compose, den kanoniske afløser for `humle93/socialpilot-android` jf. `AGENTS.md` regel 2): release-signering via GitHub Secrets samt installation og end-to-end verifikation på fysisk telefon mod Termux-serveren (login, projekter, opgaver, foreground timer-notifikation og offline-kø i flytilstand). Arkiveringen af det gamle Android-repo (`APP-08`) er gennemført ✅ 10/12 (`archived=true`).

**Uden for scope:**
- Videreudvikling i det udfasede og nu arkiverede `humle93/socialpilot-android`-repo (`AGENTS.md` regel 2).
- Commit af keystore-filer eller passwords i git (`AGENTS.md` regel 3 — strengt forbudt).

</domain>

<decisions>
## Implementeringsbeslutninger

- **D-01 (`android/` i dette monorepo er kanonisk — legacy-repo arkiveret ✅ 10/12):** Jf. `AGENTS.md` regel 2 foregår al Android-udvikling under `android/`. Ejeren godkendte arkivering af `humle93/socialpilot-android` 10/12, og repoet er arkiveret på GitHub (`archived=true`, read-only) og noteret som ✅ i `ROADMAP.md` (`APP-08`).
- **D-02 (Release-keystore kun i GitHub Secrets):** Jf. `AGENTS.md` regel 3 signeres builds med debug-nøglen, indtil Henning lægger en base64-kodet release-keystore og tilhørende passwords/alias i GitHub Actions Secrets (`ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`), hvorefter `android/app/build.gradle.kts` og `.github/workflows/` producerer en release-signeret APK/AAB (`APP-07`).
- **D-03 (Foreground Service & Offline-kø er kodet — fysisk enhedsbevis kræves før ✅):** `TimerService` (`TimerNotificationTest.kt`) og `OfflineQueue`/`TimerSync` inkl. enhedstests er merget i PR #1 (`cfeff58`), men tæller først som ✅ i `ROADMAP.md`, når de er visuelt og funktionelt verificeret på ejerens fysiske telefon mod Termux-serveren og i flytilstand (`APP-02`, `APP-04`, `APP-05`, `APP-06`).

</decisions>

<specifics>
## Målt baseline på `main` (`cfeff58` + arkivering 2026-12-10)

| Krav | Beskrivelse | Status på `main` | Bevis |
|---|---|---|---|
| `APP-01` | Kotlin + Jetpack Compose-projekt under `android/` | ✅ Leveret | `android/` på `main` |
| `APP-02` | Login, projekter, opgaver og timer-bjælke verificeret fra telefonen | 🟡 Ejer-gate | Kode på `main`; mangler fysisk telefon mod Termux |
| `APP-03` | Auto-build af APK/AAB i GitHub Actions ved push til `main` | ✅ Leveret | »Android auto-build« grøn på `cfeff58` |
| `APP-04` | APK installeret på telefon og testet mod Termux-server | ⬜ Ejer-gate | Afventer Phase 4 Termux-server + fysisk telefon |
| `APP-05` | Timer-notifikation (foreground service) uden åben app | 🟡 Ejer-gate | `TimerService` + `TimerNotificationTest.kt` på `main`; mangler telefon-syn |
| `APP-06` | Offline-kø for start/stop synket efter flytilstand | 🟡 Ejer-gate | `OfflineQueue`/`TimerSync` + tests på `main`; mangler flytilstands-test |
| `APP-07` | Release-signering med rigtig keystore i GitHub Secrets | ⬜ Ejer-gate | Kræver Hennings keystore i GitHub Secrets (`AGENTS.md` regel 3) |
| `APP-08` | Beslutning om arkivering af `humle93/socialpilot-android` | ✅ Leveret (10/12) | Arkiveret på GitHub 10/12 (`archived=true`) efter ejerens godkendelse |

</specifics>

<canonical_refs>
## Kanoniske referencer

- `AGENTS.md` — Regel 2 (monorepo `android/` afløser `humle93/socialpilot-android`) og Regel 3 (keystore aldrig i git, kun i GitHub Secrets).
- `ROADMAP.md` — Sektion `3.3 SocialPilot Android-app` (`3 af 8` ✅, `3` 🟡, `2` ⬜).
- `.planning/REQUIREMENTS.md` — `APP-01` til `APP-08`.
- `android/app/build.gradle.kts`, `.github/workflows/`.

</canonical_refs>
