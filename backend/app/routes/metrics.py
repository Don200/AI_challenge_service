from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_session
from ..repositories.metrics import calculate_metrics
from ..schemas.metrics import MetricsSummary


router = APIRouter(prefix="/api/v1/metrics", tags=["metrics"])


@router.get("/summary", response_model=MetricsSummary)
def get_metrics_summary(db: Session = Depends(get_session)) -> MetricsSummary:
    return calculate_metrics(db)
