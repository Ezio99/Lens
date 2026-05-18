"""Explorer Agent LangGraph definition."""

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from agents.explorer.nodes import (
    answer_collector,
    hypothesis_generator,
    hypothesis_ranker,
    hypothesis_selector,
    insight_evaluator,
    insight_history_lookup,
    schema_lookup,
)
from agents.explorer.state import ExplorerState


def build_explorer_graph() -> CompiledStateGraph:
    graph = StateGraph(ExplorerState)

    graph.add_node("schema_lookup", schema_lookup)
    graph.add_node("insight_history_lookup", insight_history_lookup)
    graph.add_node("hypothesis_generator", hypothesis_generator)
    graph.add_node("hypothesis_ranker", hypothesis_ranker)
    graph.add_node("hypothesis_selector", hypothesis_selector)
    graph.add_node("answer_collector", answer_collector)
    graph.add_node("insight_evaluator", insight_evaluator)

    graph.add_edge(START, "schema_lookup")
    graph.add_edge("schema_lookup", "insight_history_lookup")
    graph.add_edge("insight_history_lookup", "hypothesis_generator")
    graph.add_edge("hypothesis_generator", "hypothesis_ranker")
    graph.add_edge("hypothesis_ranker", "hypothesis_selector")
    graph.add_edge("hypothesis_selector", "answer_collector")
    graph.add_edge("answer_collector", "insight_evaluator")
    graph.add_edge("insight_evaluator", END)

    return graph.compile()


explorer_graph = build_explorer_graph()
