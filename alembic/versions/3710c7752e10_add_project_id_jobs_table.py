"""Add project_id  jobs table

Revision ID: 3710c7752e10
Revises: 8958e238bc85
Create Date: 2025-11-17 20:11:12.441019

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3710c7752e10'
down_revision: Union[str, Sequence[str], None] = '8958e238bc85'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column('jobs', 'project_id',
            existing_type=sa.UUID(),
            nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column('jobs', 'project_id',
            existing_type=sa.UUID(),
            nullable=False)
