"""Add params column to jobs table

Revision ID: d72b719ef32c
Revises: 3710c7752e10
Create Date: 2025-11-18 00:15:32.297239

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'd72b719ef32c'
down_revision: Union[str, Sequence[str], None] = '3710c7752e10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Add 'params' JSONB column to 'jobs' table
    op.add_column('jobs', sa.Column('params', postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    # Remove 'params' column during downgrade
    op.drop_column('jobs', 'params')
