"""Unit tests for Analyst Agent nodes.

LLM calls and DB are mocked — no OpenAI or Postgres required.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agents.analyst.graph import _route_after_classification, _route_after_validation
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


# ── Helpers ────────────────────────────────────────────────────────────────────

def _llm_response(content: str) -> MagicMock:
    msg = MagicMock()
    msg.content = content
    return msg


def _state(**kwargs) -> AnalystState:
    kwargs.setdefault("query", "test query")
    return AnalystState(**kwargs)


# ── question_router ────────────────────────────────────────────────────────────

class TestQuestionRouter:
    async def test_data_question_sets_is_data_true(self):
        with patch("agents.analyst.nodes._sql_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("yes"))
            result = await question_router(_state(query="What are the top products?"))
        assert result == {"is_data_question": True}

    async def test_greeting_sets_is_data_false(self):
        with patch("agents.analyst.nodes._sql_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("no"))
            result = await question_router(_state(query="Hi there!"))
        assert result == {"is_data_question": False}

    async def test_yes_prefix_with_trailing_text(self):
        with patch("agents.analyst.nodes._sql_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("yes, it is"))
            result = await question_router(_state(query="Show me revenue"))
        assert result["is_data_question"] is True

    async def test_no_answer_sets_is_data_false(self):
        with patch("agents.analyst.nodes._sql_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("No"))
            result = await question_router(_state(query="What is the weather?"))
        assert result["is_data_question"] is False


# ── direct_answer ──────────────────────────────────────────────────────────────

class TestDirectAnswer:
    async def test_returns_narrative_with_no_confidence(self):
        with patch("agents.analyst.nodes._narrator_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("Hello! I can help with analytics."))
            result = await direct_answer(_state(query="Hi"))
        assert result["narrative"] == "Hello! I can help with analytics."
        assert result["confidence"] is None

    async def test_strips_whitespace_from_response(self):
        with patch("agents.analyst.nodes._narrator_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("  Hi there!  "))
            result = await direct_answer(_state(query="Hello"))
        assert result["narrative"] == "Hi there!"


# ── Classification routing ─────────────────────────────────────────────────────

class TestClassificationRouting:
    def test_data_question_routes_to_schema_lookup(self):
        state = _state(is_data_question=True)
        assert _route_after_classification(state) == "schema_rag_lookup"

    def test_non_data_question_routes_to_direct_answer(self):
        state = _state(is_data_question=False)
        assert _route_after_classification(state) == "direct_answer"


# ── SQL Routing ────────────────────────────────────────────────────────────────

class TestRouting:
    def test_valid_sql_routes_to_executor(self):
        state = _state(sql_valid=True, sql_retries=1)
        assert _route_after_validation(state) == "sql_executor"

    def test_invalid_sql_under_limit_retries(self):
        state = _state(sql_valid=False, sql_retries=1)
        assert _route_after_validation(state) == "sql_generator"

    def test_invalid_sql_at_max_retries_routes_to_context(self):
        state = _state(sql_valid=False, sql_retries=3)
        assert _route_after_validation(state) == "context_rag_lookup"

    def test_invalid_sql_above_max_retries_routes_to_context(self):
        state = _state(sql_valid=False, sql_retries=5)
        assert _route_after_validation(state) == "context_rag_lookup"


# ── schema_rag_lookup ──────────────────────────────────────────────────────────

class TestSchemaRagLookup:
    async def test_returns_schema_context(self):
        with patch("agents.analyst.nodes.retrieve_schema", return_value="schema info"):
            result = await schema_rag_lookup(_state())
        assert result == {"schema_context": "schema info"}

    async def test_passes_query_to_retriever(self):
        with patch("agents.analyst.nodes.retrieve_schema", return_value="x") as mock:
            await schema_rag_lookup(_state(query="my question"))
        mock.assert_called_once_with("my question")


# ── sql_generator ──────────────────────────────────────────────────────────────

class TestSqlGenerator:
    async def test_returns_generated_sql(self):
        with patch("agents.analyst.nodes._sql_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("SELECT 1"))
            result = await sql_generator(_state(schema_context="schema"))
        assert result["generated_sql"] == "SELECT 1"
        assert result["sql_valid"] is False

    async def test_strips_markdown_fences(self):
        with patch("agents.analyst.nodes._sql_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("```sql\nSELECT 1\n```"))
            result = await sql_generator(_state(schema_context="schema"))
        assert result["generated_sql"] == "SELECT 1"


# ── sql_validator ──────────────────────────────────────────────────────────────

def _mock_engine(*, raises: Exception | None = None) -> MagicMock:
    mock_conn = AsyncMock()
    if raises:
        mock_conn.execute = AsyncMock(side_effect=raises)
    else:
        mock_conn.execute = AsyncMock(return_value=MagicMock())

    mock_engine = MagicMock()
    mock_engine.connect.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_engine.connect.return_value.__aexit__ = AsyncMock(return_value=False)
    mock_engine.dispose = AsyncMock()
    return mock_engine


class TestSqlValidator:
    async def test_explain_success_sets_valid_true(self):
        with patch("agents.analyst.nodes.create_async_engine", return_value=_mock_engine()):
            result = await sql_validator(_state(generated_sql="SELECT 1"))
        assert result["sql_valid"] is True
        assert result["sql_retries"] == 1

    async def test_explain_failure_sets_valid_false(self):
        err = Exception("column does_not_exist does not exist")
        with patch("agents.analyst.nodes.create_async_engine", return_value=_mock_engine(raises=err)):
            result = await sql_validator(_state(generated_sql="SELECT does_not_exist FROM orders"))
        assert result["sql_valid"] is False

    async def test_increments_retry_counter(self):
        with patch("agents.analyst.nodes.create_async_engine", return_value=_mock_engine()):
            result = await sql_validator(_state(sql_retries=2))
        assert result["sql_retries"] == 3


# ── sql_executor ───────────────────────────────────────────────────────────────

class TestSqlExecutor:
    async def test_returns_rows_from_db(self):
        mock_row = MagicMock()
        mock_row._mapping = {"col": "val"}

        mock_execute_result = MagicMock()
        mock_execute_result.fetchmany.return_value = [mock_row]

        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock(return_value=mock_execute_result)

        mock_engine = MagicMock()
        mock_engine.connect.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_engine.connect.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_engine.dispose = AsyncMock()

        with patch("agents.analyst.nodes.create_async_engine", return_value=mock_engine):
            result = await sql_executor(_state(generated_sql="SELECT 1"))

        assert result["query_result"] == [{"col": "val"}]

    async def test_returns_error_on_db_exception(self):
        mock_engine = MagicMock()
        mock_engine.connect.side_effect = Exception("connection refused")
        mock_engine.dispose = AsyncMock()

        with patch("agents.analyst.nodes.create_async_engine", return_value=mock_engine):
            result = await sql_executor(_state(generated_sql="SELECT 1"))

        assert "error" in result
        assert result["query_result"] == []


# ── context_rag_lookup ─────────────────────────────────────────────────────────

class TestContextRagLookup:
    async def test_returns_rag_context(self):
        with patch("agents.analyst.nodes.retrieve_context", return_value="business context"):
            result = await context_rag_lookup(_state())
        assert result == {"rag_context": "business context"}


# ── narrator ───────────────────────────────────────────────────────────────────

class TestNarrator:
    async def test_returns_narrative_and_confidence(self):
        response = "Sales are up across all categories.\nCONFIDENCE: 0.9"
        with patch("agents.analyst.nodes._narrator_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response(response))
            result = await narrator(_state(query_result=[{"revenue": 100}]))
        assert result["narrative"] == "Sales are up across all categories."
        assert result["confidence"] == 0.9

    async def test_graceful_failure_on_db_error(self):
        result = await narrator(_state(error="connection refused"))
        assert "Unable to answer" in result["narrative"]
        assert result["confidence"] == 0.0

    async def test_graceful_failure_after_max_retries(self):
        result = await narrator(_state(sql_retries=3, query_result=[]))
        assert "rephrase" in result["narrative"].lower()
        assert result["confidence"] == 0.0

    async def test_falls_back_to_raw_when_no_confidence_line(self):
        with patch("agents.analyst.nodes._narrator_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("plain text answer"))
            result = await narrator(_state(query_result=[{"x": 1}]))
        assert result["narrative"] == "plain text answer"
        assert result["confidence"] == 0.5
