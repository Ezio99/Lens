from datetime import datetime

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    session_id: str | None = None
    user_id: str | None = None


class InsightResponse(BaseModel):
    id: int
    title: str
    narrative: str
    confidence: float
    verdict: str = "confirmed"
    created_at: datetime
