"""А17. Faithfulness відповіді чату (RAGAS).

Джерело: Es та ін., 2023 (https://arxiv.org/abs/2309.15217).

F = |твердження, підтверджені контекстом| / |усі твердження|.
Розбиття на твердження і вердикти дає модель, рахує код.
"""

from __future__ import annotations

from collections.abc import Sequence


def faithfulness(supported: Sequence[bool]) -> float:
    """Частка підтверджених тверджень. Відповідь без тверджень — помилка, а не 1.0."""
    if not supported:
        raise ValueError("Немає жодного твердження для оцінки faithfulness")
    return sum(1 for s in supported if s) / len(supported)


def unsupported_indices(supported: Sequence[bool]) -> list[int]:
    """Індекси тверджень без підтвердження — їх інтерфейс підсвічує."""
    return [i for i, s in enumerate(supported) if not s]
