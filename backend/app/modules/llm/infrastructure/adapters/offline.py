"""Офлайн-режим: детерміновані відповіді на правилах і ключових словах замість Claude API.

Потрібен для автотестів і для демонстрації, коли ключа немає. Якість аналізу тут нижча, ніж у моделі:
ключові слова не розуміють контексту, тому результати офлайн-режиму позначаються в інтерфейсі.
Структура відповідей та сама, що й у моделі, тож решта коду працює без змін.
"""
import json
import re
from collections import defaultdict

from app.modules.llm.domain.entities import Usage
from app.modules.llm.infrastructure.adapters.fake import FakeLLM
from app.modules.llm.infrastructure.adapters.offline_path import HANDLERS

FRAG = re.compile(r'<fragment ([^>]*)>\n(.*?)\n</fragment>', re.S)
ATTR = re.compile(r'(\w+)="([^"]*)"')

# Коди офлайн-кодувальника: id, назва, визначення, корені слів
CODES = [
    ("PAIN_SLIDING", "Сповзає", "Річ сповзає або з'їжджає протягом дня", ["сповза", "з'їжджа", "з’їжджа", "спуска", "підтягу"]),
    ("PAIN_ROLLING", "Закручується", "Край або пояс закручується", ["закручу", "скручу", "згортає", "завертає"]),
    ("PAIN_LADDERS", "Рветься", "Річ швидко рветься, з'являються затяжки, стрілки чи дірки", ["стрілк", "затяжк", "порвал", "рвуться", "дірк", "протерл"]),
    ("PAIN_PILLING", "Катишки", "На речі з'являються катишки", ["катишк"]),
    ("PAIN_LEAK", "Промокає", "Річ не тримає воду", ["промок", "протік", "голова мокра", "спина мокра"]),
    ("PAIN_PARTS", "Ламається деталь", "Річ ціла, а зламалася одна її частина", ["блискавка розій", "розійшлася блискавк", "зламалася блискавк", "блискавці відір", "блискавка заїд", "ручка відір", "ручки потріск"]),
    ("PAIN_FIND", "Нічого не знайти", "Потрібне не вдається швидко дістати", ["не можу знайти", "поки знайду", "щоб знайти", "на дотик"]),
    ("PAIN_VIEW", "Закриває огляд", "Деталь речі заважає бачити або рухатися", ["огляд", "не бачу", "не видно", "на очі", "на носі", "як шори"]),
    ("PAIN_CARRY", "Нікуди подіти", "Незручно носити із собою, сушити чи складати", ["нікуди", "ніде повісити", "у сумці", "в пакет"]),
    ("PAIN_WAIST", "Тисне і ріже", "Пояс чи резинка тисне, ріже, лишає сліди", ["тисн", "ріж", "резинк", "давить", "впива"]),
    ("PAIN_SEAMS", "Шви натирають", "Шви натирають або муляють", ["шов", "шви", "натира", "муля", "ластовиц"]),
    ("FIT_SIZE", "Складно з розміром", "Важко підібрати розмір через зріст, обхвати чи сітку розмірів", ["розмір", "зріст", "висок", "довжин", "пишн", "стегн", "коротк"]),
    ("WANT_PRINTS", "Хочуть принти", "Бажання яскравих, артових чи незвичних принтів", ["принт", "візерун", "яскрав", "малюн", "кольоров"]),
    ("WANT_SEEN", "Щоб було видно в темряві", "Хочуть, щоб людину помічали ввечері на дорозі", ["світився", "світилась", "відбивач", "світлими смуг"]),
    ("WANT_BASIC", "Потрібна проста база", "Бажання простих речей без декору", ["чорн", "базов", "прост"]),
    ("EXPRESS_SELF", "Річ як самовираження", "Одяг як спосіб показати характер, настрій, дивність", ["настр", "характер", "дивн", "самовираж", "приколь", "смішн"]),
    ("AD_IRRITATION", "Дратує сексуалізована реклама", "Роздратування від сексуалізованої подачі", ["сексуал", "для чоловік", "об'єкт", "об’єкт", "дратує", "бісить", "принизл"]),
    ("PRICE_LIMIT", "Ціна і межа ціни", "Скільки готові платити, що дорого чи дешево", ["грн", "дорог", "дешев", "ціна", "ціну", "переплат"]),
    ("DURABILITY_VALUE", "Готові платити за довговічність", "Важливо, щоб річ довго служила, навіть дорожче", ["довго", "служ", "носяться", "сезон", "якісн"]),
    ("CHANNEL_ONLINE", "Купують онлайн", "Купівля чи дізнавання через соцмережі, маркетплейси, сайт", ["інстаграм", "інст", "маркетплейс", "онлайн", "розетк", "сайт"]),
    ("CHANNEL_OFFLINE", "Купують офлайн", "Купівля в магазинах, на маркетах, у секондах", ["супермаркет", "магазин", "маркет диз", "ринок", "мережев", "секонд"]),
    ("ECO", "Екологічність", "Важливість екологічності й переробки", ["еко", "переробл", "викида", "сміття"]),
]
NEGATIONS = ["ніколи не", "не сповза", "не дратує", "не заважає", "нормально", "подобаються красиві", "не для мене", "байдуже"]


