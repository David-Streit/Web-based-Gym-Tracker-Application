"""Server-assigned roles and permissions (08A pattern).

The role comes from the database (users.is_admin), never from the browser.
Pages and API routes check a permission BEFORE they call a service.
"""
from __future__ import annotations

from dataclasses import dataclass

from services.auth_service import AuthService

LOG_WORKOUTS = "workouts:log"
TRACK_BODYWEIGHT = "bodyweight:track"
MANAGE_USERS = "users:manage"

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "user": frozenset({LOG_WORKOUTS, TRACK_BODYWEIGHT}),
    # Admins do not track workouts or bodyweight themselves (rule from the Advanced Programming version).
    # They look up normal users and manage (delete / correct) their entries.
    "admin": frozenset({MANAGE_USERS}),
}


@dataclass(frozen=True)
class Principal:
    id: int
    username: str
    role: str
    permissions: frozenset[str]


_auth = AuthService()


def principal_for(user_id: int | None) -> Principal | None:
    if user_id is None:
        return None
    user = _auth.get_user_by_id(user_id)
    if user is None:
        return None
    role = "admin" if user["is_admin"] else "user"
    return Principal(user["id"], user["username"], role, ROLE_PERMISSIONS[role])
