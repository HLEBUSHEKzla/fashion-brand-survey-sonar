"""Довіра до якісного висновку за мотивами GRADE-CERQual (Lewin та ін., 2018).

https://pmc.ncbi.nlm.nih.gov/articles/PMC5791047/
Починаємо з високої довіри і знижуємо її за серйозні застереження у чотирьох компонентах. Балів немає навмисно:
автори методу застерігають, що число створює хибну точність. Метод придумано для огляду багатьох
досліджень, тут його пристосовано до одного, а правило «серйозне застереження = мінус щабель» — наше.
"""

from __future__ import annotations

from dataclasses import dataclass

LABELS = ("дуже низька", "низька", "помірна", "висока")
COMPONENTS = {"method": "методичні обмеження", "coherence": "узгодженість", "adequacy": "достатність даних", "relevance": "релевантність"}


@dataclass(frozen=True)
class Concern:
    component: str
    serious: bool
    reason: str

    def __post_init__(self) -> None:
        if self.component not in COMPONENTS:
            raise ValueError(f"Невідомий компонент {self.component}")


def confidence(concerns: list[Concern]) -> str:
    """Кожен компонент знімає щонайбільше один щабель, скільки б причин у ньому не було."""
    lowered = {c.component for c in concerns if c.serious}
    return LABELS[max(0, 3 - len(lowered))]
