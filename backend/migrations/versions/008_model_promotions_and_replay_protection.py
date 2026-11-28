"""Create model promotions, consumed artifacts, and promotion audit events tables

Revision ID: 008_model_promotions_and_replay_protection
Revises: 007_prediction_validation_ledger
Create Date: 2026-11-29 01:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '008_model_promotions_and_replay_protection'
down_revision: Union[str, None] = '007_prediction_validation_ledger'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. model_promotions
    op.create_table(
        'model_promotions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('promotion_id', sa.String(length=64), nullable=False),
        sa.Column('candidate_model_id', sa.String(length=128), nullable=False),
        sa.Column('candidate_model_version', sa.String(length=64), nullable=False),
        sa.Column('baseline_model_id', sa.String(length=128), nullable=False),
        sa.Column('baseline_model_version', sa.String(length=64), nullable=False),
        sa.Column('candidate_artifact_id', sa.String(length=128), nullable=False),
        sa.Column('baseline_artifact_id', sa.String(length=128), nullable=False),
        sa.Column('dataset_id', sa.String(length=128), nullable=False),
        sa.Column('dataset_version', sa.String(length=64), nullable=False),
        sa.Column('dataset_content_hash', sa.String(length=128), nullable=False),
        sa.Column('brier_score_candidate', sa.Float(), nullable=False),
        sa.Column('brier_score_baseline', sa.Float(), nullable=False),
        sa.Column('relative_brier_improvement', sa.Float(), nullable=False),
        sa.Column('directional_accuracy_candidate', sa.Float(), nullable=False),
        sa.Column('directional_accuracy_baseline', sa.Float(), nullable=False),
        sa.Column('sample_size', sa.Integer(), nullable=False),
        sa.Column('promoted_by_principal', sa.String(length=128), nullable=False),
        sa.Column('promoted_at_utc', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.String(length=32), nullable=False),
        sa.Column('verdict', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('promotion_id')
    )
    op.create_index('ix_model_promotions_promotion_id', 'model_promotions', ['promotion_id'])
    op.create_index('ix_model_promotions_candidate_artifact_id', 'model_promotions', ['candidate_artifact_id'])
    op.create_index('ix_model_promotions_baseline_artifact_id', 'model_promotions', ['baseline_artifact_id'])

    # 2. consumed_artifacts
    op.create_table(
        'consumed_artifacts',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('artifact_id', sa.String(length=128), nullable=False),
        sa.Column('model_id', sa.String(length=128), nullable=False),
        sa.Column('model_version', sa.String(length=64), nullable=False),
        sa.Column('dataset_id', sa.String(length=128), nullable=False),
        sa.Column('dataset_version', sa.String(length=64), nullable=False),
        sa.Column('consumed_by_promotion_id', sa.String(length=64), nullable=False),
        sa.Column('consumed_by_principal', sa.String(length=128), nullable=False),
        sa.Column('consumed_at_utc', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('artifact_id', name='uq_consumed_artifacts_artifact_id')
    )
    op.create_index('ix_consumed_artifacts_artifact_id', 'consumed_artifacts', ['artifact_id'])

    # 3. promotion_audit_events
    op.create_table(
        'promotion_audit_events',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('event_id', sa.String(length=64), nullable=False),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('action', sa.String(length=64), nullable=False),
        sa.Column('actor_principal_id', sa.String(length=128), nullable=False),
        sa.Column('candidate_model', sa.String(length=128), nullable=False),
        sa.Column('baseline_model', sa.String(length=128), nullable=False),
        sa.Column('candidate_artifact_id', sa.String(length=128), nullable=False),
        sa.Column('result', sa.String(length=32), nullable=False),
        sa.Column('details_json', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('event_id')
    )
    op.create_index('ix_promotion_audit_events_event_id', 'promotion_audit_events', ['event_id'])


def downgrade() -> None:
    op.drop_table('promotion_audit_events')
    op.drop_table('consumed_artifacts')
    op.drop_table('model_promotions')
