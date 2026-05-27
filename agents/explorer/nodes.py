"""LangGraph node functions for the Explorer Agent."""

from __future__ import annotations

import json
import logging
import uuid

import httpx
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from agents.explorer.prompts import (
    HYPOTHESIS_GENERATION,
    HYPOTHESIS_RANKING,
    INSIGHT_EVALUATION,
)
from agents.explorer.state import ExplorerState
from config import settings
from rag.retriever import retrieve_insight_history, retrieve_schema, retrieve_context

logger = logging.getLogger(__name__)

_gen_llm = ChatOpenAI(
    model="gpt-4o",
    temperature=0.7,
    api_key=SecretStr(settings.OPENAI_API_KEY),
)

_eval_llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0,
    api_key=SecretStr(settings.OPENAI_API_KEY),
)


def _strip_fences(text: str) -> str:
    return (
        text.strip()
        .removeprefix("```json")
        .removeprefix("```")
        .removesuffix("```")
        .strip()
    )


async def schema_lookup(state: ExplorerState) -> dict:
    schema_context = retrieve_schema("e-commerce business metrics and trends")
    kpi_definitions = retrieve_context("KPI definitions business metrics")
    logger.info("schema_lookup: retrieved schema and KPI context")
    return {"schema_context": schema_context, "kpi_definitions": kpi_definitions}


async def insight_history_lookup(state: ExplorerState) -> dict:
    history = retrieve_insight_history()
    logger.info("insight_history_lookup: %d past insights found", len(history))
    return {"insight_history": history}


async def hypothesis_generator(state: ExplorerState) -> dict:
    history_str = "\n".join(f"- {h}" for h in state.insight_history) or "None yet."
    prompt = HYPOTHESIS_GENERATION.format(
        schema_context=state.schema_context,
        kpi_definitions=state.kpi_definitions,
        insight_history=history_str,
        count=settings.EXPLORER_HYPOTHESIS_COUNT,
    )
    response = await _gen_llm.ainvoke(prompt)
    try:
        hypotheses = json.loads(_strip_fences(str(response.content)))
        if not isinstance(hypotheses, list):
            raise ValueError("expected a list")
    except (json.JSONDecodeError, ValueError):
        logger.warning("hypothesis_generator: failed to parse response as JSON list")
        hypotheses = []
    logger.info("hypothesis_generator: generated %d hypotheses", len(hypotheses))
    return {"hypotheses": hypotheses}


async def hypothesis_ranker(state: ExplorerState) -> dict:
    history_str = "\n".join(f"- {h}" for h in state.insight_history) or "None yet."
    ranked: list[dict] = []

    for hypothesis in state.hypotheses:
        prompt = HYPOTHESIS_RANKING.format(
            insight_history=history_str,
            hypothesis=hypothesis,
        )
        response = await _eval_llm.ainvoke(prompt)
        try:
            scores = json.loads(_strip_fences(str(response.content)))
            score = (scores.get("novelty", 0) + scores.get("value", 0)) / 2
        except (json.JSONDecodeError, KeyError):
            score = 0.0
        ranked.append({"hypothesis": hypothesis, "score": score})

    ranked.sort(key=lambda x: x["score"], reverse=True)
    logger.info("hypothesis_ranker: ranked %d hypotheses", len(ranked))
    return {"ranked_hypotheses": ranked}


async def hypothesis_selector(state: ExplorerState) -> dict:
    top_k = settings.EXPLORER_SELECT_TOP_K
    selected = [r["hypothesis"] for r in state.ranked_hypotheses[:top_k]]
    logger.info("hypothesis_selector: selected top %d hypotheses", len(selected))
    return {"selected": selected}


async def answer_collector(state: ExplorerState) -> dict:
    """Call POST /query for each selected hypothesis and collect the narrative answer."""
    answers: list[dict] = []

    async with httpx.AsyncClient(base_url=settings.API_BASE_URL, timeout=120) as client:
        for hypothesis in state.selected:
            session_id = f"explorer-{uuid.uuid4()}"
            narrative, confidence = await _query_analyst(client, hypothesis, session_id)
            answers.append({
                "hypothesis": hypothesis,
                "narrative": narrative,
                "confidence": confidence,
            })
            logger.info("answer_collector: answered '%s...'", hypothesis[:60])

    return {"answers": answers}


async def _query_analyst(client: httpx.AsyncClient, question: str, session_id: str) -> tuple[str, float]:
    """Consume the SSE stream from POST /query and return (narrative, confidence)."""
    narrative_tokens: list[str] = []
    confidence = 0.0

    async with client.stream(
        "POST",
        "/query",
        json={"question": question, "session_id": session_id, "user_id": "explorer"},
    ) as response:
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                try:
                    data = json.loads(line[6:])
                except json.JSONDecodeError:
                    continue
                if "token" in data:
                    narrative_tokens.append(data["token"])
                if "confidence" in data:
                    confidence = data["confidence"]

    return "".join(narrative_tokens).strip(), confidence


async def insight_evaluator(state: ExplorerState) -> dict:
    """Score each answer on 4 dimensions; accept if mean ≥ threshold."""
    threshold = settings.EXPLORER_INSIGHT_THRESHOLD
    evaluated: list[dict] = []
    accepted: list[dict] = []

    for answer in state.answers:
        if not answer["narrative"]:
            continue

        prompt = INSIGHT_EVALUATION.format(
            hypothesis=answer["hypothesis"],
            narrative=answer["narrative"],
            confidence=answer["confidence"],
        )
        response = await _eval_llm.ainvoke(prompt)
        try:
            scores = json.loads(_strip_fences(str(response.content)))
            verdict = scores.pop("verdict", "mixed")
            if verdict not in ("confirmed", "refuted", "mixed"):
                verdict = "mixed"
            mean_score = sum(scores.values()) / len(scores) if scores else 0.0
        except (json.JSONDecodeError, ZeroDivisionError):
            scores = {}
            verdict = "mixed"
            mean_score = 0.0

        entry = {**answer, "scores": scores, "verdict": verdict, "mean_score": mean_score, "accepted": mean_score >= threshold}
        evaluated.append(entry)

        if entry["accepted"]:
            accepted.append(entry)
            logger.info(
                "insight_evaluator: accepted '%s...' (score=%.1f)",
                answer["hypothesis"][:60],
                mean_score,
            )

    logger.info(
        "insight_evaluator: %d/%d insights accepted", len(accepted), len(evaluated)
    )
    return {"evaluated": evaluated, "accepted_insights": accepted}
