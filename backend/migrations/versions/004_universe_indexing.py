"""Create universe indexing and backfill tables

Revision ID: 004_universe_indexing
Revises: 003_backtest_runs
Create Date: 2026-10-24 13:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '004_universe_indexing'
down_revision: Union[str, None] = '003_backtest_runs'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add ScripMaster metadata columns to instruments table
    op.add_column('instruments', sa.Column('instrument_token', sa.String(length=64), nullable=True))
    op.add_column('instruments', sa.Column('trading_symbol', sa.String(length=64), nullable=True))
    op.add_column('instruments', sa.Column('lot_size', sa.Integer(), nullable=True, server_default='1'))
    op.add_column('instruments', sa.Column('tick_size', sa.Numeric(precision=10, scale=4), nullable=True, server_default='0.05'))
    op.add_column('instruments', sa.Column('exchange_segment', sa.String(length=32), nullable=True))
    op.add_column('instruments', sa.Column('listing_status', sa.String(length=32), nullable=False, server_default='ACTIVE'))
    op.create_index(op.f('ix_instruments_instrument_token'), 'instruments', ['instrument_token'], unique=False)

    # 2. Create universe_import_runs table
    op.create_table(
        'universe_import_runs',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('source', sa.String(length=512), nullable=False),
        sa.Column('exchange', sa.String(length=32), nullable=False, server_default='ALL'),
        sa.Column('total_rows', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('accepted_rows', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('skipped_rows', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('rejection_summary', sa.JSON(), nullable=True),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='COMPLETED'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by', sa.String(length=64), nullable=False, server_default='system'),
        sa.PrimaryKeyConstraint('id')
    )

    # 3. Create instrument_backfill_status table
    op.create_table(
        'instrument_backfill_status',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('instrument_id', sa.Integer(), nullable=False),
        sa.Column('timeframe', sa.String(length=16), nullable=False, server_default='1d'),
        sa.Column('requested_start', sa.DateTime(timezone=True), nullable=True),
        sa.Column('requested_end', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_backfilled_timestamp', sa.DateTime(timezone=True), nullable=True),
        sa.Column('earliest_available_timestamp', sa.DateTime(timezone=True), nullable=True),
        sa.Column('total_candles_ingested', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='PENDING'),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('last_error', sa.Text(), nullable=True),
        sa.Column('provider_source', sa.String(length=32), nullable=False, server_default='samco'),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('instrument_id', 'timeframe', name='uq_backfill_inst_tf')
    )
    op.create_index(op.f('ix_instrument_backfill_status_instrument_id'), 'instrument_backfill_status', ['instrument_id'], unique=False)
    op.create_index(op.f('ix_instrument_backfill_status_status'), 'instrument_backfill_status', ['status'], unique=False)
    op.create_index(op.f('ix_instrument_backfill_status_timeframe'), 'instrument_backfill_status', ['timeframe'], unique=False)

    # 4. Create universe_jobs table
    op.create_table(
        'universe_jobs',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('job_type', sa.String(length=32), nullable=False),
        sa.Column('provider', sa.String(length=32), nullable=False, server_default='samco'),
        sa.Column('exchange', sa.String(length=16), nullable=False, server_default='NSE'),
        sa.Column('timeframe', sa.String(length=16), nullable=False, server_default='1d'),
        sa.Column('start_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('end_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('batch_size', sa.Integer(), nullable=False, server_default='50'),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='QUEUED'),
        sa.Column('total_instruments', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('processed_instruments', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('failed_instruments', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('checkpoint_instrument_id', sa.Integer(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('metadata_json', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('created_by', sa.String(length=64), nullable=False, server_default='system'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_universe_jobs_job_type'), 'universe_jobs', ['job_type'], unique=False)
    op.create_index(op.f('ix_universe_jobs_status'), 'universe_jobs', ['status'], unique=False)


def downgrade() -> None:
    op.drop_table('universe_jobs')
    op.drop_table('instrument_backfill_status')
    op.drop_table('universe_import_runs')
    op.drop_index(op.f('ix_instruments_instrument_token'), table_name='instruments')
    op.drop_column('instruments', 'listing_status')
    op.drop_column('instruments', 'exchange_segment')
    op.drop_column('instruments', 'tick_size')
    op.drop_column('instruments', 'lot_size')
    op.drop_column('instruments', 'trading_symbol')
    op.drop_column('instruments', 'instrument_token')
