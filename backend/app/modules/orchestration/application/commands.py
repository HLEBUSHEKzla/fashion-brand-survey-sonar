"""Конвеєр етапів з точками рішення людини.

Виконання йде графом LangGraph (`graph.py`) з чекпойнтером. Тут — опис етапів і воріт,
запуск графа у фоновому потоці, рішення людини і стан для інтерфейсу.
"""
import logging
import threading
import traceback
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from sqlalchemy import JSON, DateTime, Integer, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.analysis.api import build_insights, build_themes
from app.modules.coding.api import approve_codebook, build_codebook, code_all, reliability, widen_codebook
from app.modules.competitors.api import listing as competitor_listing
from app.modules.ingestion.api import corpus_documents, fragments, respondents
from app.modules.llm.api import BudgetExceeded, documents_block, get_gateway
from app.modules.prioritization.api import build_signals, compare_hypotheses, enrich_signals, find_refutations
from app.modules.quant.api import build_questionnaire
from app.modules.strategy.api import build_alternatives, run_skeptic
from app.modules.survey_plan.api import run_audit
from app.shared.db import Base, SessionLocal, utcnow
from app.shared.events import ActionRefused, subscribe

log = logging.getLogger("sonar.pipeline")


class PipelineRunRow(Base):
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="idle")  # idle | running | waiting | paused | failed | done
    stages: Mapped[dict] = mapped_column(JSON, default=dict)         # stage → {status, started, finished, result, error}
    waiting_gate: Mapped[str | None] = mapped_column(String(40))
    generation: Mapped[int] = mapped_column(Integer, default=1)  # новий потік графа після скидання етапів
    error: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class HumanDecisionRow(Base):
    """Рішення людини як команда (патерн Command): хто, коли, що і чому. Журнал не редагується."""

    __tablename__ = "human_decisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    gate: Mapped[str] = mapped_column(String(40))
    choice: Mapped[str] = mapped_column(String(200))
    reason: Mapped[str] = mapped_column(Text)
    user_id: Mapped[int] = mapped_column(Integer)
    user_name: Mapped[str] = mapped_column(String(120))
    own_opinion: Mapped[str | None] = mapped_column(Text, default="")  # думка людини до підказок системи
    outcome: Mapped[str | None] = mapped_column(Text, default="")  # що показала перевірка згодом
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


@dataclass(frozen=True)
class Stage:
    key: str
    title: str
    run: Callable[[Session, int, int], object] | None = None
    gate: str | None = None  # після етапу потрібне рішення людини


@dataclass(frozen=True)
class Gate:
    key: str
    title: str
    question: str
    choices: tuple[str, ...]


def _ingest_check(s: Session, project_id: int, run_id: int) -> dict:
    rs = respondents(s, project_id)
    if not rs:
        raise ValueError("Немає даних: завантажте файли або демонстраційний набір")
    by = {}
    for r in rs:
        by[r["source_type"]] = by.get(r["source_type"], 0) + 1
    return {"respondents": len(rs), "by_source": by,
            "unverified_transcripts": sum(1 for r in rs if r["source_type"] == "transcript" and not r["transcript_verified"])}


def _themes_and_signals(s: Session, project_id: int, run_id: int) -> dict:
    n = build_themes(s, project_id, run_id)
    # окремий прохід по всьому корпусу лише за спростуваннями
    refutations = find_refutations(s, project_id, run_id)
    return {"themes": n, "signals": build_signals(s, project_id, refutations, run_id),
            "refutations": sum(len(v) for v in refutations.values())}


def _critique(s: Session, project_id: int, run_id: int) -> dict:
    checked = run_skeptic(s, project_id, run_id)
    enrich_signals(s, project_id, run_id)
    return {"checked": checked, "hypotheses": compare_hypotheses(s, project_id, run_id)}


def _alternatives(s: Session, project_id: int, run_id: int) -> dict:
    comps = [{"name": c["name"], "tier": c["tier_label"], "notes": c["notes"][:300]} for c in competitor_listing(s, project_id)]
    return {"alternatives": build_alternatives(s, project_id, run_id, comps or None)}


