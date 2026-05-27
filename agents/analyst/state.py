from typing import Annotated

from pydantic import BaseModel, ConfigDict


def _append(existing: list, new: list) -> list:
    return existing + new


class AnalystState(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    query: str
    is_data_question: bool = True
    schema_context: str = ""
    generated_sql: str = ""
    sql_valid: bool = False
    sql_retries: int = 0
    last_sql_error: str | None = None
    query_result: list[dict] = []
    rag_context: str = ""
    narrative: str = ""
    confidence: float | None = None
    error: str | None = None
    # Append-only — new [{"query": ..., "answer": ...}] items are appended each turn
    conversation_history: Annotated[list[dict], _append] = []