def _fragments(text: str) -> list[dict]:
    out = []
    for attrs, body in FRAG.findall(text):
        d = dict(ATTR.findall(attrs))
        d["text"] = re.sub(r"^\[питання: .*?\]\n", "", body, flags=re.S)
        out.append(d)
    return out


def _sentence(text: str, stem: str) -> str:
    for sent in re.split(r"(?<=[.!?…])\s+", text):
        if stem in sent.lower():
            return sent.strip()
    return text.strip()[:200]


def _match(text: str) -> list[tuple[str, str, str]]:
    low = text.lower()
    out = []
    for cid, _, _, stems in CODES:
        for st in stems:
            if st in low:
                sent = _sentence(text, st)
                stance = "against" if any(n in sent.lower() for n in NEGATIONS) and cid in ("PAIN_SLIDING", "AD_IRRITATION", "WANT_PRINTS") else "for"
                out.append((cid, sent, stance))
                break
    return out


def _codebook(messages, system):
    frags = _fragments(messages[0]["content"])
    codes = []
    for cid, name, definition, stems in CODES:
        example = next((_sentence(f["text"], st) for f in frags for st in stems if st in f["text"].lower()), "")
        codes.append({"id": cid, "name": name, "definition": definition, "include": f"Згадки: {', '.join(stems[:4])}",
                      "exclude": "Загальні слова без зв'язку з досвідом респондента", "example": example})
    return {"codes": codes, "notes": "Офлайн-режим: кодбук на ключових словах."}


def _coding(messages, system):
    frags = _fragments(messages[0]["content"])
    return {"fragments": [{"fragment_id": f["id"], "assignments": [{"code_id": c, "quote": q, "stance": s} for c, q, s in _match(f["text"])]}
                          for f in frags], "new_codes": [], "ambiguous": []}


def _reliability(messages, system):
    # другий «кодувальник»: ті самі правила, але без слабких коренів — щоб згода не була штучно 1.0
    out = _coding(messages, system)
    for i, f in enumerate(out["fragments"]):
        if i % 5 == 4 and f["assignments"]:
            f["assignments"] = f["assignments"][:-1]
    return out


THEME_MAP = [
    ("Річ підводить протягом дня", ["PAIN_LADDERS", "PAIN_SLIDING", "PAIN_ROLLING", "PAIN_PILLING"]),
    ("Негода сильніша за річ", ["PAIN_LEAK"]),
    ("Річ заважає бачити й рухатися", ["PAIN_VIEW"]),
    ("Її нікуди подіти", ["PAIN_CARRY"]),
    ("Ламається одна деталь", ["PAIN_PARTS"]),
    ("У речі нічого не знайти", ["PAIN_FIND"]),
    ("Помітність у темряві", ["WANT_SEEN"]),
    ("Посадка і розмір", ["PAIN_WAIST", "FIT_SIZE", "PAIN_SEAMS"]),
    ("Річ як самовираження", ["WANT_PRINTS", "EXPRESS_SELF"]),
    ("Проста база як окрема потреба", ["WANT_BASIC"]),
    ("Неприйняття сексуалізованої реклами", ["AD_IRRITATION"]),
    ("Ціна і довговічність", ["PRICE_LIMIT", "DURABILITY_VALUE"]),
    ("Канали купівлі", ["CHANNEL_ONLINE", "CHANNEL_OFFLINE"]),
]

