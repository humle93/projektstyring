"""Pydantic-modeller for hvert JSON-svar.

Modellerne er ikke kun dokumentation: ``response_model`` på ruterne gør dem til
kontrakten, FastAPI validerer hvert svar imod dem, og feltnavnene ender i
``/openapi.json``. Dermed kan ``backend/tests/test_api_fields.py`` sammenligne
eksemplerne i ``docs/api-spec.md`` med skemaet på feltniveau.
"""
from typing import Literal, Optional

from pydantic import BaseModel


class HealthOut(BaseModel):
    """Readiness-svar fra /api/health — både 200 og 503 har samme felter."""
    ok: bool
    time: str
    schema_version: int
    expected_schema_version: int
    database: str


class TokenOut(BaseModel):
    token: str
    username: str


class SetupOut(BaseModel):
    needs_setup: bool


class MeOut(BaseModel):
    id: int
    username: str


class ProjectOut(BaseModel):
    """Et projekt som det ligger i tabellen (uden tællere)."""
    id: int
    owner_id: int
    name: str
    description: Optional[str] = None
    color: Optional[str] = None
    archived: int
    created_at: Optional[str] = None


class ProjectListOut(ProjectOut):
    """Projektet i listen, med opgaveantal og samlet tid."""
    task_count: int
    done_count: int
    total_seconds: int


class TaskOut(BaseModel):
    id: int
    project_id: int
    title: str
    status: Literal["todo", "doing", "done"]
    due_date: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class TimeLogOut(BaseModel):
    """En tidslog-række, som den ligger i tabellen."""
    id: int
    user_id: int
    project_id: int
    task_id: Optional[int] = None
    started_at: str
    stopped_at: Optional[str] = None
    note: Optional[str] = None
    updated_at: Optional[str] = None


class TimeLogDetailOut(TimeLogOut):
    """Tidslog med projekt- og opgavenavn fra joinet."""
    project_name: str
    project_color: Optional[str] = None
    task_title: Optional[str] = None


class TimeLogListOut(TimeLogDetailOut):
    """Tidslog i listen, med beregnet varighed."""
    seconds: int


class ActiveTimerOut(BaseModel):
    active: Optional[TimeLogDetailOut] = None
    server_time: str


class StoppedOut(BaseModel):
    stopped: TimeLogOut


class HoursRowOut(BaseModel):
    project_id: int
    project_name: str
    project_color: Optional[str] = None
    period: str
    seconds: int
    hours: float


class HoursReportOut(BaseModel):
    period: Literal["week", "month"]
    rows: list[HoursRowOut]


class SummaryOut(BaseModel):
    today_seconds: int
    week_seconds: int
    open_tasks: int
