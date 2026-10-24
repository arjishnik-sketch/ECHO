"""Create market scanner tables

Revision ID: 006_market_scanner
Revises: 005_realtime_streaming
Create Date: 2026-10-24 14:40:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '006_market_scanner'
down_revision: Union[str, None] = '005_realtime_streaming'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create scanner_runs table
    op.create_table(
        'scanner_runs',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('exchange', sa.String(length=16), nullable=False, server_default='ALL'),
        sa.Column('timeframe', sa.String(length=16), nullable=False, server_default='1d'),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='QUEUED'),
        sa.Column('conditions', sa.JSON(), nullable=False),
        sa.Column('total_instruments', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('scanned_instruments', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('matched_instruments', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('error_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('checkpoint_instrument_id', sa.Integer(), nullable=True),
        sa.Column('cancel_requested', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('provider_source', sa.String(length=32), nullable=False, server_default='yfinance'),
        sa.Column('feed_mode', sa.String(length=32), nullable=False, server_default='DELAYED'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by', sa.String(length=64), nullable=False, server_default='analyst'),
        sa.Column('error_log', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_scanner_runs_exchange'), 'scanner_runs', ['exchange'], unique=False)
    op.create_index(op.f('ix_scanner_runs_timeframe'), 'scanner_runs', ['timeframe'], unique=False)
    op.create_index(op.f('ix_scanner_runs_status'), 'scanner_runs', ['status'], unique=False)
    op.create_index(op.f('ix_scanner_runs_created_at'), 'scanner_runs', ['created_at'], unique=False)

    # 2. Create scanner_results table
    op.create_table(
        'scanner_results',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('run_id', sa.String(length=36), nullable=False),
        sa.Column('instrument_id', sa.Integer(), nullable=False),
        sa.Column('symbol', sa.String(length=32), nullable=False),
        sa.Column('exchange_code', sa.String(length=16), nullable=False),
        sa.Column('timeframe', sa.String(length=16), nullable=False, server_default='1d'),
        sa.Column('observation_timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('close_price', sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column('change_percent', sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column('matched_conditions', sa.JSON(), nullable=False),
        sa.Column('indicator_values', sa.JSON(), nullable=False),
        sa.Column('composite_score', sa.Numeric(precision=6, scale=4), nullable=False, server_default='0.0'),
        sa.Column('rank', sa.Integer(), nullable=True),
        sa.Column('analogue_matches_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('analogue_top_similarity', sa.Numeric(precision=5, scale=4), nullable=True),
        sa.Column('analogue_forward_expectation', sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column('provider_source', sa.String(length=64), nullable=False, server_default='Yahoo Finance'),
        sa.Column('feed_mode', sa.String(length=32), nullable=False, server_default='DELAYED'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['run_id'], ['scanner_runs.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_scanner_results_run_id'), 'scanner_results', ['run_id'], unique=False)
    op.create_index(op.f('ix_scanner_results_instrument_id'), 'scanner_results', ['instrument_id'], unique=False)
    op.create_index(op.f('ix_scanner_results_symbol'), 'scanner_results', ['symbol'], unique=False)
    op.create_index(op.f('ix_scanner_results_exchange_code'), 'scanner_results', ['exchange_code'], unique=False)
    op.create_index(op.f('ix_scanner_results_composite_score'), 'scanner_results', ['composite_score'], unique=False)
    op.create_index(op.f('ix_scanner_results_created_at'), 'scanner_results', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_table('scanner_results')
    op.drop_table('scanner_runs')
