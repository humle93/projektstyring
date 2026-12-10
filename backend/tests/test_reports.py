"""Timer pr. projekt pr. uge og måned, med CSV-eksport."""
DATE = {"Authorization": "x"}


def _entry(client, auth, project_id, start, stop, **extra):
    r = client.post("/api/timelogs", json={"project_id": project_id, "started_at": start,
                                           "stopped_at": stop, **extra}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def test_weekly_report_groups_by_project_and_monday(client, auth):
    a = client.post("/api/projects", json={"name": "Steamgears"}, headers=auth).json()
    b = client.post("/api/projects", json={"name": "Brygguiden"}, headers=auth).json()
    _entry(client, auth, a["id"], "2026-11-30T09:00:00+00:00", "2026-11-30T10:00:00+00:00")
    _entry(client, auth, a["id"], "2026-12-01T09:00:00+00:00", "2026-12-01T11:30:00+00:00")
    _entry(client, auth, b["id"], "2026-12-07T09:00:00+00:00", "2026-12-07T09:30:00+00:00")

    r = client.get("/api/reports/hours?period=week", headers=auth)
    assert r.status_code == 200
    rows = r.json()["rows"]
    assert [(x["period"], x["project_name"], x["seconds"], x["hours"]) for x in rows] == [
        ("2026-12-07", "Brygguiden", 1800, 0.5),
        ("2026-11-30", "Steamgears", 12600, 3.5),
    ]


def test_monthly_report_groups_by_month(client, auth):
    a = client.post("/api/projects", json={"name": "Steamgears"}, headers=auth).json()
    _entry(client, auth, a["id"], "2026-11-30T09:00:00+00:00", "2026-11-30T10:00:00+00:00")
    _entry(client, auth, a["id"], "2026-12-01T09:00:00+00:00", "2026-12-01T11:30:00+00:00")

    rows = client.get("/api/reports/hours?period=month", headers=auth).json()["rows"]
    assert [(x["period"], x["hours"]) for x in rows] == [("2026-12", 2.5), ("2026-11", 1.0)]


def test_report_can_be_filtered_by_project(client, auth):
    a = client.post("/api/projects", json={"name": "A"}, headers=auth).json()
    b = client.post("/api/projects", json={"name": "B"}, headers=auth).json()
    _entry(client, auth, a["id"], "2026-12-01T09:00:00+00:00", "2026-12-01T10:00:00+00:00")
    _entry(client, auth, b["id"], "2026-12-01T09:00:00+00:00", "2026-12-01T12:00:00+00:00")
    rows = client.get(f"/api/reports/hours?period=week&project_id={b['id']}", headers=auth).json()["rows"]
    assert [(x["project_name"], x["hours"]) for x in rows] == [("B", 3.0)]


def test_report_ignores_other_users(client, auth, project):
    _entry(client, auth, project["id"], "2026-12-01T09:00:00+00:00", "2026-12-01T10:00:00+00:00")
    assert client.get("/api/reports/hours", headers={"Authorization": "Bearer nej"}).status_code == 401


def test_csv_export_has_header_rows_and_download_name(client, auth, project):
    _entry(client, auth, project["id"], "2026-11-30T09:00:00+00:00", "2026-11-30T10:00:00+00:00")
    r = client.get("/api/reports/hours.csv?period=month", headers=auth)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment; filename=\"projektstyring-timer-month.csv\"" == r.headers["content-disposition"]
    lines = r.text.strip().splitlines()
    assert lines[0] == "projekt,periode,timer,sekunder"
    assert lines[1] == "Steamgears,2026-11,1.00,3600"


def test_csv_quotes_project_names_with_commas(client, auth):
    p = client.post("/api/projects", json={"name": "Steamgears, EU"}, headers=auth).json()
    _entry(client, auth, p["id"], "2026-11-30T09:00:00+00:00", "2026-11-30T10:00:00+00:00")
    text = client.get("/api/reports/hours.csv?period=month", headers=auth).text
    assert '"Steamgears, EU",2026-11,1.00,3600' in text
