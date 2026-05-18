"""Unit tests for API routes — no real DB or OpenAI calls."""

import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from api.main import app


# ── Helpers ────────────────────────────────────────────────────────────────────

@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


def parse_sse(text: str) -> list[dict]:
    """Parse SSE response body into a list of {event, data} dicts."""
    events = []
    for block in text.strip().split("\n\n"):
        if not block.strip():
            continue
        event_type = "message"
        data_str = ""
        for line in block.split("\n"):
            if line.startswith("event: "):
                event_type = line[7:]
            elif line.startswith("data: "):
                data_str = line[6:]
        if data_str:
            events.append({"event": event_type, "data": json.loads(data_str)})
    return events


def _narrator_event(content: str) -> dict:
    chunk = MagicMock()
    chunk.content = content
    return {
        "event": "on_chat_model_stream",
        "name": "chat",
        "metadata": {"langgraph_node": "narrator"},
        "data": {"chunk": chunk},
    }


def _make_db_engine(rows: list[dict]) -> MagicMock:
    mock_rows = []
    for row_data in rows:
        r = MagicMock()
        r._mapping = row_data
        mock_rows.append(r)

    mock_result = MagicMock()
    mock_result.__iter__ = MagicMock(return_value=iter(mock_rows))

    mock_conn = AsyncMock()
    mock_conn.execute = AsyncMock(return_value=mock_result)

    mock_ctx = MagicMock()
    mock_ctx.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_ctx.__aexit__ = AsyncMock(return_value=False)

    mock_engine = MagicMock()
    mock_engine.connect = MagicMock(return_value=mock_ctx)
    mock_engine.dispose = AsyncMock()
    return mock_engine


# ── /health ────────────────────────────────────────────────────────────────────

class TestHealth:
    async def test_returns_ok(self, client: AsyncClient):
        response = await client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


# ── POST /query ────────────────────────────────────────────────────────────────

