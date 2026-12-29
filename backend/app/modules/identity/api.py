"""Публічний фасад identity: залежності FastAPI для перевірки користувача і доступу до проєкту."""
import jwt
from fastapi import Depends, HTTPException, Path, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.modules.identity.application.commands import create_user, grant, has_role, has_users, members, project_ids_of, role_in
from app.modules.identity.domain.entities import CurrentUser, Role
from app.modules.identity.domain.services import read_token
from app.modules.identity.infrastructure.models import UserRow
from app.shared.config import get_settings
from app.shared.db import get_session

__all__ = ["current_user", "project_access", "Role", "CurrentUser", "create_user", "grant", "has_users", "members", "project_ids_of", "role_in"]

_oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def current_user(token: str = Depends(_oauth2), session: Session = Depends(get_session)) -> CurrentUser:
    try:
        uid = read_token(token, "access", get_settings().jwt_secret)
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Недійсний або прострочений токен")
    user = session.get(UserRow, uid)
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Користувача не знайдено")
    return CurrentUser(user.id, user.email, user.name)


def project_access(minimum: Role = Role.VIEWER):
    """Кожен запит фільтрується за project_id: чужий проєкт недоступний."""

    def dep(
        project_id: int = Path(...),
        user: CurrentUser = Depends(current_user),
        session: Session = Depends(get_session),
    ) -> CurrentUser:
        if not has_role(session, user.id, project_id, minimum):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Немає доступу до цього проєкту")
        return user

    return dep
