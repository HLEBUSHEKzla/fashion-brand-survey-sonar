"""Що виходить назовні. У запит іде лише тема: без назви бренду, імен, цитат людей і чисел проєкту."""
import re

from app.modules.methods.api import latin

WORD = re.compile(r"[\w'’]+", re.U)
RUN = 4  # стільки слів поспіль уже схоже на цитату


def _words(text: str) -> list[str]:
    return [w.lower() for w in WORD.findall(text)]


def _runs(text: str) -> set[tuple[str, ...]]:
    w = _words(text)
    return {tuple(w[i:i + RUN]) for i in range(len(w) - RUN + 1)}


def _stem(word: str) -> str:
    """Основа слова латиницею: «Мряці», «Мряку» і «Mriaka» мають впізнаватися однаково."""
    w = re.sub(r"[^a-z0-9]", "", latin(word))
    w = re.sub(r"c(?=[iye])", "k", w)
    return re.sub(r"[aeiouy]+$", "", w) if len(w) > 3 else w


def _named(query: str, name: str) -> bool:
    q, n = [_stem(w) for w in _words(query)], [x for w in _words(name) if (x := _stem(w))]
    same = lambda a, b: a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)) and abs(len(a) - len(b)) <= 3)  # noqa: E731
    return bool(n) and len("".join(n)) > 2 and any(all(same(a, b) for a, b in zip(q[i:], n)) for i in range(len(q) - len(n) + 1))


def leaks(query: str, names: list[str], private_texts: list[str], numbers: bool = True) -> list[str]:
    """Чому запит не можна відправляти. Порожній список означає, що можна. numbers=False — запит пише людина: рік у ньому не таємниця."""
    out = ["назва або ім'я"] if any(_named(query, name) for name in names) else []
    if numbers and re.search(r"\d", query):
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
