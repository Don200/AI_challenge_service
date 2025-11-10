from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from ..models import Session as SessionModel


def ensure_session(db: Session, session_id: UUID) -> SessionModel:
    session = db.get(SessionModel, session_id)
    if session is None:
        session = SessionModel(session_id=session_id)
        db.add(session)
    return session
