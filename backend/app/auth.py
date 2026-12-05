"""Login og sessioner. PBKDF2 fra stdlib — ingen native bcrypt-build i Termux."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException

from .db import get_conn

SESSION_DAYS = int(os.environ.get("PS_SESSION_DAYS", "30"))
ITERATIONS = 260_000

# Efter så mange fejlede forsøg på samme brugernavn inden for vinduet låses login
# midlertidigt. Tælleren nulstilles ved et vellykket login og når vinduet udløber.
LOGIN_MAX_ATTEMPTS = max(1, int(os.environ.get("PS_LOGIN_MAX_ATTEMPTS", "5")))
LOGIN_WINDOW_MINUTES = max(1, int(os.environ.get("PS_LOGIN_WINDOW_MINUTES", "15")))


class TooManyAttempts(Exception):
    """Login er låst midlertidigt efter for mange fejlede forsøg."""

    def __init__(self, retry_after: int) -> None:
        self.retry_after = max(1, int(retry_after))
        super().__init__(too_many_attempts_message(self.retry_after))


def too_many_attempts_message(seconds: int) -> str:
    minutes = max(1, (seconds + 59) // 60)
    return f"For mange loginforsøg — prøv igen om {minutes} minutter"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2${ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt_hex, hash_hex = stored.split("$")
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iters))
    return hmac.compare_digest(dk.hex(), hash_hex)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _purge_expired(conn, now: datetime) -> int:
    return conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now.isoformat(),)).rowcount


def purge_expired_sessions() -> int:
    """Slet sessioner, der er udløbet. Returnerer antallet af slettede rækker."""
    with get_conn() as conn:
        return _purge_expired(conn, _now())


def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = _now()
    expires = (now + timedelta(days=SESSION_DAYS)).isoformat()
    with get_conn() as conn:
        _purge_expired(conn, now)
        conn.execute("INSERT INTO sessions(token, user_id, expires_at) VALUES (?,?,?)", (token, user_id, expires))
    return token


def delete_session(token: str) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


def ensure_login_allowed(username: str) -> None:
    """Rejs TooManyAttempts, hvis brugernavnet er låst i det aktuelle vindue.

    Tælleren gælder også ukendte brugernavne, så et 429 ikke afslører, om kontoen findes.
    """
    now = _now()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT failures, first_at FROM login_attempts WHERE username = ?", (username,)
        ).fetchone()
    if not row:
        return
    first = datetime.fromisoformat(row["first_at"])
    if now - first >= timedelta(minutes=LOGIN_WINDOW_MINUTES):
        return
    if row["failures"] >= LOGIN_MAX_ATTEMPTS:
        raise TooManyAttempts(int((first + timedelta(minutes=LOGIN_WINDOW_MINUTES) - now).total_seconds()))


def register_failed_login(username: str) -> None:
    """Tæl et fejlet forsøg. Forsøg ældre end vinduet startes forfra."""
    now = _now()
    cutoff = (now - timedelta(minutes=LOGIN_WINDOW_MINUTES)).isoformat()
    with get_conn() as conn:
        conn.execute("DELETE FROM login_attempts WHERE last_at < ?", (cutoff,))
        conn.execute(
            """INSERT INTO login_attempts(username, failures, first_at, last_at) VALUES (?,1,?,?)
               ON CONFLICT(username) DO UPDATE SET
                   failures = CASE WHEN login_attempts.first_at < ? THEN 1
                                   ELSE login_attempts.failures + 1 END,
                   first_at = CASE WHEN login_attempts.first_at < ? THEN excluded.first_at
                                   ELSE login_attempts.first_at END,
                   last_at = excluded.last_at""",
            (username, now.isoformat(), now.isoformat(), cutoff, cutoff),
        )


def clear_login_attempts(username: str) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM login_attempts WHERE username = ?", (username,))


def current_user(authorization: str = Header(default="")) -> dict:
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Mangler login")
    token = authorization[7:].strip()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT u.id, u.username, s.expires_at FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ?",
            (token,),
        ).fetchone()
    if not row:
        raise HTTPException(401, "Session udløbet — log ind igen")
    if row["expires_at"] < _now().isoformat():
        delete_session(token)  # ryd op med det samme i stedet for at gemme rækken
        raise HTTPException(401, "Session udløbet — log ind igen")
    return {"id": row["id"], "username": row["username"], "token": token}


CurrentUser = Depends(current_user)
