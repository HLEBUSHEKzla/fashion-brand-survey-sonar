"""Кожне число, на яке спирається вказівка чи мінімум, хтось справді рахує."""
import ast
import re

from app.modules.journey.application import facts, hints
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
        rules = [(h.id, h.when) for h in source.hints] + [(h.id, " + ".join(re.findall(r"\{(\w+)", f"{h.text} {h.why} {h.source}")) or "0") for h in source.hints]
        rules += [(f"мінімум {source.n}", m.when) for m in source.minimum] + [(f"принести {source.n}", b.when) for b in source.bring if b.when] if hasattr(source, "minimum") else []
        for where, rule in rules:
            for name in _names(rule) - set(known):
                missing.setdefault(name, set()).add(where)
    assert not missing, "\n".join(f"{k}: {sorted(v)}" for k, v in missing.items())


def test_numbers_are_filled_in_the_source_too(client, team):  # noqa: F811
    with SessionLocal() as s:
        got = {**facts.gather(s, team["id"]), "links_found": 2, "links_tested": 1200, "link_a": "стиль", "link_b": "ціна", "people": 39, "strangers": 0, "people_unmarked": 39}
        rows = {h["code"]: h for h in hints.for_step(s, team["id"], 2, None, got)}
    assert rows["В2.22"]["source"] == "порівняння всіх пар відповідей, перевірено 1\u00a0200"
    # не позначено — це ще не «незнайомих немає»
    assert "В2.35" in rows and "В2.1" not in rows
