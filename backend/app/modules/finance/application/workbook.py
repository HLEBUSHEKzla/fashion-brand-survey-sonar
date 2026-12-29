"""Фінмодель у xlsx. Рахують формули, тож змінене число одразу змінює решту."""
import io

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from app.modules.finance.application.commands import values
from app.modules.finance.domain.inputs import NUMBERS, PRECISION
from app.modules.finance.domain.plan import MONTHS, OWN_SHOP, RESERVE_MONTHS, RESERVE_SHARE, SCENARIOS
from app.modules.finance.infrastructure.models import FinanceModelRow

BOLD, INPUT = Font(bold=True), PatternFill("solid", fgColor="FFF4D6")


def safe(x):
    """Текст, що починається зі знака формули, Excel не повинен виконувати."""
    return "'" + x if isinstance(x, str) and x[:1] in "=+-@" else x


def _head(ws, row: int, cells: list[str]) -> None:
    for i, x in enumerate(cells, 1):
        ws.cell(row, i, x).font = BOLD


def workbook(row: FinanceModelRow) -> bytes:
    v = values(row)
    if v is None:
        raise ValueError("Ще бракує чисел: без них формулам нема що рахувати")
    wb = Workbook()
    ws = wb.active
    ws.title = "Числа"
    _head(ws, 1, ["Число", "Значення", "Одиниця", "Точність", "Звідки"])
    at = {}
    for i, n in enumerate(NUMBERS, 2):
        got = row.numbers.get(n.id) or {}
        ws.append([n.title, v[n.id], "частка" if n.percent else n.unit, PRECISION.get(got.get("precision"), "ще не вказано"), safe(got.get("source", ""))])
        ws.cell(i, 2).fill = INPUT
        if n.percent:
            ws.cell(i, 2).number_format = "0.0%"
        at[n.id] = f"'Числа'!$B${i}"
    channels = row.channels or [OWN_SHOP]
    one = wb.create_sheet("Одна річ")
    _head(one, 1, ["Що", "Скільки"])
    one.append(["Собівартість", f"=({at['material']}+{at['work']}+{at['packaging']})*(1+{at['inflation']})/(1-{at['defects']})"])
    one.append(["Ціна", f"={at['price']}"])
    one.append(["Націнка, разів", "=B3/B2"])
    _head(one, 7, ["Канал", "Частка продажів", "Комісія", "Доставка", "Післяплата", "Чистий дохід", "Лишається з речі"])
    first = 8
    for i, c in enumerate(channels, first):
        one.append([safe(c["name"]), c.get("share") or 0, (c.get("commission") or 0) / 100, c.get("delivery") or 0, c.get("cod") or 0,
                    f"=$B$3*(1-C{i}-{at['acquiring']}-{at['tax']}-{at['ads']})-D{i}-E{i}", f"=F{i}-$B$2"])
        for col in "BCDE":
            one[f"{col}{i}"].fill = INPUT
        one[f"C{i}"].number_format = "0.0%"
    last = first + len(channels) - 1
    one["A5"], one["B5"] = "Чистий дохід у середньому", f"=IF(SUM(B{first}:B{last})=0,SUM(F{first}:F{last})/{len(channels)},SUMPRODUCT(B{first}:B{last},F{first}:F{last})/SUM(B{first}:B{last}))"
    one["A6"], one["B6"] = "Лишається з речі", "=B5-B2"
    cost, net, left = "'Одна річ'!$B$2", "'Одна річ'!$B$5", "'Одна річ'!$B$6"
    st = wb.create_sheet("Старт і нуль")
    _head(st, 1, ["Що", "Скільки"])
    st.append(["До перших продажів", f"={at['batch']}*{cost}+{at['samples']}+{at['shoot']}+{at['trademark']}"])
    st.append(["Разом із пів року витрат", f"=B2+{RESERVE_MONTHS}*{at['fixed']}"])
    st.append(["І ще запас", f"=B3*(1+{RESERVE_SHARE})"])
    st.append(["Речей на місяць, щоб вийти в нуль", f'=IF({left}<=0,"не досягти",ROUNDUP({at["fixed"]}/{left},0))'])
    st.append(["Прибуток за місяць", f"={at['sales']}*{left}-{at['fixed']}"])
    for key, (title, speed) in SCENARIOS.items():
        _months(wb.create_sheet(title[:31].capitalize()), at, cost, net, speed)
    for sheet in wb.worksheets:
        for col in range(1, sheet.max_column + 1):
            sheet.column_dimensions[get_column_letter(col)].width = 34 if col == 1 else 18
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _months(ws, at: dict, cost: str, net: str, speed: float) -> None:
    ws["A1"], ws["B1"] = "Темп продажів", speed
    ws["B1"].fill = INPUT
    _head(ws, 3, ["Місяць", "Продано", "Надходження", "Нова партія", "Виплати", "Залишок речей", "Залишок грошей"])
    want = f"({at['sales']}*$B$1)"
    ws.append([1, 0, 0, f"={at['batch']}*{cost}", f"=D4+{at['samples']}+{at['shoot']}+{at['trademark']}+{at['fixed']}", f"={at['batch']}", f"={at['own']}+C4-E4"])
    for t in range(2, MONTHS + 1):
        r = t + 3
        more = f"IF(F{r - 1}-B{r}<{want},{at['batch']},0)" if t < MONTHS else "0"
        ws.append([t, f"=MIN(F{r - 1},{want})", f"=B{r}*{net}", f"={more}*{cost}", f"=D{r}+{at['fixed']}+{at['payout']}", f"=F{r - 1}-B{r}+{more}", f"=G{r - 1}+C{r}-E{r}"])
    ws["A17"], ws["B17"] = "Найменший залишок", f"=MIN(G4:G{MONTHS + 3})"
