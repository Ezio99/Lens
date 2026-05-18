from datetime import datetime

from pydantic import BaseModel


class QueryRequest(BaseModel):
    question: str
    session_id: str | None = None
    user_id: str | None = None


class InsightResponse(BaseModel):
    id: int
    title: str
    narrative: str
    sql: str
    confidence: float
    created_at: datetime
