"""Що виходить назовні. У запит іде лише тема: без назви бренду, імен, цитат людей і чисел проєкту."""
import re

WORD = re.compile(r"[\w'’]+", re.U)
RUN = 4  # стільки слів поспіль уже схоже на цитату


def _words(text: str) -> list[str]:
    return [w.lower() for w in WORD.findall(text)]


def _runs(text: str) -> set[tuple[str, ...]]:
    w = _words(text)
    return {tuple(w[i:i + RUN]) for i in range(len(w) - RUN + 1)}


def leaks(query: str, names: list[str], private_texts: list[str]) -> list[str]:
    """Чому запит не можна відправляти. Порожній список означає, що можна."""
    low, out = " ".join(_words(query)), []
    for name in names:
        n = " ".join(_words(name))
        if len(n) > 2 and re.search(rf"\b{re.escape(n)}\b", low):
            out.append("назва або ім'я")
            break
    if re.search(r"\d", query):
        out.append("число")
    if re.search(r"@|https?:|www\.", query):
        out.append("адреса")
    mine = _runs(query)
    if mine and any(mine & _runs(t) for t in private_texts):
        out.append("дослівна цитата")
    return out


def same_title(a: str, b: str) -> bool:
    """Чи та сама назва в моделі й у каталозі. Регістр, розділові знаки й підзаголовок не важать."""
    x, y = set(_words(a)), set(_words(b))
    return bool(x and y) and len(x & y) / min(len(x), len(y)) >= 0.85 and len(x & y) >= min(3, len(x), len(y))
