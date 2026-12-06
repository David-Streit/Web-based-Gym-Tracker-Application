"""Server-side sessions (08A pattern).

The browser only gets a random session id in an HttpOnly cookie. Everything
else (who is signed in, the CSRF token, flash messages) stays on the server.

Kept in memory like the course example: sessions are lost on restart and this
only works with a single server process. A shared store (DB/Redis) would be
needed before a multi-process deployment.
"""
from __future__ import annotations

import os
import secrets
import time
from dataclasses import dataclass, field

SESSION_COOKIE = "gym_session"
SESSION_TTL_SECONDS = 8 * 60 * 60
# Set COOKIE_SECURE=1 when the app is served over HTTPS.
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"


@dataclass
class Session:
    id: str
    csrf: str
    expires_at: float
    user_id: int | None = None
    flashes: list[tuple[str, str]] = field(default_factory=list)


class SessionStore:
    def __init__(self, ttl_seconds: int = SESSION_TTL_SECONDS):
        self._sessions: dict[str, Session] = {}
        self.ttl_seconds = ttl_seconds

    def create(self, user_id: int | None = None) -> Session:
        s = Session(
            id=secrets.token_urlsafe(32),
            csrf=secrets.token_urlsafe(32),
            expires_at=time.time() + self.ttl_seconds,
            user_id=user_id,
        )
        self._sessions[s.id] = s
        return s

    def get(self, session_id: str | None) -> Session | None:
        if not session_id:
            return None
        s = self._sessions.get(session_id)
        if s is None:
            return None
        if s.expires_at < time.time():
            self.delete(session_id)
            return None
        return s

    def delete(self, session_id: str | None) -> None:
        if session_id:
            self._sessions.pop(session_id, None)

    def clear(self) -> None:
        self._sessions.clear()


browser_sessions = SessionStore()
# Opaque bearer tokens for the REST API (POST /api/auth/token).
api_tokens = SessionStore()
