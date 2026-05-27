"""POST /explore — manually triggers the Explorer Agent."""

import logging

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException
from fastapi.responses import JSONResponse

from agents.explorer.runner import run_explorer
from config import settings

logger = logging.getLogger(__name__)
router = APIRouter()

_explorer_running = False


async def _run_and_reset() -> None:
    global _explorer_running
    try:
        await run_explorer()
    finally:
        _explorer_running = False


@router.get("/explore/status")
async def explorer_status() -> JSONResponse:
    return JSONResponse(content={"running": _explorer_running})


@router.post("/explore", status_code=202)
async def trigger_explore(
    background_tasks: BackgroundTasks,
    x_explore_secret: str | None = Header(default=None),
) -> JSONResponse:
    if settings.EXPLORE_SECRET and x_explore_secret != settings.EXPLORE_SECRET:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Explore-Secret header")
    global _explorer_running
    if _explorer_running:
        logger.info("Explorer already running — ignoring duplicate trigger")
        return JSONResponse(status_code=409, content={"message": "Explorer already running"})
    _explorer_running = True
    background_tasks.add_task(_run_and_reset)
    logger.info("Manual explore trigger received — queued as background task")
    return JSONResponse(status_code=202, content={"message": "Explorer run queued"})
