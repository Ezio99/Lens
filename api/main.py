import logging
import logging.config
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from api.limiter import limiter
from api.routes import explore, insights, query
from config import settings
from tracing import setup_tracing

logging.config.dictConfig({
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "format": '{"time": "%(asctime)s", "level": "%(levelname)s", "logger": "%(name)s", "message": "%(message)s"}',
        }
    },
    "handlers": {
        "stdout": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        }
    },
    "root": {"handlers": ["stdout"], "level": "INFO"},
})

logger = logging.getLogger(__name__)

_CREATE_INSIGHT_FEED = """
CREATE TABLE IF NOT EXISTS insight_feed (
    id          SERIAL PRIMARY KEY,
    title       TEXT NOT NULL,
    narrative   TEXT NOT NULL,
    sql         TEXT NOT NULL DEFAULT '',
    confidence  FLOAT NOT NULL DEFAULT 0.0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
"""


_ADD_VERDICT_COLUMN = """
ALTER TABLE insight_feed ADD COLUMN IF NOT EXISTS verdict TEXT NOT NULL DEFAULT 'confirmed'
"""


async def _ensure_insight_feed_table() -> None:
    engine = create_async_engine(settings.DATABASE_URL)
    try:
        async with engine.begin() as conn:
            await conn.execute(text(_CREATE_INSIGHT_FEED))
            await conn.execute(text(_ADD_VERDICT_COLUMN))
    except Exception as exc:
        logger.error("Failed to create insight_feed table: %s", exc)
    finally:
        await engine.dispose()


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_tracing()
    await _ensure_insight_feed_table()
    logger.info("Lens API started")

    yield

    logger.info("Lens API shutting down")


app = FastAPI(title="Lens", version="0.1.0", lifespan=lifespan)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(query.router)
app.include_router(insights.router)
app.include_router(explore.router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
