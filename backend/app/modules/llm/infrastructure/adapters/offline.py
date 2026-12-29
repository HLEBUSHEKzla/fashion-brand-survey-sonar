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
    ("PAIN_SLIDING", "Сповзають", "Колготки сповзають або з'їжджають протягом дня", ["сповза", "з'їжджа", "з’їжджа", "спуска", "підтягу"]),
    ("PAIN_ROLLING", "Закручуються на талії", "Пояс закручується або скручується", ["закручу", "скручу", "згортає", "завертає"]),
    ("PAIN_LADDERS", "Стрілки і затяжки", "Колготки швидко рвуться, з'являються стрілки чи затяжки", ["стрілк", "затяжк", "порвал", "рвуться", "дірк", "протерл"]),
    ("PAIN_PILLING", "Катишки", "На колготках з'являються катишки", ["катишк"]),
    ("PAIN_WAIST", "Тиснуть і ріжуть", "Пояс чи резинка тисне, ріже, лишає сліди", ["тисн", "ріж", "резинк", "давить", "впива"]),
    ("PAIN_SEAMS", "Шви натирають", "Шви чи ластовиця натирають або муляють", ["шов", "шви", "натира", "муля", "ластовиц"]),
    ("FIT_SIZE", "Складно з розміром", "Важко підібрати розмір через зріст, обхвати чи сітку розмірів", ["розмір", "зріст", "висок", "довжин", "пишн", "стегн", "коротк"]),
    ("WANT_PRINTS", "Хочуть принти", "Бажання яскравих, артових чи незвичних принтів", ["принт", "візерун", "яскрав", "малюн", "кольоров"]),
    ("WANT_BASIC", "Потрібні базові чорні", "Бажання простих базових чорних колгот без декору", ["чорн", "базов", "прост"]),
    ("EXPRESS_SELF", "Річ як самовираження", "Одяг як спосіб показати характер, настрій, дивність", ["настр", "характер", "дивн", "самовираж", "приколь", "смішн"]),
    ("AD_IRRITATION", "Дратує сексуалізована реклама", "Роздратування від сексуалізованої подачі білизни", ["сексуал", "для чоловік", "об'єкт", "об’єкт", "дратує", "бісить", "принизл"]),
    ("PRICE_LIMIT", "Ціна і межа ціни", "Скільки готові платити, що дорого чи дешево", ["грн", "дорог", "дешев", "ціна", "ціну", "переплат"]),
    ("DURABILITY_VALUE", "Готові платити за довговічність", "Важливо, щоб колготки довго служили, навіть дорожче", ["довго", "служ", "носяться", "сезон", "якісн"]),
    ("CHANNEL_ONLINE", "Купують онлайн і в Instagram", "Купівля чи дізнавання через Instagram, маркетплейси, онлайн", ["інстаграм", "інст", "маркетплейс", "онлайн", "розетк", "сайт"]),
    ("CHANNEL_OFFLINE", "Купують офлайн", "Купівля в магазинах, супермаркетах, на маркетах", ["супермаркет", "магазин", "маркет диз", "ринок", "мережев"]),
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
    ("Функціональні болі з колготами", "Найчастіші болі — стрілки, сповзання і закручування на талії.", ["PAIN_LADDERS", "PAIN_SLIDING", "PAIN_ROLLING", "PAIN_PILLING"]),
    ("Посадка і тиск на талії", "Частина людей не може знайти колготки, що не тиснуть і пасують за зростом та обхватами.", ["PAIN_WAIST", "FIT_SIZE", "PAIN_SEAMS"]),
    ("Принти як самовираження", "Для частини аудиторії колготки з принтом — спосіб показати характер і настрій.", ["WANT_PRINTS", "EXPRESS_SELF"]),
    ("Базові чорні як окрема потреба", "Помітна група хоче просто якісні чорні колготки без декору.", ["WANT_BASIC"]),
    ("Неприйняття сексуалізованої реклами", "Сексуалізована подача білизни дратує значну частину аудиторії.", ["AD_IRRITATION"]),
    ("Ціна і довговічність", "Люди готові платити більше за колготки, які довго служать, але мають чітку межу ціни.", ["PRICE_LIMIT", "DURABILITY_VALUE"]),
    ("Канали купівлі", "Купівля змішана: онлайн і Instagram поруч зі звичними магазинами.", ["CHANNEL_ONLINE", "CHANNEL_OFFLINE"]),
]


