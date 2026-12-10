"""Manuel tilføjelse og rettelse af tidsregistreringer."""
from datetime import datetime, timedelta, timezone

import pytest

# GET /api/timelogs viser som standard kun de seneste 7 dage, så testdatoerne skal være
# relative til i dag — en fast dato bliver en tidsbombe, når den glider ud af vinduet.
DAY = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()


def _ts(clock, offset="+00:00"):
    """Tidsstempel i går kl. `clock` (HH:MM) med den givne UTC-offset."""
    return f"{DAY}T{clock}:00{offset}"


def _log(client, auth, project, start=None, stop=None, **extra):
    start = start or _ts("09:00")
    stop = stop or _ts("10:30")
    body = {"project_id": project["id"], "started_at": start, "stopped_at": stop, **extra}
    return client.post("/api/timelogs", json=body, headers=auth)


def test_add_manual_log_returns_duration(client, auth, project):
    r = _log(client, auth, project, note="glemt timer")
    assert r.status_code == 201
    body = r.json()
    assert body["seconds"] == 5400
    assert body["note"] == "glemt timer"
    assert body["project_name"] == "Steamgears"

    logs = client.get("/api/timelogs", headers=auth).json()
    assert [l["id"] for l in logs] == [body["id"]]
    assert logs[0]["seconds"] == 5400


def test_add_manual_log_with_task_sets_title(client, auth, project):
    task = client.post(f"/api/projects/{project['id']}/tasks", json={"title": "Skriv artikel"},
                       headers=auth).json()
    body = _log(client, auth, project, task_id=task["id"]).json()
    assert body["task_title"] == "Skriv artikel"
    assert body["task_id"] == task["id"]


def test_add_manual_log_normalises_to_utc(client, auth, project):
    body = _log(client, auth, project, start=_ts("10:00", "+01:00"),
                stop=_ts("10:30", "+01:00")).json()
    assert body["started_at"] == _ts("09:00")
    assert body["stopped_at"] == _ts("09:30")
    assert body["seconds"] == 1800


def test_add_manual_log_rejects_bad_intervals(client, auth, project):
    assert _log(client, auth, project, start=_ts("10:00"),
                stop=_ts("09:00")).status_code == 400
    assert _log(client, auth, project, start="i går", stop=_ts("09:00")).status_code == 400


def test_add_manual_log_rejects_foreign_project_and_task(client, auth, project):
    assert client.post("/api/timelogs", json={
        "project_id": 9999, "started_at": _ts("09:00"),
        "stopped_at": _ts("10:00")}, headers=auth).status_code == 404

    other = client.post("/api/projects", json={"name": "Andet"}, headers=auth).json()
    task = client.post(f"/api/projects/{other['id']}/tasks", json={"title": "Fremmed"},
                       headers=auth).json()
    assert _log(client, auth, project, task_id=task["id"]).status_code == 400


def test_patch_edits_times_and_note(client, auth, project):
    log = _log(client, auth, project).json()
    r = client.patch(f"/api/timelogs/{log['id']}", headers=auth, json={
        "started_at": _ts("08:00"),
        "stopped_at": _ts("09:15"),
        "note": "rettet",
    })
    assert r.status_code == 200
    body = r.json()
    assert body["seconds"] == 4500
    assert body["note"] == "rettet"
    assert body["updated_at"]


def test_patch_rejects_inverted_interval(client, auth, project):
    log = _log(client, auth, project).json()
    r = client.patch(f"/api/timelogs/{log['id']}", headers=auth,
                     json={"stopped_at": _ts("08:00")})
    assert r.status_code == 400
    assert client.get("/api/timelogs", headers=auth).json()[0]["seconds"] == 5400


def test_patch_keeps_note_when_only_times_change(client, auth, project):
    log = _log(client, auth, project, note="behold mig").json()
    body = client.patch(f"/api/timelogs/{log['id']}", headers=auth, json={
        "stopped_at": _ts("11:00")}).json()
    assert body["note"] == "behold mig"
    assert body["seconds"] == 7200


def test_other_users_log_is_invisible(client, auth, project):
    log = _log(client, auth, project).json()
    other = client.post("/api/auth/register", json={"username": "anden", "password": "hemmelig123"})
    assert other.status_code == 403  # registrering er lukket
    r = client.patch(f"/api/timelogs/{log['id']}", headers={"Authorization": "Bearer findes-ikke"},
                     json={"note": "x"})
    assert r.status_code == 401
