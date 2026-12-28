from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy.orm import Session

import jwt

from app.modules.identity.api import current_user
from app.modules.identity.application.commands import issue_tokens, login
from app.modules.identity.domain.services import read_token
from app.shared.config import get_settings
from app.shared.db import get_session

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RefreshIn(BaseModel):
    refresh_token: str


@router.post("/login")
def login_endpoint(form: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(get_session)):
    tokens = login(session, form.username, form.password)
    if not tokens:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неправильний email або пароль")
    return tokens


@router.post("/refresh")
def refresh(body: RefreshIn):
    try:
        uid = read_token(body.refresh_token, "refresh", get_settings().jwt_secret)
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Недійсний refresh-токен")
    return issue_tokens(uid)


@router.get("/me")
def me(user=Depends(current_user)):
    return {"id": user.id, "email": user.email, "name": user.name}
