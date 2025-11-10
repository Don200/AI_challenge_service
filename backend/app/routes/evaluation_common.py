from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from ..repositories.queries import upsert_query
from ..repositories.sessions import ensure_session


def get_or_create_query(
    db: Session,
    *,
    session_id: UUID,
    query_id: UUID,
    history_dialog: str,
    last_message: str,
    hint: str,
):
    ensure_session(db, session_id)
    return upsert_query(
        db,
        session_id=session_id,
        query_id=query_id,
        history_dialog=history_dialog,
        last_message=last_message,
        hint=hint,
    )
