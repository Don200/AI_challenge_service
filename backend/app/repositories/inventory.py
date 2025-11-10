from __future__ import annotations

from typing import List

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from ..models import InventoryItem
import logging
logger = logging.getLogger(__name__)


def _build_search_conditions(search_text: str):
    terms = [term.strip() for term in search_text.split() if term.strip()]
    if not terms:
        return None
    conditions = []
    for term in terms:
        
        pattern = f"%{term.lower()}%"
        logger.info(f"find term in db: {pattern}")
        conditions.append(
            or_(
                InventoryItem.title.ilike(pattern),
                InventoryItem.sku.ilike(pattern),
            )
        )
    return and_(*conditions) if conditions else None


def search_inventory_items(
    db: Session,
    *,
    text: str,
    limit: int = 5,
) -> List[InventoryItem]:
    if not text:
        return []
    stmt = select(InventoryItem)
    
    conditions = _build_search_conditions(text)
    # if conditions is not None:
    #     stmt = stmt.where(conditions)
    stmt = stmt.order_by(InventoryItem.available_qty.desc().nullslast()).limit(limit)
    return list(db.execute(stmt).scalars())
