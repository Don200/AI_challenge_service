from __future__ import annotations

from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class HintFeedbackPayload(BaseModel):
    preferred: Literal["new", "old", "equal"] = Field(..., description="Какая подсказка понравилась пользователю.")
    found_helpful: bool = Field(..., description="Помогла ли подсказка пользователю.")
    comment: Optional[str] = Field(None, description="Произвольный комментарий пользователя.")


class HintFeedbackResponse(HintFeedbackPayload):
    query_id: UUID


class SourceFeedbackPayload(BaseModel):
    url: str = Field(..., description="URL источника, который пользователь оценивает.")
    is_helpful: bool = Field(..., description="Полезен ли источник.")
    comment: Optional[str] = Field(None, description="Комментарий пользователя.")


class SourceFeedbackResponse(SourceFeedbackPayload):
    query_id: UUID
