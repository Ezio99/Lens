"""Top-level entry point for an Explorer run.

Invokes the graph, persists accepted insights to insight_feed,
and indexes them into the insight_history RAG collection.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from agents.explorer.graph import explorer_graph
from agents.explorer.state import ExplorerState
from config import settings
from rag.collections import get_or_create_collection
from tracing import get_callback_handler

logger = logging.getLogger(__name__)


async def run_explorer() -> int:
    """Execute one full Explorer run. Returns number of insights accepted."""
    logger.info("Explorer run started")
    state = ExplorerState()

    handler = get_callback_handler()
    config = {
        "callbacks": [handler] if handler else [],
        "metadata": {"langfuse_tags": ["explorer"]},
    }

    try:
        result = await explorer_graph.ainvoke(state, config=config)
    except Exception as exc:
        logger.error("Explorer graph failed: %s", exc, exc_info=True)
        return 0

    accepted = result.get("accepted_insights", [])
    if not accepted:
        logger.info("Explorer run complete — no insights accepted")
        return 0

    await _persist_insights(accepted)
    _index_insight_history(accepted)
    logger.info("Explorer run complete — %d insights stored", len(accepted))
    return len(accepted)


async def _persist_insights(insights: list[dict]) -> None:
    engine = create_async_engine(settings.DATABASE_URL)
    try:
        async with engine.begin() as conn:
            for insight in insights:
                await conn.execute(
                    text(
                        "INSERT INTO insight_feed (title, narrative, sql, confidence, verdict, created_at) "
                        "VALUES (:title, :narrative, :sql, :confidence, :verdict, :created_at)"
                    ),
                    {
                        "title": insight["hypothesis"][:200],
                        "narrative": insight["narrative"],
                        "sql": "",
                        "confidence": insight["confidence"],
                        "verdict": insight.get("verdict", "confirmed"),
                        "created_at": datetime.now(timezone.utc),
                    },
                )
    except Exception as exc:
        logger.error("Failed to persist insights: %s", exc, exc_info=True)
    finally:
        await engine.dispose()


def _index_insight_history(insights: list[dict]) -> None:
    """Add accepted insight titles to the insight_history ChromaDB collection."""
    try:
        collection = get_or_create_collection("insight_history")
        existing = collection.get(include=["ids"])
        next_id = len(existing["ids"])

        collection.add(
            documents=[i["hypothesis"] for i in insights],
            ids=[str(next_id + idx) for idx in range(len(insights))],
        )
        logger.info("Indexed %d insights into insight_history", len(insights))
    except Exception as exc:
        logger.error("Failed to index insight history: %s", exc, exc_info=True)
