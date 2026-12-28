from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import jwt

from app.modules.identity.api import current_user, project_access
from app.modules.identity.application.commands import (
    add_member,
    change_password,
    change_role,
    issue_tokens,
    login,
    members,
    remove_member,
)
from app.modules.identity.domain.entities import Role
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


class PasswordIn(BaseModel):
    old_password: str
    new_password: str


@router.post("/password")
def post_password(body: PasswordIn, user=Depends(current_user), s: Session = Depends(get_session)):
    try:
        change_password(s, user.id, body.old_password, body.new_password)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"ok": True}


members_router = APIRouter(prefix="/api/projects/{project_id}/members", tags=["members"])


class MemberIn(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    name: str = Field(default="", max_length=120)
    role: Role
    password: str | None = None


class RoleIn(BaseModel):
    role: Role


@members_router.get("")
def list_members(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return members(s, project_id)


@members_router.post("")
def post_member(project_id: int, body: MemberIn, user=Depends(project_access(Role.OWNER)), s: Session = Depends(get_session)):
    try:
        add_member(s, project_id, body.email, body.name, body.role.value, body.password)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return members(s, project_id)


@members_router.patch("/{user_id}")
def patch_member(project_id: int, user_id: int, body: RoleIn, user=Depends(project_access(Role.OWNER)), s: Session = Depends(get_session)):
    try:
        change_role(s, project_id, user_id, body.role.value)
    except KeyError:
        raise HTTPException(404, "Учасника не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return members(s, project_id)


@members_router.delete("/{user_id}")
def delete_member(project_id: int, user_id: int, user=Depends(project_access(Role.OWNER)), s: Session = Depends(get_session)):
    try:
        remove_member(s, project_id, user_id)
    except KeyError:
        raise HTTPException(404, "Учасника не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return members(s, project_id)
