"""Конвеєр етапів з чекпойнтами і точками рішення людини.

У ТЗ це граф LangGraph. Для MVP той самий граф реалізовано власним невеликим виконавцем:
кожен етап — вузол, стан зберігається в БД після кожного вузла (чекпойнт), на точках рішення
виконання зупиняється, доки людина не ухвалить рішення з обов'язковою причиною.
"""
import logging
import threading
import traceback
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from sqlalchemy import JSON, DateTime, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.analysis.api import build_themes
from app.modules.coding.api import approve_codebook, build_codebook, code_all, reliability
from app.modules.competitors.api import listing as competitor_listing
from app.modules.ingestion.api import respondents
from app.modules.llm.api import BudgetExceeded
from app.modules.prioritization.api import build_signals, compare_hypotheses
from app.modules.quant.api import build_questionnaire
from app.modules.strategy.api import build_alternatives, run_skeptic
from app.modules.survey_plan.api import run_audit
from app.shared.db import Base, SessionLocal, utcnow

log = logging.getLogger("sonar.pipeline")


class PipelineRunRow(Base):
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="idle")  # idle | running | waiting | paused | failed | done
    stages: Mapped[dict] = mapped_column(JSON, default=dict)         # stage → {status, started, finished, result, error}
    waiting_gate: Mapped[str | None] = mapped_column(String(40))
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
    return {"themes": n, "signals": build_signals(s, project_id)}


def _alternatives(s: Session, project_id: int, run_id: int) -> dict:
    comps = [{"name": c["name"], "tier": c["tier_label"], "notes": c["notes"][:300]} for c in competitor_listing(s, project_id)]
    return {"alternatives": build_alternatives(s, project_id, run_id, comps or None)}


STAGES: list[Stage] = [
    Stage("audit", "Етап 0: аудит плану", lambda s, p, r: {"findings": run_audit(s, p, r)}),
    Stage("ingest", "Дані й знеособлення", _ingest_check, gate="data"),
    Stage("codebook", "Чернетка кодбука", lambda s, p, r: {"codes": len(build_codebook(s, p, r).codes)}, gate="codebook"),
    Stage("coding", "Кодування і перевірка цитат", lambda s, p, r: code_all(s, p, r)),
    Stage("reliability", "Надійність кодування", lambda s, p, r: reliability(s, p, r)),
    Stage("themes", "Теми, насичення, сигнали", _themes_and_signals),
    Stage("skeptic", "Скептик і порівняння з гіпотезами",
          lambda s, p, r: {"checked": run_skeptic(s, p, r), "hypotheses": compare_hypotheses(s, p, r)}, gate="signals"),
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
            row.status, row.error = "running", None
            s.commit()
        t = threading.Thread(target=_execute, args=(project_id,), daemon=True)
        _threads[project_id] = t
        t.start()
        return True


def _set_stage(s: Session, row: PipelineRunRow, key: str, **fields) -> None:
    stages = {k: dict(v) for k, v in row.stages.items()}
    stages.setdefault(key, {}).update(fields)
    row.stages = stages
    s.commit()


def _execute(project_id: int) -> None:
    with SessionLocal() as s:
        row = get_run(s, project_id)
        for st in STAGES:
            if row.stages.get(st.key, {}).get("status") == "done":
                continue
            _set_stage(s, row, st.key, status="running", started=utcnow().isoformat(), error=None)
            try:
                result = st.run(s, project_id, row.id) if st.run else {}
            except BudgetExceeded as exc:
                _set_stage(s, row, st.key, status="pending", error=str(exc))
                row.status, row.error = "paused", str(exc)
                s.commit()
                return
            except Exception as exc:  # етап впав: стан зберігається, можна перезапустити
                log.error("Етап %s впав: %s", st.key, traceback.format_exc())
                _set_stage(s, row, st.key, status="failed", error=str(exc)[:500])
                row.status, row.error = "failed", f"{st.title}: {exc}"[:500]
                s.commit()
                return
            _set_stage(s, row, st.key, status="done", finished=utcnow().isoformat(),
                       result=result if isinstance(result, dict) else {"value": str(result)})
            if st.gate and not _gate_passed(s, project_id, st.gate):
                row.status, row.waiting_gate = "waiting", st.gate
                s.commit()
                return
        row.status, row.waiting_gate = "done", None
        s.commit()


def _gate_passed(s: Session, project_id: int, gate: str) -> bool:
    d = s.scalar(select(HumanDecisionRow).where(HumanDecisionRow.project_id == project_id, HumanDecisionRow.gate == gate)
                 .order_by(HumanDecisionRow.id.desc()))
    return d is not None and d.choice not in ("stop", "rebuild")


def decide(s: Session, project_id: int, gate: str, choice: str, reason: str, user_id: int, user_name: str) -> dict:
    row = get_run(s, project_id)
    if gate not in GATES:
        raise ValueError("Невідома точка рішення")
    if choice not in GATES[gate].choices:
        raise ValueError(f"Варіанти: {', '.join(GATES[gate].choices)}")
    if len(reason.strip()) < 5:
        raise ValueError("Вкажіть причину рішення")
    s.add(HumanDecisionRow(project_id=project_id, gate=gate, choice=choice, reason=reason.strip(),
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
    for k in keys[keys.index(stage_key):]:
        _set_stage(s, row, k, status="pending", result=None, error=None)
    row.status, row.waiting_gate, row.error = "idle", None, None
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
             "reason": d.reason, "user": d.user_name, "at": d.created_at.isoformat()} for d in rows]
