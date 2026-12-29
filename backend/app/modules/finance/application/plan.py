"""Бізнес-план, дві хвилини про бренд і заявка на грант складаються з уже вирішеного. Порожнє місце лишається порожнім."""
from sqlalchemy.orm import Session

from app.modules.finance.application.commands import current, with_real
from app.modules.finance.application.path_facts import from_samples, words
from app.modules.journey.api import current_decisions, decision_out, gather_facts, number, project_steps, sheet
from app.modules.projects.api import get_context
from app.shared.events import collect
from app.shared.word import build

SECTIONS = [
    ("Резюме", ["idea", "proposition", "money_decision"]), ("Бізнес", ["mission", "final_mission", "ownership", "roles"]), ("Продукт", ["concept", "items", "item_cards", "materials"]),
    ("Ринок", ["audience", "portraits", "competitors", "niche", "prices"]), ("Маркетинг", ["positioning", "voice", "touch", "channels", "first_posts"]),
    ("Операції", ["capacity", "thresholds", "returns", "unboxing"]), ("Фінанси", ["money_rules", "funding", "price"]),
]
SPEECH_WORDS = 280  # дві хвилини спокійної мови
CALC = {"ground": "calculated", "ground_label": "порахували"}


def _agreed(s: Session, project_id: int) -> dict[str, dict]:
    titles = {t.slot: (t.title, n) for n, st in project_steps(s, project_id).items() for t in st.topics}
    return {d.slot: {**decision_out(d), "title": titles[d.slot][0]} for d in current_decisions(s, project_id) if d.outcome == "agreed" and d.slot in titles}


def business_plan(s: Session, project_id: int) -> dict:
    done, where = _agreed(s, project_id), {t.slot: (t.title, n) for n, st in project_steps(s, project_id).items() for t in st.topics}
    row = current(s, project_id)
    got = with_real(s, project_id, row) if row else None
    pages: dict[str, list] = {}
    for part in collect(s, "BookPages", {"project_id": project_id}):
        for k, blocks in part.items():
            pages.setdefault(k, []).extend(blocks)
    sections = []
    for title, slots in SECTIONS:
        parts = [{"title": done[x]["title"], "text": done[x]["statement"], "ground": done[x]["ground"], "ground_label": done[x]["ground_label"]} for x in slots if x in done]
        if title == "Продукт":
            parts += [{k: b.get(k) for k in ("title", "text", "table", "ground", "ground_label")} for b in pages.get("collection", []) if b["key"] == "items_table"]
        if title == "Фінанси" and got:
            parts += [{"title": a, "text": b, **CALC} for a, b in words(got)]
            parts += [{"title": "Звідки собівартість", "text": note, **CALC}] if (note := from_samples(s, project_id)) else []
        lack = [{"title": where[x][0], "step": where[x][1]} for x in slots if x not in done and x in where]
        if title == "Фінанси" and not got:
            lack.append({"title": "розрахунок грошей", "step": 5})
        sections.append({"title": title, "parts": parts, "lacking": lack})
    return {"sections": sections, "speech": speech(s, project_id, done, got), "sides": sides(done, got, gather_facts(s, project_id), bool(row and row.numbers.get("target_markup")))}


def sides(done: dict[str, dict], got: dict | None, known: dict, own_target: bool) -> list[dict]:
    """Сильне, слабке, можливості й загрози: лише те, що вже видно з рішень і чисел. Головне обирає команда."""
    say = lambda slot: done[slot]["statement"] + (" (поки здогад)" if done[slot]["ground"] == "assumption" else "") if slot in done else ""  # noqa: E731
    slow = got["scenarios"]["slow"] if got else {}
    found = {
        "Сильне": [say("proposition"), got and slow["lowest"] >= 0 and "Удвічі повільніші продажі ви витримаєте.", got and got["markup"] and not got["markup"]["below"] and f"Націнка {number(got['markup']['markup'], '.1f')} не нижча за {number(got['markup']['target'], '.1f')}: {'так ви вирішили' if own_target else 'це досвід курсу'}."],
        "Слабке": [known.get("cost_guess") and "Собівартість поки здогад.", known.get("missing_costs") and f"Не враховано: {known['missing_costs']}.", known.get("makers") == 1 and "Виробник лише один.",
                   (known.get("role_load") or 0) >= 0.8 and f"Майже за все відповідає одна людина: {known['role_top']}."],
        "Можливості": [say("niche"), say("open_need")],
        "Загрози": [got and slow["negative_month"] and f"Якщо продажі підуть удвічі повільніше, гроші скінчаться на {slow['negative_month']}-й місяць.", known.get("losing_channels") and f"Збиткові канали: {known['losing_channels']}.",
                    known.get("driver_effect") and f"Помилка на 10% у числі «{known['driver']}» змінює заробіток з речі на {number(known['driver_effect'], '%')}."],
    }
    return [{"title": k, "items": items} for k, xs in found.items() if (items := [x for x in xs if x])]


