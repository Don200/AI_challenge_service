from __future__ import annotations

from typing import Callable, Iterable, List

from sqlalchemy.orm import Session

from ..repositories.inventory import search_inventory_items
from ..schemas.common import InventoryItemSchema

SessionFactory = Callable[[], Session]


class InventoryService:
    def __init__(self, session_factory: SessionFactory):
        self._session_factory = session_factory

    def lookup(self, text: str | None, *, limit: int = 5) -> List[InventoryItemSchema]:
        if not text:
            return []
        session = self._session_factory()
        try:
            items = search_inventory_items(session, text=text, limit=limit)
            return [InventoryItemSchema.model_validate(item) for item in items]
        finally:
            session.close()

    @staticmethod
    def to_prompt_table(items: Iterable[InventoryItemSchema]) -> str:
        rows = []
        for item in items:
            if not item.title:
                continue
            rows.append(
                f"- {item.title}"
                f"{f' ({item.form})' if item.form else ''}"
                f"{f', SKU {item.sku}' if item.sku else ''}"
                f"{f', аптека {item.pharmacy_code}' if item.pharmacy_code else ''}"
                f"{f', внутренние данные {item.available_qty}' if item.available_qty is not None else ''}"
                f"{f', цена {item.price:.2f} ₽' if item.price is not None else ''}"
            )
        return "\n".join(rows)
