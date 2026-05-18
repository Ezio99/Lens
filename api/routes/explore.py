"""POST /explore — manually triggers the Explorer Agent."""

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/explore", status_code=202)
async def trigger_explore() -> JSONResponse:
    # Explorer Agent is implemented in Phase 5.
    # APScheduler wiring in main.py will replace this stub.
    logger.info("Manual explore trigger received (Explorer not yet implemented)")
    return JSONResponse(
        status_code=202,
        content={"message": "Explorer run queued"},
    )
