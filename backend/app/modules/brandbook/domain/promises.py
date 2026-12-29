"""Гучні слова, за які питають докази, і правила з платформи, з якими звіряють тексти."""
import re

LOUD = re.compile(r"\b(екологічн\w*|еко(?:-\w+)?|натуральн\w*|органічн\w*|вічн\w*|безпечн\w*|гіпоалергенн\w*|антибактеріальн\w*|безвідходн\w*|вуглецево\w*|найкращ\w*|найякісніш\w*)\b", re.I)
PROOF = re.compile(r"сертифікат|стандарт|за даними|лаборатор|протокол|склад[уі]?\b|\d+\s*%|oeko|gots|grs", re.I)


def unproven(texts: list[str]) -> list[str]:
    """Слова, поруч із якими в тому самому тексті немає доказу. «Ніколи не кажемо «еко»» — це правило, а не обіцянка."""
    out = []
    for t in texts:
        for part in re.split(r"(?<=[.!?…])\s+|\n", t):
            if not PROOF.search(part) and not re.search(r"\b(не|без|ніколи)\b", part, re.I):
                out += [m.group(1).lower() for m in LOUD.finditer(part)]
    return list(dict.fromkeys(out))


def split_words(text: str) -> list[str]:
    return [w for w in (x.strip().strip("«»\"'") for x in re.split(r"[,;\n]", text or "")) if len(w) > 1]


def forbidden_in(text: str, words: list[str]) -> list[tuple[str, str]]:
    """Заборонені слова в тексті: (уривок, слово). Закінчення відкидаємо, щоб упізнати відмінки."""
    out = []
    for w in words:
        stem = re.escape(w[: max(4, len(w) - 2)] if " " not in w else w)
        if m := re.search(rf"[^.!?\n]*\b{stem}\w*[^.!?\n]*[.!?…]?", text, re.I):
            out.append((m.group(0).strip(), w))
    return out
