"""Підставляння чисел у текст вказівки так, як їх пишуть українською: 1 200 грн, 3,3, 47%."""
import re
from string import Formatter


def number(v, spec: str = "") -> str:
    if v is None:
        return "—"
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return str(v)
    if spec == "%":
        return f"{v * 100:.0f}%"
    if spec:
        text = format(v, spec)
    elif isinstance(v, float) and v != int(v):
        text = f"{v:.2f}".rstrip("0").rstrip(".") if abs(v) < 100 else f"{v:.0f}"
    else:
        text = str(int(v))
    whole, _, tail = text.partition(".")
    sign, digits = ("−", whole[1:]) if whole.startswith("-") else ("", whole)
    if digits.isdigit() and len(digits) > 3:
        digits = re.sub(r"(?<=\d)(?=(\d{3})+$)", "\u00a0", digits)
    return sign + digits + ("," + tail if tail else "")


class _Ukrainian(Formatter):
    def format_field(self, value, spec):
        return number(value, spec)

    def get_value(self, key, args, kwargs):
        return kwargs.get(key)


def fill(text: str, facts: dict) -> str:
    return _Ukrainian().vformat(text, (), facts)


def plural(n: int, one: str, few: str, many: str) -> str:
    """Форма слова після числа: 1 людина, 2 людини, 5 людей."""
    n = abs(n)
    if n % 10 == 1 and n % 100 != 11:
        return one
    return few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many


def counted(n: int, one: str, few: str, many: str) -> str:
    return f"{number(n)} {plural(n, one, few, many)}"
