"""Create realtime streaming and live quotes tables

Revision ID: 005_realtime_streaming
Revises: 004_universe_indexing
Create Date: 2026-10-24 13:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '005_realtime_streaming'
down_revision: Union[str, None] = '004_universe_indexing'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add source_type to ohlcv_candles table to distinguish live/historical observations
    op.add_column(
        'ohlcv_candles',
        sa.Column('source_type', sa.String(length=32), nullable=False, server_default='HISTORICAL')
    )

    # 2. Create realtime_quotes table
    op.create_table(
        'realtime_quotes',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('instrument_id', sa.Integer(), nullable=False),
        sa.Column('symbol', sa.String(length=32), nullable=False),
        sa.Column('exchange_code', sa.String(length=16), nullable=False),
        sa.Column('price', sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column('change', sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column('percent_change', sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column('volume', sa.BigInteger(), nullable=True),
        sa.Column('open_price', sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column('high_price', sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column('low_price', sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column('close_price', sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column('source_timestamp', sa.DateTime(timezone=True), nullable=True),
        sa.Column('receive_timestamp', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('provider', sa.String(length=32), nullable=False, server_default='samco'),
        sa.Column('feed_status', sa.String(length=32), nullable=False, server_default='REAL_TIME'),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('instrument_id')
    )
    op.create_index(op.f('ix_realtime_quotes_instrument_id'), 'realtime_quotes', ['instrument_id'], unique=True)
    op.create_index(op.f('ix_realtime_quotes_symbol'), 'realtime_quotes', ['symbol'], unique=False)
    op.create_index('ix_realtime_quotes_sym_exc', 'realtime_quotes', ['symbol', 'exchange_code'], unique=False)

    # 3. Create streaming_subscriptions table
    op.create_table(
        'streaming_subscriptions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('instrument_id', sa.Integer(), nullable=False),
        sa.Column('symbol', sa.String(length=32), nullable=False),
        sa.Column('exchange_code', sa.String(length=16), nullable=False),
        sa.Column('instrument_token', sa.String(length=64), nullable=True),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='ACTIVE'),
        sa.Column('subscribed_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('last_tick_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('instrument_id')
    )
    op.create_index(op.f('ix_streaming_subscriptions_instrument_id'), 'streaming_subscriptions', ['instrument_id'], unique=True)
    op.create_index(op.f('ix_streaming_subscriptions_symbol'), 'streaming_subscriptions', ['symbol'], unique=False)
    op.create_index(op.f('ix_streaming_subscriptions_instrument_token'), 'streaming_subscriptions', ['instrument_token'], unique=False)
    op.create_index('ix_streaming_subs_sym_exc', 'streaming_subscriptions', ['symbol', 'exchange_code'], unique=False)


def downgrade() -> None:
    op.drop_table('streaming_subscriptions')
    op.drop_table('realtime_quotes')
    op.drop_column('ohlcv_candles', 'source_type')