STAGES: list[Stage] = [
    Stage("audit", "Етап 0: аудит плану", lambda s, p, r: {"findings": run_audit(s, p, r)}),
    Stage("ingest", "Дані й знеособлення", _ingest_check, gate="data"),
    Stage("codebook", "Чернетка кодбука", lambda s, p, r: {"codes": len(build_codebook(s, p, r).codes)}, gate="codebook"),
    Stage("coding", "Кодування і перевірка цитат", lambda s, p, r: {**code_all(s, p, r), "widened": widen_codebook(s, p, r)}),
    Stage("reliability", "Надійність кодування", lambda s, p, r: reliability(s, p, r)),
    Stage("themes", "Теми, спростування, сигнали", _themes_and_signals),
    Stage("insights", "Глибинний шар", lambda s, p, r: build_insights(s, p, r)),
    Stage("skeptic", "Скептик і порівняння з гіпотезами",
          _critique, gate="signals"),
    Stage("alternatives", "Альтернативи позиціонування", _alternatives, gate="alternative"),
    Stage("wave2", "Анкета другої хвилі", lambda s, p, r: {"kano": len(build_questionnaire(s, p, r)["kano"])}),
]

GATES: dict[str, Gate] = {
    "data": Gate("data", "Перевірка даних",
                 "Перевірте ролі дикторів і знеособлення на екрані «Дані». Чи можна передавати дані моделі?",
                 ("approve", "stop")),
    "codebook": Gate("codebook", "Затвердження кодбука",
                     "Перегляньте коди на екрані «Кодбук». Затвердити кодбук для кодування всіх даних?",
                     ("approve", "rebuild")),
    "signals": Gate("signals", "Прийняття сигналів",
                    "Перегляньте сигнали, вердикти скептика і порівняння з гіпотезами. Будувати альтернативи на цих сигналах?",
                    ("approve", "stop")),
    "alternative": Gate("alternative", "Вибір альтернативи для перевірки",
                        "Яку альтернативу (або кілька) перевіряти в другій хвилі?",
                        ("A", "B", "C", "all")),
}

_threads: dict[int, threading.Thread] = {}
_lock = threading.Lock()


def get_run(s: Session, project_id: int) -> PipelineRunRow:
    row = s.scalar(select(PipelineRunRow).where(PipelineRunRow.project_id == project_id))
    if not row:
        row = PipelineRunRow(project_id=project_id, stages={st.key: {"status": "pending"} for st in STAGES})
        s.add(row)
        s.commit()
    return row


def start(project_id: int) -> bool:
    """Запускає конвеєр у фоні до наступної точки рішення. Повертає False, якщо він уже працює."""
    with _lock:
        t = _threads.get(project_id)
        if t and t.is_alive():
            return False
        with SessionLocal() as s:
            row = get_run(s, project_id)
            if row.status == "waiting":
                return False
            if row.status == "paused":
                # людина свідомо продовжила після ліміту: це новий прогін з новим лічильником, готові етапи не повторюються
                row.generation = (row.generation or 1) + 1
            row.status, row.error = "running", None
            s.commit()
        t = threading.Thread(target=_execute, args=(project_id,), daemon=True)
        _threads[project_id] = t
        t.start()
        return True


def is_running(project_id: int) -> bool:
    t = _threads.get(project_id)
    return bool(t and t.is_alive())


def _set_stage(s: Session, row: PipelineRunRow, key: str, **fields) -> None:
    stages = {k: dict(v) for k, v in row.stages.items()}
    stages.setdefault(key, {}).update(fields)
    row.stages = stages
    s.commit()


class _Paused(Exception):
    pass


def _run_stage(project_id: int, run_id: int, st: Stage) -> None:
    """Вузол графа: виконує етап і записує результат. Уже виконаний етап пропускається."""
    with SessionLocal() as s:
        row = get_run(s, project_id)
        if row.stages.get(st.key, {}).get("status") == "done":
            return
        _set_stage(s, row, st.key, status="running", started=utcnow().isoformat(), error=None)
        try:
            result = st.run(s, project_id, run_id) if st.run else {}
        except BudgetExceeded as exc:
            _set_stage(s, row, st.key, status="pending", error=str(exc))
            raise _Paused(str(exc)) from exc
        except Exception as exc:
            _set_stage(s, row, st.key, status="failed", error=str(exc)[:500])
            raise
        # рішення, ухвалені до цього запуску етапу, не рахуються: після перезапуску людина вирішує знову
        floor = s.scalar(select(func.max(HumanDecisionRow.id)).where(HumanDecisionRow.project_id == project_id)) or 0
        _set_stage(s, row, st.key, status="done", finished=utcnow().isoformat(), decision_floor=floor,
                   result=result if isinstance(result, dict) else {"value": str(result)})


