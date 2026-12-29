"""Офлайн-відповіді для шляху створення бренду: прості правила замість моделі, щоб екрани й тести працювали без ключа."""
import json
import re

CHECK = re.compile(r'<check id="([^"]+)">(.*?)</check>', re.S)
QUESTION = re.compile(r'<question id="([^"]+)">(.*?)</question>', re.S)
ANSWER = re.compile(r'<answer id="([^"]+)">.*?<text>(.*?)</text>', re.S)
DOC = re.compile(r"<fragment ([^>]*)>\n(.*?)\n</fragment>", re.S)
ATTR = re.compile(r'(\w+)="([^"]*)"')

# Що офлайн-режим уміє помітити: код вказівки і вираз, який її видає
SIGNS = {
    "В1.1": r"[^.!?\n]*\b(?:для всіх|усі,? хто|всім,? хто|будь-якого віку)\b[^.!?\n]*", "В1.2": r"[^.!?\n]*\b(?:якісні речі|якісний одяг|гарний одяг)\b[^.!?\n]*",
    "В3.3": r"[^.!?\n]*\b(?:бавовн|поліамід|щільн|ден\b)[^.!?\n]*", "В3.4": r"[^.!?\n]*\b(?:унікальн|високої якості|індивідуальн)[^.!?\n]*",
    "В4.3": r"[^.!?\n]*\b(?:шкарпет|одяг|сумк|рюкза|взутт|плащ|дощовик)\w*[^.!?\n]*", "В11.4": r"[^.!?\n]*\b(?:нам потрібні гроші|потребуємо коштів)[^.!?\n]*",
}
WHERE = {"В4.3": "назв"}  # ця вказівка дивиться лише на самі назви, а не на опис бренду
VAGUE = re.compile(r"якіс|всіх|усіх|гарн|круто|стильн|унікальн|модн", re.I)


def _docs(messages) -> list[dict]:
    return [{**dict(ATTR.findall(a)), "text": body} for a, body in DOC.findall(messages[0]["content"])]


def _first(text: str) -> str:
    return re.split(r"(?<=[.!?…])\s+|\n", text.strip())[0]


def _stems(text: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[а-яіїєґ]{4,}", text.lower())}


def clarify(messages, system):
    vague = [(q, t) for q, t in ANSWER.findall(messages[0]["content"]) if len(t.strip()) < 40 and VAGUE.search(t)]
    return {"items": [{"question_id": q, "ask": "Який останній випадок це показує?"} for q, _ in vague[:3]]}


def compare(messages, system):
    topics: dict[str, dict[str, dict[str, str]]] = {}
    for d in _docs(messages):
        topics.setdefault(d["topic"], {}).setdefault(d["question"], {})[d["who"]] = d["text"]
    out = []
    for t, asked in topics.items():
        both = [list(x.items())[:2] for x in asked.values() if len(x) > 1]
        if not both:
            who, text = next(iter(next(iter(asked.values())).items()))
            out.append({"topic_id": t, "verdict": "agree", "quotes": [], "note": "Відповіла одна людина.", "only_one": [{"who": who, "quote": _first(text)}]})
            continue
        # тема розходиться, якщо розійшлася відповідь хоча б на одне її запитання
        close = lambda pair: len(_stems(pair[0][1]) & _stems(pair[1][1])) / max(1, min(len(_stems(x[1])) for x in pair)) >= 0.4  # noqa: E731
        apart = next((x for x in both if not close(x)), None)
        out.append({"topic_id": t, "verdict": "differ" if apart else "agree", "note": "Відповіді ведуть до різних рішень." if apart else "Відповіді спираються на те саме.",
                    "quotes": [{"who": w, "quote": _first(text)} for w, text in apart or []], "only_one": []})
    return {"topics": out}


def challenge(messages, system):
    seen, out = set(), []
    for d in _docs(messages):
        if d["topic"] not in seen:
            seen.add(d["topic"])
            out.append({"topic_id": d["topic"], "question": "Хто, крім тебе, це підтвердив?", "quote": _first(d["text"])})
    return {"topics": out}


def hints(messages, system):
    found = []
    for code, _ in CHECK.findall(messages[0]["content"]):
        for d in _docs(messages):
            fits = code in SIGNS and WHERE.get(code, "") in d.get("title", "").lower()
            m = re.search(SIGNS[code], d["text"], re.I) if fits else None
            if m:
                found.append({"check_id": code, "quote": m.group(0).strip(), "second_quote": "", "note": "Помічено за словами, без розуміння змісту."})
                break
    return {"findings": found}


def objections(messages, system):
    against = [d for d in _docs(messages) if d.get("title", "").startswith(("Проти", "Вказівка"))]
    return {"objections": [{"text": "Якщо це так, рішення тримається на слабкому місці.", "quote": _first(d["text"])} for d in against[:3]]}


def materials(messages, system):
    text = "\n".join(d["text"] for d in _docs(messages))
    parts = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if len(p.strip()) > 40]
    out = []
    for q, body in QUESTION.findall(messages[0]["content"]):
        best = max(parts, key=lambda p: len(_stems(p) & _stems(body)), default=None)
        if best and len(_stems(best) & _stems(body)) >= 2:
            out.append({"question_id": q, "quote": best})
    return {"matches": out}


