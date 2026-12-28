from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity.domain.entities import ROLE_RANK, Role
from app.modules.identity.domain.services import hash_password, make_token, verify_password
from app.modules.identity.infrastructure.models import MembershipRow, UserRow
from app.shared.config import get_settings


def has_users(s: Session) -> bool:
    return s.scalar(select(UserRow.id).limit(1)) is not None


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


MIN_PASSWORD = 10


def members(s: Session, project_id: int) -> list[dict]:
    rows = s.execute(select(UserRow, MembershipRow.role).join(MembershipRow, MembershipRow.user_id == UserRow.id)
                     .where(MembershipRow.project_id == project_id).order_by(UserRow.name))
    return [{"user_id": u.id, "email": u.email, "name": u.name, "role": role} for u, role in rows]


def _is_last_owner(s: Session, project_id: int, user_id: int) -> bool:
    owners = [m["user_id"] for m in members(s, project_id) if m["role"] == Role.OWNER.value]
    return owners == [user_id]


def add_member(s: Session, project_id: int, email: str, name: str, role: str, password: str | None) -> None:
    email = email.lower().strip()
    user = s.scalar(select(UserRow).where(UserRow.email == email))
    if user is None:
        if not password or len(password) < MIN_PASSWORD:
            raise ValueError(f"Для нового користувача задайте пароль від {MIN_PASSWORD} символів")
        user = create_user(s, email, name.strip() or email.split("@")[0], password)
    elif role_in(s, user.id, project_id):
        raise ValueError("Цей користувач уже в проєкті")
    grant(s, user.id, project_id, Role(role))


def change_role(s: Session, project_id: int, user_id: int, role: str) -> None:
    if role_in(s, user_id, project_id) is None:
        raise KeyError(user_id)
    if role != Role.OWNER.value and _is_last_owner(s, project_id, user_id):
        raise ValueError("У проєкті має лишитися щонайменше один власник")
    grant(s, user_id, project_id, Role(role))


def remove_member(s: Session, project_id: int, user_id: int) -> None:
    row = s.scalar(select(MembershipRow).where(MembershipRow.user_id == user_id, MembershipRow.project_id == project_id))
    if row is None:
        raise KeyError(user_id)
    if _is_last_owner(s, project_id, user_id):
        raise ValueError("Останнього власника прибрати не можна")
    s.delete(row)
    s.commit()


def change_password(s: Session, user_id: int, old: str, new: str) -> None:
    user = s.get(UserRow, user_id)
    if not verify_password(user.password_hash, old):
        raise ValueError("Поточний пароль неправильний")
    if len(new) < MIN_PASSWORD:
        raise ValueError(f"Новий пароль має бути від {MIN_PASSWORD} символів")
    user.password_hash = hash_password(new)
    s.commit()
