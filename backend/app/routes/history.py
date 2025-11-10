from __future__ import annotations

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_session
from ..repositories.queries import get_query_with_score, list_queries_by_session, get_session_stats
from ..repositories.rewrites import get_rewrite
from ..schemas.common import HintScores, SearchDocument, InventoryItemSchema
from ..schemas.feedback import HintFeedbackResponse, SourceFeedbackResponse
from ..schemas.history import JudgeDetails, QuerySummary, RewriteDetails, SessionStats


router = APIRouter(prefix="/api/v1/sessions", tags=["history"])


def _truncate(text: str, limit: int = 120) -> str:
    value = (text or "").strip()
    if len(value) <= limit:
        return value
    return value[: limit - 3].rstrip() + "..."


@router.get("/{session_id}/queries", response_model=List[QuerySummary])
def list_session_queries(session_id: UUID, db: Session = Depends(get_session)) -> List[QuerySummary]:
    queries = list_queries_by_session(db, session_id=session_id)
    return [
        QuerySummary(
            query_id=query.query_id,
            hint_preview=_truncate(query.hint),
            has_rewrite=bool(query.rewrites),
            last_message=_truncate(query.last_message or "", 80),
            created_at=query.created_at,
        )
        for query in queries
    ]


@router.get("/{session_id}/queries/{query_id}/judge", response_model=JudgeDetails)
def get_judge_details(
    session_id: UUID,
    query_id: UUID,
    db: Session = Depends(get_session),
) -> JudgeDetails:
    query = get_query_with_score(db, session_id=session_id, query_id=query_id)
    if query is None or query.judge_score is None:
        raise HTTPException(status_code=404, detail="Judge score not found")

    score = query.judge_score
    scores = HintScores(
        relevance=score.relevance,
        correctness=score.correctness,
        completeness=score.completeness,
        relevance_prob=score.relevance_prob,
        correctness_prob=score.correctness_prob,
        completeness_prob=score.completeness_prob,
    )
    feedback = None
    if query.user_feedback:
        feedback = HintFeedbackResponse(
            query_id=query.user_feedback.query_id,
            preferred=query.user_feedback.preferred,
            found_helpful=query.user_feedback.found_helpful,
            comment=query.user_feedback.comment,
        )
    return JudgeDetails(
        history_dialog=query.history_dialog,
        last_message=query.last_message,
        hint=query.hint,
        hint_preview=_truncate(query.hint),
        scores=scores,
        comments=score.comments,
        user_feedback=feedback,
        created_at=query.created_at,
    )


@router.get("/{session_id}/queries/{query_id}/rewrite", response_model=RewriteDetails)
def get_rewrite_details(
    session_id: UUID,
    query_id: UUID,
    db: Session = Depends(get_session),
) -> RewriteDetails:
    rewrite = get_rewrite(db, session_id=session_id, query_id=query_id)
    if rewrite is None:
        raise HTTPException(status_code=404, detail="Rewrite not found")

    scores = HintScores(
        relevance=rewrite.relevance,
        correctness=rewrite.correctness,
        completeness=rewrite.completeness,
        relevance_prob=rewrite.relevance_prob,
        correctness_prob=rewrite.correctness_prob,
        completeness_prob=rewrite.completeness_prob,
    )

    search_results = None
    if rewrite.search_results:
        try:
            search_results = [SearchDocument.model_validate(item) for item in rewrite.search_results]
        except Exception:
            # TODO: нормализовать поисковые результаты, если формат устареет.
            search_results = None
    source_feedbacks = None
    parent_query = rewrite.query
    if parent_query and parent_query.source_feedbacks:
        source_feedbacks = [
            SourceFeedbackResponse(
                query_id=feedback.query_id,
                url=feedback.url,
                is_helpful=feedback.is_helpful,
                comment=feedback.comment,
            )
            for feedback in parent_query.source_feedbacks
        ]

    inventory_items = None
    if rewrite.inventory_snapshot:
        try:
            inventory_items = [
                InventoryItemSchema.model_validate(item) for item in rewrite.inventory_snapshot
            ]
        except Exception:
            inventory_items = None

    return RewriteDetails(
        hint=rewrite.text,
        scores=scores,
        search_query=rewrite.search_query,
        search_results=search_results,
        source_feedbacks=source_feedbacks,
        intent=rewrite.intent,
        comments=rewrite.comments,
        inventory_items=inventory_items,
    )


@router.get("/{session_id}/stats", response_model=SessionStats)
def get_session_statistics(session_id: UUID, db: Session = Depends(get_session)) -> SessionStats:
    total, improved = get_session_stats(db, session_id=session_id)
    return SessionStats(total_queries=total, improved_queries=improved)
