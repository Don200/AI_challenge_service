from __future__ import annotations

from pydantic import BaseModel


class FeedbackMetricsSummary(BaseModel):
    total_feedback: int
    preferred_new: int
    preferred_old: int
    preferred_equal: int
    found_helpful: int
    helpful_rate: float


class MetricsSummary(BaseModel):
    total_queries: int
    improved_queries: int
    improvement_rate: float
    avg_old_relevance: float
    avg_old_correctness: float
    avg_old_completeness: float
    avg_new_relevance: float
    avg_new_correctness: float
    avg_new_completeness: float
    delta_relevance: float
    delta_correctness: float
    delta_completeness: float
    feedback_metrics: FeedbackMetricsSummary | None = None
