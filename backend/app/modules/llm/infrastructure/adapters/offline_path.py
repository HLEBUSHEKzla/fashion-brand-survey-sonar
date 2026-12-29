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
    "В4.3": r"[^.!?\n]*\b(?:колготк|шкарпет|одяг|сумк|взутт)\w*[^.!?\n]*", "В11.4": r"[^.!?\n]*\b(?:нам потрібні гроші|потребуємо коштів)[^.!?\n]*",
}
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
            m = re.search(SIGNS[code], d["text"], re.I) if code in SIGNS else None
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


HANDLERS = {"research.queries": queries, "research.compare": literature, "prioritization.kinds": kinds, "journey.clarify": clarify, "journey.compare": compare, "journey.challenge": challenge, "journey.hints": hints,
            "journey.objections": objections, "journey.materials": materials}
