"""Create prediction validation ledger table

Revision ID: 007_prediction_validation_ledger
Revises: 006_market_scanner
Create Date: 2026-10-24 15:50:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '007_prediction_validation_ledger'
down_revision: Union[str, None] = '006_market_scanner'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'prediction_records',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('instrument_id', sa.Integer(), nullable=False),
        sa.Column('symbol', sa.String(length=32), nullable=False),
        sa.Column('exchange_code', sa.String(length=16), nullable=False),
        sa.Column('market', sa.String(length=32), nullable=False, server_default='IN'),
        sa.Column('timeframe', sa.String(length=16), nullable=False, server_default='1d'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('market_timezone', sa.String(length=64), nullable=False, server_default='Asia/Kolkata'),
        sa.Column('created_at_market_tz', sa.String(length=64), nullable=True),
        sa.Column('forecast_horizon', sa.String(length=16), nullable=False, server_default='1d'),
        sa.Column('forecast_window_start', sa.DateTime(timezone=True), nullable=False),
        sa.Column('forecast_window_end', sa.DateTime(timezone=True), nullable=False),
        sa.Column('earliest_evaluation_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('directional_forecast', sa.String(length=32), nullable=False),
        sa.Column('forecasted_return', sa.Numeric(precision=10, scale=6), nullable=True),
        sa.Column('forecasted_range_low', sa.Numeric(precision=10, scale=6), nullable=True),
        sa.Column('forecasted_range_high', sa.Numeric(precision=10, scale=6), nullable=True),
        sa.Column('composite_score', sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column('rationale', sa.Text(), nullable=False),
        sa.Column('evidence_snapshot', sa.JSON(), nullable=False),
        sa.Column('input_candle_timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('input_candle_id', sa.BigInteger(), nullable=True),
        sa.Column('input_data_hash', sa.String(length=64), nullable=False),
        sa.Column('reference_price', sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column('data_source', sa.String(length=64), nullable=False, server_default='Yahoo Finance'),
        sa.Column('feed_mode', sa.String(length=32), nullable=False, server_default='DELAYED'),
        sa.Column('source_timestamp', sa.DateTime(timezone=True), nullable=True),
        sa.Column('data_available_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('feature_engine_version', sa.String(length=32), nullable=False, server_default='v1.0.0'),
        sa.Column('prediction_engine_version', sa.String(length=64), nullable=False, server_default='echo-signal-v1.0.0'),
        sa.Column('config_version', sa.String(length=32), nullable=False, server_default='default-v1'),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='PENDING'),
        sa.Column('evaluated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('evaluation_status', sa.String(length=32), nullable=False, server_default='PENDING'),
        sa.Column('outcome_price', sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column('realized_return', sa.Numeric(precision=10, scale=6), nullable=True),
        sa.Column('realized_direction', sa.String(length=16), nullable=True),
        sa.Column('is_direction_correct', sa.Boolean(), nullable=True),
        sa.Column('absolute_error', sa.Numeric(precision=10, scale=6), nullable=True),
        sa.Column('squared_error', sa.Numeric(precision=12, scale=8), nullable=True),
        sa.Column('outcome_candle_id', sa.BigInteger(), nullable=True),
        sa.Column('outcome_candle_timestamp', sa.DateTime(timezone=True), nullable=True),
        sa.Column('evaluation_reason', sa.Text(), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_prediction_records_instrument_id'), 'prediction_records', ['instrument_id'], unique=False)
    op.create_index(op.f('ix_prediction_records_symbol'), 'prediction_records', ['symbol'], unique=False)
    op.create_index(op.f('ix_prediction_records_exchange_code'), 'prediction_records', ['exchange_code'], unique=False)
    op.create_index(op.f('ix_prediction_records_forecast_horizon'), 'prediction_records', ['forecast_horizon'], unique=False)
    op.create_index(op.f('ix_prediction_records_status'), 'prediction_records', ['status'], unique=False)
    op.create_index(op.f('ix_prediction_records_created_at'), 'prediction_records', ['created_at'], unique=False)
    op.create_index(op.f('ix_prediction_records_earliest_evaluation_time'), 'prediction_records', ['earliest_evaluation_time'], unique=False)
    op.create_index(op.f('ix_prediction_records_prediction_engine_version'), 'prediction_records', ['prediction_engine_version'], unique=False)
    op.create_index('ix_pred_status_eval_time', 'prediction_records', ['status', 'earliest_evaluation_time'], unique=False)
    op.create_index('ix_pred_inst_horizon_status', 'prediction_records', ['instrument_id', 'forecast_horizon', 'status'], unique=False)
    op.create_index('ix_pred_engine_version_created', 'prediction_records', ['prediction_engine_version', 'created_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_pred_engine_version_created', table_name='prediction_records')
    op.drop_index('ix_pred_inst_horizon_status', table_name='prediction_records')
    op.drop_index('ix_pred_status_eval_time', table_name='prediction_records')
    op.drop_index(op.f('ix_prediction_records_prediction_engine_version'), table_name='prediction_records')
    op.drop_index(op.f('ix_prediction_records_earliest_evaluation_time'), table_name='prediction_records')
    op.drop_index(op.f('ix_prediction_records_created_at'), table_name='prediction_records')
    op.drop_index(op.f('ix_prediction_records_status'), table_name='prediction_records')
    op.drop_index(op.f('ix_prediction_records_forecast_horizon'), table_name='prediction_records')
    op.drop_index(op.f('ix_prediction_records_exchange_code'), table_name='prediction_records')
    op.drop_index(op.f('ix_prediction_records_symbol'), table_name='prediction_records')
    op.drop_index(op.f('ix_prediction_records_instrument_id'), table_name='prediction_records')
    op.drop_table('prediction_records')
