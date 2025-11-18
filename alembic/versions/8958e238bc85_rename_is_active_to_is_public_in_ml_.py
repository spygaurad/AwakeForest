"""rename is_active to is_public in ml_models

Revision ID: 8958e238bc85
Revises: e9dcdf075818
Create Date: 2025-11-09 23:02:29.280219

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8958e238bc85'
down_revision: Union[str, Sequence[str], None] = 'e9dcdf075818'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("ml_models", schema=None) as batch_op:
        batch_op.alter_column("is_active", new_column_name="is_public")



def downgrade() -> None:
    with op.batch_alter_table("ml_models", schema=None) as batch_op:
        batch_op.alter_column("is_public", new_column_name="is_active")
