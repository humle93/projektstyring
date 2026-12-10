# API-specifikation — Projektstyring

REST-API'et er bygget med FastAPI og kører som standard på `http://<server>:8000`.
Interaktiv dokumentation: `/docs` (Swagger UI) og `/redoc`. OpenAPI-skema: `/openapi.json`.

Siden er en kontrakt, ikke kun prosa: `backend/tests/test_api_spec.py` sammenligner hver
`### METODE /sti`-overskrift med skemaet på `/openapi.json` — ruterne i begge retninger, de
dokumenterede statuskoder, query-parametrene og hvilke endpoints der kræver login. En ny rute
uden overskrift her — eller en rute, der er fjernet fra koden men stadig står her — gør
testsuiten rød.

Feltniveauet er også dækket: svarene kommer fra Pydantic-modellerne i `backend/app/schemas.py`,
så `/openapi.json` beskriver hvert felt. Hvert `Svar:`-eksempel nedenfor sammenlignes med skemaet
— også i lister og indlejrede objekter — af `backend/tests/test_api_fields.py`; et felt, der kun
findes i koden eller kun i eksemplet, gør testsuiten rød. `Request:`-eksempler er anmodninger til
serveren.

## Konventioner

- **Format:** JSON, `Content-Type: application/json`.
- **Auth:** `Authorization: Bearer <session-token>` på alle endpoints undtagen `health`, `setup`,
  `register` og `login`.
- **Tid:** ISO 8601 i UTC, fx `2026-11-16T12:04:32+00:00`.
- **Fejl:** `{"detail": "beskrivelse"}` med passende HTTP-status.
- **Ejerskab:** Alle ressourcer er scoped til den indloggede bruger. Fremmede id'er giver `404`.

| Status | Betydning |
|---|---|
| 200 | OK |
| 201 | Oprettet |
| 204 | Slettet (intet indhold) |
| 400 | Ugyldig kombination (fx opgave uden for projektet) |
| 401 | Mangler/udløbet session |
| 403 | Registrering lukket |
| 404 | Findes ikke / ikke din |
| 409 | Konflikt (fx ingen aktiv timer, brugernavn optaget) |
| 429 | For mange loginforsøg — vent det antal sekunder, `Retry-After` angiver |
| 503 | Databasen eller skemaet er ikke klar (kun `/api/health`) |

## System

### `GET /api/health`
Uden auth. Readiness-tjek, som `check-remote.sh` og boot-scriptet bruger.

Svar:
```json
{"ok": true, "time": "2026-12-05T15:00:00+00:00", "schema_version": 3,
 "expected_schema_version": 3, "database": "ok"}
```
`schema_version` er højeste kørte migrering, `expected_schema_version` er den kode, der kører, og
`database` er `"ok"`, når filen kan læses. Ellers svarer endpointet `503` med `ok: false` og en dansk
forklaring i `database`: filen er væk eller tom, er ikke en database, kan ikke åbnes, eller skemaet er
ældre eller nyere end koden (fx en gendannet backup under en kørende server).

## Auth

### `GET /api/auth/setup`
Uden auth. → `{"needs_setup": true}` — `true` når der endnu ikke findes brugere.

### `POST /api/auth/register` → 201
Request:
```json
{"username": "henning", "password": "min 8 tegn"}
```
→ `{"token": "...", "username": "henning"}`. Kun tilladt ved første bruger eller med `PS_ALLOW_REGISTER=1`;
ellers `403`.

### `POST /api/auth/login`
Request:
```json
{"username": "henning", "password": "..."}
```
→ `{"token": "...", "username": "henning"}`. Fejl → `401`. Efter `PS_LOGIN_MAX_ATTEMPTS` fejlede
forsøg inden for `PS_LOGIN_WINDOW_MINUTES` → `429` med `Retry-After` (sekunder); tælleren ryddes ved
et vellykket login og gælder også ukendte brugernavne.

### `POST /api/auth/logout` → 204
Sletter den aktuelle session.

### `GET /api/auth/me`
→ `{"id": 1, "username": "henning"}`

## Projekter

### `GET /api/projects?include_archived=false`
Svar:
```json
[{
  "id": 1, "owner_id": 1, "name": "Steamgears", "description": "",
  "color": "#6366f1", "archived": 0, "created_at": "...",
  "task_count": 4, "done_count": 1, "total_seconds": 5400
}]
```

