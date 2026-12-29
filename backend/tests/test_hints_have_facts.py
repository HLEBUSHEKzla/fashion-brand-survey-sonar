"""Кожне число, на яке спирається вказівка чи мінімум, хтось справді рахує."""
import ast
import re

from app.modules.journey.application import facts
from app.modules.journey.infrastructure.templates import all_packs, base_steps
from app.shared.db import SessionLocal
from tests.test_money import fill_all
from tests.test_path import team  # noqa: F401


def _names(rule: str) -> set[str]:
    return {n.id for n in ast.walk(ast.parse(rule or "0", mode="eval")) if isinstance(n, ast.Name)} - {"abs"}


def test_every_name_in_the_hints_is_counted_somewhere(client, team):  # noqa: F811
    # поки чисел немає, гроші чесно мовчать, тому заповнюємо їх
    fill_all(client, {**team, "money": f"/api/projects/{team['id']}/money"})
    with SessionLocal() as s:
        known = facts.gather(s, team["id"])
    missing = {}
    for source in [*base_steps(), *all_packs().values()]:
        rules = [(h.id, h.when) for h in source.hints] + [(h.id, " + ".join(re.findall(r"\{(\w+)", h.text)) or "0") for h in source.hints]
        rules += [(f"мінімум {source.n}", m.when) for m in source.minimum] + [(f"принести {source.n}", b.when) for b in source.bring if b.when] if hasattr(source, "minimum") else []
        for where, rule in rules:
            for name in _names(rule) - set(known):
                missing.setdefault(name, set()).add(where)
    assert not missing, "\n".join(f"{k}: {sorted(v)}" for k, v in missing.items())
