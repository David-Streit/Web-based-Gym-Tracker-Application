from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel

from services.auth_service import AuthService
from web.sessions import api_tokens

router = APIRouter(prefix="/api/auth", tags=["Auth"])
auth_service = AuthService()


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post("/token", response_model=Token, responses={401: {"description": "Wrong username or password"}})
def issue_token(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    """Exchange username + password for an opaque bearer token (valid 8 hours)."""
    try:
        user_id = auth_service.login(form.username, form.password)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=api_tokens.create(user_id=user_id).id)
