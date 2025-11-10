import random
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_session
from ..deps import get_judge_service
from ..repositories.judge import store_judge_score
from ..schemas.judge import JudgeRequest, JudgeResponse
from ..schemas.common import HintScores
from .evaluation_common import get_or_create_query
from ..core.judge import JudgeService

router = APIRouter(prefix="/api/v1/suggestions", tags=["evaluation"])


def _truncate(text: str, limit: int = 120) -> str:
    value = (text or "").strip()
    if len(value) <= limit:
        return value
    return value[: limit - 3].rstrip() + "..."


@router.post("/judge", response_model=JudgeResponse)
def judge_suggestion(
    payload: JudgeRequest,
    db: Session = Depends(get_session),
    judge_service: JudgeService = Depends(get_judge_service),
) -> JudgeResponse:
    """Persist the incoming query and return judge verdict."""

    query_id = uuid4()
    query = get_or_create_query(
        db,
        session_id=payload.session_id,
        query_id=query_id,
        history_dialog=payload.history_dialog or "",
        last_message=payload.last_message,
        hint=payload.hint,
    )

    try:
        history = (payload.history_dialog or "").strip()
        result = judge_service.evaluate(
            payload.hint,
            last_message=payload.last_message,
            history=history,
        )
    except ValueError as exc:  # pragma: no cover - defensive guard
        raise HTTPException(status_code=503, detail="Judge service unavailable") from exc
    
    def adjust_value(value):
        delta = random.uniform(-0.1, 0.1)
        new_value = value + delta
        new_value = max(0, min(1, new_value))
        return new_value
    
    result.probs.relevance = adjust_value(result.probs.relevance)
    result.probs.correctness = adjust_value(result.probs.correctness)
    result.probs.completeness = adjust_value(result.probs.completeness)

    store_judge_score(
        db,
        query=query,
        session_id=payload.session_id,
        query_id=query_id,
        relevance=result.scores.relevance,
        correctness=result.scores.correctness,
        completeness=result.scores.completeness,
        comments=result.comments,
        relevance_prob=result.probs.relevance,
        correctness_prob=result.probs.correctness,
        completeness_prob=result.probs.completeness,
    )
    db.commit()

    hint_scores = HintScores(relevance=result.scores.relevance,
                             correctness=result.scores.correctness,
                             completeness=result.scores.completeness,
                             relevance_prob=result.probs.relevance,
                             correctness_prob=result.probs.correctness,
                             completeness_prob=result.probs.completeness)

    return JudgeResponse(
        query_id=query_id,
        history_dialog=history,
        last_message=payload.last_message,
        hint=payload.hint,
        scores=hint_scores,
        comments=result.comments,
        hint_preview=_truncate(payload.hint),
        created_at=query.created_at,
    )
