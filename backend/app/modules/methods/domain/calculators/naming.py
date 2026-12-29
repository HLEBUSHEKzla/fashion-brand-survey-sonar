"""Назва і бренд: схожість назв, збіг асоціацій, покриття цінностей, відстань до конкурентів."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from app.modules.methods.domain.calculators.proportion import wilson_interval
from app.modules.methods.domain.registry import threshold

_LATIN = {"а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d", "е": "e", "є": "ie", "ж": "zh", "з": "z", "и": "y",
          "і": "i", "ї": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s",
          "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ь": "", "ю": "iu", "я": "ia",
          "'": "", "’": ""}
# Грубе спрощення звучання: дзвінкі й глухі, близькі голосні, подвоєння. Підказка, а не фонетичний аналіз.
_SOUND = [("shch", "s"), ("sch", "s"), ("sh", "s"), ("ch", "s"), ("zh", "s"), ("kh", "h"), ("ph", "f"), ("ck", "k"), ("qu", "kv"),
          ("ts", "s"), ("x", "ks"), ("w", "v"), ("c", "k"), ("q", "k"), ("z", "s"), ("b", "p"), ("d", "t"), ("g", "h"),
          ("ie", "e"), ("iu", "u"), ("ia", "a"), ("y", "i"), ("j", "i"), ("e", "i"), ("o", "a")]


def latin(text: str) -> str:
    return "".join(_LATIN.get(c, c) for c in text.lower())


def sound(text: str) -> str:
    t = re.sub(r"[^a-z]", "", latin(text))
    for a, b in _SOUND:
        t = t.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", t)


def levenshtein(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def _similar(a: str, b: str) -> float:
    longest = max(len(a), len(b))
    return 1 - levenshtein(a, b) / longest if longest else 0.0


def name_similarity(a: str, b: str) -> dict:
    """Схожість за написанням, у латиниці й за звучанням. Береться найбільша."""
    clean = lambda x: re.sub(r"[^\w]", "", x.lower())  # noqa: E731
    parts = {"spelling": _similar(clean(a), clean(b)), "latin": _similar(clean(latin(a)), clean(latin(b))), "sound": _similar(sound(a), sound(b))}
    best = max(parts.values())
    return {**parts, "score": best, "check": best >= threshold("name_similarity", "manual_check")}


def association_match(intended: Sequence[str], answers: Sequence[Sequence[str]]) -> dict | None:
    """Частка людей, які назвали хоча б одне задумане слово. Порівнюємо за основою слова."""
    if not answers or not intended:
        return None
    stem = lambda w: w.strip().lower()[: max(4, len(w.strip()) - 2)]  # noqa: E731
    want = {stem(w) for w in intended if w.strip()}
    hits = sum(any(stem(w) in want for w in words if w.strip()) for words in answers)
    low, high = wilson_interval(hits, len(answers))
    return {"k": hits, "n": len(answers), "share": hits / len(answers), "low": low, "high": high}


def value_coverage(actions: Mapping[str, Mapping[str, str]], touchpoints: Sequence[str]) -> dict:
    """Матриця «цінність × дотик». actions: цінність → дотик → дія."""
    covered = {v: [t for t in touchpoints if (row.get(t) or "").strip()] for v, row in actions.items()}
    return {"share": sum(bool(t) for t in covered.values()) / len(actions) if actions else 0.0,
            "empty_values": [v for v, t in covered.items() if not t],
            "empty_touchpoints": [t for t in touchpoints if not any(t in c for c in covered.values())], "covered": covered}
