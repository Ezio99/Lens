"""LangGraph node functions for the Analyst Agent."""

from __future__ import annotations

import json
import logging

from langchain_openai import ChatOpenAI
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import create_async_engine

from agents.analyst.prompts import NARRATOR, SQL_GENERATION
from agents.analyst.state import AnalystState
from config import settings
from rag.retriever import retrieve_context, retrieve_schema

logger = logging.getLogger(__name__)

_sql_llm = ChatOpenAI(
    model="gpt-4o",
    temperature=0,
    api_key=SecretStr(settings.OPENAI_API_KEY),
)

_narrator_llm = ChatOpenAI(
    model="gpt-4o",
    temperature=0.3,
    api_key=SecretStr(settings.OPENAI_API_KEY),
)

MAX_RESULT_ROWS = 20
_HISTORY_TURNS = 3  # number of past exchanges to include in prompts


def _history_section(history: list[dict]) -> str:
    if not history:
        return ""
    recent = history[-_HISTORY_TURNS:]
    lines = ["## Conversation History (most recent first)"]
    for turn in reversed(recent):
        lines.append(f"Q: {turn['query']}\nA: {turn['answer']}")
    return "\n".join(lines) + "\n"


_ROUTER_PROMPT = """\
You are a routing assistant for an e-commerce analytics tool built on the Brazilian Olist dataset.
Decide whether the following input requires querying the database.
Answer "yes" if the input asks about orders, revenue, products, customers, sellers, delivery, reviews, payments, geography, or is a follow-up to a previous data question (e.g. "tell me more", "what about sellers?", "break it down by region").
Answer "no" if it's a greeting, small talk, general knowledge, or question about the tool itself.
{history_section}Reply with a single word: yes or no.
Input: {query}
"""

_DIRECT_ANSWER_PROMPT = """\
You are a helpful assistant for Lens, an analytics tool built on the Brazilian Olist e-commerce dataset.
{history_section}The user says: "{query}"
Respond naturally and briefly, using the conversation history above if relevant (e.g. the user's name, prior context).
If it's a greeting with no history, explain what you can help with (analytics questions about orders, products, customers, revenue, etc.).
Keep your response to 2-3 sentences.
"""


async def question_router(state: AnalystState) -> dict:
    prompt = _ROUTER_PROMPT.format(
        query=state.query,
        history_section=_history_section(state.conversation_history),
    )
    response = await _sql_llm.ainvoke(prompt)
    answer = str(response.content).strip().lower()
    is_data = answer.startswith("yes")
    logger.info("question_router: '%s' → is_data_question=%s", state.query[:60], is_data)
    return {"is_data_question": is_data}


async def direct_answer(state: AnalystState) -> dict:
    prompt = _DIRECT_ANSWER_PROMPT.format(
        query=state.query,
        history_section=_history_section(state.conversation_history),
    )
    response = await _narrator_llm.ainvoke(prompt)
    narrative = str(response.content).strip()
    return {
        "narrative": narrative,
        "confidence": None,
        "conversation_history": [{"query": state.query, "answer": narrative}],
    }


async def schema_rag_lookup(state: AnalystState) -> dict:
    context = retrieve_schema(state.query)
    logger.info("schema_rag_lookup: retrieved %d chars", len(context))
    return {"schema_context": context}


async def sql_generator(state: AnalystState) -> dict:
    if state.last_sql_error:
        error_section = (
            "## Previous Attempt Failed\n"
            f"Your last SQL was rejected by PostgreSQL with this error:\n{state.last_sql_error}\n\n"
            "Fix the query to address this specific error.\n\n"
        )
    else:
        error_section = ""

    prompt = SQL_GENERATION.format(
        schema_context=state.schema_context,
        query=state.query,
        conversation_history_section=_history_section(state.conversation_history),
        error_section=error_section,
    )
    response = await _sql_llm.ainvoke(prompt)
    sql = str(response.content).strip().removeprefix("```sql").removesuffix("```").strip()
    logger.info("sql_generator: generated SQL (attempt %d)", state.sql_retries + 1)
    return {"generated_sql": sql, "sql_valid": False, "last_sql_error": None}


async def sql_validator(state: AnalystState) -> dict:
    """Validate SQL using PostgreSQL EXPLAIN — no LLM, no hallucinations."""
    engine = create_async_engine(settings.DATABASE_URL)
    try:
        async with engine.connect() as conn:
            from sqlalchemy import text
            await conn.execute(text(f"EXPLAIN {state.generated_sql}"))
        logger.info("sql_validator: valid (attempt %d)", state.sql_retries + 1)
        return {"sql_valid": True, "sql_retries": state.sql_retries + 1, "last_sql_error": None}
    except Exception as exc:
        error_msg = str(exc)
        logger.warning("sql_validator: invalid (attempt %d) — %s", state.sql_retries + 1, error_msg)
        return {"sql_valid": False, "sql_retries": state.sql_retries + 1, "last_sql_error": error_msg}
    finally:
        await engine.dispose()


async def sql_executor(state: AnalystState) -> dict:
    engine = create_async_engine(settings.DATABASE_URL)
    try:
        async with engine.connect() as conn:
            from sqlalchemy import text
            result = await conn.execute(text(state.generated_sql))
            rows = [dict(row._mapping) for row in result.fetchmany(MAX_RESULT_ROWS)]
        logger.info("sql_executor: %d rows returned", len(rows))
        return {"query_result": rows}
    except Exception as exc:
        logger.error("sql_executor: %s", exc)
        return {"error": str(exc), "query_result": []}
    finally:
        await engine.dispose()


async def context_rag_lookup(state: AnalystState) -> dict:
    context = retrieve_context(state.query)
    logger.info("context_rag_lookup: retrieved %d chars", len(context))
    return {"rag_context": context}


async def narrator(state: AnalystState) -> dict:
    if state.error:
        return {
            "narrative": f"Unable to answer: {state.error}",
            "confidence": 0.0,
        }

    if not state.query_result and state.sql_retries >= 3:
        detail = f" Last error: {state.last_sql_error}" if state.last_sql_error else ""
        return {
            "narrative": (
                "I wasn't able to build a working SQL query for this question after 3 attempts."
                f"{detail}\n\nTry rephrasing — for example, be explicit about which metric "
                "(revenue, order count, review score) and which dimension (category, state, seller) you want."
            ),
            "confidence": 0.0,
        }

    prompt = NARRATOR.format(
        query=state.query,
        query_result=json.dumps(state.query_result, indent=2, default=str),
        rag_context=state.rag_context,
        conversation_history_section=_history_section(state.conversation_history),
    )
    response = await _narrator_llm.ainvoke(prompt)
    raw = str(response.content).strip()

    confidence = 0.5
    if "CONFIDENCE:" in raw:
        parts = raw.rsplit("CONFIDENCE:", 1)
        narrative = parts[0].strip()
        try:
            confidence = float(parts[1].strip())
        except ValueError:
            pass
    else:
        narrative = raw

    return {
        "narrative": narrative,
        "confidence": confidence,
        "conversation_history": [{"query": state.query, "answer": narrative}],
    }
