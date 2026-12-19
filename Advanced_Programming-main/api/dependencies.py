"""REST API authentication and permissions.

The API works independently of the web pages: a client first gets an opaque
bearer token from POST /api/auth/token, then sends it as
`Authorization: Bearer <token>`.

    no / invalid token          -> 401
    signed in, missing permission -> 403
    another user's workout      -> 404 (enforced in WorkoutService)
"""
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from services.permissions import LOG_WORKOUTS, MANAGE_USERS, Principal, principal_for
from web.sessions import api_tokens

# tokenUrl makes the "Authorize" button in Swagger (/docs) work.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


def current_principal(token: Annotated[str | None, Depends(oauth2_scheme)]) -> Principal:
    stored = api_tokens.get(token)
    principal = principal_for(stored.user_id) if stored else None
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return principal


def current_user_id(principal: Annotated[Principal, Depends(current_principal)]) -> int:
    """Signed-in user who may log workouts. Checked before any service call."""
    if LOG_WORKOUTS not in principal.permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin accounts cannot track workouts",
        )
    return principal.id


def current_admin_id(principal: Annotated[Principal, Depends(current_principal)]) -> int:
    """Signed-in admin. Normal users get 403 before AdminService is called."""
    if MANAGE_USERS not in principal.permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin rights required",
        )
    return principal.id
