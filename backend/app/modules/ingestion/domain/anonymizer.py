"""Знеособлення до відправки в будь-який зовнішній API.

Правила: телефони, email, нікнейми, посилання, імена зі списку респондентів і імена,
які словник pymorphy3 позначає як власні імена. Локальна модель для складних випадків — після MVP.
"""
import re
from functools import lru_cache

PHONE = re.compile(r"\+?\d[\d\s()-]{8,16}\d")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
HANDLE = re.compile(r"(?<![\w.])@[A-Za-z0-9_.]{2,}")
URL = re.compile(r"https?://\S+|(?:www\.|instagram\.com/|t\.me/)\S+")
WORD = re.compile(r"\b[А-ЯІЇЄҐ][а-яіїєґ'’]{2,}\b")

# Слова з великої, які словник іноді вважає іменами, але в цих даних це не люди
_NOT_NAMES = {"Київ", "Львів", "Одеса", "Харків", "Дніпро", "Україна", "Бог", "Віра", "Надія", "Любов", "Роса", "Слава", "Лада", "Шкода"}


@lru_cache
def _morph():
    import pymorphy3

    return pymorphy3.MorphAnalyzer(lang="uk")


_TOPONYMS = {"київ", "львів", "одеса", "харків", "дніпро", "україна", "ужгород", "вінниця", "полтава", "чернігів", "житомир", "луцьк", "рівне", "тернопіль", "запоріжжя", "суми"}
_NON_NAME_POS = {"NPRO", "VERB", "INFN", "CONJ", "PRCL", "ADVB", "ADJF", "ADJS", "NUMR", "PREP", "PRED", "COMP", "GRND", "PRTF"}
_PRONOUNS = {"мені", "мене", "мною", "нам", "нас", "їй", "йому", "тобі", "тебе", "вам", "вас", "їм", "них", "немає"}


def _is_name(word: str, sentence_start: bool = False) -> bool:
    """Ім'я, якщо словник бачить у слові лише іменникові розбори і серед них є Name/Surn.

    Якщо найімовірніший розбір не ім'я («Ярина» — ще й рослина), слово вважаємо ім'ям лише всередині
    речення: там велика літера сама вказує на власну назву.
    """
    if word in _NOT_NAMES or word.lower() in _PRONOUNS:
        return False
    if not _morph().word_is_known(word.lower()):
        return False  # слово, якого немає в словнику (часто описка), не чіпаємо
    parses = _morph().parse(word)
    if {p.normal_form for p in parses} & _TOPONYMS:
        return False
    if any(p.tag.POS in _NON_NAME_POS for p in parses):
        return False
    named = [p for p in parses if {"Name"} <= p.tag.grammemes or {"Surn"} <= p.tag.grammemes]
    if not named:
        return False
    first_is_name = parses[0] in named
    return first_is_name or not sentence_start


class Anonymizer:
    def __init__(self, known_names: list[str] | None = None, known_contacts: list[str] | None = None):
        self.known = [n.strip() for n in (known_names or []) if n and n.strip()]
        self.contacts = [c.strip() for c in (known_contacts or []) if c and c.strip()]
        self.replaced = 0

    def _sub(self, pattern: re.Pattern, repl: str, text: str) -> str:
        text, n = pattern.subn(repl, text)
        self.replaced += n
        return text

    def __call__(self, text: str) -> str:
        for c in self.contacts:
            if c in text:
                text = text.replace(c, "[КОНТАКТ]")
                self.replaced += 1
        text = self._sub(EMAIL, "[EMAIL]", text)
        text = self._sub(URL, "[ПОСИЛАННЯ]", text)
        text = self._sub(HANDLE, "[НІК]", text)
        text = self._sub(PHONE, "[ТЕЛЕФОН]", text)
        for full in self.known:
            for part in full.split():
                if len(part) > 2 and part in text:
                    text = re.sub(rf"\b{re.escape(part)}\w*", "[ІМ'Я]", text)
                    self.replaced += 1

        def name_sub(m: re.Match) -> str:
            before = text[:m.start()].rstrip()
            start = not before or before[-1] in ".!?…\n:—-«\"("
            if _is_name(m.group(0), sentence_start=start):
                self.replaced += 1
                return "[ІМ'Я]"
            return m.group(0)

        return WORD.sub(name_sub, text)
