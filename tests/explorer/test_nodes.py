"""Unit tests for Explorer Agent nodes.

LLM calls and HTTP client are mocked — no OpenAI or network required.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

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


# ── Helpers ────────────────────────────────────────────────────────────────────

def _state(**kwargs) -> ExplorerState:
    return ExplorerState(**kwargs)


def _llm_response(content: str) -> MagicMock:
    msg = MagicMock()
    msg.content = content
    return msg


def _mock_http_stream(*lines: str):
    """Build a mock httpx AsyncClient that streams the given SSE lines."""
    async def _aiter_lines():
        for line in lines:
            yield line

    mock_response = MagicMock()
    mock_response.aiter_lines = MagicMock(return_value=_aiter_lines())

    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__aenter__ = AsyncMock(return_value=mock_response)
    mock_stream_ctx.__aexit__ = AsyncMock(return_value=False)

    mock_client = MagicMock()
    mock_client.stream = MagicMock(return_value=mock_stream_ctx)

    mock_client_ctx = MagicMock()
    mock_client_ctx.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client_ctx.__aexit__ = AsyncMock(return_value=False)

    return mock_client_ctx


# ── schema_lookup ──────────────────────────────────────────────────────────────

class TestSchemaLookup:
    async def test_returns_schema_and_kpi_context(self):
        with (
            patch("agents.explorer.nodes.retrieve_schema", return_value="schema info"),
            patch("agents.explorer.nodes.retrieve_context", return_value="kpi info"),
        ):
            result = await schema_lookup(_state())
        assert result["schema_context"] == "schema info"
        assert result["kpi_definitions"] == "kpi info"


# ── insight_history_lookup ─────────────────────────────────────────────────────

class TestInsightHistoryLookup:
    async def test_returns_history_list(self):
        with patch("agents.explorer.nodes.retrieve_insight_history", return_value=["insight A"]):
            result = await insight_history_lookup(_state())
        assert result["insight_history"] == ["insight A"]

    async def test_returns_empty_list_when_no_history(self):
        with patch("agents.explorer.nodes.retrieve_insight_history", return_value=[]):
            result = await insight_history_lookup(_state())
        assert result["insight_history"] == []


# ── hypothesis_generator ───────────────────────────────────────────────────────

class TestHypothesisGenerator:
    async def test_returns_list_of_hypotheses(self):
        hypotheses = ["What is the top category?", "Which sellers churn most?"]
        with patch("agents.explorer.nodes._gen_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response(
                '["What is the top category?", "Which sellers churn most?"]'
            ))
            result = await hypothesis_generator(_state(schema_context="s", kpi_definitions="k"))
        assert result["hypotheses"] == hypotheses

    async def test_strips_markdown_fences(self):
        with patch("agents.explorer.nodes._gen_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response(
                '```json\n["hypothesis 1"]\n```'
            ))
            result = await hypothesis_generator(_state(schema_context="s", kpi_definitions="k"))
        assert result["hypotheses"] == ["hypothesis 1"]

    async def test_returns_empty_list_on_bad_json(self):
        with patch("agents.explorer.nodes._gen_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("not json"))
            result = await hypothesis_generator(_state(schema_context="s", kpi_definitions="k"))
        assert result["hypotheses"] == []

    async def test_returns_empty_list_when_response_is_not_a_list(self):
        with patch("agents.explorer.nodes._gen_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response('{"key": "value"}'))
            result = await hypothesis_generator(_state(schema_context="s", kpi_definitions="k"))
        assert result["hypotheses"] == []


# ── hypothesis_ranker ──────────────────────────────────────────────────────────

class TestHypothesisRanker:
    async def test_ranks_and_sorts_by_mean_score(self):
        responses = [
            '{"novelty": 8, "value": 6}',   # mean 7.0
            '{"novelty": 4, "value": 2}',   # mean 3.0
        ]
        call_count = 0

        async def _invoke(prompt):
            nonlocal call_count
            r = _llm_response(responses[call_count])
            call_count += 1
            return r

        with patch("agents.explorer.nodes._eval_llm") as mock_llm:
            mock_llm.ainvoke = _invoke
            result = await hypothesis_ranker(_state(hypotheses=["h1", "h2"]))

        ranked = result["ranked_hypotheses"]
        assert ranked[0]["hypothesis"] == "h1"
        assert ranked[0]["score"] == 7.0
        assert ranked[1]["hypothesis"] == "h2"
        assert ranked[1]["score"] == 3.0

    async def test_defaults_score_to_zero_on_bad_json(self):
        with patch("agents.explorer.nodes._eval_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("bad json"))
            result = await hypothesis_ranker(_state(hypotheses=["h1"]))
        assert result["ranked_hypotheses"][0]["score"] == 0.0


# ── hypothesis_selector ────────────────────────────────────────────────────────

class TestHypothesisSelector:
    async def test_selects_top_k(self):
        ranked = [{"hypothesis": f"h{i}", "score": float(10 - i)} for i in range(10)]
        with patch("agents.explorer.nodes.settings") as mock_settings:
            mock_settings.EXPLORER_SELECT_TOP_K = 3
            result = await hypothesis_selector(_state(ranked_hypotheses=ranked))
        assert result["selected"] == ["h0", "h1", "h2"]

    async def test_returns_all_when_fewer_than_k(self):
        ranked = [{"hypothesis": "only one", "score": 9.0}]
        with patch("agents.explorer.nodes.settings") as mock_settings:
            mock_settings.EXPLORER_SELECT_TOP_K = 5
            result = await hypothesis_selector(_state(ranked_hypotheses=ranked))
        assert result["selected"] == ["only one"]


# ── answer_collector ───────────────────────────────────────────────────────────

class TestAnswerCollector:
    async def test_collects_narrative_and_confidence(self):
        mock_client = _mock_http_stream(
            'data: {"token": "Revenue "}',
            'data: {"token": "is up."}',
            'data: {"confidence": 0.85, "error": null}',
        )
        with patch("agents.explorer.nodes.httpx.AsyncClient", return_value=mock_client):
            result = await answer_collector(_state(selected=["What is top revenue?"]))

        assert len(result["answers"]) == 1
        assert result["answers"][0]["narrative"] == "Revenue is up."
        assert result["answers"][0]["confidence"] == 0.85
        assert result["answers"][0]["hypothesis"] == "What is top revenue?"

    async def test_collects_answers_for_multiple_hypotheses(self):
        async def _aiter_lines():
            yield 'data: {"token": "Answer."}'
            yield 'data: {"confidence": 0.7}'

        mock_response = MagicMock()
        mock_response.aiter_lines = MagicMock(return_value=_aiter_lines())

        mock_stream_ctx = MagicMock()
        mock_stream_ctx.__aenter__ = AsyncMock(return_value=mock_response)
        mock_stream_ctx.__aexit__ = AsyncMock(return_value=False)

        mock_client = MagicMock()
        mock_client.stream = MagicMock(return_value=mock_stream_ctx)

        mock_client_ctx = MagicMock()
        mock_client_ctx.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("agents.explorer.nodes.httpx.AsyncClient", return_value=mock_client_ctx):
            result = await answer_collector(_state(selected=["q1", "q2"]))

        assert len(result["answers"]) == 2

    async def test_skips_non_data_lines(self):
        mock_client = _mock_http_stream(
            "event: token",
            'data: {"token": "Hello"}',
            ": keep-alive",
            'data: {"confidence": 0.6}',
        )
        with patch("agents.explorer.nodes.httpx.AsyncClient", return_value=mock_client):
            result = await answer_collector(_state(selected=["q"]))
        assert result["answers"][0]["narrative"] == "Hello"


# ── insight_evaluator ──────────────────────────────────────────────────────────

class TestInsightEvaluator:
    _good_scores = '{"statistical_significance": 8, "actionability": 7, "non_obviousness": 8, "data_sufficiency": 7}'
    _bad_scores  = '{"statistical_significance": 4, "actionability": 3, "non_obviousness": 3, "data_sufficiency": 4}'

    def _answers(self, n: int = 1):
        return [{"hypothesis": f"h{i}", "narrative": "Some insight.", "confidence": 0.8}
                for i in range(n)]

    async def test_accepts_high_scoring_insight(self):
        with (
            patch("agents.explorer.nodes._eval_llm") as mock_llm,
            patch("agents.explorer.nodes.settings") as mock_settings,
        ):
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response(self._good_scores))
            mock_settings.EXPLORER_INSIGHT_THRESHOLD = 6.5
            result = await insight_evaluator(_state(answers=self._answers()))

        assert len(result["accepted_insights"]) == 1
        assert result["evaluated"][0]["accepted"] is True

    async def test_rejects_low_scoring_insight(self):
        with (
            patch("agents.explorer.nodes._eval_llm") as mock_llm,
            patch("agents.explorer.nodes.settings") as mock_settings,
        ):
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response(self._bad_scores))
            mock_settings.EXPLORER_INSIGHT_THRESHOLD = 6.5
            result = await insight_evaluator(_state(answers=self._answers()))

        assert len(result["accepted_insights"]) == 0
        assert result["evaluated"][0]["accepted"] is False

    async def test_skips_answers_with_empty_narrative(self):
        answers = [{"hypothesis": "h", "narrative": "", "confidence": 0.0}]
        with patch("agents.explorer.nodes._eval_llm") as mock_llm:
            mock_llm.ainvoke = AsyncMock()
            result = await insight_evaluator(_state(answers=answers))

        mock_llm.ainvoke.assert_not_called()
        assert result["evaluated"] == []

    async def test_defaults_score_to_zero_on_bad_json(self):
        with (
            patch("agents.explorer.nodes._eval_llm") as mock_llm,
            patch("agents.explorer.nodes.settings") as mock_settings,
        ):
            mock_llm.ainvoke = AsyncMock(return_value=_llm_response("not json"))
            mock_settings.EXPLORER_INSIGHT_THRESHOLD = 6.5
            result = await insight_evaluator(_state(answers=self._answers()))

        assert result["evaluated"][0]["mean_score"] == 0.0
        assert result["evaluated"][0]["accepted"] is False
