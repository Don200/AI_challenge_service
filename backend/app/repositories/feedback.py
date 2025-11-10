from __future__ import annotations

from typing import Iterable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import SourceFeedback, UserFeedback


def upsert_user_feedback(
    db: Session,
    *,
    query_pk: UUID,
    session_id: UUID,
    query_id: UUID,
    preferred: str,
    found_helpful: bool,
    comment: str | None,
) -> UserFeedback:
    stmt = select(UserFeedback).where(UserFeedback.query_pk == query_pk)
    feedback = db.execute(stmt).scalar_one_or_none()

    if feedback is None:
        feedback = UserFeedback(
            query_pk=query_pk,
            session_id=session_id,
            query_id=query_id,
            preferred=preferred,
            found_helpful=found_helpful,
            comment=comment,
        )
        db.add(feedback)
        db.flush()
    else:
        feedback.preferred = preferred
        feedback.found_helpful = found_helpful
        feedback.comment = comment

    return feedback


def upsert_source_feedback(
    db: Session,
    *,
    query_pk: UUID,
    session_id: UUID,
    query_id: UUID,
    url: str,
    is_helpful: bool,
    comment: str | None,
) -> SourceFeedback:
    stmt = select(SourceFeedback).where(
        SourceFeedback.query_pk == query_pk,
        SourceFeedback.url == url,
    )
    feedback = db.execute(stmt).scalar_one_or_none()

    if feedback is None:
        feedback = SourceFeedback(
            query_pk=query_pk,
            session_id=session_id,
            query_id=query_id,
            url=url,
            is_helpful=is_helpful,
            comment=comment,
        )
        db.add(feedback)
        db.flush()
    else:
        feedback.is_helpful = is_helpful
        feedback.comment = comment

    return feedback


def list_source_feedbacks(db: Session, *, query_pk: UUID) -> Iterable[SourceFeedback]:
    stmt = select(SourceFeedback).where(SourceFeedback.query_pk == query_pk)
    return db.execute(stmt).scalars().all()
