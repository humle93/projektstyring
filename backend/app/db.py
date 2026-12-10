"""SQLite-lag uden ORM — holder afhængigheder små, så det kører i Termux.

Skemaet oprettes af ``SCHEMA``, og ændringer bagefter køres som nummererede migreringer i
``MIGRATIONS``. Hver migrering køres kun én gang pr. database og registreres i
``schema_migrations``, så en gammel database kan opgraderes uden at miste data.
"""
import os
import sqlite3
from contextlib import contextmanager
from typing import Callable

DB_PATH = os.environ.get("PS_DB_PATH", os.path.join(os.path.dirname(__file__), "..", "projektstyring.db"))

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    color TEXT DEFAULT '#6366f1',
    archived INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    status TEXT DEFAULT 'todo' CHECK (status IN ('todo','doing','done')),
    due_date TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS time_logs (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    started_at TEXT NOT NULL,
    stopped_at TEXT,
    note TEXT DEFAULT '',
    updated_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_tasks_project ON tasks(project_id);
CREATE INDEX IF NOT EXISTS idx_logs_user ON time_logs(user_id, stopped_at);
CREATE INDEX IF NOT EXISTS idx_logs_project_started ON time_logs(project_id, started_at);
"""

MIGRATIONS: list[tuple[int, str, Callable]] = []


def migration(version: int, name: str):
    """Registrér en migrering. Funktionen får en åben forbindelse og kører i samme transaktion."""
    def wrap(fn: Callable) -> Callable:
        MIGRATIONS.append((version, name, fn))
        return fn
    return wrap


@migration(1, "time_logs.updated_at")
def _time_logs_updated_at(conn: sqlite3.Connection) -> None:
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(time_logs)")}
    if "updated_at" not in columns:
        conn.execute("ALTER TABLE time_logs ADD COLUMN updated_at TEXT")
    # Retttede rækker får et tidsstempel, så en redigering kan ses.
    conn.execute("UPDATE time_logs SET updated_at = COALESCE(updated_at, stopped_at, started_at)")


@migration(2, "time_logs.one_active_timer_per_user")
def _one_active_timer_per_user(conn: sqlite3.Connection) -> None:
    """Højst én åben tidslog pr. bruger — håndhævet af databasen, ikke kun af appen.

    Gamle databaser kan have flere åbne rækker (fx efter to samtidige start-kald).
    De ældste lukkes på deres egen starttid, så varigheden bliver nul og ingen
    registreringer går tabt, før invarianten håndhæves.
    """
    conn.execute("""
        UPDATE time_logs SET stopped_at = started_at
        WHERE stopped_at IS NULL
          AND id NOT IN (SELECT MAX(id) FROM time_logs WHERE stopped_at IS NULL GROUP BY user_id)
    """)
    # Starter man en ny timer, lukkes den forrige automatisk — også hvis rækken
    # indsættes uden om API'et.
    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS stop_previous_timer
        BEFORE INSERT ON time_logs
        WHEN NEW.stopped_at IS NULL
        BEGIN
            UPDATE time_logs SET stopped_at = NEW.started_at
            WHERE user_id = NEW.user_id AND stopped_at IS NULL;
        END
    """)
    # Sidste værn: databasen afviser to åbne rækker for samme bruger.
    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS uniq_active_timer_per_user
        ON time_logs(user_id) WHERE stopped_at IS NULL
    """)


@migration(3, "login_attempts")
def _login_attempts(conn: sqlite3.Connection) -> None:
    """Fejlede loginforsøg pr. brugernavn, så login kan låses midlertidigt.

    Tælleren holdes pr. brugernavn (også ukendte), så et 429 ikke afslører, om
    kontoen findes. Rækker ældre end vinduet ryddes af auth.register_failed_login.
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS login_attempts (
            username TEXT PRIMARY KEY,
            failures INTEGER NOT NULL DEFAULT 0,
            first_at TEXT NOT NULL,
            last_at TEXT NOT NULL
        )
    """)


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")  # robust på SD-kort/Android
    return conn


@contextmanager
def get_conn():
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def migrate(conn: sqlite3.Connection) -> list[int]:
    """Kør de migreringer, databasen endnu ikke har set. Returnerer de kørte versioner."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT DEFAULT (datetime('now'))
        );
    """)
    done = {row["version"] for row in conn.execute("SELECT version FROM schema_migrations")}
    applied: list[int] = []
    for version, name, fn in sorted(MIGRATIONS, key=lambda m: m[0]):
        if version in done:
            continue
        fn(conn)
        conn.execute("INSERT INTO schema_migrations(version, name) VALUES (?,?)", (version, name))
        applied.append(version)
    return applied


def schema_version() -> int:
    """Højeste migrering, databasen har kørt. 0 hvis databasen er tom eller fra før migreringer."""
    with get_conn() as conn:
        try:
            row = conn.execute("SELECT MAX(version) AS version FROM schema_migrations").fetchone()
        except sqlite3.OperationalError:
            return 0
    return int(row["version"] or 0)

def health_status() -> dict:
    """Kort svar til ``/api/health``: kan databasen læses, og matcher skemaet koden?

    Returnerer altid et svar; ``ok`` er False med en dansk ``problem``-tekst, når
    filen mangler, er korrupt, tom eller har et andet skema end ``MIGRATIONS``.
    Bruges som readiness-tjek, så en halvstartet eller gendannet backend opdages,
    uden at nogen skal logge ind.
    """
    expected = max((version for version, _, _ in MIGRATIONS), default=0)
    try:
        with get_conn() as conn:
            row = conn.execute("SELECT MAX(version) AS version FROM schema_migrations").fetchone()
            version = int((row["version"] if row else 0) or 0)
    except sqlite3.OperationalError as exc:
        if "no such table" in str(exc):
            problem = "databasen er tom (schema_migrations mangler) — start backend igen, så migreringerne kører"
        else:
            problem = f"databasen kan ikke åbnes ({exc})"
        return {"ok": False, "schema_version": 0, "expected_schema_version": expected, "problem": problem}
    except sqlite3.Error as exc:
        return {"ok": False, "schema_version": 0, "expected_schema_version": expected,
                "problem": f"databasen kan ikke læses ({exc})"}
    if version == expected:
        return {"ok": True, "schema_version": version, "expected_schema_version": expected, "problem": None}
    if version < expected:
        problem = f"skema {version}, koden har {expected} — start backend igen, så migreringerne kører"
    else:
        problem = f"skema {version}, men koden kender kun {expected} — gendan en backup fra samme version"
    return {"ok": False, "schema_version": version, "expected_schema_version": expected, "problem": problem}


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        migrate(conn)
