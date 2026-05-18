"""LangGraph node functions for the Analyst Agent."""

from __future__ import annotations

import json
import logging

from langchain_openai import ChatOpenAI
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import create_async_engine

from agents.analyst.prompts import NARRATOR, SQL_GENERATION, SQL_VALIDATION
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


async def schema_rag_lookup(state: AnalystState) -> dict:
    context = retrieve_schema(state.query)
    logger.info("schema_rag_lookup: retrieved %d chars", len(context))
    return {"schema_context": context}


async def sql_generator(state: AnalystState) -> dict:
    prompt = SQL_GENERATION.format(
        schema_context=state.schema_context,
        query=state.query,
    )
    response = await _sql_llm.ainvoke(prompt)
    sql = str(response.content).strip().removeprefix("```sql").removesuffix("```").strip()
    logger.info("sql_generator: generated SQL (attempt %d)", state.sql_retries + 1)
    return {"generated_sql": sql, "sql_valid": False}


async def sql_validator(state: AnalystState) -> dict:
    prompt = SQL_VALIDATION.format(
        schema_context=state.schema_context,
        generated_sql=state.generated_sql,
    )
    response = await _sql_llm.ainvoke(prompt)

    try:
        raw = str(response.content).strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        result = json.loads(raw)
        valid = result.get("valid", False)
        if not valid:
            logger.warning("sql_validator: invalid — %s", result.get("reason"))
    except json.JSONDecodeError:
        valid = False
        logger.warning("sql_validator: could not parse response as JSON")

    return {"sql_valid": valid, "sql_retries": state.sql_retries + 1}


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
        return {
            "narrative": "Could not generate a valid SQL query after 3 attempts. Please rephrase your question.",
            "confidence": 0.0,
        }

    prompt = NARRATOR.format(
        query=state.query,
        generated_sql=state.generated_sql,
        query_result=json.dumps(state.query_result, indent=2, default=str),
        rag_context=state.rag_context,
    )
    response = await _narrator_llm.ainvoke(prompt)

    try:
        raw = str(response.content).strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        result = json.loads(raw)
        return {
            "narrative": result.get("narrative", ""),
            "confidence": float(result.get("confidence", 0.0)),
        }
    except json.JSONDecodeError:
        return {"narrative": str(response.content).strip(), "confidence": 0.5}
