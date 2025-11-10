from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.types import JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from .database import Base


class Session(Base):
    __tablename__ = "sessions"

    session_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    queries = relationship(
        "Query",
        back_populates="session",
        cascade="all, delete-orphan",
    )


class Query(Base):
    __tablename__ = "queries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.session_id", ondelete="CASCADE"), nullable=False)
    query_id = Column(UUID(as_uuid=True), nullable=False)
    history_dialog = Column(Text, nullable=False)
    last_message = Column(Text, nullable=True)
    hint = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session = relationship("Session", back_populates="queries")
    judge_score = relationship(
        "JudgeScore",
        back_populates="query",
        uselist=False,
        cascade="all, delete-orphan",
    )
    rewrites = relationship(
        "Rewrite",
        back_populates="query",
        cascade="all, delete-orphan",
    )
    user_feedback = relationship(
        "UserFeedback",
        back_populates="query",
        uselist=False,
        cascade="all, delete-orphan",
    )
    source_feedbacks = relationship(
        "SourceFeedback",
        back_populates="query",
        cascade="all, delete-orphan",
    )

    __table_args__ = (UniqueConstraint("session_id", "query_id", name="uq_queries_session_query"),)


class JudgeScore(Base):
    __tablename__ = "judge_scores"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_pk = Column(UUID(as_uuid=True), ForeignKey("queries.id", ondelete="CASCADE"), nullable=False, unique=True)
    session_id = Column(UUID(as_uuid=True), nullable=False)
    query_id = Column(UUID(as_uuid=True), nullable=False)
    relevance = Column(String(16), nullable=False)
    correctness = Column(String(16), nullable=False)
    completeness = Column(String(16), nullable=False)
    comments = Column(JSON, nullable=True)
    relevance_prob = Column(Float, nullable=True)
    correctness_prob = Column(Float, nullable=True)
    completeness_prob = Column(Float, nullable=True)

    query = relationship("Query", back_populates="judge_score")


class Rewrite(Base):
    __tablename__ = "rewrites"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_pk = Column(UUID(as_uuid=True), ForeignKey("queries.id", ondelete="CASCADE"), nullable=False)
    session_id = Column(UUID(as_uuid=True), nullable=False)
    query_id = Column(UUID(as_uuid=True), nullable=False)
    text = Column(Text, nullable=False)
    relevance = Column(String(16), nullable=False)
    correctness = Column(String(16), nullable=False)
    completeness = Column(String(16), nullable=False)
    search_query = Column(Text, nullable=True)
    search_results = Column(JSON, nullable=True)
    relevance_prob = Column(Float, nullable=True)
    correctness_prob = Column(Float, nullable=True)
    completeness_prob = Column(Float, nullable=True)
    intent = Column(Text, nullable=True)
    comments = Column(JSON, nullable=True)
    inventory_snapshot = Column(JSON, nullable=True)

    query = relationship("Query", back_populates="rewrites")


class UserFeedback(Base):
    __tablename__ = "user_feedbacks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_pk = Column(UUID(as_uuid=True), ForeignKey("queries.id", ondelete="CASCADE"), nullable=False, unique=True)
    session_id = Column(UUID(as_uuid=True), nullable=False)
    query_id = Column(UUID(as_uuid=True), nullable=False)
    preferred = Column(String(8), nullable=False)
    found_helpful = Column(Boolean, nullable=False)
    comment = Column(Text, nullable=True)

    query = relationship("Query", back_populates="user_feedback")


class SourceFeedback(Base):
    __tablename__ = "source_feedbacks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_pk = Column(UUID(as_uuid=True), ForeignKey("queries.id", ondelete="CASCADE"), nullable=False)
    session_id = Column(UUID(as_uuid=True), nullable=False)
    query_id = Column(UUID(as_uuid=True), nullable=False)
    url = Column(Text, nullable=False)
    is_helpful = Column(Boolean, nullable=False)
    comment = Column(Text, nullable=True)

    query = relationship("Query", back_populates="source_feedbacks")

    __table_args__ = (UniqueConstraint("query_pk", "url", name="uq_source_feedback_query_url"),)


class InventoryItem(Base):
    __tablename__ = "inventory_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sku = Column(String(64), nullable=True, index=True)
    title = Column(Text, nullable=False, index=True)
    form = Column(String(128), nullable=True)
    available_qty = Column(Integer, nullable=True)
    pharmacy_code = Column(String(64), nullable=True, index=True)
    price = Column(Float, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=True)
