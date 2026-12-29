"""Чернетка анкети та її баланс: минуле, вибір, майбутнє.

Порядок запитань не випадковий. Спершу те, що людина справді робила, потім незручності, потім вибір,
і лише наприкінці ставлення до ідеї: раніше почуте запитання підказує відповідь на наступне.
Роль запитання записано в полі method. Для анкет, складених без нього, роль видно зі слів.
"""
import re

PAST = re.compile(r"востаннє|останн\w+ (раз|купівл|покупк|замовлен|річ|пар)|минул\w+|за (останн\w+|пів ?року|рік|місяць)|пригадай|згадай|коли ви купували", re.I)
HYPOTHETICAL = re.compile(r"чи (купили|замовили|придбали|носили|хотіли) б|купил[аи]? б|чи готов|уявіть|якби|скільки б ви|чи сподобал\w+ б", re.I)
CERTAINTY = re.compile(r"наскільки (ви |ти )?(в цьому )?(впевнен|певн)", re.I)
STYLE = re.compile(r"стил\w* (вашого |твого )?(одяг|вбранн)|як (ви |ти )?(зазвичай |найчастіше )?одяга|ваш\w* стил|гардероб", re.I)

INTENT = "intent"
MIN_PAST = 2  # той самий поріг, що в реєстрі методик: plan_balance
YES = ("так, куплю", "швидше так")

# Перевірки, які додають до готової анкети. Не більше трьох: довгу анкету кидають на половині
CHECKS = {
    "certainty": {"why": "Відсіює ввічливе «так»: окремо рахуємо тих, хто впевнений на 8 і більше.",
                  "question": {"text": "Наскільки ви впевнені в попередній відповіді, від 0 до 10?", "type": "likert", "scale": {"min": 0, "max": 10}, "method": "certainty"}},
    "repeat": {"why": "Те саме іншими словами: видно, чи відповідають не навмання.",
               "question": {"text": "Якби така річ уже продавалася, ви б її замовили?", "type": "single", "options": ["так", "ні", "не знаю"], "method": "repeat"}},
    "knows_brand": {"why": "Розділяє своїх і незнайомих. Без цього симпатію до вас не відрізнити від попиту.",
                    "question": {"text": "Чи знали ви про нас до цієї анкети?", "type": "single", "options": ["ні, вперше чую", "так, знаю вас"], "method": "knows_brand"}},
    "style": {"why": "Покаже, чи пов'язаний стиль одягу з рештою відповідей.",
              "question": {"text": "Як ви зазвичай одягаєтеся?", "type": "multi", "method": "style",
                           "options": ["базово й просто", "класично", "спортивно", "ніжно, жіночно", "яскраво, з візерунками", "багато чорного", "вінтаж", "по-різному, за настроєм"]}},
    "last_purchase": {"why": "Минуле люди знають краще за майбутнє.",
                      "question": {"text": "Коли ви востаннє купували {goods}?", "type": "single", "method": "bought", "segment": False,
                                   "options": ["цього місяця", "за останні пів року", "понад пів року тому", "не купую"]}},
}
BOUGHT = ("цього місяця", "за останні пів року")


def tense(q: dict) -> str:
    """past | future | '' — про що питаємо."""
    if q.get("method") in ("bought", "past"):
        return "past"
    if q.get("method") in (INTENT, "repeat") or HYPOTHETICAL.search(q.get("text", "")):
        return "future"
    return "past" if PAST.search(q.get("text", "")) else ""


def balance(plan: dict | None) -> dict:
    qs = [q for q in (plan or {}).get("questions", []) if q.get("method") != "attention_check"]
    has = lambda method, words: sum(q.get("method") == method or bool(words and words.search(q.get("text", ""))) for q in qs)  # noqa: E731
    tenses = [tense(q) for q in qs]
    return {"plan_questions": len(qs), "past_questions": tenses.count("past"),
            # намір із запитанням про впевненість поруч — свідомий хід, а не помилка
            "hypothetical_questions": sum(bool(HYPOTHETICAL.search(q.get("text", ""))) and q.get("method") not in (INTENT, "repeat") for q in qs),
            "intent_questions": tenses.count("future"), "certainty_questions": has("certainty", CERTAINTY), "style_questions": has("style", STYLE)}


def missing_checks(plan: dict | None) -> list[str]:
    qs = (plan or {}).get("questions", [])
    used = {q.get("method") for q in qs}
    out = []
    if qs and balance(plan)["past_questions"] < MIN_PAST and "bought" not in used:
        out.append("last_purchase")
    out += [k for k in ("knows_brand", "certainty", "style", "repeat") if k not in used]
    b = balance(plan)
    if b["certainty_questions"] or not b["intent_questions"]:
        out = [k for k in out if k != "certainty"]
    if not b["intent_questions"]:
        out = [k for k in out if k != "repeat"]
    if b["style_questions"]:
        out = [k for k in out if k != "style"]
    return out


def add_check(plan: dict, kind: str, goods: str) -> dict:
    """Додає одну перевірку поруч із запитанням, до якого вона належить."""
    if kind not in CHECKS:
        raise ValueError("Такої перевірки немає")
    qs = [dict(q) for q in plan.get("questions", [])]
    q = {**CHECKS[kind]["question"], "id": free_id(qs), "goal_ids": [], "block": "form"}
    q["text"] = q["text"].format(goods=goods)
    intent = next((i for i, x in enumerate(qs) if x.get("method") == INTENT or tense(x) == "future"), None)
    if kind in ("certainty", "repeat"):
        if intent is None:
            raise ValueError("Спершу потрібне запитання про намір купити: перевіряти ще нема чого")
        q["of"], q["goal_ids"] = qs[intent]["id"], qs[intent].get("goal_ids", [])
        at = intent + 1 if kind == "certainty" else len(qs)
    else:
        at = 0 if kind == "last_purchase" else len(qs)
    qs.insert(at, q)
    return {**plan, "questions": qs}


