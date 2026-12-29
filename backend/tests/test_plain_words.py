"""Словник 5.6 із ТЗ: на екранах шляху немає термінів дослідника (вимога І-2)."""
import re

import pytest
import yaml

from app.shared.config import ROOT_DIR

SRC = ROOT_DIR / "frontend" / "src"
SCREENS = sorted([*(SRC / "path").rglob("*.ts*"), SRC / "modules/projects/ProjectsPage.tsx", SRC / "modules/identity/LoginPage.tsx"])
TEMPLATES = sorted((ROOT_DIR / "backend/app/modules/journey/templates").rglob("*.yaml"))
BANNED = re.compile(r"\b(конвеєр\w*|прог[оі]н\w{0,4}|респондент\w*|кодбук\w*|код(?:и|ів|ами|ах)|сигнал\w*|рів(?:ень|ня|ні|нем) доказовості|скептик\w*"
                    r"|хвил(?:я|і|ю|ею|ь|ями|ях)|маркап\w*|statement-р[іе]ч\w*|JTBD|CJM|ToV|УТП|BEP)\b", re.I)
# поля шаблону, які бачить засновник
SHOWN = {"text", "why", "do", "source", "title", "name", "label", "weak", "strong", "used_in", "goal", "about", "outcome", "ask", "note", "threshold", "options", "intro", "result",
         "heading", "lesson", "out", "back", "enough", "hint", "how", "unit", "maker_questions", "early", "gives", "costs"}


def no_comments(code: str) -> str:
    return re.sub(r"(?<!:)//[^\n]*|/\*.*?\*/", "", code, flags=re.S)


def shown(x, key: str = ""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from shown(v, str(k))
    elif isinstance(x, list):
        for v in x:
            yield from shown(v, key)
    elif isinstance(x, str) and key in SHOWN:
        yield x


@pytest.mark.parametrize("path", SCREENS, ids=lambda p: p.name)
def test_screen_speaks_plainly(path):
    found = {m[0] for m in BANNED.finditer(no_comments(path.read_text(encoding="utf-8")))}
    assert not found, f"{path.name}: {found}"


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.name)
def test_template_speaks_plainly(path):
    found = {(m[0], t[:70]) for t in shown(yaml.safe_load(path.read_text(encoding="utf-8"))) for m in BANNED.finditer(t)}
    assert not found, found


def test_the_check_itself_works():
    assert BANNED.search("Запустити конвеєр") and BANNED.search("рівень доказовості") and BANNED.search("нова хвиля")
    assert not BANNED.search("лишилося 12 хвилин") and not BANNED.search("кодекс")
    assert len(SCREENS) > 15 and len(TEMPLATES) > 10
