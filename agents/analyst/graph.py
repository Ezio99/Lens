"""Analyst Agent LangGraph definition."""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph

from agents.analyst.nodes import (
    context_rag_lookup,
    direct_answer,
    narrator,
    question_router,
    schema_rag_lookup,
    sql_executor,
    sql_generator,
    sql_validator,
)
from agents.analyst.state import AnalystState

MAX_SQL_RETRIES = 3


def _route_after_classification(state: AnalystState) -> str:
    return "schema_rag_lookup" if state.is_data_question else "direct_answer"


def _route_after_validation(state: AnalystState) -> str:
    if state.sql_valid:
        return "sql_executor"
    if state.sql_retries >= MAX_SQL_RETRIES:
        return "context_rag_lookup"
    return "sql_generator"


def build_analyst_graph() -> CompiledStateGraph:
    graph = StateGraph(AnalystState)

    graph.add_node("question_router", question_router)
    graph.add_node("direct_answer", direct_answer)
    graph.add_node("schema_rag_lookup", schema_rag_lookup)
    graph.add_node("sql_generator", sql_generator)
    graph.add_node("sql_validator", sql_validator)
    graph.add_node("sql_executor", sql_executor)
    graph.add_node("context_rag_lookup", context_rag_lookup)
    graph.add_node("narrator", narrator)

    graph.set_entry_point("question_router")

    graph.add_conditional_edges(
        "question_router",
        _route_after_classification,
        {"schema_rag_lookup": "schema_rag_lookup", "direct_answer": "direct_answer"},
    )
    graph.add_edge("direct_answer", END)

    graph.add_edge("schema_rag_lookup", "sql_generator")
    graph.add_edge("sql_generator", "sql_validator")
    graph.add_conditional_edges(
        "sql_validator",
        _route_after_validation,
        {
            "sql_executor": "sql_executor",
            "sql_generator": "sql_generator",
            "context_rag_lookup": "context_rag_lookup",
        },
    )
    graph.add_edge("sql_executor", "context_rag_lookup")
    graph.add_edge("context_rag_lookup", "narrator")
    graph.add_edge("narrator", END)

    return graph.compile(checkpointer=MemorySaver())


analyst_graph = build_analyst_graph()