def set_version(plan: dict, question_id: str, text_b: str) -> dict:
    """Друге формулювання того самого запитання. Порожнє прибирає його."""
    qs = [dict(q) for q in plan.get("questions", [])]
    q = next((q for q in qs if q["id"] == question_id), None)
    if q is None:
        raise KeyError(question_id)
    text_b = text_b.strip()
    if text_b and text_b.lower() == q["text"].strip().lower():
        raise ValueError("Друга версія має питати про те саме, але іншими словами")
    if text_b and q.get("type") not in ("single", "multi"):
        raise ValueError("Порівняти дві версії можна лише для запитання з варіантами відповіді")
    if text_b:
        q["text_b"] = text_b
    else:
        q.pop("text_b", None)
    return {**plan, "questions": qs}


def free_id(questions: list[dict]) -> str:
    used = {q["id"] for q in questions}
    n = len(questions) + 1
    while f"Q{n}" in used:
        n += 1
    return f"Q{n}"


def starter_plan(goods: str, hypotheses: list[str]) -> dict:
    """Чернетка, з якої починає ведучий. Її треба правити під себе, для того вона й коротка."""
    price = [("too_cheap", "За якої ціни ви засумнівалися б у якості?"), ("cheap", "Яку ціну ви назвали б вигідною?"),
             ("expensive", "Яка ціна вже дорога, але ви б іще подумали?"), ("too_expensive", "За якої ціни ви точно не купите?")]
    qs = [
        {"text": f"Коли ви востаннє купували {goods}?", "type": "single", "options": CHECKS["last_purchase"]["question"]["options"], "method": "bought", "goal_ids": ["G1"], "segment": True},
        {"text": "Розкажіть про ту покупку: що саме взяли, де, за скільки і чому саме це?", "type": "open", "method": "past", "goal_ids": ["G1", "G3"]},
        {"text": "Пригадайте останній раз, коли така річ вас підвела. Що сталося і що ви зробили?", "type": "open", "method": "past", "goal_ids": ["G2"]},
        {"text": "Що ви вже пробували, щоб цього не ставалося?", "type": "open", "goal_ids": ["G2"]},
        {"text": "Де ви купували такі речі за останній рік?", "type": "multi", "options": ["магазин", "маркетплейс", "сайт бренду", "соцмережі", "маркет або ярмарок", "секонд"], "goal_ids": ["G3"]},
        {"text": "Що для вас важливіше, коли обираєте між двома схожими речами?", "type": "single", "options": ["як сидить", "матеріал", "вигляд", "ціна", "хто виробник"], "goal_ids": ["G2"]},
        {**CHECKS["style"]["question"], "goal_ids": ["G1"]},
        *({"text": t, "type": "price", "unit": "грн", "method": f"van_westendorp_{k}", "goal_ids": ["G4"]} for k, t in price),
        {"text": "Щоб ми знали, що ви читаєте, оберіть «зелений».", "type": "single", "options": ["синій", "зелений", "червоний"], "method": "attention_check", "expected": "зелений", "goal_ids": []},
        {"text": "Прочитайте опис ідеї. Що в ній незрозуміле або зайве?", "type": "open", "goal_ids": ["G5"]},
        {"text": "Якщо така річ коштуватиме як остання куплена, чи купите ви її?", "type": "single", "options": [*YES, "не знаю", "швидше ні", "ні"], "positive": list(YES), "method": INTENT, "goal_ids": ["G5"]},
        {**CHECKS["certainty"]["question"], "goal_ids": ["G5"], "of": "Q14"},
        {**CHECKS["knows_brand"]["question"], "goal_ids": []},
        {"text": "Скільки вам років?", "type": "single", "options": ["до 18", "18–24", "25–34", "35–44", "45 і більше"], "goal_ids": []},
    ]
    return {
        "title": "Чернетка анкети", "version": "0.1",
        "goals": [{"id": "G1", "text": f"Хто ці люди і як вони купують {goods}."}, {"id": "G2", "text": "Що їм муляє і як вони з цим справляються."},
                  {"id": "G3", "text": "Де купують і звідки дізнаються."}, {"id": "G4", "text": "Скільки платять і яку ціну вважають нормальною."},
                  {"id": "G5", "text": "Чи зрозуміла ідея і чи готові за неї платити."}],
        "hypotheses": [{"id": f"H{i}", "goal_id": "", "text": t} for i, t in enumerate(hypotheses, 1)],
        "sample_plan": {"target_segments": [], "planned_forms": 60, "planned_interviews": 10, "recruitment_channels": []},
        "questions": [{"id": f"Q{i}", "block": "form", **q} for i, q in enumerate(qs, 1)],
        "interview_guide": ["Розкажіть про свій останній раз, коли купували таке.", "Що було перед тим? Коли зрозуміли, що треба нова річ?",
                            "Між чим вибирали? Що вас ледь не зупинило?", "Покажіть, якщо не важко, що носите найчастіше. Чому саме це?",
                            "Що дратує в речах, які вже маєте?", "Що ви купили б удруге не думаючи?"],
    }


def is_reaction(q: dict) -> bool:
    """Чи питаємо про ставлення до ідеї, ціни або самого бренду. За такими відповідями не можна вирішувати, хто «наш»."""
    method = q.get("method") or ""
    return tense(q) == "future" or method in (INTENT, "repeat", "certainty", "knows_brand", "attention_check") or method.startswith(("van_westendorp", "kano", "maxdiff"))


def is_style(q: dict) -> bool:
    return q.get("method") == "style" or bool(STYLE.search(q.get("text", "")))