def _themes(messages, system):
    m = re.search(r"<coded_data>\n(.*)\n</coded_data>", messages[0]["content"], re.S)
    codes = {c["id"]: c for c in json.loads(m.group(1))} if m else {}
    themes = []
    for name, ids in THEME_MAP:
        present = [i for i in ids if i in codes]
        if not present:
            continue
        counter = [q["fragment"] for i in present for q in codes[i].get("counter", [])][:4]
        n = max(codes[i].get("respondents", 0) for i in present)
        claim = f"Слова цієї теми є у відповідях, людей щонайменше {n}: {', '.join(codes[i]['name'].lower() for i in present)}."
        themes.append({"name": name, "claim": claim, "description": "Офлайн-режим: збіг ключових слів, а не аналіз змісту.", "code_ids": present, "counter_evidence_ids": counter,
                       "counter_note": "" if counter else "Протилежних фрагментів не знайдено.",
                       "unknowns": "Офлайн-режим: тема зібрана за заданою схемою, без аналізу змісту моделлю."})
    return {"themes": themes}


def _audit(messages, system):
    m = re.search(r"<plan>\n(.*)\n</plan>", messages[0]["content"], re.S)
    qs = json.loads(m.group(1)) if m else []
    issues = []
    for q in qs:
        t = q["text"]
        if t.startswith("Чи погоджуєтеся"):
            issues.append(("ASSUMPTION_LEADING", "Чи погоджуєтеся ви, що", "Формулювання підказує бажану відповідь.",
                           "Як ви ставитеся до реклами, у якій акцент на сексуальності?", "high", q["id"]))
        if re.search(r"\b(якість і ціна|ціна і якість)\b", t):
            issues.append(("CLARITY_DOUBLE", re.search(r"(якість і ціна|ціна і якість)", t).group(1),
                           "Два питання в одному: незрозуміло, на що саме відповідає людина.", "Розділіть на два питання: окремо про якість і про ціну.", "high", q["id"]))
        if t.startswith("Скільки б"):
            issues.append(("HYPOTHETICAL", "Скільки б ви заплатили", "Гіпотетична ціна без контексту зазвичай завищена.",
                           "Спитайте про останню покупку або використайте чотири питання Van Westendorp.", "medium", q["id"]))
        latin = re.findall(r"[A-Za-z]{4,}(?:\s[A-Za-z]{3,})?", t)
        if latin:
            issues.append(("CLARITY_TERM", latin[0], "Жаргон, який респондент може не зрозуміти.",
                           "Як ви зазвичай дізнаєтеся про нові бренди і де купуєте такі речі?", "high", q["id"]))
    return {"issues": [{"problem_code": c, "quote": qt, "problem": p, "suggestion": s, "severity": sev, "question_id": qid}
                       for c, qt, p, s, sev, qid in issues]}


def _hypotheses(messages, system):
    c = messages[0]["content"]
    sigs = json.loads(re.search(r"<signals>\n(.*?)\n</signals>", c, re.S).group(1))
    hyps = json.loads(re.search(r"<hypotheses>\n(.*?)\n</hypotheses>", c, re.S).group(1))
    out = []
    stems = lambda text: {w[:5] for w in re.findall(r"[а-яіїєґ’']{5,}", text.lower())}  # noqa: E731
    for h in hyps:
        # два спільні корені: одне слово на кшталт «річ» збігається з чим завгодно
        hit = [x for x in sigs if len(stems(h["text"]) & stems(x["claim"] + json.dumps(x["quotes"], ensure_ascii=False))) >= 2]
        strong = [x for x in hit if x["level"] != "гіпотеза"]
        status = "supported" if strong else "not_enough"
        out.append({"hypothesis_id": h["id"], "status": status, "signal_keys": [x["key"] for x in hit],
                    "explanation": "Офлайн-режим: зіставлення за ключовими словами." + (f" Сигнали: {', '.join(x['key'] for x in hit)}." if hit else " Прямих сигналів немає.")})
    return {"checks": out}


