"""Create enum and job_item

Revision ID: 397fe8e03485
Revises: a4f868bfd6a0
Create Date: 2025-11-18 00:38:11.044024

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '397fe8e03485'
down_revision: Union[str, Sequence[str], None] = 'd72b719ef32c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.execute("ALTER TYPE jobstatus RENAME VALUE 'QUEUED' TO 'queued'")
    op.execute("ALTER TYPE jobstatus RENAME VALUE 'RUNNING' TO 'running'")
    op.execute("ALTER TYPE jobstatus RENAME VALUE 'COMPLETED' TO 'completed'")
    op.execute("ALTER TYPE jobstatus RENAME VALUE 'FAILED' TO 'failed'")
    op.execute("ALTER TYPE jobstatus RENAME VALUE 'CANCELLED' TO 'cancelled'")


def downgrade() -> None:
    # To make the migration reversible, we do the opposite
    op.execute("ALTER TYPE jobstatus RENAME VALUE 'queued' TO 'QUEUED'")
    op.execute("ALTER TYPE jobstatus RENAME VALUE 'running' TO 'RUNNING'")
    op.execute("ALTER TYPE jobstatus RENAME VALUE 'completed' TO 'COMPLETED'")
    op.execute("ALTER TYPE jobstatus RENAME VALUE 'failed' TO 'FAILED'")
    op.execute("ALTER TYPE jobstatus RENAME VALUE 'cancelled' TO 'CANCELLED'")