"""Конвеєр як граф LangGraph.

Вузли — етапи з `STAGES`, після етапів з точкою рішення стоїть вузол-ворота з `interrupt()`.
Чекпойнтер SQLite зберігає стан графа після кожного вузла: зупинений бюджетом, упалий або
призупинений на рішенні людини граф продовжується з того самого місця.
Ворота кодбука мають цикл: рішення «rebuild» повертає граф до вузла кодбука.
"""
import sqlite3
from functools import lru_cache
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.shared.config import get_settings


class PipelineState(TypedDict, total=False):
    project_id: int
    run_id: int
    last: str


@lru_cache
def checkpointer() -> SqliteSaver:
    conn = sqlite3.connect(get_settings().checkpoint_path, check_same_thread=False)
    return SqliteSaver(conn)


def build_graph(stages, run_stage, gate_passed, last_choice):
    """run_stage(project_id, run_id, stage) виконує етап; gate_passed/last_choice читають журнал рішень."""
    g = StateGraph(PipelineState)
    keys = [st.key for st in stages]

    for st in stages:
        def stage_node(state: PipelineState, st=st) -> PipelineState:
            run_stage(state["project_id"], state["run_id"], st)
            return {"last": st.key}

        g.add_node(st.key, stage_node)
        if st.gate:
            def gate_node(state: PipelineState, gate=st.gate) -> PipelineState:
                if not gate_passed(state["project_id"], gate):
                    interrupt({"gate": gate})  # граф чекає на рішення людини
                return {}

            g.add_node(f"gate_{st.gate}", gate_node)

    g.add_edge(START, keys[0])
    for i, st in enumerate(stages):
        nxt = keys[i + 1] if i + 1 < len(keys) else END
        if not st.gate:
            g.add_edge(st.key, nxt)
            continue
        gate_key = f"gate_{st.gate}"
        g.add_edge(st.key, gate_key)

        def route(state: PipelineState, gate=st.gate, here=st.key, nxt=nxt) -> str:
            choice = last_choice(state["project_id"], gate)
            if choice == "stop":
                return END
            if choice == "rebuild":
                return here
            return nxt

        g.add_conditional_edges(gate_key, route, [END, st.key, nxt] if nxt != END else [END, st.key])
    return g.compile(checkpointer=checkpointer())