def _skeptic(messages, system):
    c = messages[0]["content"]
    if "<alternatives>" in c:
        alts = json.loads(re.search(r"<alternatives>\n(.*?)\n</alternatives>", c, re.S).group(1))
        return {"items": [{"title": a["title"], "counter_arguments": [
            "Сигнали з першої хвилі якісні: частку сегмента треба перевірити кількісно.",
            f"Альтернатива відмовляється від «{a['gives_up'][:60]}», а це може бути частиною аудиторії."]} for a in alts]}
    d = json.loads(re.search(r"<claim_with_evidence>\n(.*?)\n</claim_with_evidence>", c, re.S).group(1))
    n, counter = d["respondents"], len(d["counter_evidence"])
    verdict = "holds" if n >= 8 and counter <= n / 4 else ("weakens" if n >= 3 else "fails")
    return {"verification": [{"question": "Чи не тримається висновок на одній гучній людині?",
                              "answer": f"Докази від {n} респондентів."},
                             {"question": "Чи є протидокази?", "answer": f"Протидоказів: {counter}."}],
            "alternative_explanations": ["Вибірка набрана через канали бренду і може бути прихильною."],
            "verdict": verdict, "summary": f"Офлайн-перевірка: {n} респондентів, {counter} протидоказів."}


def _alternatives(messages, system):
    c = messages[0]["content"]
    sigs = json.loads(re.search(r"<signals>\n(.*?)\n</signals>", c, re.S).group(1))
    keys = [x["key"] for x in sigs if x["level"] != "гіпотеза"]
    pick = lambda *ws: [x["key"] for x in sigs if any(w in x["claim"].lower() for w in ws) and x["key"] in keys]
    return {"alternatives": [
        {"title": "Річ для тих, хто виражає себе", "segment": "Люди, які вбираються, щоб їх помітили",
         "needs": ["річ як самовираження"], "aesthetic": "Один сміливий елемент у кожній речі",
         "gives_up": "Покупців, яким потрібна лише проста база", "signal_keys": pick("принт", "самовираж", "реклам"), "hypotheses_used": [],
         "risks": ["Ніша може бути вузькою"], "to_validate": ["Частка тих, хто купить помітну річ", "Ціна за неї"]},
        {"title": "Річ, яка не підводить", "segment": "Ті, хто носить таке щодня",
         "needs": ["посадка", "довговічність"], "aesthetic": "Спокійна база з одним акцентом",
         "gives_up": "Сміливу естетику як головний аргумент", "signal_keys": pick("сповза", "рветься", "промока", "огляд", "розмір", "ціна"), "hypotheses_used": [],
         "risks": ["Конкуренція з масмаркетом за ціною"], "to_validate": ["Чи помітять різницю за день носіння", "Межа ціни за довговічність"]},
        {"title": "Розміри поза стандартом", "segment": "Люди, яким звичайна сітка не підходить",
         "needs": ["розмірна сітка"], "aesthetic": "Крій, який масштабується під зріст",
         "gives_up": "Широку аудиторію стандартних розмірів", "signal_keys": pick("розмір"), "hypotheses_used": [],
         "risks": ["Обмеження виробництва за кількістю розмірів"], "to_validate": ["Скільки таких людей", "Готовність платити більше"]}]}


def _questionnaire(messages, system):
    return {"intro": "Дякуємо, що допомагаєте новому бренду. Опитування займе 7 хвилин.",
            "needs": [{"id": "N1", "text": "Рідше поправляти річ протягом дня", "source_key": "S1"},
                      {"id": "N2", "text": "Довше носити її без пошкоджень", "source_key": "S1"}],
            "kano": [{"id": f"K{i + 1}", "feature": f, "functional": f"Як ви почуватиметеся, якщо річ {f}?",
                      "dysfunctional": f"Як ви почуватиметеся, якщо річ {no}?", "source_key": "S1"}
                     for i, (f, no) in enumerate([("тримається на місці цілий день", "сповзає або перекручується"), ("ніде не тисне", "тисне надвечір"),
                                                  ("має помітну деталь", "зовсім проста"), ("служить щонайменше сезон", "служить менше сезону"),
                                                  ("є в крайніх розмірах", "є лише в середніх розмірах")])],
            "maxdiff_items": [{"id": f"M{i + 1}", "text": t, "source_key": "S1"} for i, t in enumerate(
                ["тримається на місці", "ніде не тисне", "не рветься після першого носіння", "помітна деталь", "проста, без декору", "реклама без сексуалізації",
                 "розміри для високих", "упаковка без пластику", "зрозуміла ціна", "можна купити в соцмережах"])],
            "price_product": "річ з цього опитування",
            "price_questions": [{"id": "vw_too_cheap", "text": "За якої ціни ви засумнівалися б у якості?"},
                                {"id": "vw_cheap", "text": "За якої ціни це була б вигідна покупка?"},
                                {"id": "vw_expensive", "text": "За якої ціни це почало б здаватися дорогим?"},
                                {"id": "vw_too_expensive", "text": "За якої ціни ви б точно не купили?"}]}


