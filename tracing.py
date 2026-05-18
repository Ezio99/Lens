"""Langfuse tracing setup.

Two integrations:
- LangChain/LangGraph: CallbackHandler passed via config at invocation time
- LlamaIndex: LlamaIndexInstrumentor auto-instruments all retrievals/embeddings at startup

Usage:
    # At app startup (once)
    from tracing import setup_tracing
    setup_tracing()

    # Per request
    from tracing import get_callback_handler
    result = await analyst_graph.ainvoke(
        state,
        config={
            "callbacks": [get_callback_handler()],
            "metadata": {
                "langfuse_session_id": "session-123",
                "langfuse_user_id": "user-456",
                "langfuse_tags": ["analyst"],
            },
        },
    )
"""

from __future__ import annotations

import logging

from config import settings

logger = logging.getLogger(__name__)


def setup_tracing() -> None:
    """
    Initialize Langfuse tracing. Call once at application startup.
    No-op if credentials are not configured.
    """
    if not settings.langfuse_enabled:
        logger.info("Langfuse credentials not set — tracing disabled")
        return

    import os
    os.environ.setdefault("LANGFUSE_PUBLIC_KEY", settings.LANGFUSE_PUBLIC_KEY)
    os.environ.setdefault("LANGFUSE_SECRET_KEY", settings.LANGFUSE_SECRET_KEY)
    os.environ.setdefault("LANGFUSE_HOST", settings.LANGFUSE_HOST)

    # Auto-instrument all LlamaIndex retrievals and embeddings
    from openinference.instrumentation.llama_index import LlamaIndexInstrumentor
    LlamaIndexInstrumentor().instrument()

    from langfuse import get_client
    try:
        get_client().auth_check()
        logger.info("Langfuse tracing enabled (host: %s)", settings.LANGFUSE_HOST)
    except Exception as exc:
        logger.warning("Langfuse auth failed — tracing disabled: %s", exc)


def get_callback_handler():
    """
    Return a LangChain CallbackHandler for the current request.
    Pass session_id, user_id, and tags via config metadata at invocation time:

        config={
            "callbacks": [get_callback_handler()],
            "metadata": {
                "langfuse_session_id": "...",
                "langfuse_user_id": "...",
                "langfuse_tags": ["analyst"],
            },
        }

    Returns None if Langfuse is not configured.
    """
    if not settings.langfuse_enabled:
        return None

    from langfuse.langchain import CallbackHandler
    return CallbackHandler()
