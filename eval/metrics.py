"""Metric computation for the Analyst eval suite.

Three metric groups:
- SQL execution rate   — basic sanity check (no LLM needed)
- RAGAS               — faithfulness + answer relevancy (needs OpenAI)
- DeepEval GEval      — correctness vs expected answer (needs OpenAI)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import openai
from ragas.embeddings import OpenAIEmbeddings
from ragas.llms import llm_factory
from ragas.metrics.collections import AnswerRelevancy, Faithfulness

from config import settings
from eval.evaluator import EvalResult

logger = logging.getLogger(__name__)


@dataclass
class MetricSummary:
    sql_execution_rate: float       # 0–1
    has_results_rate: float         # 0–1
    mean_confidence: float          # 0–1
    total_tokens: int               # across all questions
    faithfulness: float | None      # 0–1, None if RAGAS skipped
    answer_relevancy: float | None  # 0–1, None if RAGAS skipped
    correctness: float | None       # 0–1, None if DeepEval skipped

    def __str__(self) -> str:
        lines = [
            "── Eval Results ─────────────────────────────",
            f"  SQL execution rate   : {self.sql_execution_rate:.0%}",
            f"  Has results rate     : {self.has_results_rate:.0%}",
            f"  Mean confidence      : {self.mean_confidence:.2f}",
            f"  Total tokens used    : {self.total_tokens:,}",
        ]
        if self.faithfulness is not None:
            lines.append(f"  Faithfulness (RAGAS) : {self.faithfulness:.2f}")
        if self.answer_relevancy is not None:
            lines.append(f"  Answer relevancy     : {self.answer_relevancy:.2f}")
        if self.correctness is not None:
            lines.append(f"  Correctness (GEval)  : {self.correctness:.2f}")
        lines.append("─────────────────────────────────────────────")
        return "\n".join(lines)


def compute_execution_metrics(results: list[EvalResult]) -> dict:
    n = len(results)
    return {
        "sql_execution_rate": sum(1 for r in results if r.sql_executed) / n,
        "has_results_rate": sum(1 for r in results if r.has_results) / n,
        "mean_confidence": sum(r.confidence for r in results) / n,
        "total_tokens": sum(r.total_tokens for r in results),
    }


async def compute_ragas_metrics(results: list[EvalResult]) -> dict:
    """Compute faithfulness and answer relevancy via RAGAS."""
    # Skip questions with no narrative or empty results — RAGAS can't score them
    scorable = [r for r in results if r.narrative and r.has_results]
    if not scorable:
        logger.warning("RAGAS: no scorable results — skipping")
        return {"faithfulness": None, "answer_relevancy": None}

    async_oai = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    llm = llm_factory("gpt-4o-mini", client=async_oai)
    embeddings = OpenAIEmbeddings(client=async_oai)

    faith_metric = Faithfulness(llm=llm)
    relevancy_metric = AnswerRelevancy(llm=llm, embeddings=embeddings)

    faith_inputs = [
        {"user_input": r.question, "response": r.narrative, "retrieved_contexts": [r.context_str]}
        for r in scorable
    ]
    relevancy_inputs = [
        {"user_input": r.question, "response": r.narrative}
        for r in scorable
    ]

    faith_scores     = await faith_metric.abatch_score(faith_inputs)
    relevancy_scores = await relevancy_metric.abatch_score(relevancy_inputs)

    def _mean(scores: list) -> float:
        values = [s.value for s in scores if s.value is not None]
        return sum(values) / len(values) if values else 0.0

    return {
        "faithfulness":     _mean(faith_scores),
        "answer_relevancy": _mean(relevancy_scores),
    }


async def compute_deepeval_metrics(results: list[EvalResult]) -> dict:
    """Compute answer correctness via DeepEval GEval."""
    from deepeval.metrics import GEval
    from deepeval.test_case import LLMTestCase, SingleTurnParams

    scorable = [r for r in results if r.narrative and r.expected_answer]
    if not scorable:
        logger.warning("DeepEval: no scorable results — skipping")
        return {"correctness": None}

    metric = GEval(
        name="Correctness",
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.EXPECTED_OUTPUT,
        ],
        criteria=(
            "Determine whether the actual output contains the key facts present "
            "in the expected output. The actual output may include more detail — "
            "award full marks if all key facts are present and nothing is contradicted."
        ),
        model="gpt-4o-mini",
        threshold=0.5,
    )

    scores: list[float] = []
    for r in scorable:
        test_case = LLMTestCase(
            input=r.question,
            actual_output=r.narrative,
            expected_output=r.expected_answer,
        )
        await metric.a_measure(test_case)
        scores.append(metric.score)

    return {"correctness": sum(scores) / len(scores) if scores else None}


async def compute_all(results: list[EvalResult]) -> MetricSummary:
    exec_metrics = compute_execution_metrics(results)
    ragas_metrics = await compute_ragas_metrics(results)
    deepeval_metrics = await compute_deepeval_metrics(results)

    return MetricSummary(
        sql_execution_rate=exec_metrics["sql_execution_rate"],
        has_results_rate=exec_metrics["has_results_rate"],
        mean_confidence=exec_metrics["mean_confidence"],
        faithfulness=ragas_metrics["faithfulness"],
        answer_relevancy=ragas_metrics["answer_relevancy"],
        correctness=deepeval_metrics["correctness"],
    )
