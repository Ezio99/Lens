"""POST /explore — manually triggers the Explorer Agent."""

import logging

from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import JSONResponse

from agents.explorer.runner import run_explorer

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/explore", status_code=202)
async def trigger_explore(background_tasks: BackgroundTasks) -> JSONResponse:
    background_tasks.add_task(run_explorer)
    logger.info("Manual explore trigger received — queued as background task")
    return JSONResponse(status_code=202, content={"message": "Explorer run queued"})