def _chat(messages, system):
    corpus = system[-1]["text"] if system else ""
    q = re.search(r"<question>\n(.*?)\n</question>", messages[0]["content"], re.S).group(1).lower()
    words = [w[:5] for w in re.findall(r"[а-яіїєґ']{4,}", q) if w not in ("кажуть", "скільки", "респонденти", "люди", "чому")]
    pages = [{"id": i, "respondent": t, "text": body} for i, t, body in re.findall(r'<page id="([^"]+)" title="([^"]*)">\n(.*?)\n</page>', messages[0]["content"], re.S)]
    hits = [f for f in pages + _fragments(corpus) if any(w in f["text"].lower() for w in words)][:6]
    if not hits:
        return {"citations": [], "answer": "У корпусі не знайшлося фрагментів про це.", "claims": [],
                "respondents_for": 0, "respondents_against": 0, "insufficient_evidence": "Офлайн-пошук за ключовими словами нічого не знайшов."}
    resp = {f["respondent"] for f in hits if not f["id"].startswith("book:")}
    cites = [{"fragment_id": f["id"], "quote": _sentence(f["text"], next(w for w in words if w in f["text"].lower()))} for f in hits]
    return {"citations": cites, "answer": ("Про це вже є запис у книзі бренду. " if len(resp) < len({f["respondent"] for f in hits}) else "") + f"Серед людей про це говорять щонайменше {len(resp)} (офлайн-пошук за словами, без аналізу моделлю).",
            "claims": [{"text": "Тему згадують кілька респондентів", "fragment_ids": [f["id"] for f in hits]}],
            "respondents_for": len(resp), "respondents_against": 0, "insufficient_evidence": None}


def _kb_check(messages, system):
    doc = re.search(r"<kb_document[^>]*>\n(.*?)\n</kb_document>", messages[0]["content"], re.S).group(1)
    claims = []
    for line in doc.splitlines():
        line = line.strip("-* ").strip()
        if len(line) > 40 and not line.startswith("#"):
            claims.append({"text": line[:300], "status": "needs_source", "fragment_ids": [],
                           "note": "Офлайн-режим не перевіряє твердження проти даних."})
    return {"claims": claims[:10]}


def _idea(messages, system):
    return {"supporting_signals": [], "contradicting_signals": [], "data_says": "Офлайн-режим: оцінка ідей потребує Claude API.",
            "dna_fit": "Не оцінено", "competitor_note": "Не оцінено", "pre_mortem": ["Не оцінено в офлайн-режимі"],
            "cheapest_test": "Опитування в сторіз з двома варіантами", "unknowns": "Потрібен Claude API",
            "insufficient_evidence": "Офлайн-режим"}


def _competitor(messages, system):
    m = re.search(r'<competitor name="([^"]*)" tier="([^"]*)"[^>]*>\n(.*?)\n</competitor>', messages[0]["content"], re.S)
    return {"positioning": m.group(3)[:200] if m else "", "audience": "Не оцінено", "aesthetic": "Не оцінено",
            "price_note": "", "strengths": [], "gaps": [], "comparability": f"Рівень ринку: {m.group(2) if m else '?'}",
            "overlap": "Не оцінено", "unknowns": "Офлайн-режим: профіль потребує Claude API",
            "expressiveness": 3, "price_level": 3, "brand_expressiveness": 3, "brand_price_level": 3}


def _research(messages, system):
    return {"summary": "Пошук в інтернеті недоступний в офлайн-режимі.", "sources": [],
            "insufficient_evidence": "Потрібен Claude API з інструментом web_search."}


