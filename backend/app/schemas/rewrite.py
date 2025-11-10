from uuid import UUID

from typing import Dict, Optional

from pydantic import BaseModel, Field

from .common import HintScores, SearchDocument, InventoryItemSchema


class RewriteRequest(BaseModel):
    session_id: UUID = Field(..., description="External session identifier.")
    query_id: UUID = Field(..., description="External query identifier within the session.")


class RewriteResponse(BaseModel):
    hint: str
    scores: HintScores
    comments: Optional[Dict[str, str]] = None
    search_query: str | None = None
    search_results: list[SearchDocument] | None = None
    intent: str | None = None
    inventory_items: list[InventoryItemSchema] | None = None


__all__ = [
    "RewriteRequest",
    "RewriteResponse",
]
