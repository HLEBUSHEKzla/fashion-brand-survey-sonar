"""З чого складається картка речі і що вважаємо повною карткою."""
import re

ROLES = {"base": "основа", "statement": "помітна річ", "trial": "проба", "extra": "доповнення"}
ROLE_HELP = {"base": "те, що купуватимуть щодня", "statement": "те, за що запам'ятають", "trial": "малий ризик, щоб дізнатися нове", "extra": "те, що додають до покупки"}
VERDICTS = {"batch": "у партію", "rework": "доопрацювати", "drop": "прибрати"}
AFTER = {"keep": "лишаємо", "rework": "переробляємо", "drop": "прибираємо"}

# Поля картки: id → (назва, що це). Перші п'ять запитань про матеріал — із зустрічі 7
TEXTS = {
    "about": ("Що це і для кого", "Одне речення: хто, коли й навіщо це вдягне"),
    "fit": ("Посадка", "Прилягає, вільна, довжина, де має бути талія чи резинка"),
    "mood": ("Настрій", "Як людина має почуватися"),
    "details": ("Деталі", "Шви, застібки, оздоблення, логотип"),
    "material": ("Матеріал", "Склад і щільність"),
    "season": ("Сезон", "Коли це носять"),
    "wear": ("Куди й як часто", "На роботу щодня, раз на місяць на свято"),
    "wash": ("Догляд", "Як це пратимуть насправді, а не як треба"),
    "shape": ("Як тримає форму", "Після дня носіння і після прання"),
    "color": ("Кольори", "Перелік через кому"),
}
CHOICES = {
    "material_from": ("Звідки знаємо склад", {"seller": "зі слів продавця", "label": "з документа чи бірки", "test": "перевірили самі"}),
    "mockup": ("З чого макет", {"cheap": "дешева заміна", "real": "справжня тканина"}),
    "sizes_from": ("Звідки розміри", {"people": "назвали люди", "maker": "сітка виробника", "guess": "навмання"}),
}
TICKS = {"complex": "Складна у пошитті", "trend_color": "У трендовому кольорі"}
AMOUNTS = {"quantity": "Кількість, шт.", "colors": "Кольорів", "cost": "Собівартість, грн", "price": "Ціна, грн", "cost_real": "Справжня собівартість, грн"}
MUST = {"fit": "посадка", "material": "матеріал"}
COMMON_TESTS = [("усадка після прання", "не більше 5%", True), ("фарба на вологій тканині", "не лишає сліду", True), ("тертя: катишки", "немає після 8 годин носіння", False)]


def lacking(card: dict, numbers: dict) -> list[str]:
    """Чого бракує конструктору."""
    out = [name for k, name in MUST.items() if not (card.get(k) or "").strip()]
    return out + ([] if any((numbers.get("sizes") or {}).values()) else ["розміри"])


def image_type(data: bytes) -> str | None:
    """За вмістом, а не за назвою файла."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    return "image/webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else None


COLUMNS = {"name": r"позиц|назв|товар|item|name|product", "sold": r"продан|sold|кільк", "stock": r"залишок|залишк|stock|left", "weeks": r"тижн|week",
           "price": r"ціна|price", "full": r"повн\w* цін|full"}
PERSONAL = re.compile(r"тел|phone|mail|пошта|прізвищ|ім'я|імя|піб|адрес|address|клієнт|customer|покупець|покупц", re.I)


def read_columns(head: list[str]) -> tuple[dict[str, int], list[str]]:
    """Які стовпчики беремо, а які відкидаємо, бо там люди."""
    personal = [h for h in head if PERSONAL.search(h)]
    found = {}
    for key in ("full", "name", "sold", "stock", "weeks", "price"):  # «за повною ціною» раніше за «ціна»
        for i, h in enumerate(head):
            if h not in personal and i not in found.values() and re.search(COLUMNS[key], h, re.I):
                found[key] = i
                break
    return found, personal
