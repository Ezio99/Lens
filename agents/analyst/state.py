from pydantic import BaseModel, ConfigDict


class AnalystState(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    query: str
    schema_context: str = ""
    generated_sql: str = ""
    sql_valid: bool = False
    sql_retries: int = 0
    query_result: list[dict] = []
    rag_context: str = ""
    narrative: str = ""
    confidence: float = 0.0
    error: str | None = None
