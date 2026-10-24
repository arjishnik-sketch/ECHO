"""Initial schema for ECHO Intelligence

Revision ID: 001_initial_schema
Revises: 
Create Date: 2026-10-24 11:35:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. data_sources
    op.create_table(
        'data_sources',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=128), nullable=False),
        sa.Column('provider_type', sa.String(length=32), nullable=False, server_default='historical_delayed'),
        sa.Column('base_url', sa.String(length=256), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_data_sources_code'), 'data_sources', ['code'], unique=True)
    op.create_index(op.f('ix_data_sources_id'), 'data_sources', ['id'], unique=False)

    # 2. market_sessions
    op.create_table(
        'market_sessions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=16), nullable=False),
        sa.Column('name', sa.String(length=128), nullable=False),
        sa.Column('country', sa.String(length=64), nullable=False),
        sa.Column('timezone', sa.String(length=64), nullable=False),
        sa.Column('currency', sa.String(length=8), nullable=False),
        sa.Column('open_time', sa.String(length=8), nullable=False),
        sa.Column('close_time', sa.String(length=8), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_market_sessions_code'), 'market_sessions', ['code'], unique=True)
    op.create_index(op.f('ix_market_sessions_id'), 'market_sessions', ['id'], unique=False)

    # 3. instruments
    op.create_table(
        'instruments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('symbol', sa.String(length=32), nullable=False),
        sa.Column('exchange_code', sa.String(length=16), nullable=False),
        sa.Column('provider_ticker', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=256), nullable=False),
        sa.Column('asset_type', sa.String(length=32), nullable=False, server_default='equity'),
        sa.Column('currency', sa.String(length=8), nullable=False, server_default='INR'),
        sa.Column('data_source_id', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['data_source_id'], ['data_sources.id'], ),
        sa.ForeignKeyConstraint(['exchange_code'], ['market_sessions.code'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('symbol', 'exchange_code', name='uq_instrument_symbol_exchange')
    )
    op.create_index(op.f('ix_instruments_exchange_code'), 'instruments', ['exchange_code'], unique=False)
    op.create_index(op.f('ix_instruments_id'), 'instruments', ['id'], unique=False)
    op.create_index(op.f('ix_instruments_provider_ticker'), 'instruments', ['provider_ticker'], unique=False)
    op.create_index(op.f('ix_instruments_symbol'), 'instruments', ['symbol'], unique=False)

    # 4. ohlcv_candles
    op.create_table(
        'ohlcv_candles',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('instrument_id', sa.Integer(), nullable=False),
        sa.Column('timeframe', sa.String(length=16), nullable=False),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('open', sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column('high', sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column('low', sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column('close', sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column('volume', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('adjusted_close', sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column('is_final', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('exchange_timezone', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('instrument_id', 'timeframe', 'timestamp', name='uq_candle_inst_tf_ts')
    )
    op.create_index(op.f('ix_ohlcv_candles_instrument_id'), 'ohlcv_candles', ['instrument_id'], unique=False)
    op.create_index(op.f('ix_ohlcv_candles_timeframe'), 'ohlcv_candles', ['timeframe'], unique=False)
    op.create_index(op.f('ix_ohlcv_candles_timestamp'), 'ohlcv_candles', ['timestamp'], unique=False)
    op.create_index('ix_candles_inst_tf_ts_desc', 'ohlcv_candles', ['instrument_id', 'timeframe', sa.text('timestamp DESC')], unique=False)


def downgrade() -> None:
    op.drop_table('ohlcv_candles')
    op.drop_table('instruments')
    op.drop_table('market_sessions')
    op.drop_table('data_sources')
