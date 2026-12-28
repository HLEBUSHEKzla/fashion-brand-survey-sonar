"""Спільні фікстури: тимчасова БД, офлайн-режим моделі, тестові користувачі з ролями."""
import os
import secrets
import tempfile
from pathlib import Path

import pytest

_tmp = Path(tempfile.mkdtemp(prefix="sonar_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["LLM_MODE"] = "fake"
os.environ.setdefault("JWT_SECRET", secrets.token_urlsafe(32))
os.environ["SEED_FILE"] = str(_tmp / "no_seed.json")
os.environ["CHECKPOINT_PATH"] = str(_tmp / "checkpoints.db")
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["RATE_LOGIN"] = "1000"
os.environ["RATE_PAID"] = "1000"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.models_registry import init_db  # noqa: E402
from app.modules.identity.api import Role, create_user, grant  # noqa: E402
from app.modules.projects.api import create_project  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

init_db()  # щоб кожен файл тестів працював і окремо

# conftest може імпортуватись двічі (як conftest і як tests.conftest), тому пароль тримаємо в оточенні
PASSWORD = os.environ.setdefault("SONAR_TEST_PASSWORD", secrets.token_urlsafe(12))


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def project(client):
    """Проєкт з трьома ролями і другий, чужий проєкт для перевірки ізоляції."""
    with SessionLocal() as s:
        p = create_project(s, "Тестовий проєкт")
        other = create_project(s, "Чужий проєкт")
        users = {}
        for role in Role:
            u = create_user(s, f"{role.value}@test.local", role.value, PASSWORD)
            grant(s, u.id, p.id, role)
            users[role.value] = u.email
        outsider = create_user(s, "outsider@test.local", "outsider", PASSWORD)
        grant(s, outsider.id, other.id, Role.OWNER)
        users["outsider"] = outsider.email
    return {"id": p.id, "other_id": other.id, "users": users}


def login(client, email: str) -> dict:
    r = client.post("/api/auth/login", data={"username": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def analyst(client, project):
    return login(client, project["users"]["analyst"])


@pytest.fixture(scope="session")
def viewer(client, project):
    return login(client, project["users"]["viewer"])


@pytest.fixture(scope="session")
def outsider(client, project):
    return login(client, project["users"]["outsider"])
