from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_session
from ..repositories.feedback import upsert_source_feedback, upsert_user_feedback
from ..repositories.queries import get_query_with_score
from ..schemas.feedback import (
    HintFeedbackPayload,
    HintFeedbackResponse,
    SourceFeedbackPayload,
    SourceFeedbackResponse,
)


router = APIRouter(
    prefix="/api/v1/sessions/{session_id}/queries/{query_id}/feedback",
    tags=["feedback"],
)


@router.post("/hint", response_model=HintFeedbackResponse)
def save_hint_feedback(
    session_id: UUID,
    query_id: UUID,
    payload: HintFeedbackPayload,
    db: Session = Depends(get_session),
) -> HintFeedbackResponse:
    query = get_query_with_score(db, session_id=session_id, query_id=query_id)
    if query is None:
        raise HTTPException(status_code=404, detail="Query not found")

    feedback = upsert_user_feedback(
        db,
        query_pk=query.id,
        session_id=session_id,
        query_id=query_id,
        preferred=payload.preferred,
        found_helpful=payload.found_helpful,
        comment=payload.comment,
    )
    db.commit()

    return HintFeedbackResponse(
        query_id=feedback.query_id,
        preferred=feedback.preferred,
        found_helpful=feedback.found_helpful,
        comment=feedback.comment,
    )


@router.post("/source", response_model=SourceFeedbackResponse)
def save_source_feedback(
    session_id: UUID,
    query_id: UUID,
    payload: SourceFeedbackPayload,
    db: Session = Depends(get_session),
) -> SourceFeedbackResponse:
    query = get_query_with_score(db, session_id=session_id, query_id=query_id)
    if query is None:
        raise HTTPException(status_code=404, detail="Query not found")

    feedback = upsert_source_feedback(
        db,
        query_pk=query.id,
        session_id=session_id,
        query_id=query_id,
        url=payload.url.strip(),
        is_helpful=payload.is_helpful,
        comment=payload.comment,
    )
    db.commit()

    return SourceFeedbackResponse(
        query_id=feedback.query_id,
        url=feedback.url,
        is_helpful=feedback.is_helpful,
        comment=feedback.comment,
    )