def _gate_passed_id(project_id: int, gate: str) -> bool:
    with SessionLocal() as s:
        return _gate_passed(s, project_id, gate)


def _last_choice(project_id: int, gate: str) -> str | None:
    with SessionLocal() as s:
        d = s.scalar(select(HumanDecisionRow).where(HumanDecisionRow.project_id == project_id, HumanDecisionRow.gate == gate)
                     .order_by(HumanDecisionRow.id.desc()))
        return d.choice if d else None


def _graph():
    from app.modules.orchestration.application.graph import build_graph

    return build_graph(STAGES, _run_stage, _gate_passed_id, _last_choice)


def _execute(project_id: int) -> None:
    from langgraph.types import Command

    with SessionLocal() as s:
        row = get_run(s, project_id)
        generation = row.generation
        run_id = row.id * 1000 + generation  # ліміт на прогін рахується заново після кожного перезапуску
    graph = _graph()
    config = {"configurable": {"thread_id": f"project-{project_id}-gen-{generation}"}}
    snap = graph.get_state(config)
    if snap.next and snap.interrupts:
        inp = Command(resume=True)      # людина ухвалила рішення
    elif snap.next:
        inp = None                      # продовження після збою чи паузи бюджету
    else:
        inp = {"project_id": project_id, "run_id": run_id}
    try:
        graph.invoke(inp, config)
        snap = graph.get_state(config)
        with SessionLocal() as s:
            row = get_run(s, project_id)
            if snap.interrupts:
                row.status, row.waiting_gate = "waiting", snap.interrupts[0].value["gate"]
            else:
                row.status, row.waiting_gate = "done", None
            s.commit()
    except _Paused as exc:
        with SessionLocal() as s:
            row = get_run(s, project_id)
            row.status, row.error = "paused", str(exc)
            s.commit()
    except Exception as exc:  # етап упав: чекпойнт лишається, наступний запуск продовжить з нього
        log.error("Конвеєр впав: %s", traceback.format_exc())
        with SessionLocal() as s:
            row = get_run(s, project_id)
            failed = next((st.title for st in STAGES if row.stages.get(st.key, {}).get("status") == "failed"), "Етап")
            row.status, row.error = "failed", f"{failed}: {exc}"[:500]
            s.commit()


def _gate_passed(s: Session, project_id: int, gate: str) -> bool:
    row = get_run(s, project_id)
    stage = next(st for st in STAGES if st.gate == gate)
    floor = row.stages.get(stage.key, {}).get("decision_floor", 0)
    d = s.scalar(select(HumanDecisionRow).where(HumanDecisionRow.project_id == project_id, HumanDecisionRow.gate == gate,
                                                HumanDecisionRow.id > floor)
                 .order_by(HumanDecisionRow.id.desc()))
    return d is not None and d.choice not in ("stop", "rebuild")


def decide(s: Session, project_id: int, gate: str, choice: str, reason: str, user_id: int, user_name: str,
           own_opinion: str = "") -> dict:
    row = get_run(s, project_id)
    if gate not in GATES:
        raise ValueError("Невідома точка рішення")
    if choice not in GATES[gate].choices:
        raise ValueError(f"Варіанти: {', '.join(GATES[gate].choices)}")
    if len(reason.strip()) < 5:
        raise ValueError("Вкажіть причину рішення")
    if row.waiting_gate != gate:
        raise ValueError("Конвеєр зараз не чекає на це рішення")
    s.add(HumanDecisionRow(project_id=project_id, gate=gate, choice=choice, reason=reason.strip(), own_opinion=own_opinion.strip(),
                           user_id=user_id, user_name=user_name))
    s.commit()
    if gate == "codebook" and choice == "approve":
        approve_codebook(s, project_id)
    if gate == "codebook" and choice == "rebuild":
        _set_stage(s, row, "codebook", status="pending", result=None)
    if row.waiting_gate == gate:
        row.waiting_gate = None
        row.status = "idle" if choice not in ("stop",) else "done"
        s.commit()
    return {"ok": True, "continue": choice not in ("stop",)}


