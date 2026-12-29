"""Тематична модель для перехресної перевірки тем (А6): NMF на TF-IDF з лематизацією pymorphy3.

Модель не замінює аналіз, а показує, чи бачить «сліпий» статистичний метод ті самі групи фрагментів.
"""
import re
from functools import lru_cache

from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer

_TOKEN = re.compile(r"[а-яіїєґa-z'’]{3,}", re.I)
# службові й надто загальні для цього корпусу слова
_STOP = set("""
але або було буде бути вже все від для його їх як яка які який коли так також тоді тому треба цей ця це ці
що щоб чи щось там тут ось просто дуже більш менш може можна мені мене мій моя моє мої наш нас вони вона він
ми ви ти себе свій своя свої тобто ніби навіть ще лише тільки зараз завжди ніколи інколи коли-небудь
бренд бренду бренди річ річі раз рази
""".split())


@lru_cache
def _morph():
    import pymorphy3

    return pymorphy3.MorphAnalyzer(lang="uk")


@lru_cache(maxsize=50000)
def _lemma(word: str) -> str:
    return _morph().parse(word)[0].normal_form


def lemmatize(text: str, skip: frozenset[str] = frozenset()) -> str:
    words = [(w.lower(), _lemma(w.lower())) for w in _TOKEN.findall(text)]
    return " ".join(lemma for w, lemma in words if not {w, lemma} & (_STOP | skip))


def goods_words(goods: str) -> frozenset[str]:
    """Назва самого товару є в кожній відповіді й тем не розрізняє."""
    low = [w.lower() for w in _TOKEN.findall(goods)]
    return frozenset([*low, *(_lemma(w) for w in low)])


def nmf_topics(texts: list[str], k: int, top_words: int = 8, seed: int = 0, goods: str = "") -> tuple[list[list[str]], list[int]]:
    """Повертає слова кожної теми і домінантну тему для кожного тексту."""
    skip = goods_words(goods)
    docs = [lemmatize(t, skip) for t in texts]
    vec = TfidfVectorizer(min_df=2, max_df=0.6, ngram_range=(1, 2), sublinear_tf=True)
    X = vec.fit_transform(docs)
    k = max(2, min(k, X.shape[0] - 1, X.shape[1] - 1))
    model = NMF(n_components=k, init="nndsvda", random_state=seed, max_iter=600)
    W = model.fit_transform(X)
    vocab = vec.get_feature_names_out()
    words = [[vocab[i] for i in comp.argsort()[::-1][:top_words]] for comp in model.components_]
    dominant = [int(row.argmax()) if row.max() > 0 else -1 for row in W]
    return words, dominant
