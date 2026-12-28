from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity.domain.entities import ROLE_RANK, Role
from app.modules.identity.domain.services import hash_password, make_token, verify_password
from app.modules.identity.infrastructure.models import MembershipRow, UserRow
from app.shared.config import get_settings


def create_user(s: Session, email: str, name: str, password: str) -> UserRow:
    user = s.scalar(select(UserRow).where(UserRow.email == email))
    if user:
        return user
    user = UserRow(email=email, name=name, password_hash=hash_password(password))
    s.add(user)
    s.commit()
    return user


def grant(s: Session, user_id: int, project_id: int, role: Role) -> None:
    row = s.scalar(select(MembershipRow).where(MembershipRow.user_id == user_id, MembershipRow.project_id == project_id))
    if row:
        row.role = role.value
    else:
        s.add(MembershipRow(user_id=user_id, project_id=project_id, role=role.value))
    s.commit()


def login(s: Session, email: str, password: str) -> dict | None:
    user = s.scalar(select(UserRow).where(UserRow.email == email.lower().strip()))
    if not user or not verify_password(user.password_hash, password):
        return None
    return issue_tokens(user.id)


def issue_tokens(user_id: int) -> dict:
    st = get_settings()
    return {
        "access_token": make_token(user_id, "access", st.jwt_secret, timedelta(minutes=st.access_token_minutes)),
        "refresh_token": make_token(user_id, "refresh", st.jwt_secret, timedelta(days=st.refresh_token_days)),
        "token_type": "bearer",
    }


def role_in(s: Session, user_id: int, project_id: int) -> Role | None:
    row = s.scalar(select(MembershipRow).where(MembershipRow.user_id == user_id, MembershipRow.project_id == project_id))
    return Role(row.role) if row else None


def has_role(s: Session, user_id: int, project_id: int, minimum: Role) -> bool:
    role = role_in(s, user_id, project_id)
    return role is not None and ROLE_RANK[role] >= ROLE_RANK[minimum]


def project_ids_of(s: Session, user_id: int) -> list[int]:
    return list(s.scalars(select(MembershipRow.project_id).where(MembershipRow.user_id == user_id)))
