from collections import Counter
from itertools import combinations

from app.modules.quant.domain.design import consistent_prices, design_versions


def test_every_pair_is_shown_and_items_are_balanced():
    items = [f"M{i}" for i in range(12)]
    tasks = [t for v in design_versions(items) for t in v]
    shown = Counter(x for t in tasks for x in t)
    pairs = Counter(p for t in tasks for p in combinations(sorted(t), 2))
    assert max(shown.values()) - min(shown.values()) <= 1
    assert len(pairs) >= 62  # з 66 пар; один набір на всіх лишав 25 пар без жодного порівняння
    assert all(len(set(t)) == 4 for t in tasks)


def test_inconsistent_prices_are_rejected():
    assert consistent_prices(100, 200, 400, 600)
    assert not consistent_prices(600, 400, 200, 100)