def reset_from(s: Session, project_id: int, stage_key: str) -> None:
    """Повторний запуск з певного етапу: він і всі наступні знову стають pending."""
    row = get_run(s, project_id)
    keys = [st.key for st in STAGES]
    if stage_key not in keys:
        raise ValueError("Невідомий етап")
    if is_running(project_id):
        raise ValueError("Конвеєр працює: дочекайтеся завершення етапу")
    for k in keys[keys.index(stage_key):]:
        _set_stage(s, row, k, status="pending", result=None, error=None)
    # новий потік графа: виконані етапи вузли пропустять, решта піде заново
    row.status, row.waiting_gate, row.error = "idle", None, None
    row.generation = (row.generation or 1) + 1
    s.commit()


def state(s: Session, project_id: int) -> dict:
    row = get_run(s, project_id)
    gate = GATES.get(row.waiting_gate) if row.waiting_gate else None
    return {
        "status": row.status, "error": row.error,
        "stages": [{"key": st.key, "title": st.title, "gate": st.gate, **row.stages.get(st.key, {"status": "pending"})}
                   for st in STAGES],
        "waiting_gate": {"key": gate.key, "title": gate.title, "question": gate.question, "choices": list(gate.choices)} if gate else None,
    }


def decisions(s: Session, project_id: int) -> list[dict]:
    rows = s.scalars(select(HumanDecisionRow).where(HumanDecisionRow.project_id == project_id).order_by(HumanDecisionRow.id.desc()))
    return [{"id": d.id, "gate": d.gate, "gate_title": GATES[d.gate].title if d.gate in GATES else d.gate, "choice": d.choice,
             "reason": d.reason, "own_opinion": d.own_opinion or "", "outcome": d.outcome or "", "user": d.user_name, "at": d.created_at.isoformat()} for d in rows]


def save_outcome(s: Session, project_id: int, decision_id: int, outcome: str) -> None:
    """Єдине поле журналу, яке дописують пізніше: чи справдилося рішення."""
    d = s.get(HumanDecisionRow, decision_id)
    if d is None or d.project_id != project_id:
        raise KeyError(decision_id)
    d.outcome = outcome.strip()
    s.commit()


def estimate(s: Session, project_id: int) -> dict:
    """Груба вилка вартості повного прогону: корпус читають два кодувальники, пошук спростувань і глибинний шар."""
    frags = fragments(s, project_id, limit=100000)
    if not frags:
        return {"tokens": 0, "low_usd": 0, "high_usd": 0, "remaining_usd": round(get_gateway().remaining_usd(), 2),
                "note": "Спершу імпортуйте дані."}
    tokens = get_gateway().estimate_tokens(documents_block(corpus_documents(frags)))
    # вхід: 3 читання основною моделлю і 2 другою; вихід кодування порівнянний з корпусом
    low = tokens * (3 * 4 + 2 * 2) / 1e6 + tokens * 0.5 * (20 + 10) / 1e6
    high = tokens * (3 * 5 + 2 * 2.5) / 1e6 + tokens * 1.5 * (20 + 10) / 1e6 + 1.0
    return {"tokens": tokens, "low_usd": round(low + 0.3, 2), "high_usd": round(high + 0.5, 2),
            "remaining_usd": round(get_gateway().remaining_usd(), 2),
            "note": "Оцінка за розміром корпусу. Точна сума з'явиться в налаштуваннях після прогону."}


def _on_project_deleting(p: dict) -> None:
    """Чекпойнти графа живуть в окремому файлі. Без очищення новий проєкт із тим самим id продовжив би чужий прогін."""
    from app.modules.orchestration.application.graph import checkpointer

    if is_running(p["project_id"]):
        raise ActionRefused("Конвеєр працює. Дочекайтеся паузи або завершення")
    with SessionLocal() as s:
        generation = get_run(s, p["project_id"]).generation or 1
    for g in range(1, generation + 1):
        checkpointer().delete_thread(f"project-{p['project_id']}-gen-{g}")


subscribe("ProjectDeleting", _on_project_deleting)
