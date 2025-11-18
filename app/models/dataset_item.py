# app/models/dataset_item.py
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, BigInteger, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from datetime import datetime
import uuid

from app.core.database import Base

class DatasetItem(Base):
    __tablename__ = "dataset_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    dataset_id = Column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # storage identity
    key = Column(String, nullable=False)            # e.g. "canande/CANANDE3_cog.tif"
    uri = Column(String, nullable=False)            # e.g. "s3://bucket/canande/CANANDE3_cog.tif"
    mime_type = Column(String, nullable=False, default="image/tiff")
    size_bytes = Column(BigInteger, nullable=True)

    # geo
    crs = Column(String, nullable=True)             # per-item CRS (optional)
    bounds = Column(Geometry(geometry_type="POLYGON", srid=4326), nullable=True)
    # centroid = Column(Geometry(geometry_type="POINT", srid=4326), nullable=True)

    # 🔑 map attribute "meta" to DB column named "metadata"
    meta = Column("metadata_json", JSONB, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # relationships
    dataset = relationship("Dataset", back_populates="items")
    annotations = relationship("Annotation", back_populates="dataset_item", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="dataset_item", cascade="all, delete-orphan")
    job_items = relationship("JobItem", back_populates="dataset_item", cascade="all, delete-orphan")

# Indexes
Index("uq_datasetitem_dataset_key", DatasetItem.dataset_id, DatasetItem.key, unique=True)
Index("idx_datasetitem_bounds", DatasetItem.bounds, postgresql_using="gist")
# Index("idx_datasetitem_centroid", DatasetItem.centroid, postgresql_using="gist")
