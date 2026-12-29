"""Вид твердження і рівень, якого воно може сягнути.

Слова мають стелю. Скільки б людей не сказали «куплю», покупкою це не стане. Вище піднімає інший вид
доказу: слід, вибір між справжніми речами, оплата. Стелю ставить код, вид можна виправити вручну.
"""
import re

from app.modules.methods.api import CAUSE, EXPERIENCE, FUTURE, KIND_LABELS, RUNGS, level_ceiling

OWN_ONLY = 2
CEILING = "Стеля рівня: "

_FUTURE = re.compile(r"\b(куплять|купили б|купуватимуть|буд\w+ (купувати|платити|носити)|готов\w* (платити|купити|купувати|доплат\w+|чекати)|"
                     r"платитимуть|хоч(е|уть|емо|ть)\b.*\b(купити|замовити)|замовлятимуть|повернуться|погодяться)", re.I)
_CAUSE = re.compile(r"\b(через те|тому що|бо\b|завдяки|причин\w+|обирають .*(через|за)|купують .*(через|за|заради)|впливає|довіряють .*(бо|через|завдяки)|змушує|"
                    r"вирішальн\w+|через)\b", re.I)


def guess_kind(claim: str) -> str:
    """Запасний спосіб, коли модель не відповіла: за словами самого твердження."""
    return FUTURE if _FUTURE.search(claim) else CAUSE if _CAUSE.search(claim) else EXPERIENCE


def ceiling(kind: str, tests: list[dict], own_only: bool) -> dict:
    """tests: пройдені перевірки вчинком [{rung, audience}]. Повертає стелю і пояснення словами."""
    if kind == CAUSE:  # про причину говорить лише дослід, де змінили одну деталь: сама покупка не пояснює, чому купили
        tests = [t for t in tests if t.get("one_detail")]
    best = max((t["rung"] for t in tests), default=0)
    level = level_ceiling(kind, best)
    why = f"це {KIND_WORDS[kind]}, а підтверджують його лише слова" if best < 3 else f"це {KIND_WORDS[kind]}, найсильніший доказ: «{RUNGS[best]}»"
    paid_strangers = any(t["rung"] >= 5 and t.get("audience") == "strangers" for t in tests)
    if own_only and level > OWN_ONLY and not paid_strangers:
        return {"level": OWN_ONLY, "reason": "усі, хто це сказав, уже знають вас. Незнайомих серед них немає", "only_words": best < 3, "best_rung": best}
    return {"level": level, "reason": why, "only_words": best < 3, "best_rung": best}


KIND_WORDS = {EXPERIENCE: "твердження про досвід", CAUSE: "пояснення причини", FUTURE: "твердження про майбутнє"}
__all__ = ["CAUSE", "EXPERIENCE", "FUTURE", "KIND_LABELS", "KIND_WORDS", "RUNGS", "ceiling", "guess_kind", "CEILING", "OWN_ONLY"]


def final_level(level: int, tests: list[dict], cap: int) -> int:
    """Підсумковий рівень: слова дають основу, пройдений вчинок піднімає її до стелі, провалений опускає до гіпотези."""
    if any(t["outcome"] == "failed" for t in tests):
        return 1
    if any(t["outcome"] == "passed" for t in tests) and level >= 2:
        return cap
    return min(level, cap)
