from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, Field

from .common import LAST_MESSAGE, DEFAULT_HINT, HintScores


class JudgeRequest(BaseModel):
    session_id: UUID = Field(..., description="External session identifier.")
    history_dialog: str | None = Field(None, description="Conversation history.")
    last_message: str = Field(..., description="Последнее сообщение в диалоге.", example=LAST_MESSAGE)
    hint: str = Field(..., description="Raw hint produced by the assistant.", example=DEFAULT_HINT)


class JudgeResponse(BaseModel):
    query_id: UUID
    history_dialog: str
    last_message: str | None
    hint: str
    scores: HintScores
    comments: dict[str, str] | None = None
    hint_preview: str
    created_at: datetime