### `POST /api/projects` → 201
`{"name": "Steamgears", "description": "", "color": "#6366f1"}` → projektobjekt.

### `PATCH /api/projects/{project_id}`
Delvis opdatering: `name`, `description`, `color`, `archived` (bool). → projektobjekt.

### `DELETE /api/projects/{project_id}` → 204
Sletter projektet med tilhørende opgaver og tidslogs (foreign keys).

## Opgaver

### `GET /api/projects/{project_id}/tasks`
→ liste af opgaver, sorteret `doing` → `todo` → `done`.
Svar:
```json
[{"id": 7, "project_id": 1, "title": "Skriv artikel", "status": "todo",
  "due_date": "2026-11-20", "created_at": "...", "updated_at": "..."}]
```

### `POST /api/projects/{project_id}/tasks` → 201
`{"title": "Skriv artikel", "status": "todo", "due_date": "2026-11-20"}` → opgaveobjekt.

### `PATCH /api/tasks/{task_id}`
`title`, `status` (`todo` | `doing` | `done`), `due_date`. → opgaveobjekt.

### `DELETE /api/tasks/{task_id}` → 204

## Timere og tidslog

### `GET /api/timers/active`
Svar:
```json
{"active": {"id": 3, "user_id": 1, "project_id": 1, "project_name": "Steamgears",
  "project_color": "#6366f1", "task_id": 7, "task_title": "Skriv artikel",
  "started_at": "...", "stopped_at": null, "note": "", "updated_at": null},
 "server_time": "2026-11-16T12:04:32+00:00"}
```
`active` er `null`, når ingen timer kører. `server_time` bruges til at korrigere klientens ur.

### `POST /api/timers/start` → 201
Request:
```json
{"project_id": 1, "task_id": 7, "note": ""}
```
Stopper automatisk en eventuel forrige timer — håndhævet i databasen, så to samtidige kald ikke
kan efterlade to åbne timere. Flytter opgaven fra `todo` til `doing`.
→ samme svar som `GET /api/timers/active`. Opgave fra andet projekt → `400`.

### `POST /api/timers/stop`
→ `{"stopped": {...}}`. Ingen aktiv timer → `409`.

### `GET /api/timelogs?project_id=1&days=7`
→ liste, nyeste først (max 500). Hvert element har `project_name`, `project_color`, `task_title`
og `seconds` (beregnet varighed, også for en kørende timer).

### `POST /api/timelogs` → 201
Tilføj en afsluttet tidsregistrering manuelt (fx en timer, der blev glemt at starte).
Request:
```json
{"project_id": 1, "task_id": 7, "started_at": "2026-12-01T09:00:00+00:00",
 "stopped_at": "2026-12-01T10:30:00+00:00", "note": "glemt timer"}
```
Tider er ISO 8601 og gemmes i UTC; `stopped_at` skal være efter `started_at` (ellers `400`),
og `task_id` skal høre til projektet (`400`). → logobjekt med `seconds`.

### `PATCH /api/timelogs/{log_id}`
Ret `started_at`, `stopped_at`, `note` eller `task_id`. Felter, der ikke sendes, bevares;
`updated_at` sættes. Omvendt interval → `400`. → logobjekt med `seconds`.

### `DELETE /api/timelogs/{log_id}` → 204

## Rapporter

### `GET /api/reports/hours?period=week|month&project_id=1`
Timer pr. projekt pr. periode. `week` grupperer fra mandag (`period` er datoen, fx `2026-11-30`),
`month` giver `2026-11`. Kørende timere tælles med til nu.
Svar:
```json
{"period": "week", "rows": [
  {"project_id": 1, "project_name": "Steamgears", "project_color": "#6366f1",
   "period": "2026-11-30", "seconds": 12600, "hours": 3.5}]}
```

### `GET /api/reports/hours.csv?period=week|month`
Samme rækker som CSV (`projekt,periode,timer,sekunder`) med
`Content-Disposition: attachment; filename="projektstyring-timer-<period>.csv"`.

## Statistik

### `GET /api/stats/summary`
Svar:
```json
{"today_seconds": 3600, "week_seconds": 12600, "open_tasks": 3}
```
`today` er fra UTC-midnat, `week` fra mandag. Kørende timere indgår med tiden til "nu".

## Klientbrug

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"henning","password":"..."}' | jq -r .token)

curl -s localhost:8000/api/projects -H "Authorization: Bearer $TOKEN"
```
