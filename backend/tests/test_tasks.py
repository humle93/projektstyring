"""Opgavetavlen: de tre tilstande, statusovergange og tidslog knyttet til opgaven."""
from datetime import datetime, timedelta, timezone

from app import db


def _project(client, auth, name="Steamgears"):
    return client.post("/api/projects", json={"name": name}, headers=auth).json()


def _task(client, auth, project_id, title, **extra):
    return client.post(f"/api/projects/{project_id}/tasks", json={"title": title, **extra}, headers=auth)


def _task_row(task_id):
    with db.get_conn() as conn:
        return conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()


def test_new_task_starts_in_todo_and_is_stored(client, auth):
    p = _project(client, auth)
    r = _task(client, auth, p["id"], "Skriv artikel")
    assert r.status_code == 201
    task = r.json()
    assert task["status"] == "todo"
    assert task["project_id"] == p["id"]
    assert _task_row(task["id"])["status"] == "todo"


def test_invalid_status_is_rejected_on_create(client, auth):
    p = _project(client, auth)
    assert _task(client, auth, p["id"], "Ulovlig", status="i-gang").status_code == 422
    with db.get_conn() as conn:
        assert conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_status_walks_todo_doing_done_and_is_persisted(client, auth):
    p = _project(client, auth)
    task = _task(client, auth, p["id"], "Skriv artikel").json()
    for status in ("doing", "done", "todo"):
        r = client.patch(f"/api/tasks/{task['id']}", json={"status": status}, headers=auth)
        assert r.status_code == 200 and r.json()["status"] == status
        assert _task_row(task["id"])["status"] == status


def test_invalid_status_on_patch_is_rejected_and_changes_nothing(client, auth):
    p = _project(client, auth)
    task = _task(client, auth, p["id"], "Skriv artikel").json()
    assert client.patch(f"/api/tasks/{task['id']}", json={"status": "færdig"}, headers=auth).status_code == 422
    assert _task_row(task["id"])["status"] == "todo"


def test_board_lists_doing_then_todo_then_done(client, auth):
    p = _project(client, auth)
    a = _task(client, auth, p["id"], "A").json()
    _task(client, auth, p["id"], "B")
    c = _task(client, auth, p["id"], "C").json()
    client.patch(f"/api/tasks/{a['id']}", json={"status": "done"}, headers=auth)
    client.patch(f"/api/tasks/{c['id']}", json={"status": "doing"}, headers=auth)

    order = [(t["title"], t["status"]) for t in client.get(f"/api/projects/{p['id']}/tasks", headers=auth).json()]
    assert order == [("C", "doing"), ("B", "todo"), ("A", "done")]


def test_starting_a_timer_moves_the_task_to_doing(client, auth):
    p = _project(client, auth)
    task = _task(client, auth, p["id"], "Skriv artikel").json()
    assert client.post("/api/timers/start", json={"project_id": p["id"], "task_id": task["id"]}, headers=auth).status_code == 201
    assert _task_row(task["id"])["status"] == "doing"
    client.post("/api/timers/stop", headers=auth)

    # en færdig opgave må ikke sendes tilbage til "i gang" af en ny timer
    client.patch(f"/api/tasks/{task['id']}", json={"status": "done"}, headers=auth)
    client.post("/api/timers/start", json={"project_id": p["id"], "task_id": task["id"]}, headers=auth)
    assert _task_row(task["id"])["status"] == "done"
    client.post("/api/timers/stop", headers=auth)


def test_manual_timelog_is_tied_to_the_task_and_project(client, auth):
    p = _project(client, auth)
    t = _task(client, auth, p["id"], "Skriv artikel").json()
    start = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    stop = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()

    r = client.post("/api/timelogs", json={"project_id": p["id"], "task_id": t["id"],
                                           "started_at": start, "stopped_at": stop}, headers=auth)
    assert r.status_code == 201
    log = r.json()
    assert (log["project_id"], log["task_id"], log["task_title"]) == (p["id"], t["id"], "Skriv artikel")
    assert log["seconds"] == 3600

    with db.get_conn() as conn:
        row = conn.execute("SELECT user_id, project_id, task_id FROM time_logs WHERE id=?", (log["id"],)).fetchone()
    assert (row["project_id"], row["task_id"]) == (p["id"], t["id"])
    listed = client.get(f"/api/timelogs?project_id={p['id']}", headers=auth).json()
    assert [l["id"] for l in listed] == [log["id"]]


def test_timelog_rejects_a_task_from_another_project(client, auth):
    a = _project(client, auth)
    b = client.post("/api/projects", json={"name": "Brygguiden"}, headers=auth).json()
    foreign = _task(client, auth, b["id"], "Fremmed opgave").json()
    now = datetime.now(timezone.utc)
    r = client.post("/api/timelogs", json={"project_id": a["id"], "task_id": foreign["id"],
                                           "started_at": (now - timedelta(hours=1)).isoformat(),
                                           "stopped_at": now.isoformat()}, headers=auth)
    assert r.status_code == 400
    assert client.post("/api/timers/start", json={"project_id": a["id"], "task_id": foreign["id"]},
                       headers=auth).status_code == 400
    with db.get_conn() as conn:
        assert conn.execute("SELECT COUNT(*) FROM time_logs").fetchone()[0] == 0


def test_deleting_a_task_keeps_its_timelog_but_clears_the_link(client, auth):
    p = _project(client, auth)
    t = _task(client, auth, p["id"], "Skriv artikel").json()
    now = datetime.now(timezone.utc)
    log = client.post("/api/timelogs", json={"project_id": p["id"], "task_id": t["id"],
                                             "started_at": (now - timedelta(hours=1)).isoformat(),
                                             "stopped_at": now.isoformat()}, headers=auth).json()

    assert client.delete(f"/api/tasks/{t['id']}", headers=auth).status_code == 204
    with db.get_conn() as conn:
        row = conn.execute("SELECT project_id, task_id FROM time_logs WHERE id=?", (log["id"],)).fetchone()
    assert row["project_id"] == p["id"] and row["task_id"] is None
    assert client.get(f"/api/timelogs?project_id={p['id']}", headers=auth).json()[0]["id"] == log["id"]


def test_task_of_another_user_is_invisible(client, auth):
    p = _project(client, auth)
    t = _task(client, auth, p["id"], "Skriv artikel").json()
    other = client.post("/api/auth/register", json={"username": "mette", "password": "hemmelig123"})
    assert other.status_code == 403  # registrering er lukket efter første konto
    with db.get_conn() as conn:
        conn.execute("INSERT INTO users(username,password_hash) VALUES ('mette','pbkdf2$1$00$00')")
        uid = conn.execute("SELECT id FROM users WHERE username='mette'").fetchone()["id"]
    from app.auth import create_session
    h = {"Authorization": f"Bearer {create_session(uid)}"}
    assert client.get(f"/api/projects/{p['id']}/tasks", headers=h).status_code == 404
    assert client.patch(f"/api/tasks/{t['id']}", json={"status": "done"}, headers=h).status_code == 404
    assert client.delete(f"/api/tasks/{t['id']}", headers=h).status_code == 404