def _themes(messages, system):
    m = re.search(r"<coded_data>\n(.*)\n</coded_data>", messages[0]["content"], re.S)
    codes = {c["id"]: c for c in json.loads(m.group(1))} if m else {}
    themes = []
    for name, _, ids in THEME_MAP:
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
                           "Як ви ставитеся до реклами білизни, у якій акцент на сексуальності?", "high", q["id"]))
        if re.search(r"\b(якість і ціна|ціна і якість)\b", t):
            issues.append(("CLARITY_DOUBLE", re.search(r"(якість і ціна|ціна і якість)", t).group(1),
                           "Два питання в одному: незрозуміло, на що саме відповідає людина.", "Розділіть на два питання: окремо про якість і про ціну.", "high", q["id"]))
        if t.startswith("Скільки б"):
            issues.append(("HYPOTHETICAL", "Скільки б ви заплатили", "Гіпотетична ціна без контексту зазвичай завищена.",
                           "Спитайте про останню покупку або використайте чотири питання Van Westendorp.", "medium", q["id"]))
        latin = re.findall(r"[A-Za-z]{4,}(?:\s[A-Za-z]{3,})?", t)
        if latin:
            issues.append(("CLARITY_TERM", latin[0], "Жаргон, який респондент може не зрозуміти.",
                           "Як ви зазвичай дізнаєтеся про нові бренди і де купуєте колготки?", "high", q["id"]))
    return {"issues": [{"problem_code": c, "quote": qt, "problem": p, "suggestion": s, "severity": sev, "question_id": qid}
                       for c, qt, p, s, sev, qid in issues]}


def _hypotheses(messages, system):
    c = messages[0]["content"]
    sigs = json.loads(re.search(r"<signals>\n(.*?)\n</signals>", c, re.S).group(1))
    hyps = json.loads(re.search(r"<hypotheses>\n(.*?)\n</hypotheses>", c, re.S).group(1))
    words = {"H1": "сповз", "H2": "принт", "H3": "сексуал", "H4": "цін", "H5": "посадк", "H6": "канал"}
    out = []
    for h in hyps:
        w = words.get(h["id"], h["text"][:5].lower())
        hit = [x for x in sigs if w in x["claim"].lower() or w in json.dumps(x["quotes"], ensure_ascii=False).lower()]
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
        {"title": "Артові колготки для тих, хто виражає себе", "segment": "Аудиторія артових спільнот 18–35",
         "needs": ["принти як самовираження", "без сексуалізації"], "aesthetic": "Яскраві авторські принти",
         "gives_up": "Покупців, яким потрібні лише базові чорні", "signal_keys": pick("принт", "сексуал"), "hypotheses_used": [],
         "risks": ["Ніша може бути вузькою", "Принт може розтягуватись на пишних розмірах"], "to_validate": ["Частка тих, хто купить принти", "Ціна за принт"]},
        {"title": "Колготки, що не сповзають і не тиснуть", "segment": "Ті, хто носить колготки щодня",
         "needs": ["посадка", "довговічність"], "aesthetic": "Спокійна база з одним акцентом",
         "gives_up": "Сміливу дивну естетику як головний аргумент", "signal_keys": pick("бол", "посадк", "ціна"), "hypotheses_used": [],
         "risks": ["Конкуренція з масмаркетом за ціною"], "to_validate": ["Кано для посадки і пояса", "Межа ціни за довговічність"]},
        {"title": "Розміри поза стандартом", "segment": "Люди з розмірами 4–6 і зростом від 175 см",
         "needs": ["розмірна сітка", "принти на великі розміри"], "aesthetic": "Принти, які масштабуються під розмір",
         "gives_up": "Широку аудиторію стандартних розмірів", "signal_keys": pick("посадк"), "hypotheses_used": ["H5"],
         "risks": ["Обмеження виробництва 3–4 розміри"], "to_validate": ["Розмір сегмента", "Готовність платити більше"]}]}


def _questionnaire(messages, system):
    return {"intro": "Дякуємо, що допомагаєте новому бренду. Опитування займе 7 хвилин.",
            "needs": [{"id": "N1", "text": "Рідше поправляти колготки протягом дня", "source_key": "S1"},
                      {"id": "N2", "text": "Довше носити пару без стрілок", "source_key": "S1"}],
            "kano": [{"id": f"K{i + 1}", "feature": f, "functional": f"Як ви почуватиметеся, якщо колготки {f}?",
                      "dysfunctional": f"Як ви почуватиметеся, якщо колготки {no}?", "source_key": "S1"}
                     for i, (f, no) in enumerate([("не сповзають протягом дня", "сповзають протягом дня"), ("мають пояс, що не тисне", "мають пояс, що тисне"),
                                                  ("мають авторський принт", "без жодного принта"), ("служать щонайменше сезон", "служать менше сезону"),
                                                  ("є в розмірах 5–6", "лише до розміру 4")])],
            "maxdiff_items": [{"id": f"M{i + 1}", "text": t, "source_key": "S1"} for i, t in enumerate(
                ["не сповзають", "не закручуються на талії", "не рвуться після першого носіння", "авторський принт",
                 "базовий чорний без декору", "реклама без сексуалізації", "розміри для високих", "екологічна упаковка",
                 "ціна до 500 грн", "можна купити в Instagram"])],
            "price_product": "колготки з авторським принтом, 60 ден",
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


def _insights(messages, system):
    return {"segments": [], "ladders": [], "say_do_gaps": [], "lead_users": [], "aesthetics": [],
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
