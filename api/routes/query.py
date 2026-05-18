"""POST /query — streams the analyst response as SSE events.

Event sequence:
    event: sql    {"sql": "SELECT ...", "rows": [...]}   (once, after DB execution)
    event: token  {"token": "..."}                       (one per narrator token)
    event: done   {"confidence": 0.9, "error": null}     (once, on completion)
"""

import json
import logging

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from agents.analyst.graph import analyst_graph
from agents.analyst.state import AnalystState
from api.schemas import QueryRequest
from tracing import get_callback_handler

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/query")
async def query(request: QueryRequest) -> StreamingResponse:
    async def generate():
        state = AnalystState(query=request.question)
        handler = get_callback_handler()

        config = {
            "callbacks": [handler] if handler else [],
            "metadata": {
                "langfuse_session_id": request.session_id,
                "langfuse_user_id": request.user_id,
                "langfuse_tags": ["analyst"],
            },
        }

        accumulated_sql = ""
        sql_event_sent = False
        narrator_buffer = ""
        confidence_reached = False

        try:
            async for event in analyst_graph.astream_events(state, config=config, version="v2"):
                kind = event["event"]
                name = event.get("name", "")

                # Capture SQL when generated
                if kind == "on_chain_end" and name == "sql_generator":
                    accumulated_sql = event["data"].get("output", {}).get("generated_sql", "")

                # Emit sql event once executor finishes
                if kind == "on_chain_end" and name == "sql_executor" and not sql_event_sent:
                    rows = event["data"].get("output", {}).get("query_result", [])
                    payload = json.dumps({"sql": accumulated_sql, "rows": rows}, default=str)
                    yield f"event: sql\ndata: {payload}\n\n"
                    sql_event_sent = True

                # Stream narrator tokens — stop before the CONFIDENCE line
                if (
                    kind == "on_chat_model_stream"
                    and event.get("metadata", {}).get("langgraph_node") == "narrator"
                    and not confidence_reached
                ):
                    chunk = event["data"]["chunk"]
                    token = chunk.content if isinstance(chunk.content, str) else ""
                    if not token:
                        continue
                    narrator_buffer += token
                    if "CONFIDENCE:" in narrator_buffer:
                        confidence_reached = True
                        continue
                    yield f"event: token\ndata: {json.dumps({'token': token})}\n\n"

                # Final event — confidence + error from completed state
                if kind == "on_chain_end" and name == "LangGraph":
                    output = event["data"].get("output", {})
                    payload = json.dumps({
                        "confidence": output.get("confidence", 0.0),
                        "error": output.get("error"),
                    })
                    yield f"event: done\ndata: {payload}\n\n"

        except Exception as exc:
            logger.error("query stream error: %s", exc)
            payload = json.dumps({"error": str(exc)})
            yield f"event: done\ndata: {payload}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
