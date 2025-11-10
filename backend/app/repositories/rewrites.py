from __future__ import annotations

from typing import Mapping
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Query, Rewrite


def store_rewrite(
    db: Session,
    *,
    query: Query,
    payload: Mapping[str, object],
) -> None:
    # TODO: поддержать историю нескольких переписываний вместо полного удаления.
    for rewrite in list(query.rewrites):
        db.delete(rewrite)

    rewrite = Rewrite(
        query_pk=query.id,
        session_id=query.session_id,
        query_id=query.query_id,
        text=str(payload.get("text", "")),
        relevance=payload.get("relevance"),
        correctness=payload.get("correctness"),
        completeness=payload.get("completeness"),
        search_query=payload.get("search_query"),
        search_results=payload.get("search_results"),
        relevance_prob=payload.get("relevance_prob"),
        correctness_prob=payload.get("correctness_prob"),
        completeness_prob=payload.get("completeness_prob"),
        intent=payload.get("intent"),
        comments=payload.get("comments"),
        inventory_snapshot=payload.get("inventory_snapshot"),
    )
    db.add(rewrite)


def get_rewrite(
    db: Session,
    *,
    session_id: UUID,
    query_id: UUID,
) -> Rewrite | None:
    stmt = select(Rewrite).where(
        Rewrite.session_id == session_id,
        Rewrite.query_id == query_id,
    )
    return db.execute(stmt).scalar_one_or_none()