def speech(s: Session, project_id: int, done: dict[str, dict], got: dict | None) -> dict:
    """Пояснення бренду за дві хвилини: ваші ж слова в порядку, у якому їх легко слухати."""
    order = [("Що це", "idea"), ("Для кого", "audience"), ("Чому нас оберуть", "proposition"), ("Хто ми за характером", "character"), ("Що шиємо першим", "concept")]
    lines = [{"title": t, "text": " ".join(done[k]["statement"].split("\n")[:2])} for t, k in order if k in done]
    if got and got["left"] > 0 and got["break_even"]:
        lines.append({"title": "Як це заробляє", "text": f"Річ коштує нам {number(round(got['cost']))} грн, продаємо за {number(round(got['price']))}. Після всіх витрат лишається {number(round(got['left']))}. У нуль виходимо від {got['break_even']['units']} речей на місяць."})
    if got:
        lines.append({"title": "Скільки треба", "text": f"На старт {number(round(got['launch']))} грн, із запасом на пів року {number(round(got['need_with_reserve']))}."})
    count = sum(len(x["text"].split()) for x in lines)
    return {"lines": lines, "words": count, "too_long": count > SPEECH_WORDS}


def plan_docx(s: Session, project_id: int) -> bytes:
    p = business_plan(s, project_id)
    pages = [{"title": x["title"], "blocks": [{"title": b["title"], "text": b.get("text"), "table": b.get("table"), "note": f"Підстава: {b['ground_label']}."} for b in x["parts"]]
              + ([{"title": "", "note": "Ще не вирішено: " + ", ".join(v["title"].lower() for v in x["lacking"]) + "."}] if x["lacking"] else [])} for x in p["sections"]]
    if p["speech"]["lines"]:
        pages.insert(0, {"title": "Бренд за дві хвилини", "blocks": [{"title": x["title"], "text": x["text"]} for x in p["speech"]["lines"]]})
    return build(get_context(s, project_id).name, "Бізнес-план. Складено з рішень команди, порожні місця позначено", pages)


GRANT = [("problem", "Проблема", ["niche", "open_need"]), ("goal", "Мета", ["mission", "final_mission"]), ("actions", "Дії", ["concept", "items"]), ("after", "Життя після гранту", ["money_rules", "next_items"]),
         ("budget", "Бюджет", []), ("team", "Команда", [])]


def grant(s: Session, project_id: int) -> list[dict]:
    """Кожне твердження з місцем, звідки воно взялося. Чого ще немає, те й написано."""
    done, own = _agreed(s, project_id), sheet(s, project_id, "grant")
    row = current(s, project_id)
    got = with_real(s, project_id, row) if row else None
    roles = [f"{r['area']}: {r['who']}" for r in sheet(s, project_id, "roles") if r.get("who")]
    out = []
    for key, title, slots in GRANT:
        parts = [{"text": own[key], "source": "ви написали для заявки"}] if own.get(key) else []
        parts += [{"text": done[x]["statement"], "source": f"рішення «{done[x]['title']}», {done[x]['ground_label']}"} for x in slots if x in done]
        if key == "budget" and got:
            parts.append({"text": f"На старт {number(round(got['launch']))} грн, із запасом {number(round(got['need_with_reserve']))} грн.", "source": "розрахунок"})
        if key == "team" and roles:
            parts.append({"text": "\n".join(roles), "source": "хто за що відповідає"})
        out.append({"key": key, "title": title, "parts": parts})
    return out


def grant_docx(s: Session, project_id: int) -> bytes:
    pages = [{"title": x["title"], "blocks": [{"text": p["text"], "note": f"Джерело: {p['source']}."} for p in x["parts"]] or [{"note": "Ще не вирішено."}]} for x in grant(s, project_id)]
    return build(get_context(s, project_id).name, "Чернетка заявки на грант", pages)
