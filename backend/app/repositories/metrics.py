from __future__ import annotations

from statistics import mean
from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..models import Query
from ..schemas.metrics import FeedbackMetricsSummary, MetricsSummary

FALLBACK_SCORE = 0.6


def _avg(values: List[float]) -> float:
    return mean(values) if values else 0.0


def calculate_metrics(db: Session) -> MetricsSummary:
    stmt = (
        select(Query)
        .options(
            selectinload(Query.judge_score),
            selectinload(Query.rewrites),
            selectinload(Query.user_feedback),
        )
    )
    queries = db.execute(stmt).scalars().unique().all()

    total_queries = 0
    improved_queries = 0

    old_relevance: List[float] = []
    old_correctness: List[float] = []
    old_completeness: List[float] = []

    new_relevance: List[float] = []
    new_correctness: List[float] = []
    new_completeness: List[float] = []

    feedback_entries = []

    for query in queries:
        score = query.judge_score
        if score is None:
            continue

        total_queries += 1

        old_relevance.append(score.relevance_prob or FALLBACK_SCORE)
        old_correctness.append(score.correctness_prob or FALLBACK_SCORE)
        old_completeness.append(score.completeness_prob or FALLBACK_SCORE)

        rewrite = query.rewrites[0] if query.rewrites else None
        if rewrite is not None:
            improved_queries += 1
            new_relevance.append(rewrite.relevance_prob or FALLBACK_SCORE)
            new_correctness.append(rewrite.correctness_prob or FALLBACK_SCORE)
            new_completeness.append(rewrite.completeness_prob or FALLBACK_SCORE)

        if query.user_feedback is not None:
            feedback_entries.append(
                {
                    "preferred": query.user_feedback.preferred,
                    "found_helpful": query.user_feedback.found_helpful,
                }
            )

    improvement_rate = (improved_queries / total_queries) * 100 if total_queries else 0.0

    feedback_metrics = None
    if feedback_entries:
        total_feedback = len(feedback_entries)
        preferred_new = sum(1 for f in feedback_entries if f["preferred"] == "new")
        preferred_old = sum(1 for f in feedback_entries if f["preferred"] == "old")
        preferred_equal = sum(1 for f in feedback_entries if f["preferred"] == "equal")
        found_helpful = sum(1 for f in feedback_entries if f["found_helpful"])
        helpful_rate = (found_helpful / total_feedback) * 100 if total_feedback else 0.0
        feedback_metrics = FeedbackMetricsSummary(
            total_feedback=total_feedback,
            preferred_new=preferred_new,
            preferred_old=preferred_old,
            preferred_equal=preferred_equal,
            found_helpful=found_helpful,
            helpful_rate=helpful_rate,
        )

    return MetricsSummary(
        total_queries=total_queries,
        improved_queries=improved_queries,
        improvement_rate=improvement_rate,
        avg_old_relevance=_avg(old_relevance),
        avg_old_correctness=_avg(old_correctness),
        avg_old_completeness=_avg(old_completeness),
        avg_new_relevance=_avg(new_relevance),
        avg_new_correctness=_avg(new_correctness),
        avg_new_completeness=_avg(new_completeness),
        delta_relevance=_avg(new_relevance) - _avg(old_relevance),
        delta_correctness=_avg(new_correctness) - _avg(old_correctness),
        delta_completeness=_avg(new_completeness) - _avg(old_completeness),
        feedback_metrics=feedback_metrics,
    )
