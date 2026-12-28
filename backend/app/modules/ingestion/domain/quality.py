"""Перевірка якості відповідей до аналізу: дублікати, неуважні й суперечливі анкети.

Ознаки неуважності — за Meade і Craig, 2012 (https://doi.org/10.1037/a0028085): однакові відповіді
підряд, порожні за змістом тексти, повтори. Прапорець не видаляє людину: рішення за командою.
Лише повні дублікати рахуються в доказах як одна людина. Пороги — проєктні рішення.
"""
import re

# Одне змінене слово псує три трійки слів, тому поріг не може бути близьким до 1.
# У незалежних відповідей спільних трійок майже немає (менше ніж 0,05).
DUPLICATE_SIMILARITY = 0.5
MIN_WORDS_FOR_DUPLICATE = 20
SHORT_WORDS = 3
MIN_SCALES = 5

_WORD = re.compile(r"[\w'’]+")


def _shingles(text: str) -> set[tuple[str, ...]]:
    w = [x.lower() for x in _WORD.findall(text)]
    return {tuple(w[i:i + 3]) for i in range(len(w) - 2)}


def _num(v) -> float | None:
    try:
        return float(str(v).replace(",", ".").replace(" ", ""))
    except ValueError:
        return None


def find_duplicates(texts: dict[str, str]) -> dict[str, str]:
    """код респондента → код того, чиї відповіді він повторює."""
    sets = {k: _shingles(t) for k, t in texts.items() if len(_WORD.findall(t)) >= MIN_WORDS_FOR_DUPLICATE}
    out: dict[str, str] = {}
    keys = sorted(sets)
    for i, b in enumerate(keys):
        for a in keys[:i]:
            if a in out:
                continue
            if len(sets[a] & sets[b]) / len(sets[a] | sets[b]) >= DUPLICATE_SIMILARITY:
                out[b] = a
                break
    return out


def attention_expected(question: dict) -> str | None:
    """Очікувана відповідь на питання уважності: поле expected або слово в лапках у тексті питання."""
    m = re.search(r"«([^»]+)»", question.get("text", ""))
    return question.get("expected") or (m.group(1) if m else None)


def respondent_flags(texts: list[str], answers: dict, questions: dict[str, dict]) -> list[dict]:
    flags = []
    for qid, q in questions.items():
        want = attention_expected(q) if q.get("method") == "attention_check" else None
        if want and answers.get(qid) and str(answers[qid]).strip().lower() != want.strip().lower():
            flags.append({"kind": "attention", "note": f"Питання на уважність ({qid}): треба було «{want}», відповідь «{answers[qid]}»."})
    if len(texts) >= 2:
        short = sum(1 for t in texts if len(_WORD.findall(t)) < SHORT_WORDS)
        if short * 2 >= len(texts):
            flags.append({"kind": "short", "note": f"Відкритих відповідей коротших за {SHORT_WORDS} слова: {short} з {len(texts)}."})
    scales = [answers[q] for q, meta in questions.items() if meta.get("type") == "likert" and answers.get(q)]
    if len(scales) >= MIN_SCALES and len(set(scales)) == 1:
        flags.append({"kind": "straightlining", "note": f"На всі {len(scales)} шкал відповідь однакова: {scales[0]}."})
    low = next((_num(answers.get(q)) for q, m in questions.items() if m.get("method") == "van_westendorp_too_cheap"), None)
    high = next((_num(answers.get(q)) for q, m in questions.items() if m.get("method") == "van_westendorp_too_expensive"), None)
    if low is not None and high is not None and low >= high:
        flags.append({"kind": "inconsistent", "note": f"«Підозріло дешево» ({low:g}) не менше за «надто дорого» ({high:g})."})
    return flags


def sample_warnings(by_source: dict[str, int]) -> list[str]:
    n = sum(by_source.values())
    out = ["Вибірка невипадкова: частки описують цих респондентів, а не ринок."]
    if n and n < 30:
        out.append(f"Лише {n} респондентів: інтервали для часток дуже широкі, числа читайте як орієнтир.")
    talks = by_source.get("interview", 0) + by_source.get("transcript", 0)
    if n and talks < 9:
        out.append(f"Глибинних розмов {talks}. Насичення в однорідній групі зазвичай настає після 9–17 (Hennink, Kaiser, 2022).")
    if len(by_source) == 1:
        out.append("Один тип джерел: тріангуляція неможлива, рівень «підтверджено» недосяжний.")
    return out