def _claims(messages, tag="claims"):
    return json.loads(re.search(rf"<{tag}>\n(.*?)\n</{tag}>", messages[0]["content"], re.S).group(1))


def _confirm(messages, system):
    cases = json.loads(re.search(r"<cases>\n(.*?)\n</cases>", messages[0]["content"], re.S).group(1))
    return {"checks": [{"index": c["index"], "contradicts": True} for c in cases]}


def _disconfirm(messages, system):
    return {"items": [{"key": c["key"], "refutations": []} for c in _claims(messages)]}


def _questions(messages, system):
    return {"items": [{"key": c["key"], "questions": ["Скільки різних людей про це говорять?"]} for c in _claims(messages)]}


def _answers(messages, system):
    n = len({q["respondent"] for q in _claims(messages, "quotes")})
    return {"answers": [{"question": q, "answer": f"За цими цитатами: {n}. Офлайн-режим зміст не оцінює."} for q in _claims(messages, "questions")]}


def _enrich(messages, system):
    return {"items": [{"key": x["key"], "jtbd": "", "kano_prelim": "unknown", "brand_fit": "unknown",
                       "brand_fit_reason": "Офлайн-режим не оцінює відповідність ДНК.", "reactions": []} for x in _claims(messages, "signals")]}


SAYS = re.compile(r"(важлив|принципово|купую тільки|купую лише).*|.*(важлив|принципово)", re.I)
VALUES = re.compile(r"маленьк|місцев|українськ|якіст|довговічн|екологічн", re.I)
DOES = re.compile(r"(купи|взя|замови)(ла|в|ли)\b.*(маркетплейс|знижк|супермаркет|найдешевш)", re.I)


def _say_do(corpus: str) -> list[dict]:
    """Одна людина: спершу каже, що для неї важливо, а остання покупка була зовсім іншою."""
    says, does = {}, {}
    for f in _fragments(corpus):
        for sent in re.split(r"(?<=[.!?…])\s+", f["text"]):
            if SAYS.search(sent) and VALUES.search(sent):
                says.setdefault(f["respondent"], (f["id"], sent.strip()))
            elif DOES.search(sent):
                does.setdefault(f["respondent"], (f["id"], sent.strip()))
    return [{"says_fragment": says[r][0], "says": says[r][1], "does_fragment": does[r][0], "does": does[r][1],
             "note": "Слова й остання покупка розходяться."} for r in says if r in does]


def _insights(messages, system):
    return {"segments": [], "ladders": [], "say_do_gaps": _say_do(system[-1]["text"] if system else ""), "lead_users": [], "aesthetics": [],
            "insufficient_evidence": "Глибинний шар потребує Claude API."}


def _selfcheck(messages, system):
    return {"checks": [{"index": x["index"], "keep": True, "reason": "Офлайн-режим не перевіряє."} for x in _claims(messages, "items")]}


def _pilot(messages, system):
    return {"issues": []}


def _verify(messages, system):
    return {"checks": [{"index": c["index"], "supported": bool(c["fragments"])} for c in _claims(messages)]}


def offline_llm() -> FakeLLM:
    return FakeLLM({
        **HANDLERS, "survey_plan.audit": _audit, "coding.codebook": _codebook, "coding.code": _coding, "coding.reliability": _reliability,
        "analysis.themes": _themes, "prioritization.hypotheses": _hypotheses, "strategy.skeptic": _skeptic,
        "strategy.counterarguments": _skeptic, "strategy.alternatives": _alternatives, "quant.questionnaire": _questionnaire,
        "search.chat": _chat, "knowledge.check": _kb_check, "ideas.assess": _idea, "competitors.profile": _competitor,
        "research.web": _research, "prioritization.disconfirm": _disconfirm, "prioritization.confirm": _confirm, "coding.merge": lambda messages, system: {"codes": []}, "prioritization.formalize": lambda messages, system: {"items": []}, "prioritization.enrich": _enrich,
        "strategy.skeptic_questions": _questions, "strategy.skeptic_answers": _answers, "analysis.insights": _insights,
        "quant.pilot": _pilot, "coding.selfcheck": _selfcheck, "search.verify": _verify,
    }, usage=Usage(0, 0))