FUTURE = re.compile(r"купл|купит|купува(ти|л)муть|готов|замовл|доплат", re.I)
CAUSE = re.compile(r"через|тому що|\bбо\b|причин|завдяки|довіря", re.I)


def kinds(messages, system):
    found = json.loads(re.search(r"<claims>\n(.*?)\n</claims>", messages[0]["content"], re.S).group(1))
    return {"items": [{"key": c["key"], "kind": "future" if FUTURE.search(c["claim"]) else "cause" if CAUSE.search(c["claim"]) else "experience"} for c in found]}


TOPICS = [(r"ціна|ціну|грн|плат", "willingness to pay price consumer goods"), (r"купл|купит|замовл", "purchase intention new product sales"),
          (r"сповза|розмір|посадк|муля", "clothing fit comfort satisfaction"), (r"реклам|сексуал", "sexualized advertising brand attitude")]


def queries(messages, system):
    out = []
    for d in _docs(messages):
        topic = next((t for w, t in TOPICS if re.search(w, d["text"], re.I)), "clothing purchase decision")
        out.append({"id": d["id"], "topic": "поведінка покупців", "support": topic, "refute": f"{topic} overestimated"})
    return {"items": out}


def literature(messages, system):
    """Обидві офлайн-праці показують, що слова про покупку перебільшують справжню."""
    return {"items": [{"id": d["id"], "stance": "contradicts", "finding": "Те, що люди кажуть про майбутню купівлю, перебільшує справжню", "quote": _first(d["text"].split("\n", 1)[1]),
                       "measured": "deeds", "similar": "medium", "why_similar": "інші речі, але той самий вид рішення"} for d in _docs(messages)]}


FEATURES = [("що спиняє", r"сповза|муля|рветь|стрілк|тисне|незручн|зациплю", "Річ підводить у звичайний день"), ("ціна", r"грн|ціна|ціну|дорог|дешев|знижк", "Рахує, на скільки вистачить речі"),
            ("що переконує", r"відгук|радять|подруг|фото|прикла", "Вірить тим, хто вже носив"), ("потреба", r"зручн|комфорт|тепл|щодня|робот", "Хоче забути про річ до вечора"),
            ("що радує", r"гарн|подоба|колір|краси|любл", "Тішиться, коли річ помітили")]
PATH = [("need", r"потріб|закінчил|порвал|стрілк", "Стара річ підвела"), ("search", r"шука|дивлю|інстаграм|сайт|магазин", "Шукає там, де вже купувала"),
        ("compare", r"порівню|відгук|склад|розмір", "Порівнює розмір і відгуки"), ("buy", r"купую|купила|купил|замов", "Платить"), ("wear", r"ношу|носила|вдяга|сповза", "Носить цілий день")]
