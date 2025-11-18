"""add job_item

Revision ID: 3dd6bf423a2e
Revises: 397fe8e03485
Create Date: 2025-11-18 00:57:11.039927

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '3dd6bf423a2e'
down_revision: Union[str, Sequence[str], None] = '397fe8e03485'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


jobstatus_enum = postgresql.ENUM(
    'queued',
    'running',
    'completed',
    'failed',
    'cancelled',
    name='jobstatus',
    create_type=False,  # This will now be correctly respected
)

def upgrade():
    op.create_table(
        'job_items',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('job_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_item_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('dataset_items.id', ondelete='CASCADE'), nullable=False),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('params', postgresql.JSONB, nullable=True),
        sa.Column('status', jobstatus_enum, nullable=False, server_default='queued'),
        sa.Column('progress', sa.Integer, nullable=False, server_default='0'),
        sa.Column('result', postgresql.JSONB, nullable=True),
        sa.Column('error_message', sa.Text, nullable=True),
        sa.Column('started_at', sa.DateTime, nullable=True),
        sa.Column('completed_at', sa.DateTime, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('idx_jobitem_job', 'job_items', ['job_id'])
    op.create_index('idx_jobitem_item', 'job_items', ['dataset_item_id'])
    op.create_index('idx_jobitem_status', 'job_items', ['status'])

def downgrade():
    op.drop_index('idx_jobitem_status', table_name='job_items')
    op.drop_index('idx_jobitem_item', table_name='job_items')
    op.drop_index('idx_jobitem_job', table_name='job_items')
    op.drop_table('job_items')