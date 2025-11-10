from __future__ import annotations

from typing import Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel
from datetime import datetime

from .common import HintScores, SearchDocument, InventoryItemSchema
from .feedback import HintFeedbackResponse, SourceFeedbackResponse


class QuerySummary(BaseModel):
    query_id: UUID
    hint_preview: str
    has_rewrite: bool
    last_message: str | None = None
    created_at: datetime


class JudgeDetails(BaseModel):
    history_dialog: str
    last_message: Optional[str] = None
    hint: str
    hint_preview: str
    scores: HintScores
    comments: Optional[Dict[str, str]] = None
    user_feedback: Optional[HintFeedbackResponse] = None
    created_at: datetime


class RewriteDetails(BaseModel):
    hint: str
    scores: HintScores
    search_query: Optional[str] = None
    search_results: Optional[List[SearchDocument]] = None
    source_feedbacks: Optional[List[SourceFeedbackResponse]] = None
    intent: Optional[str] = None
    comments: Optional[Dict[str, str]] = None
    inventory_items: Optional[List[InventoryItemSchema]] = None


class SessionStats(BaseModel):
    total_queries: int
    improved_queries: int
