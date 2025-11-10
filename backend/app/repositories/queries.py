from __future__ import annotations

from uuid import UUID

from sqlalchemy import select, func, distinct
from sqlalchemy.orm import Session, selectinload

from ..models import Query, Rewrite


def upsert_query(
    db: Session,
    *,
    session_id: UUID,
    query_id: UUID,
    history_dialog: str,
    last_message: str,
    hint: str,
) -> Query:
    stmt = select(Query).where(Query.session_id == session_id, Query.query_id == query_id)
    query = db.execute(stmt).scalar_one_or_none()

    if query is None:
        query = Query(
            session_id=session_id,
            query_id=query_id,
            history_dialog=history_dialog,
            last_message=last_message,
            hint=hint,
        )
        db.add(query)
        db.flush()
    else:
        query.history_dialog = history_dialog
        query.last_message = last_message
        query.hint = hint

    return query


def get_query_with_score(db: Session, *, session_id: UUID, query_id: UUID) -> Query | None:
    stmt = (
        select(Query)
        .where(Query.session_id == session_id, Query.query_id == query_id)
        .options(
            selectinload(Query.judge_score),
            selectinload(Query.rewrites),
            selectinload(Query.user_feedback),
            selectinload(Query.source_feedbacks),
        )
    )
    return db.execute(stmt).scalar_one_or_none()


def list_queries_by_session(db: Session, *, session_id: UUID) -> list[Query]:
    stmt = (
        select(Query)
        .where(Query.session_id == session_id)
        .order_by(Query.created_at.desc())
        .options(
            selectinload(Query.rewrites),
            selectinload(Query.user_feedback),
            selectinload(Query.source_feedbacks),
        )
    )
    return list(db.execute(stmt).scalars().all())


def get_session_stats(db: Session, *, session_id: UUID) -> tuple[int, int]:
    total_stmt = select(func.count(Query.query_id)).where(Query.session_id == session_id)
    total = db.execute(total_stmt).scalar_one()

    improved_stmt = select(func.count(distinct(Rewrite.query_id))).where(Rewrite.session_id == session_id)
    improved = db.execute(improved_stmt).scalar_one()

    return total or 0, improved or 0
