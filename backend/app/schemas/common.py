from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

LAST_MESSAGE = """user: Посоветуйте аналог мезим
operator: Уточните, есть ли аллергии?
user: Аллергий нет, нужен препарат для пищеварения."""

DEFAULT_HINT = (
    "Предложите пользователю мезим форте или креон, уточните противопоказания и напомните о консультации с врачом."
)


class EvaluationRequest(BaseModel):
    history_dialog: str = Field(
        ...,
        description="History of the conversation as a plain text transcript.",
        example=LAST_MESSAGE,
    )
    hint: str = Field(
        ...,
        description="Hint produced by the AI assistant.",
        example=DEFAULT_HINT,
    )


class HintScores(BaseModel):
    relevance: Literal["relevant", "irrelevant"]
    correctness: Literal["correct", "incorrect"]
    completeness: Literal["complete", "incomplete", "excessive"]
    relevance_prob: float | None = None
    correctness_prob: float | None = None
    completeness_prob: float | None = None


class HintCandidate(BaseModel):
    source: Literal["Оригинальная", "Сгенерированная"]
    text: str
    scores: HintScores
    comments: Dict[str, str] | None = None


class SearchDocument(BaseModel):
    url: str
    title: str
    snippet: str
    content: str | None = None


class InventoryItemSchema(BaseModel):
    sku: str | None = None
    title: str
    form: str | None = None
    available_qty: int | None = None
    pharmacy_code: str | None = None
    price: float | None = None
    updated_at: datetime | None = None

    class Config:
        from_attributes = True


class SearchPayload(BaseModel):
    query: str
    results: List[SearchDocument]


class EvaluationResponse(BaseModel):
    final_hint: HintCandidate
    candidates: List[HintCandidate]
    intent: Dict[str, float | str]
    search: Optional[SearchPayload] = None
