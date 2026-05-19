"""POST /explore — manually triggers the Explorer Agent."""

import logging

from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import JSONResponse

from agents.explorer.runner import run_explorer

logger = logging.getLogger(__name__)
router = APIRouter()

_explorer_running = False


async def _run_and_reset() -> None:
    global _explorer_running
    try:
        await run_explorer()
    finally:
        _explorer_running = False


@router.post("/explore", status_code=202)
async def trigger_explore(background_tasks: BackgroundTasks) -> JSONResponse:
    global _explorer_running
    if _explorer_running:
        logger.info("Explorer already running — ignoring duplicate trigger")
        return JSONResponse(status_code=409, content={"message": "Explorer already running"})
    _explorer_running = True
    background_tasks.add_task(_run_and_reset)
    logger.info("Manual explore trigger received — queued as background task")
    return JSONResponse(status_code=202, content={"message": "Explorer run queued"})
