"""Завантаження версіонованих шаблонів промптів із папки prompts/ модуля.

Файл має вигляд `<назва>.v<N>.md`. Береться найбільша версія, її номер іде в журнал прогону.
"""
import re
from functools import lru_cache
from pathlib import Path

MODULES_DIR = Path(__file__).resolve().parents[1] / "modules"


def load_prompt(module: str, name: str, **fill: str) -> tuple[str, str]:
    """fill підставляє в шаблон те, що залежить від проєкту: наприклад {goods} — що саме робить бренд."""
    text, version = _read(module, name)
    for key, value in fill.items():
        text = text.replace(f"{{{key}}}", value)
    return text, version


@lru_cache
def _read(module: str, name: str) -> tuple[str, str]:
    folder = MODULES_DIR / module / "prompts"
    versions = []
    for p in folder.glob(f"{name}.v*.md"):
        m = re.match(rf"{re.escape(name)}\.v(\d+)\.md$", p.name)
        if m:
            versions.append((int(m.group(1)), p))
    if not versions:
        raise FileNotFoundError(f"Немає промпту {module}/{name}")
    ver, path = max(versions)
    return path.read_text(encoding="utf-8").strip(), f"{name}.v{ver}"
