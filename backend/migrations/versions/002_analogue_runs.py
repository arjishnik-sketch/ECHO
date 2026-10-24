"""Create analogue_runs table

Revision ID: 002_analogue_runs
Revises: 001_initial_schema
Create Date: 2026-10-24 12:05:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '002_analogue_runs'
down_revision: Union[str, None] = '001_initial_schema'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'analogue_runs',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('instrument_id', sa.Integer(), nullable=False),
        sa.Column('timeframe', sa.String(length=16), nullable=False, server_default='1d'),
        sa.Column('query_timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('cross_instrument', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('min_similarity', sa.Numeric(precision=5, scale=4), nullable=False, server_default='0.6000'),
        sa.Column('raw_matches_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('independent_matches_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('forecast_data', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_analogue_runs_instrument_id'), 'analogue_runs', ['instrument_id'], unique=False)
    op.create_index(op.f('ix_analogue_runs_query_timestamp'), 'analogue_runs', ['query_timestamp'], unique=False)


def downgrade() -> None:
    op.drop_table('analogue_runs')
