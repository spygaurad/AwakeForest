from sqlalchemy import Column, String, Text, DateTime, ForeignKey, BigInteger, Enum as SQLEnum, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from datetime import datetime
import uuid
import enum

from app.core.database import Base


class DatasetStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)

    # Root/prefix, not a single file
    storage_path = Column(String, nullable=False)  # e.g., s3://bucket/prefix/
    bounds = Column(Geometry(geometry_type='POLYGON', srid=4326), nullable=True)  # envelope of all items
    crs = Column(String, nullable=True)  # dominant CRS for collection (optional)
    status = Column(SQLEnum(DatasetStatus), nullable=False, default=DatasetStatus.PENDING)
    file_size = Column(BigInteger, nullable=True)  # optional aggregate of all files in the dataset

    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    uploaded_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    organization = relationship("Organization", back_populates="datasets")
    uploader = relationship("User", back_populates="uploaded_datasets")
    project_links = relationship("ProjectDataset", back_populates="dataset", cascade="all, delete-orphan")

    items = relationship("DatasetItem", back_populates="dataset", cascade="all, delete-orphan")
    annotations = relationship("Annotation", back_populates="dataset", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="dataset", cascade="all, delete-orphan")
    jobs = relationship("Job", back_populates="dataset")

    def __repr__(self):
        return f"<Dataset {self.name} ({self.status})>"


# Indexes
Index('idx_dataset_bounds', Dataset.bounds, postgresql_using='gist')
Index('idx_dataset_org_status', Dataset.organization_id, Dataset.status)
