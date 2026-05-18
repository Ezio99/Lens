"""Runs a single question through the Analyst Agent and returns the full result."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field

from langchain_community.callbacks import get_openai_callback

from agents.analyst.graph import analyst_graph
from agents.analyst.state import AnalystState

logger = logging.getLogger(__name__)


@dataclass
class EvalResult:
    question: str
    expected_answer: str
    key_facts: list[str]

    # Analyst outputs
    generated_sql: str = ""
    query_result: list[dict] = field(default_factory=list)
    narrative: str = ""
    confidence: float = 0.0
    error: str | None = None

    # Token usage
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    @property
    def sql_executed(self) -> bool:
        return self.error is None and bool(self.generated_sql)

    @property
    def has_results(self) -> bool:
        return bool(self.query_result)

    @property
    def context_str(self) -> str:
        """Query results as a string — used as RAGAS 'retrieved context'."""
        return json.dumps(self.query_result, default=str)


async def run_single(question: str, expected_answer: str, key_facts: list[str]) -> EvalResult:
    result = EvalResult(question=question, expected_answer=expected_answer, key_facts=key_facts)
    try:
        state = AnalystState(query=question)
        with get_openai_callback() as cb:
            output = await analyst_graph.ainvoke(state)
        result.generated_sql = output.get("generated_sql", "")
        result.query_result = output.get("query_result", [])
        result.narrative = output.get("narrative", "")
        result.confidence = output.get("confidence", 0.0)
        result.error = output.get("error")
        result.prompt_tokens = cb.prompt_tokens
        result.completion_tokens = cb.completion_tokens
        result.total_tokens = cb.total_tokens
    except Exception as exc:
        logger.error("eval failed for '%s': %s", question, exc, exc_info=True)
        result.error = str(exc)
    return result
