"""Перевірки плану, які робить код без моделі: покриття цілей, глибина, план вибірки."""
from dataclasses import dataclass

# Насичення: Guest та ін. 2006 / Hennink, Kaiser 2022 — 9–17 інтерв'ю для однорідної вибірки
MIN_INTERVIEWS = 9
MIN_QUESTIONS_PER_GOAL = 2


@dataclass
class Finding:
    kind: str
    severity: str
    problem: str
    question_id: str | None = None
    goal_id: str | None = None
    problem_code: str = ""
    quote: str = ""
    suggestion: str = ""
    source: str = "code"


def structural_findings(plan: dict) -> list[Finding]:
    out: list[Finding] = []
    goals = {g["id"]: g for g in plan.get("goals", [])}
    questions = plan.get("questions", [])

    for q in questions:
        if not q.get("goal_ids"):
            out.append(Finding("coverage", "medium", "Питання не прив'язане до жодної цілі: незрозуміло, навіщо його ставити.",
                               question_id=q["id"], quote=q["text"], suggestion="Прив'яжіть питання до цілі або приберіть його."))
        for gid in q.get("goal_ids", []):
            if gid not in goals:
                out.append(Finding("coverage", "low", f"Питання посилається на неіснуючу ціль {gid}.", question_id=q["id"]))

    for gid, g in goals.items():
        qs = [q for q in questions if gid in q.get("goal_ids", [])]
        open_qs = [q for q in qs if q.get("type") == "open" or q.get("block") == "interview"]
        if len(qs) < MIN_QUESTIONS_PER_GOAL:
            out.append(Finding("coverage", "high",
                               f"Ціль покрита {len(qs)} питанням(и): цього замало, щоб побачити її з різних боків.",
                               goal_id=gid, quote=g["text"],
                               suggestion="Додайте щонайменше одне відкрите питання про досвід і одне закрите для оцінки поширеності."))
        elif not open_qs:
            out.append(Finding("depth", "medium", "Ціль покрита лише закритими питаннями: буде видно «скільки», але не «чому».",
                               goal_id=gid, quote=g["text"], suggestion="Додайте відкрите питання про конкретний випадок з досвіду."))

    sp = plan.get("sample_plan") or {}
    if isinstance(sp, list):  # самі сегменти без інших полів
        sp = {"target_segments": sp}
    n_int = sp.get("planned_interviews")
    if isinstance(n_int, int) and n_int < MIN_INTERVIEWS:
        out.append(Finding("sample", "high",
                           f"Заплановано {n_int} інтерв'ю. Для однорідної групи насичення зазвичай настає після 9–17 (Hennink, Kaiser 2022).",
                           suggestion="Збільшіть кількість інтерв'ю або звузьте сегмент."))
    segs = sp.get("target_segments", [])
    split = sp.get("interview_split") or {}
    if segs and split and len(split) < len(segs):
        out.append(Finding("sample", "medium", "Не для всіх цільових сегментів заплановані інтерв'ю.",
                           suggestion="Розподіліть інтерв'ю так, щоб кожен сегмент мав хоча б 3."))
    channels = " ".join(sp.get("recruitment_channels", [])).lower()
    if "знайом" in channels or "бренду" in channels:
        out.append(Finding("sample", "medium",
                           "Рекрутинг через сторінку бренду і знайомих дає вибірку, яка заздалегідь прихильна до бренду.",
                           suggestion="Додайте канал, не пов'язаний з брендом, і позначайте канал у кожного респондента."))
    return out
