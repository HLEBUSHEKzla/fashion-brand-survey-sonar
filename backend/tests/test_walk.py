"""Вигаданий бренд проходить усі одинадцять кроків. Рахуємо помічені помилки і зайві вказівки окремо."""
from datetime import timedelta

import pytest

from app.modules.identity.api import create_user
from app.modules.identity.domain.services import make_token
from app.shared.config import get_settings
from app.shared.db import SessionLocal
from app.walk import SEEDS, Walk, night_passed, project_for, show
from tests.conftest import PASSWORD


def start(client, name: str) -> Walk:
    import yaml
    seed = SEEDS / name
    brand = yaml.safe_load((seed / "path.yaml").read_text(encoding="utf-8"))
    with SessionLocal() as s:
        users = [create_user(s, f"{name}-{who}@walk.local", who, PASSWORD).id for who in brand["people"]]
    pid = project_for(brand, users)
    auth = {who: {"Authorization": f"Bearer {make_token(u, 'access', get_settings().jwt_secret, timedelta(hours=1))}"} for who, u in zip(brand["people"], users)}
    return Walk(client, pid, auth, seed)


@pytest.fixture(scope="module", params=["raincoat", "bag"])
def walked(client, request):
    w = start(client, request.param)
    for n, _ in w.all():
        if n == 6:
            night_passed(w.pid)
    return w


def test_planted_mistakes_are_noticed(walked):
    text = "\n".join(show(n, r) for n, r in walked.report.items())
    assert not any(r["missed"] for r in walked.report.values()), text
    assert not any(r["false"] for r in walked.report.values()), text


def test_fixing_the_mistake_removes_the_hint(walked):
    left = {n: r["left"] for n, r in walked.report.items() if r["left"]}
    assert not left, left


def test_brands_do_not_borrow_words():
    """Другий бренд перевіряє універсальність, тому в його даних немає товарів першого."""
    text = "\n".join(p.read_text(encoding="utf-8").lower() for p in (SEEDS / "bag").rglob("*") if p.is_file() and p.name != "README.md")
    assert not [w for w in ("дощовик", "плащ", "капюшон", "мряк") if w in text]
