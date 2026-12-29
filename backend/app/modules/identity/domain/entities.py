from dataclasses import dataclass
from enum import Enum


class Role(str, Enum):
    OWNER = "owner"
    ANALYST = "analyst"
    FOUNDER = "founder"  # відповідає на запитання шляху і вирішує на зустрічах
    VIEWER = "viewer"


# Чим більше число, тим більше прав
ROLE_RANK = {Role.VIEWER: 1, Role.FOUNDER: 2, Role.ANALYST: 3, Role.OWNER: 4}


@dataclass(frozen=True)
class CurrentUser:
    id: int
    email: str
    name: str
