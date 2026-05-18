from pydantic import BaseModel, ConfigDict


class ExplorerState(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    # Context retrieved from RAG
    schema_context: str = ""
    kpi_definitions: str = ""
    insight_history: list[str] = []

    # Hypothesis pipeline
    hypotheses: list[str] = []
    ranked_hypotheses: list[dict] = []   # [{"hypothesis": str, "score": float}]
    selected: list[str] = []             # top-K hypothesis strings

    # Answers from POST /query
    answers: list[dict] = []             # [{"hypothesis": str, "narrative": str, "confidence": float}]

    # Evaluation results
    evaluated: list[dict] = []           # answers + scores + accepted flag
    accepted_insights: list[dict] = []   # subset of evaluated where accepted=True
