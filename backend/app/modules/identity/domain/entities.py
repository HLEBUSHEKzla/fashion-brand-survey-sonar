from dataclasses import dataclass
from enum import Enum


class Role(str, Enum):
    OWNER = "owner"
    ANALYST = "analyst"
    VIEWER = "viewer"


# Чим більше число, тим більше прав
ROLE_RANK = {Role.VIEWER: 1, Role.ANALYST: 2, Role.OWNER: 3}


@dataclass(frozen=True)
class CurrentUser:
    id: int
    email: str
    name: str