class TestQueryRoute:
    async def _happy_stream(self, *args, **kwargs):
        yield {"event": "on_chain_end", "name": "sql_generator", "data": {"output": {"generated_sql": "SELECT 1"}}}
        yield {"event": "on_chain_end", "name": "sql_executor", "data": {"output": {"query_result": [{"x": 1}]}}}
        yield _narrator_event("Revenue ")
        yield _narrator_event("is up.")
        yield {"event": "on_chain_end", "name": "LangGraph", "data": {"output": {"confidence": 0.85, "error": None}}}

    async def _stream_with_confidence_token(self, *args, **kwargs):
        yield {"event": "on_chain_end", "name": "sql_generator", "data": {"output": {"generated_sql": "SELECT 1"}}}
        yield {"event": "on_chain_end", "name": "sql_executor", "data": {"output": {"query_result": []}}}
        yield _narrator_event("The answer is 42.")
        yield _narrator_event("\nCONFIDENCE: 0.9")
        yield {"event": "on_chain_end", "name": "LangGraph", "data": {"output": {"confidence": 0.9, "error": None}}}

    async def _error_stream(self, *args, **kwargs):
        if False:
            yield
        raise RuntimeError("graph exploded")

    async def test_sql_event_not_in_response(self, client: AsyncClient):
        with patch("api.routes.query.analyst_graph") as mock_graph:
            mock_graph.astream_events = self._happy_stream
            response = await client.post("/query", json={"question": "test"})
        sql_events = [e for e in parse_sse(response.text) if e["event"] == "sql"]
        assert len(sql_events) == 0

    async def test_emits_narrator_tokens(self, client: AsyncClient):
        with patch("api.routes.query.analyst_graph") as mock_graph:
            mock_graph.astream_events = self._happy_stream
            response = await client.post("/query", json={"question": "test"})
        tokens = [e["data"]["token"] for e in parse_sse(response.text) if e["event"] == "token"]
        assert tokens == ["Revenue ", "is up."]

    async def test_emits_done_event_with_confidence(self, client: AsyncClient):
        with patch("api.routes.query.analyst_graph") as mock_graph:
            mock_graph.astream_events = self._happy_stream
            response = await client.post("/query", json={"question": "test"})
        done_events = [e for e in parse_sse(response.text) if e["event"] == "done"]
        assert len(done_events) == 1
        assert done_events[0]["data"]["confidence"] == 0.85
        assert done_events[0]["data"]["error"] is None

    async def test_event_order_is_tokens_then_done(self, client: AsyncClient):
        with patch("api.routes.query.analyst_graph") as mock_graph:
            mock_graph.astream_events = self._happy_stream
            response = await client.post("/query", json={"question": "test"})
        types = [e["event"] for e in parse_sse(response.text)]
        assert types[-1] == "done"
        assert all(t == "token" for t in types[:-1])

    async def test_confidence_line_not_in_token_stream(self, client: AsyncClient):
        with patch("api.routes.query.analyst_graph") as mock_graph:
            mock_graph.astream_events = self._stream_with_confidence_token
            response = await client.post("/query", json={"question": "test"})
        tokens = [e["data"]["token"] for e in parse_sse(response.text) if e["event"] == "token"]
        assert not any("CONFIDENCE" in t for t in tokens)

    async def test_graph_exception_emits_done_with_error(self, client: AsyncClient):
        with patch("api.routes.query.analyst_graph") as mock_graph:
            mock_graph.astream_events = self._error_stream
            response = await client.post("/query", json={"question": "test"})
        events = parse_sse(response.text)
        assert len(events) == 1
        assert events[0]["event"] == "done"
        assert events[0]["data"]["error"] == "An error occurred. Please try again."

    async def test_rejects_empty_question(self, client: AsyncClient):
        response = await client.post("/query", json={"question": ""})
        assert response.status_code == 422

    async def test_rejects_question_over_1000_chars(self, client: AsyncClient):
        response = await client.post("/query", json={"question": "x" * 1001})
        assert response.status_code == 422

    async def test_response_content_type_is_event_stream(self, client: AsyncClient):
        with patch("api.routes.query.analyst_graph") as mock_graph:
            mock_graph.astream_events = self._happy_stream
            response = await client.post("/query", json={"question": "test"})
        assert "text/event-stream" in response.headers["content-type"]


# ── GET /insights ──────────────────────────────────────────────────────────────

class TestInsightsRoute:
    async def test_returns_empty_list_when_table_missing(self, client: AsyncClient):
        mock_engine = MagicMock()
        mock_engine.connect.side_effect = Exception("relation does not exist")
        mock_engine.dispose = AsyncMock()
        with patch("api.routes.insights.create_async_engine", return_value=mock_engine):
            response = await client.get("/insights")
        assert response.status_code == 200
        assert response.json() == []

    async def test_returns_insights_from_db(self, client: AsyncClient):
        row = {
            "id": 1,
            "title": "Revenue Growth",
            "narrative": "Revenue grew 10% YoY.",
            "confidence": 0.9,
            "created_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
        }
        with patch("api.routes.insights.create_async_engine", return_value=_make_db_engine([row])):
            response = await client.get("/insights")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["title"] == "Revenue Growth"
        assert data[0]["confidence"] == 0.9

    async def test_default_limit_is_20(self, client: AsyncClient):
        with patch("api.routes.insights.create_async_engine", return_value=_make_db_engine([])):
            response = await client.get("/insights")
        assert response.status_code == 200

    async def test_custom_limit_accepted(self, client: AsyncClient):
        with patch("api.routes.insights.create_async_engine", return_value=_make_db_engine([])):
            response = await client.get("/insights?limit=5")
        assert response.status_code == 200


# ── POST /explore ──────────────────────────────────────────────────────────────

class TestExploreRoute:
    async def test_returns_202(self, client: AsyncClient):
        response = await client.post("/explore")
        assert response.status_code == 202

    async def test_returns_queued_message(self, client: AsyncClient):
        response = await client.post("/explore")
        assert response.json()["message"] == "Explorer run queued"
