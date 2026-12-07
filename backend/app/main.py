"""Projektstyring API — FastAPI + SQLite. Kører på PC, server eller Termux."""
import csv
import io
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .auth import (CurrentUser, TooManyAttempts, clear_login_attempts, create_session, delete_session,
                   ensure_login_allowed, hash_password, purge_expired_sessions, register_failed_login,
                   verify_password)
from .db import get_conn, health_status, init_db
from .schemas import (ActiveTimerOut, HealthOut, HoursReportOut, MeOut, ProjectListOut, ProjectOut,
                      SetupOut, StoppedOut, SummaryOut, TaskOut, TimeLogListOut, TokenOut)

app = FastAPI(title="Projektstyring API", version="0.2.0")

origins = [o for o in os.environ.get("PS_CORS_ORIGINS", "").split(",") if o]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def _startup() -> None:
    init_db()
    purge_expired_sessions()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def rows(cur) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


# ---------- Modeller ----------
class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=200)


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    color: str = "#6366f1"


class ProjectPatch(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    color: Optional[str] = None
    archived: Optional[bool] = None


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    status: Literal["todo", "doing", "done"] = "todo"
    due_date: Optional[str] = None


class TaskPatch(BaseModel):
    title: Optional[str] = None
    status: Optional[Literal["todo", "doing", "done"]] = None
    due_date: Optional[str] = None


class TimerStart(BaseModel):
    project_id: int
    task_id: Optional[int] = None
    note: str = ""


class TimeLogIn(BaseModel):
    """En manuel tidsregistrering — fx en timer, der blev glemt at starte."""
    project_id: int
    task_id: Optional[int] = None
    started_at: str
    stopped_at: str
    note: str = ""


class TimeLogPatch(BaseModel):
    task_id: Optional[int] = None
    started_at: Optional[str] = None
    stopped_at: Optional[str] = None
    note: Optional[str] = None


# ---------- Hjælpere ----------
def own_project(conn, project_id: int, user_id: int) -> dict:
    row = conn.execute("SELECT * FROM projects WHERE id=? AND owner_id=?", (project_id, user_id)).fetchone()
    if not row:
        raise HTTPException(404, "Projekt ikke fundet")
    return dict(row)


def own_task(conn, task_id: int, user_id: int) -> dict:
    row = conn.execute(
        "SELECT t.* FROM tasks t JOIN projects p ON p.id=t.project_id WHERE t.id=? AND p.owner_id=?",
        (task_id, user_id),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Opgave ikke fundet")
    return dict(row)


def own_log(conn, log_id: int, user_id: int) -> dict:
    row = conn.execute(
        """SELECT l.*, p.name AS project_name, p.color AS project_color, t.title AS task_title
           FROM time_logs l JOIN projects p ON p.id=l.project_id LEFT JOIN tasks t ON t.id=l.task_id
           WHERE l.id=? AND l.user_id=?""",
        (log_id, user_id)).fetchone()
    if not row:
        raise HTTPException(404, "Tidslog ikke fundet")
    return dict(row)


def parse_ts(value: str, field: str) -> str:
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(400, f"{field} skal være en ISO 8601-dato")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def checked_interval(started_at: str, stopped_at: str) -> tuple[str, str]:
    start = parse_ts(started_at, "started_at")
    stop = parse_ts(stopped_at, "stopped_at")
    if stop < start:
        raise HTTPException(400, "stopped_at kan ikke ligge før started_at")
    return start, stop


def log_seconds(log: dict) -> int:
    start = datetime.fromisoformat(log["started_at"])
    end = datetime.fromisoformat(log["stopped_at"]) if log["stopped_at"] else datetime.now(timezone.utc)
    return max(0, int((end - start).total_seconds()))


def log_with_seconds(conn, log_id: int, user_id: int) -> dict:
    log = own_log(conn, log_id, user_id)
    log["seconds"] = log_seconds(log)
    return log


# ---------- System ----------
@app.get("/api/health", responses={
    200: {"model": HealthOut, "description": "Databasen kan læses, og skemaet matcher koden"},
    503: {"model": HealthOut, "description": "Databasen eller skemaet er ikke klar"},
})
def health():
    """Readiness uden login: 200 kun når databasen kan læses og skemaet matcher koden."""
    status = health_status()
    return JSONResponse(
        status_code=200 if status["ok"] else 503,
        content={
            "ok": status["ok"],
            "time": now_iso(),
            "schema_version": status["schema_version"],
            "expected_schema_version": status["expected_schema_version"],
            "database": status["problem"] or "ok",
        },
    )


# ---------- Auth ----------
@app.post("/api/auth/register", status_code=201, response_model=TokenOut)
def register(body: Credentials):
    with get_conn() as conn:
        has_users = conn.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        if has_users and os.environ.get("PS_ALLOW_REGISTER") != "1":
            raise HTTPException(403, "Registrering er lukket")
        try:
            cur = conn.execute("INSERT INTO users(username, password_hash) VALUES (?,?)",
                               (body.username, hash_password(body.password)))
        except Exception:
            raise HTTPException(409, "Brugernavn findes allerede")
        uid = cur.lastrowid
    return {"token": create_session(uid), "username": body.username}


@app.post("/api/auth/login", response_model=TokenOut)
def login(body: Credentials):
    try:
        ensure_login_allowed(body.username)
    except TooManyAttempts as exc:
        raise HTTPException(429, str(exc), headers={"Retry-After": str(exc.retry_after)})
    with get_conn() as conn:
        row = conn.execute("SELECT id, password_hash FROM users WHERE username=?", (body.username,)).fetchone()
    if not row or not verify_password(body.password, row["password_hash"]):
        register_failed_login(body.username)
        raise HTTPException(401, "Forkert brugernavn eller adgangskode")
    clear_login_attempts(body.username)
    return {"token": create_session(row["id"]), "username": body.username}


@app.get("/api/auth/setup", response_model=SetupOut)
def setup_needed():
    with get_conn() as conn:
        return {"needs_setup": conn.execute("SELECT 1 FROM users LIMIT 1").fetchone() is None}


@app.post("/api/auth/logout", status_code=204)
def logout(user=CurrentUser):
    delete_session(user["token"])


@app.get("/api/auth/me", response_model=MeOut)
def me(user=CurrentUser):
    return {"id": user["id"], "username": user["username"]}


# ---------- Projekter ----------
@app.get("/api/projects", response_model=list[ProjectListOut])
def list_projects(include_archived: bool = False, user=CurrentUser):
    q = """SELECT p.*,
             (SELECT COUNT(*) FROM tasks t WHERE t.project_id=p.id) AS task_count,
             (SELECT COUNT(*) FROM tasks t WHERE t.project_id=p.id AND t.status='done') AS done_count,
             (SELECT COALESCE(SUM(strftime('%s', COALESCE(l.stopped_at, ?)) - strftime('%s', l.started_at)),0)
                FROM time_logs l WHERE l.project_id=p.id) AS total_seconds
           FROM projects p WHERE p.owner_id=?"""
    if not include_archived:
        q += " AND p.archived=0"
    with get_conn() as conn:
        return rows(conn.execute(q + " ORDER BY p.created_at DESC", (now_iso(), user["id"])))


@app.post("/api/projects", status_code=201, response_model=ProjectOut)
def create_project(body: ProjectIn, user=CurrentUser):
    with get_conn() as conn:
        cur = conn.execute("INSERT INTO projects(owner_id,name,description,color) VALUES (?,?,?,?)",
                           (user["id"], body.name, body.description, body.color))
        return own_project(conn, cur.lastrowid, user["id"])


@app.patch("/api/projects/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, body: ProjectPatch, user=CurrentUser):
    data = body.model_dump(exclude_none=True)
    with get_conn() as conn:
        own_project(conn, project_id, user["id"])
        if data:
            sets = ", ".join(f"{k}=?" for k in data)
            conn.execute(f"UPDATE projects SET {sets} WHERE id=?", (*data.values(), project_id))
        return own_project(conn, project_id, user["id"])


@app.delete("/api/projects/{project_id}", status_code=204)
def delete_project(project_id: int, user=CurrentUser):
    with get_conn() as conn:
        own_project(conn, project_id, user["id"])
        conn.execute("DELETE FROM projects WHERE id=?", (project_id,))


# ---------- Opgaver ----------
@app.get("/api/projects/{project_id}/tasks", response_model=list[TaskOut])
def list_tasks(project_id: int, user=CurrentUser):
    with get_conn() as conn:
        own_project(conn, project_id, user["id"])
        return rows(conn.execute(
            "SELECT * FROM tasks WHERE project_id=? ORDER BY CASE status WHEN 'doing' THEN 0 WHEN 'todo' THEN 1 ELSE 2 END, created_at",
            (project_id,)))


@app.post("/api/projects/{project_id}/tasks", status_code=201, response_model=TaskOut)
def create_task(project_id: int, body: TaskIn, user=CurrentUser):
    with get_conn() as conn:
        own_project(conn, project_id, user["id"])
        cur = conn.execute("INSERT INTO tasks(project_id,title,status,due_date) VALUES (?,?,?,?)",
                           (project_id, body.title, body.status, body.due_date))
        return own_task(conn, cur.lastrowid, user["id"])


@app.patch("/api/tasks/{task_id}", response_model=TaskOut)
def update_task(task_id: int, body: TaskPatch, user=CurrentUser):
    data = body.model_dump(exclude_none=True)
    with get_conn() as conn:
        own_task(conn, task_id, user["id"])
        if data:
            sets = ", ".join(f"{k}=?" for k in data)
            conn.execute(f"UPDATE tasks SET {sets}, updated_at=? WHERE id=?", (*data.values(), now_iso(), task_id))
        return own_task(conn, task_id, user["id"])


@app.delete("/api/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, user=CurrentUser):
    with get_conn() as conn:
        own_task(conn, task_id, user["id"])
        conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))


# ---------- Timere ----------
def _active(conn, user_id: int):
    row = conn.execute(
        """SELECT l.*, p.name AS project_name, p.color AS project_color, t.title AS task_title
           FROM time_logs l JOIN projects p ON p.id=l.project_id LEFT JOIN tasks t ON t.id=l.task_id
           WHERE l.user_id=? AND l.stopped_at IS NULL""", (user_id,)).fetchone()
    return dict(row) if row else None


@app.get("/api/timers/active", response_model=ActiveTimerOut)
def active_timer(user=CurrentUser):
    with get_conn() as conn:
        return {"active": _active(conn, user["id"]), "server_time": now_iso()}


@app.post("/api/timers/start", status_code=201, response_model=ActiveTimerOut)
def start_timer(body: TimerStart, user=CurrentUser):
    with get_conn() as conn:
        own_project(conn, body.project_id, user["id"])
        if body.task_id is not None:
            task = own_task(conn, body.task_id, user["id"])
            if task["project_id"] != body.project_id:
                raise HTTPException(400, "Opgaven hører ikke til projektet")
        # Kun én aktiv timer ad gangen — stop den forrige automatisk
        conn.execute("UPDATE time_logs SET stopped_at=? WHERE user_id=? AND stopped_at IS NULL", (now_iso(), user["id"]))
        conn.execute("INSERT INTO time_logs(user_id,project_id,task_id,started_at,note) VALUES (?,?,?,?,?)",
                     (user["id"], body.project_id, body.task_id, now_iso(), body.note))
        if body.task_id is not None:
            conn.execute("UPDATE tasks SET status='doing', updated_at=? WHERE id=? AND status='todo'", (now_iso(), body.task_id))
        return {"active": _active(conn, user["id"]), "server_time": now_iso()}


@app.post("/api/timers/stop", response_model=StoppedOut)
def stop_timer(user=CurrentUser):
    with get_conn() as conn:
        active = _active(conn, user["id"])
        if not active:
            raise HTTPException(409, "Ingen aktiv timer")
        conn.execute("UPDATE time_logs SET stopped_at=? WHERE id=?", (now_iso(), active["id"]))
        log = dict(conn.execute("SELECT * FROM time_logs WHERE id=?", (active["id"],)).fetchone())
        return {"stopped": log}


@app.get("/api/timelogs", response_model=list[TimeLogListOut])
def list_timelogs(project_id: Optional[int] = None, days: int = 7, user=CurrentUser):
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    q = """SELECT l.*, p.name AS project_name, p.color AS project_color, t.title AS task_title,
             strftime('%s', COALESCE(l.stopped_at, ?)) - strftime('%s', l.started_at) AS seconds
           FROM time_logs l JOIN projects p ON p.id=l.project_id LEFT JOIN tasks t ON t.id=l.task_id
           WHERE l.user_id=? AND l.started_at >= ?"""
    params: list = [now_iso(), user["id"], since]
    if project_id is not None:
        q += " AND l.project_id=?"
        params.append(project_id)
    with get_conn() as conn:
        return rows(conn.execute(q + " ORDER BY l.started_at DESC LIMIT 500", params))


@app.delete("/api/timelogs/{log_id}", status_code=204)
def delete_timelog(log_id: int, user=CurrentUser):
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM time_logs WHERE id=? AND user_id=?", (log_id, user["id"]))
        if cur.rowcount == 0:
            raise HTTPException(404, "Tidslog ikke fundet")


@app.post("/api/timelogs", status_code=201, response_model=TimeLogListOut)
def create_timelog(body: TimeLogIn, user=CurrentUser):
    """Tilføj en afsluttet tidsregistrering manuelt."""
    start, stop = checked_interval(body.started_at, body.stopped_at)
    with get_conn() as conn:
        own_project(conn, body.project_id, user["id"])
        if body.task_id is not None:
            task = own_task(conn, body.task_id, user["id"])
            if task["project_id"] != body.project_id:
                raise HTTPException(400, "Opgaven hører ikke til projektet")
        cur = conn.execute(
            "INSERT INTO time_logs(user_id,project_id,task_id,started_at,stopped_at,note,updated_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (user["id"], body.project_id, body.task_id, start, stop, body.note, now_iso()))
        return log_with_seconds(conn, cur.lastrowid, user["id"])


@app.patch("/api/timelogs/{log_id}", response_model=TimeLogListOut)
def update_timelog(log_id: int, body: TimeLogPatch, user=CurrentUser):
    """Ret en tidsregistrering — fx et forkert start- eller sluttidspunkt."""
    data = body.model_dump(exclude_none=True)
    with get_conn() as conn:
        log = own_log(conn, log_id, user["id"])
        if data.get("task_id") is not None:
            task = own_task(conn, data["task_id"], user["id"])
            if task["project_id"] != log["project_id"]:
                raise HTTPException(400, "Opgaven hører ikke til projektet")
        start = parse_ts(data["started_at"], "started_at") if "started_at" in data else log["started_at"]
        stop = parse_ts(data["stopped_at"], "stopped_at") if "stopped_at" in data else log["stopped_at"]
        if stop and stop < start:
            raise HTTPException(400, "stopped_at kan ikke ligge før started_at")
        if data:
            data["started_at"] = start
            if stop:
                data["stopped_at"] = stop
            sets = ", ".join(f"{k}=?" for k in data)
            conn.execute(f"UPDATE time_logs SET {sets}, updated_at=? WHERE id=?",
                         (*data.values(), now_iso(), log_id))
        return log_with_seconds(conn, log_id, user["id"])


def report_period_sql(period: str) -> str:
    if period == "month":
        return "strftime('%Y-%m', l.started_at)"
    return "date(l.started_at, 'weekday 0', '-6 days')"  # mandag i ugen


def hours_rows(period: str, project_id: Optional[int], user_id: int) -> list[dict]:
    q = f"""SELECT l.project_id, p.name AS project_name, p.color AS project_color,
                   {report_period_sql(period)} AS period,
                   SUM(MAX(0, strftime('%s', COALESCE(l.stopped_at, ?)) - strftime('%s', l.started_at))) AS seconds
            FROM time_logs l JOIN projects p ON p.id=l.project_id
            WHERE l.user_id=?"""
    params: list = [now_iso(), user_id]
    if project_id is not None:
        q += " AND l.project_id=?"
        params.append(project_id)
    q += " GROUP BY l.project_id, period ORDER BY period DESC, p.name COLLATE NOCASE"
    with get_conn() as conn:
        out = rows(conn.execute(q, params))
    for row in out:
        row["seconds"] = int(row["seconds"] or 0)
        row["hours"] = round(row["seconds"] / 3600, 2)
    return out


@app.get("/api/reports/hours", response_model=HoursReportOut)
def hours_report(period: Literal["week", "month"] = "week", project_id: Optional[int] = None, user=CurrentUser):
    """Timer pr. projekt pr. uge (mandag) eller pr. måned."""
    return {"period": period, "rows": hours_rows(period, project_id, user["id"])}


@app.get("/api/reports/hours.csv", response_class=Response, responses={
    200: {"content": {"text/csv": {"schema": {"type": "string"}}},
          "description": "CSV med kolonnerne projekt,periode,timer,sekunder"},
})
def hours_report_csv(period: Literal["week", "month"] = "week", project_id: Optional[int] = None, user=CurrentUser):
    """Samme tal som /api/reports/hours, som CSV til regneark."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["projekt", "periode", "timer", "sekunder"])
    for row in hours_rows(period, project_id, user["id"]):
        writer.writerow([row["project_name"], row["period"], f"{row['hours']:.2f}", row["seconds"]])
    filename = f"projektstyring-timer-{period}.csv"
    return Response(content=buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename=\"{filename}\"'})


@app.get("/api/stats/summary", response_model=SummaryOut)
def summary(user=CurrentUser):
    now = datetime.now(timezone.utc)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week = today - timedelta(days=today.weekday())
    q = """SELECT COALESCE(SUM(strftime('%s', COALESCE(stopped_at, ?)) - strftime('%s', started_at)),0)
           FROM time_logs WHERE user_id=? AND started_at >= ?"""
    with get_conn() as conn:
        t = conn.execute(q, (now_iso(), user["id"], today.isoformat())).fetchone()[0]
        w = conn.execute(q, (now_iso(), user["id"], week.isoformat())).fetchone()[0]
        open_tasks = conn.execute(
            "SELECT COUNT(*) FROM tasks t JOIN projects p ON p.id=t.project_id WHERE p.owner_id=? AND t.status!='done'",
            (user["id"],)).fetchone()[0]
    return {"today_seconds": t, "week_seconds": w, "open_tasks": open_tasks}


# ---------- Frontend ----------
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
