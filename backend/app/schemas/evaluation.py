from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class EvaluationRequest(BaseModel):
    history_dialog: str = Field(..., description="History of the conversation as a plain text transcript.")
    hint: str = Field(..., description="Hint produced by the AI assistant.")


class HintScores(BaseModel):
    relevance: Literal["relevant", "irrelevant"]
    correctness: Literal["correct", "incorrect"]
    completeness: Literal["complete", "incomplete", "excessive"]

class HintProbs(BaseModel):
    relevance: float
    correctness: float
    completeness: float
    conciseness: float

class HintCandidate(BaseModel):
    source: Literal["Оригинальная", "Сгенерированная"]
    text: str
    scores: HintScores
    comments: Dict[str, str] | None = None


class SearchDocument(BaseModel):
    url: str
    title: str
    snippet: str


class SearchPayload(BaseModel):
    query: str
    results: List[SearchDocument]


class EvaluationResponse(BaseModel):
    final_hint: HintCandidate
    candidates: List[HintCandidate]
    intent: Dict[str, float | str]
    search: Optional[SearchPayload] = None
