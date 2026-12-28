"""План показів MaxDiff і перевірка цінових відповідей."""
import random
from itertools import combinations

VERSIONS = 3


def design_versions(items: list[str], per_task: int = 4, versions: int = VERSIONS, seed: int = 1, tries: int = 200) -> list[list[list[str]]]:
    """Кілька версій анкети: разом кожна пара пунктів показується якомога рівніше.

    З багатьох випадкових планів, де пункти показано порівну, беремо той, у якому пари найрівніші.
    """
    per_task = min(per_task, len(items))
    if per_task < 3:
        return []
    n_tasks = max(6, round(len(items) * 3 / per_task))
    rnd, best, best_score = random.Random(seed), None, None
    for _ in range(tries):
        pool: list[str] = []
        plan = []
        for _ in range(n_tasks * versions):
            task: list[str] = []
            while len(task) < per_task:
                nxt = next((x for x in pool if x not in task), None)
                if nxt is None:
                    extra = items[:]
                    rnd.shuffle(extra)
                    pool += extra
                    continue
                pool.remove(nxt)
                task.append(nxt)
            plan.append(task)
        pairs = dict.fromkeys(combinations(sorted(items), 2), 0)
        for t in plan:
            for p in combinations(sorted(t), 2):
                pairs[p] += 1
        score = sum(v * v for v in pairs.values())
        if best_score is None or score < best_score:
            best, best_score = plan, score
    return [best[i * n_tasks:(i + 1) * n_tasks] for i in range(versions)]


def consistent_prices(too_cheap: float, cheap: float, expensive: float, too_expensive: float) -> bool:
    """Відповіді Van Westendorp мають сенс лише за зростанням; інші вилучаються цілим рядком."""
    return 0 < too_cheap < cheap < expensive < too_expensive