DOUBTS = [("не вгадаю розмір", r"розмір"), ("порветься за раз", r"рветь|порвал|стрілк"), ("буде сповзати", r"сповза|з'їжджа"), ("задорого для такої речі", r"дорог")]


def _said(docs: list[dict], pattern: str, limit: int) -> list[dict]:
    """По одній цитаті від людини: перше речення, де є потрібне слово."""
    out, seen = [], set()
    for d in docs:
        m = re.search(rf"[^.!?\n]*(?:{pattern})[^.!?\n]*[.!?…]?", d["text"], re.I)
        if m and d.get("respondent") not in seen and len(out) < limit:
            seen.add(d.get("respondent"))
            out.append({"fragment_id": d["id"], "quote": m.group(0).strip()})
    return out


def people(messages, system):
    docs = [{**dict(ATTR.findall(a)), "text": re.sub(r"^\[питання: .*?\]\n", "", body, flags=re.S)} for a, body in DOC.findall(system[-1]["text"])]
    traits = [{"kind": k, "text": t, "quotes": q} for k, w, t in FEATURES if (q := _said(docs, w, 4))]
    return {"portraits": [{"name": "Та, що купує надовго", "situation": "Річ потрібна на кожен день і має витримати його весь.", "traits": traits}] if traits else [],
            "path": [{"stage": st, "does": does, "feels": "", "quotes": q} for st, w, does in PATH if (q := _said(docs, w, 2))],
            "doubts": [{"text": t, "quotes": q} for t, w in DOUBTS if (q := _said(docs, w, 40))]}


def propositions(messages, system):
    found = json.loads(re.search(r"<conclusions>\n(.*?)\n</conclusions>", messages[0]["content"], re.S).group(1))
    lead = [("Зранку вдягаєш і до вечора про річ не згадуєш.", "людей, яким важливіша ціна за раз"), ("Одна річ, яку помітять, навіть якщо решта звичайна.", "тих, хто шукає непомітне")]
    return {"variants": [{"text": text, "for_keys": [c["key"]], "against_keys": [x["key"] for x in found if x["key"] != c["key"] and x["against"]][:1], "gives_up": gives, "rival": ""}
                         for (text, gives), c in zip(lead, found)]}


def book_check(messages, system):
    """Офлайн помічає лише пряме: сором, крик великими літерами, знижку як головне."""
    content = messages[0]["content"]
    text = re.search(r"<text>\n(.*?)\n</text>", content, re.S).group(1)
    rules = re.findall(r'<rule id="([^"]+)"[^>]*>(.*?)</rule>', content)
    out = []
    for sign, word, why in ((r"сховай|недолік|сором|схуд", r"сором|тіл", "Текст соромить за тіло, а ви домовилися цього не робити."), (r"лише сьогодні|встигни|останній шанс", r"тис|поспі|спок|крич", "Текст підганяє, а ви домовилися говорити спокійно.")):
        m = re.search(rf"[^.!?\n]*(?:{sign})[^.!?\n]*[.!?…]?", text, re.I)
        rule = next((i for i, t in rules if re.search(word, t, re.I)), None)
        if m and rule:
            out.append({"excerpt": m.group(0).strip(), "rule_id": rule, "why": why, "instead": ""})
    asks = [t for w, t in ((r"доставк", "доставка"), (r"поверн|обмін", "обмін і повернення")) if re.search(w, text, re.I) and not any(re.search(w, r, re.I) for _, r in rules)]
    return {"findings": out, "no_rule": asks}


HANDLERS = {"brandbook.people": people, "brandbook.propositions": propositions, "brandbook.check": book_check, "research.queries": queries, "research.compare": literature, "prioritization.kinds": kinds, "journey.clarify": clarify, "journey.compare": compare, "journey.challenge": challenge, "journey.hints": hints,
            "journey.objections": objections, "journey.materials": materials}
