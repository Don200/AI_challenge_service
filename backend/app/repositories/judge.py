from __future__ import annotations

from typing import Mapping
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import JudgeScore, Query


def store_judge_score(
    db: Session,
    *,
    query: Query,
    session_id: UUID,
    query_id: UUID,
    relevance: str,
    correctness: str,
    completeness: str,
    comments: Mapping[str, str] | None,
    relevance_prob: float | None,
    correctness_prob: float | None,
    completeness_prob: float | None,
) -> JudgeScore:
    score = query.judge_score
    if score is None:
        score = JudgeScore(
            query_pk=query.id,
            session_id=session_id,
            query_id=query_id,
        )
        query.judge_score = score
    score.relevance = relevance
    score.correctness = correctness
    score.completeness = completeness
    score.comments = dict(comments) if comments else None
    score.relevance_prob = relevance_prob
    score.correctness_prob = correctness_prob
    score.completeness_prob = completeness_prob
    db.add(score)
    return score


def get_judge_score(
    db: Session,
    *,
    session_id: UUID,
    query_id: UUID,
) -> JudgeScore | None:
    stmt = select(JudgeScore).where(
        JudgeScore.session_id == session_id,
        JudgeScore.query_id == query_id,
    )
    return db.execute(stmt).scalar_one_or_none()
