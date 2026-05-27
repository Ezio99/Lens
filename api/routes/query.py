"""POST /query — streams the analyst response as SSE events.

Event sequence:
    event: token  {"token": "..."}                       (one per narrator token)
    event: done   {"confidence": 0.9, "error": null}     (once, on completion)

SQL is intentionally not forwarded to the client — it exposes schema structure.
It is available in Langfuse traces for debugging.
"""

import json
import logging

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from agents.analyst.graph import analyst_graph
from api.limiter import limiter
from api.schemas import QueryRequest
from tracing import get_callback_handler

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/query")
@limiter.limit("10/minute")
async def query(request: Request, body: QueryRequest) -> StreamingResponse:
    async def generate():
        # Pass only ephemeral fields — conversation_history comes from checkpoint
        input_state = {
            "query": body.question,
            "is_data_question": True,
            "schema_context": "",
            "generated_sql": "",
            "sql_valid": False,
            "sql_retries": 0,
            "query_result": [],
            "rag_context": "",
            "narrative": "",
            "confidence": 0.0,
            "error": None,
            "last_sql_error": None,
        }
        handler = get_callback_handler()

        config = {
            "configurable": {"thread_id": body.session_id or "anonymous"},
            "callbacks": [handler] if handler else [],
            "metadata": {
                "langfuse_session_id": body.session_id,
                "langfuse_user_id": body.user_id,
                "langfuse_tags": ["analyst"],
            },
        }

        sql_event_sent = False
        narrator_buffer = ""
        narrator_sent = 0  # chars of narrator_buffer already yielded
        confidence_reached = False
        _STOP_MARKER = "\nCONFIDENCE:"

        try:
            async for event in analyst_graph.astream_events(input_state, config=config, version="v2"):
                kind = event["event"]
                name = event.get("name", "")

                # Mark sql as sent once executor finishes (sql not forwarded to client)
                if kind == "on_chain_end" and name == "sql_executor" and not sql_event_sent:
                    sql_event_sent = True

                node = event.get("metadata", {}).get("langgraph_node")

                # Stream narrator tokens — stop before the CONFIDENCE line.
                # Uses a look-ahead buffer so partial markers (e.g. "CONFIDENCE"
                # without the colon) are held back and never sent to the client.
                if kind == "on_chat_model_stream" and node == "narrator" and not confidence_reached:
                    chunk = event["data"]["chunk"]
                    token = chunk.content if isinstance(chunk.content, str) else ""
                    if not token:
                        continue
                    narrator_buffer += token

                    if _STOP_MARKER in narrator_buffer:
                        confidence_reached = True
                        stop_idx = narrator_buffer.index(_STOP_MARKER)
                        unsent = narrator_buffer[narrator_sent:stop_idx]
                        if unsent:
                            yield f"event: token\ndata: {json.dumps({'token': unsent})}\n\n"
                        narrator_sent = stop_idx
                        continue

                    # Hold back any suffix that could be a partial match of _STOP_MARKER
                    safe_end = len(narrator_buffer)
                    for i in range(1, len(_STOP_MARKER)):
                        if narrator_buffer.endswith(_STOP_MARKER[:i]):
                            safe_end = len(narrator_buffer) - i
                            break

                    to_send = narrator_buffer[narrator_sent:safe_end]
                    if to_send:
                        yield f"event: token\ndata: {json.dumps({'token': to_send})}\n\n"
                        narrator_sent = safe_end

                # Stream direct_answer tokens (no CONFIDENCE line to filter)
                if kind == "on_chat_model_stream" and node == "direct_answer":
                    chunk = event["data"]["chunk"]
                    token = chunk.content if isinstance(chunk.content, str) else ""
                    if token:
                        yield f"event: token\ndata: {json.dumps({'token': token})}\n\n"

                # Final event — confidence + error from completed state
                if kind == "on_chain_end" and name == "LangGraph":
                    output = event["data"].get("output", {})
                    payload = json.dumps({
                        "confidence": output.get("confidence"),
                        "error": output.get("error"),
                    })
                    yield f"event: done\ndata: {payload}\n\n"

        except Exception as exc:
            logger.error("query stream error: %s", exc, exc_info=True)
            payload = json.dumps({"error": "An error occurred. Please try again."})
            yield f"event: done\ndata: {payload}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
