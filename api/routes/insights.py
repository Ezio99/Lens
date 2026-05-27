"""GET /insights — returns the Explorer insight feed."""

import logging

from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from api.schemas import InsightResponse
from config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/insights", response_model=list[InsightResponse])
async def get_insights(limit: int = 20) -> list[InsightResponse]:
    engine = create_async_engine(settings.DATABASE_URL)
    try:
        async with engine.connect() as conn:
            rows = await conn.execute(
                text(
                    "SELECT id, title, narrative, confidence, verdict, created_at "
                    "FROM insight_feed ORDER BY created_at DESC LIMIT :limit"
                ),
                {"limit": limit},
            )
            return [InsightResponse(**dict(row._mapping)) for row in rows]
    except Exception as exc:
        # insight_feed table won't exist until the Explorer runs for the first time
        logger.warning("Could not fetch insights: %s", exc)
        return []
    finally:
        await engine.dispose()
