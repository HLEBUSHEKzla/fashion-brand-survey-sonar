"""Перевірки назви: що дивимось, де і що вважаємо зробленим. Сонар дає посилання, а не гарантію."""
import re

CHECKS = {
    "exact": {"title": "Такий самий знак", "about": "Точний збіг у реєстрі знаків. Класи запишіть через кому.",
              "links": [["Реєстр знаків України", "https://sis.nipo.gov.ua/uk/search/simple/"], ["Світова база ВОІВ", "https://branddb.wipo.int/"]]},
    "similar": {"title": "Схожі знаки", "about": "Схожі за звучанням і написанням: з іншою літерою, латиницею, з подвоєнням.",
                "links": [["TMview", "https://www.tmdn.org/tmview/"], ["Світова база ВОІВ", "https://branddb.wipo.int/"]]},
    "domain": {"title": "Адреса сайту", "about": "Домен .ua і .com або близький варіант.", "links": [["Перевірка .ua", "https://www.hostmaster.ua/whois/"]]},
    "social": {"title": "Соцмережі", "about": "Чи вільне ім'я сторінки і хто вже є під схожим.", "links": []},
    "sound": {"title": "Як звучить", "about": "Вимовте вголос, продиктуйте телефоном. Чи записали правильно?", "links": []},
    "languages": {"title": "Інші мови", "about": "Чи немає поганого значення англійською, польською, німецькою.", "links": []},
}
RESULTS = {"free": "чисто", "risk": "є схоже", "taken": "зайнято"}


def classes_in(text: str) -> set[int]:
    return {int(x) for x in re.findall(r"\b\d{1,2}\b", text or "") if 1 <= int(x) <= 45}


def done(checks: dict, kind: str) -> bool:
    return (checks.get(kind) or {}).get("result") in RESULTS


def words_in(text: str) -> list[str]:
    """Асоціації через кому, крапку з комою чи з нового рядка."""
    return [x.strip().lower() for x in re.split(r"[,;\n]", text or "") if x.strip()]
