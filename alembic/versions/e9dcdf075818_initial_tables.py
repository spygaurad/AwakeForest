"""initial schema with dataset_items

Revision ID: e9dcdf075818
Revises:
Create Date: 2025-11-09 17:42:35.342393
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# GeoAlchemy2 (use this alias in Geometry columns)
from geoalchemy2 import types as ga_types

# revision identifiers, used by Alembic.
revision: str = "e9dcdf075818"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # PostGIS first (safe if already present)
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis;")

    # --- ml_models
    op.create_table(
        "ml_models",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("display_name", sa.String(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("version", sa.String(), nullable=False),
        sa.Column("model_type", sa.Enum("DETECTION", "SEGMENTATION", "CLASSIFICATION", name="modeltype"), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("endpoint_url", sa.String(), nullable=False),
        sa.Column("supported_classes", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index(op.f("ix_ml_models_name"), "ml_models", ["name"], unique=True)

    # --- users
    op.create_table(
        "users",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("hashed_password", sa.String(), nullable=False),
        sa.Column("full_name", sa.String(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    # --- organizations
    op.create_table(
        "organizations",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
    )

    # --- datasets (collection root / prefix)
    op.create_table(
        "datasets",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("storage_path", sa.String(), nullable=False),  # e.g. s3://bucket/prefix/
        sa.Column("bounds", ga_types.Geometry(geometry_type="POLYGON", srid=4326), nullable=True),
        sa.Column("crs", sa.String(), nullable=True),
        sa.Column("status", sa.Enum("PENDING", "PROCESSING", "READY", "FAILED", name="datasetstatus"), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=True),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("uploaded_by", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"]),
    )
    # GiST for polygon bounds (use raw SQL for IF NOT EXISTS)
    op.execute("CREATE INDEX IF NOT EXISTS idx_datasets_bounds ON datasets USING gist (bounds)")
    op.create_index("idx_dataset_org_status", "datasets", ["organization_id", "status"], unique=False)

    # --- organization_members
    op.create_table(
        "organization_members",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("role", sa.Enum("OWNER", "ADMIN", "MEMBER", "VIEWER", name="organizationrole"), nullable=False),
        sa.Column("joined_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )

    # --- projects
    op.create_table(
        "projects",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    )

    # --- dataset_items (each concrete .tif/COG inside a dataset)
    op.create_table(
        "dataset_items",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("dataset_id", sa.UUID(), nullable=False),
        sa.Column("key", sa.String(), nullable=False),       # object key within bucket/prefix
        sa.Column("uri", sa.String(), nullable=False),       # full s3://... or http(s)://...
        sa.Column("mime_type", sa.String(), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("bounds", ga_types.Geometry(geometry_type="POLYGON", srid=4326), nullable=True),
        sa.Column("crs", sa.String(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
    )
    op.create_index("idx_dataset_items_dataset", "dataset_items", ["dataset_id"], unique=False)
    op.execute("CREATE INDEX IF NOT EXISTS idx_dataset_items_bounds ON dataset_items USING gist (bounds)")

    # --- annotations (optionally tied to a dataset_item)
    op.create_table(
        "annotations",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("geometry", ga_types.Geometry(srid=4326), nullable=False),
        sa.Column("annotation_type", sa.Enum("POINT", "LINE", "POLYGON", name="annotationtype"), nullable=False),
        sa.Column("class_label", sa.String(), nullable=False),
        sa.Column("source", sa.Enum("HUMAN", "MODEL", name="annotationsource"), nullable=False),
        sa.Column("properties", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("dataset_id", sa.UUID(), nullable=False),
        sa.Column("dataset_item_id", sa.UUID(), nullable=True),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["dataset_item_id"], ["dataset_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    )
    op.create_index("idx_annotation_class", "annotations", ["class_label"], unique=False)
    op.create_index("idx_annotation_project_dataset", "annotations", ["project_id", "dataset_id"], unique=False)
    op.execute("CREATE INDEX IF NOT EXISTS idx_annotations_geometry ON annotations USING gist (geometry)")

    # --- jobs (optionally for a specific dataset_item)
    op.create_table(
        "jobs",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("job_type", sa.Enum("INFERENCE", "UPLOAD", "EXPORT", name="jobtype"), nullable=False),
        sa.Column("status", sa.Enum("QUEUED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED", name="jobstatus"), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("ml_model_id", sa.UUID(), nullable=True),
        sa.Column("dataset_id", sa.UUID(), nullable=False),
        sa.Column("dataset_item_id", sa.UUID(), nullable=True),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["dataset_item_id"], ["dataset_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ml_model_id"], ["ml_models.id"]),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    )
    op.create_index("idx_job_created_by", "jobs", ["created_by"], unique=False)
    op.create_index("idx_job_dataset", "jobs", ["dataset_id"], unique=False)
    op.create_index("idx_job_status", "jobs", ["status"], unique=False)

    # --- project_datasets (link projects to datasets)
    op.create_table(
        "project_datasets",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("dataset_id", sa.UUID(), nullable=False),
        sa.Column("linked_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    )

    # --- predictions (optionally tied to a dataset_item)
    op.create_table(
        "predictions",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("geometry", ga_types.Geometry(srid=4326), nullable=False),
        sa.Column("prediction_type", sa.String(), nullable=False),
        sa.Column("class_label", sa.String(), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("properties", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ml_model_id", sa.UUID(), nullable=False),
        sa.Column("dataset_id", sa.UUID(), nullable=False),
        sa.Column("dataset_item_id", sa.UUID(), nullable=True),
        sa.Column("job_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.Enum("PENDING", "ACCEPTED", "REJECTED", name="predictionstatus"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["dataset_item_id"], ["dataset_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ml_model_id"], ["ml_models.id"]),
    )
    op.create_index("idx_prediction_confidence", "predictions", ["confidence_score"], unique=False)
    op.create_index("idx_prediction_dataset_job", "predictions", ["dataset_id", "job_id"], unique=False)
    op.create_index("idx_prediction_status", "predictions", ["status"], unique=False)
    op.execute("CREATE INDEX IF NOT EXISTS idx_predictions_geometry ON predictions USING gist (geometry)")


def downgrade() -> None:
    # Drop GiST indexes first (safe even if missing)
    op.execute("DROP INDEX IF EXISTS idx_predictions_geometry")
    op.drop_index("idx_prediction_status", table_name="predictions")
    op.drop_index("idx_prediction_dataset_job", table_name="predictions")
    op.drop_index("idx_prediction_confidence", table_name="predictions")
    op.drop_table("predictions")

    op.drop_table("project_datasets")

    op.drop_index("idx_job_status", table_name="jobs")
    op.drop_index("idx_job_dataset", table_name="jobs")
    op.drop_index("idx_job_created_by", table_name="jobs")
    op.drop_table("jobs")

    op.execute("DROP INDEX IF EXISTS idx_annotations_geometry")
    op.drop_index("idx_annotation_project_dataset", table_name="annotations")
    op.drop_index("idx_annotation_class", table_name="annotations")
    op.drop_table("annotations")

    op.execute("DROP INDEX IF EXISTS idx_dataset_items_bounds")
    op.drop_index("idx_dataset_items_dataset", table_name="dataset_items")
    op.drop_table("dataset_items")

    op.drop_table("projects")
    op.drop_table("organization_members")

    op.drop_index("idx_dataset_org_status", table_name="datasets")
    op.execute("DROP INDEX IF EXISTS idx_datasets_bounds")
    op.drop_table("datasets")

    op.drop_table("organizations")

    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")

    op.drop_index(op.f("ix_ml_models_name"), table_name="ml_models")
    op.drop_table("ml_models")
