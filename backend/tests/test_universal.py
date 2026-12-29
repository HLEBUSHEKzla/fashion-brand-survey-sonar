"""Сонар не знає наперед, що саме робить бренд: товар береться з проєкту."""
import re
from pathlib import Path

from app.modules.competitors.api import add, clean, import_table, listing, price_map
from app.modules.projects.api import create_project
from app.shared.db import SessionLocal
from app.shared.prompts import MODULES_DIR, load_prompt

ONE_PRODUCT = re.compile(r"колгот|білизн|панчіх|панчох", re.I)


def test_no_prompt_is_tied_to_one_product():
    names = {(p.parent.parent.name, re.match(r"(.+)\.v\d+$", p.stem).group(1)) for p in MODULES_DIR.glob("*/prompts/*.md")}
    assert len(names) > 25
    for module, name in names:
        text, _ = load_prompt(module, name, goods="сумки")
        assert not ONE_PRODUCT.search(text), f"{module}/{name}"
        assert "{goods}" not in text


def test_code_is_not_tied_either():
    allowed = {"offline.py", "offline_path.py", "demo.py"}  # офлайн-кодувальник і навчальний набір
    for p in MODULES_DIR.rglob("*.py"):
        if "tests" not in p.parts and p.name not in allowed:
            assert not ONE_PRODUCT.search(p.read_text(encoding="utf-8")), p


def test_goods_words_do_not_make_themes():
    from app.modules.analysis.domain.topics import goods_words, lemmatize
    assert "сумка" not in lemmatize("Сумки незручні в транспорті", goods_words("сумки й гаманці")).split()
    assert "сумка" in lemmatize("Сумки незручні в транспорті").split()


def test_market_table():
    with SessionLocal() as s:
        pid = create_project(s, "Ціни").id
        add(s, pid, "Перший", "niche")
        table = "Назва;Категорія;Ціна;Розпродано\nПерший;сумка;1 200;\nПерший;гаманець;400;\nДругий;сумка;3600;Синя сумка\nТретій;сумка;1500;\n".encode()
        assert import_table(s, pid, table) == {"rows": 4, "added": 2}
        bags = next(p for p in price_map(s, pid) if p["category"] == "сумка")
        assert (bags["min"], bags["median"], bags["max"], bags["brands"], bags["dearest"]) == (1200, 1500, 3600, 3, "Другий")
        assert listing(s, pid)[1]["facts"]["sold_out"][0]["item"] == "Синя сумка"
    assert clean({"prices": [{"price": -5}, {"price": "x"}, {"price": 3}]})["prices"] == [{"category": "", "price": 3.0}]
