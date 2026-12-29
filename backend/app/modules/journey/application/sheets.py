"""Прості таблиці кроків. Поля описано в шаблоні, тут перевірка й збереження."""
from datetime import date

from sqlalchemy.orm import Session

from app.modules.journey.application.decisions import mark_changed
from app.modules.journey.application.setup import project_steps, read_sheet
from app.modules.journey.domain.template import Sheet
from app.modules.journey.infrastructure.models import SheetRow
from app.modules.journey.infrastructure.templates import all_packs
from app.shared.events import publish

LIMIT = 200


def describe(s: Session, project_id: int, key: str) -> tuple[int, Sheet]:
    for step in project_steps(s, project_id).values():
        for sheet in step.sheets:
            if sheet.id == key:
                return step.n, sheet
    raise KeyError(key)


def get(s: Session, project_id: int, key: str) -> list[dict] | dict:
    """Рядки таблиці або поля картки. Порожнє теж нормально."""
    row = read_sheet(s, project_id, key)
    if row is not None:
        return row.data
    try:
        sheet = describe(s, project_id, key)[1]
    except KeyError:
        return {}
    return [dict(x) for x in sheet.preset] if sheet.rows else {}


def view(s: Session, project_id: int, key: str) -> dict:
    n, sheet = describe(s, project_id, key)
    return {"step": n, **sheet.model_dump(exclude={"touch"}), "data": get(s, project_id, key)}


def _clean(sheet: Sheet, record: dict) -> dict:
    out = {}
    for f in sheet.fields:
        v = record.get(f.id)
        if isinstance(v, str):
            v = v.strip()
        if v in (None, "", False):
            continue
        if f.kind == "number":
            try:
                v = float(str(v).replace(",", ".").replace(" ", "").replace("\u00a0", ""))
            except ValueError:
                raise ValueError(f"«{f.label}»: тут потрібне число")
            if v < 0:
                raise ValueError(f"«{f.label}»: число не може бути від'ємним")
        elif f.kind == "choice" and v not in f.options:
            raise ValueError(f"«{f.label}»: немає такого варіанта")
        elif f.kind == "date":
            try:
                date.fromisoformat(str(v))
            except ValueError:
                raise ValueError(f"«{f.label}»: не схоже на дату")
        elif f.kind == "tick":
            v = bool(v)
        out[f.id] = v
    if out:
        for f in sheet.fields:
            if f.must and not out.get(f.id):
                raise ValueError(f"Без позначки «{f.label}» зберегти не можна")
    return out


def put(s: Session, project_id: int, key: str, data, user_id: int | None) -> dict:
    sheet = describe(s, project_id, key)[1]
    if sheet.rows:
        if not isinstance(data, list):
            raise ValueError("Очікую перелік рядків")
        clean = [r for r in (_clean(sheet, x) for x in data[:LIMIT]) if r]
        if sheet.max and len(clean) > sheet.max:
            raise ValueError(f"Не більше {sheet.max}: інакше порівняння втрачає сенс")
    else:
        clean = _clean(sheet, data if isinstance(data, dict) else {})
    if key == "own_correction" and clean.get("promised") and clean.get("bought", 0) > clean["promised"]:
        raise ValueError("Купили не може бути більше, ніж обіцяли: рахуємо лише тих, хто обіцяв")
    row = read_sheet(s, project_id, key)
    before = row.data if row else None
    if row is None:
        row = SheetRow(project_id=project_id, key=key)
        s.add(row)
    row.data, row.updated_by = clean, user_id
    s.commit()
    if before is not None and before != clean and sheet.touch:
        mark_changed(s, project_id, sheet.touch, f"змінилась таблиця «{sheet.title}»")
    if before != clean:
        publish(s, "JourneySheetChanged", {"project_id": project_id, "key": key})
    return view(s, project_id, key)


def choose_packs(s: Session, project_id: int, ids: list[str], user_id: int) -> None:
    if unknown := set(ids) - set(all_packs()):
        raise ValueError(f"Такого набору запитань немає: {', '.join(sorted(unknown))}")
    row = read_sheet(s, project_id, "_packs")
    if row is None:
        row = SheetRow(project_id=project_id, key="_packs")
        s.add(row)
    row.data, row.updated_by = {"ids": ids}, user_id
    s.commit()
