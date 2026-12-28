"""А2–А3. Перевірка дослівних цитат.

Код перевіряє, що цитата моделі є точним підрядком фрагмента після
нормалізації пробілів і лапок. Дефект QAS-99 чи код без такої цитати
відкидається. Джерело правила: LLM-in-the-loop (https://arxiv.org/pdf/2310.15100).
"""

from __future__ import annotations

import re
import unicodedata

_QUOTES = str.maketrans(
    {
        "«": '"',
        "»": '"',
        "„": '"',
        "“": '"',
        "”": '"',
        "‟": '"',
        "’": "'",
        "‘": "'",
        "ʼ": "'",
        "`": "'",
        "´": "'",
    }
)
_SPACES = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    """NFC, однакові лапки й апострофи, один пробіл замість будь-яких пробільних символів."""
    text = unicodedata.normalize("NFC", text).translate(_QUOTES)
    return _SPACES.sub(" ", text).strip()


def is_verbatim(quote: str, text: str, case_sensitive: bool = True) -> bool:
    """Чи є цитата точним підрядком тексту після нормалізації. Порожня цитата — ні."""
    q, t = normalize_text(quote), normalize_text(text)
    if not q:
        return False
    if not case_sensitive:
        q, t = q.casefold(), t.casefold()
    return q in t
