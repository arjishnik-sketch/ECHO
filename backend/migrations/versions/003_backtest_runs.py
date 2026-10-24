"""Create backtest_runs table

Revision ID: 003_backtest_runs
Revises: 002_analogue_runs
Create Date: 2026-10-24 12:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '003_backtest_runs'
down_revision: Union[str, None] = '002_analogue_runs'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'backtest_runs',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('instrument_id', sa.Integer(), nullable=False),
        sa.Column('timeframe', sa.String(length=16), nullable=False, server_default='1d'),
        sa.Column('initial_capital', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('total_return', sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column('sharpe_ratio', sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column('max_drawdown', sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column('win_rate', sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column('total_trades', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('parameters', sa.JSON(), nullable=False),
        sa.Column('metrics', sa.JSON(), nullable=False),
        sa.Column('equity_curve', sa.JSON(), nullable=False),
        sa.Column('trades', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_backtest_runs_instrument_id'), 'backtest_runs', ['instrument_id'], unique=False)


def downgrade() -> None:
    op.drop_table('backtest_runs')
