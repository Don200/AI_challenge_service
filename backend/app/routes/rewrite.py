import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from starlette.responses import StreamingResponse

from ..database import get_session
from ..deps import get_rewrite_pipeline
from ..repositories.queries import get_query_with_score
from ..repositories.rewrites import store_rewrite
from ..schemas.common import HintScores
from ..schemas.rewrite import RewriteRequest, RewriteResponse


router = APIRouter(prefix="/api/v1/suggestions", tags=["evaluation"])
logger = logging.getLogger(__name__)


def _load_query_and_scores(db: Session, payload: RewriteRequest):
    query = get_query_with_score(db, session_id=payload.session_id, query_id=payload.query_id)
    if query is None or query.judge_score is None:
        raise HTTPException(status_code=404, detail="Query verdict not found")

    original_scores = HintScores(
        relevance=query.judge_score.relevance,
        correctness=query.judge_score.correctness,
        completeness=query.judge_score.completeness,
        relevance_prob=query.judge_score.relevance_prob,
        correctness_prob=query.judge_score.correctness_prob,
        completeness_prob=query.judge_score.completeness_prob,
    )
    return query, original_scores


def _serialize_search_results(raw_results):
    if not raw_results:
        return None
    serialized = []
    for doc in raw_results:
        if hasattr(doc, "model_dump"):
            serialized.append(doc.model_dump())
        elif hasattr(doc, "dict"):
            serialized.append(doc.dict())
        else:
            serialized.append(doc)
    return serialized


def _serialize_inventory_items(items):
    if not items:
        return None
    serialized = []
    for item in items:
        if hasattr(item, "model_dump"):
            serialized.append(item.model_dump(mode="json"))
        elif hasattr(item, "dict"):
            serialized.append(item.dict())
        else:
            serialized.append(item)
    return serialized


def _persist_rewrite(db: Session, query, result):
    serialized_results = _serialize_search_results(result.search_results)
    inventory_snapshot = _serialize_inventory_items(result.inventory_items)
    store_rewrite(
        db,
        query=query,
        payload={
            "text": result.hint,
            "relevance": result.scores.relevance,
            "correctness": result.scores.correctness,
            "completeness": result.scores.completeness,
            "search_query": result.search_query,
            "search_results": serialized_results,
            "relevance_prob": result.scores.relevance_prob,
            "correctness_prob": result.scores.correctness_prob,
            "completeness_prob": result.scores.completeness_prob,
            "intent": result.intent,
            "comments": result.comments,
            "inventory_snapshot": inventory_snapshot,
        },
    )
    db.commit()


def _sse_chunk(event_name: str, payload: dict) -> bytes:
    data = json.dumps(payload, ensure_ascii=False)
    return f"event: {event_name}\ndata: {data}\n\n".encode("utf-8")


@router.post("/rewrite", response_model=RewriteResponse)
def rewrite_suggestion(
    payload: RewriteRequest,
    db: Session = Depends(get_session),
    pipeline=Depends(get_rewrite_pipeline),
) -> RewriteResponse:
    """Run rewrite pipeline using stored judge verdict and persist generated hints."""

    query, original_scores = _load_query_and_scores(db, payload)

    result = pipeline.run(
        history_dialog=query.history_dialog,
        hint=query.hint,
        last_message=query.last_message,
        scores=original_scores,
        comments=query.judge_score.comments or None,
    )

    _persist_rewrite(db, query, result)

    return RewriteResponse(
        hint=result.hint,
        scores=result.scores,
        comments=result.comments,
        search_query=result.search_query,
        search_results=result.search_results,
        intent=result.intent,
        inventory_items=result.inventory_items,
    )


@router.post("/rewrite/stream")
def rewrite_suggestion_stream(
    payload: RewriteRequest,
    db: Session = Depends(get_session),
    pipeline=Depends(get_rewrite_pipeline),
) -> StreamingResponse:
    """Stream rewrite tokens and evaluations via SSE."""

    query, original_scores = _load_query_and_scores(db, payload)

    def event_generator():
        stored = False
        try:
            for event in pipeline.stream_run(
                history_dialog=query.history_dialog,
                hint=query.hint,
                last_message=query.last_message,
                scores=original_scores,
                comments=query.judge_score.comments or None,
            ):
                if event.result and not stored:
                    _persist_rewrite(db, query, event.result)
                    stored = True
                yield _sse_chunk(event.event, event.payload)
        except Exception as exc:
            logger.exception("Streaming rewrite failed: %s", exc)
            yield _sse_chunk("error", {"message": "rewrite_failed"})
        finally:
            if not stored:
                db.rollback()

    headers = {
        "Cache-Control": "no-cache",
        "Content-Type": "text/event-stream",
        "Connection": "keep-alive",
    }
    return StreamingResponse(event_generator(), media_type="text/event-stream", headers=headers)
