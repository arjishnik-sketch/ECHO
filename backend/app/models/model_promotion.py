"""SQLAlchemy models for transactional model promotion and durable artifact replay protection."""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, UniqueConstraint, Index
from backend.app.db.base import Base


class ModelPromotion(Base):
    """Durable record of model promotion decisions backed by transactional persistence."""
    __tablename__ = "model_promotions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    promotion_id = Column(String(64), unique=True, nullable=False, index=True)
    candidate_model_id = Column(String(128), nullable=False)
    candidate_model_version = Column(String(64), nullable=False)
    baseline_model_id = Column(String(128), nullable=False)
    baseline_model_version = Column(String(64), nullable=False)
    candidate_artifact_id = Column(String(128), nullable=False, index=True)
    baseline_artifact_id = Column(String(128), nullable=False, index=True)
    dataset_id = Column(String(128), nullable=False)
    dataset_version = Column(String(64), nullable=False)
    dataset_content_hash = Column(String(128), nullable=False)
    brier_score_candidate = Column(Float, nullable=False)
    brier_score_baseline = Column(Float, nullable=False)
    relative_brier_improvement = Column(Float, nullable=False)
    directional_accuracy_candidate = Column(Float, nullable=False)
    directional_accuracy_baseline = Column(Float, nullable=False)
    sample_size = Column(Integer, nullable=False)
    promoted_by_principal = Column(String(128), nullable=False)
    promoted_at_utc = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    status = Column(String(32), nullable=False)  # "PROMOTED", "REJECTED"
    verdict = Column(Text, nullable=False)


class ConsumedArtifact(Base):
    """Durable single-use artifact registry enforcing uniqueness to defeat replay attacks across restarts and multi-workers."""
    __tablename__ = "consumed_artifacts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    artifact_id = Column(String(128), unique=True, nullable=False, index=True)
    model_id = Column(String(128), nullable=False)
    model_version = Column(String(64), nullable=False)
    dataset_id = Column(String(128), nullable=False)
    dataset_version = Column(String(64), nullable=False)
    consumed_by_promotion_id = Column(String(64), nullable=False)
    consumed_by_principal = Column(String(128), nullable=False)
    consumed_at_utc = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        UniqueConstraint("artifact_id", name="uq_consumed_artifacts_artifact_id"),
    )


class PromotionAuditEvent(Base):
    """Immutable audit trail of all promotion transactions and security gating decisions."""
    __tablename__ = "promotion_audit_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(64), unique=True, nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    action = Column(String(64), nullable=False)
    actor_principal_id = Column(String(128), nullable=False)
    candidate_model = Column(String(128), nullable=False)
    baseline_model = Column(String(128), nullable=False)
    candidate_artifact_id = Column(String(128), nullable=False)
    result = Column(String(32), nullable=False)  # "SUCCESS", "REJECTED", "ERROR"
    details_json = Column(Text, nullable=False)
