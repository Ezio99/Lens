"""Integration tests for the full Analyst Agent graph.

Marked with @pytest.mark.integration — hits real OpenAI API and PostgreSQL.
Run with: pytest -m integration
Skip with: pytest -m 'not integration'
"""

import pytest

from agents.analyst.graph import analyst_graph
from agents.analyst.state import AnalystState


@pytest.mark.integration
async def test_end_to_end_returns_narrative():
    state = AnalystState(query="What are the top 5 product categories by total revenue?")
    result = await analyst_graph.ainvoke(state)
    assert result["narrative"]
    assert result["confidence"] > 0.0
    assert result["generated_sql"]
    assert len(result["query_result"]) > 0


@pytest.mark.integration
async def test_end_to_end_delivery_time_query():
    state = AnalystState(query="What is the average delivery time in days?")
    result = await analyst_graph.ainvoke(state)
    assert result["narrative"]
    assert result.get("error") is None
    assert result["confidence"] >= 0.5


@pytest.mark.integration
async def test_end_to_end_review_score_by_category():
    state = AnalystState(query="Which product categories have the lowest average review scores?")
    result = await analyst_graph.ainvoke(state)
    assert result["narrative"]
    assert len(result["query_result"]) > 0
