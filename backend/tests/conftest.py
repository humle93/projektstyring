"""Fælles testopsætning: hver test får sin egen SQLite-database."""
import os
import tempfile
import uuid

os.environ.setdefault("PS_DB_PATH", os.path.join(tempfile.mkdtemp(), "boot.db"))

import pytest
from fastapi.testclient import TestClient

from app import db
from app.auth import create_session, hash_password
from app.main import app


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth(client):
    """Opret en bruger direkte i databasen og returnér Authorization-headere."""
    username = "u" + uuid.uuid4().hex[:10]
    with db.get_conn() as conn:
        cur = conn.execute("INSERT INTO users(username,password_hash) VALUES (?,?)",
                           (username, hash_password("hemmelig123")))
        user_id = cur.lastrowid
    return {"Authorization": f"Bearer {create_session(user_id)}"}


@pytest.fixture
def project(client, auth):
    return client.post("/api/projects", json={"name": "Steamgears"}, headers=auth).json()
