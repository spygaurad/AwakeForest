from sqlalchemy import Column, String, DateTime, ForeignKey, Enum as SQLEnum, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from datetime import datetime
import uuid
import enum

from app.core.database import Base


class AnnotationType(str, enum.Enum):
    POINT = "point"
    LINE = "line"
    POLYGON = "polygon"


class AnnotationSource(str, enum.Enum):
    HUMAN = "human"
    MODEL = "model"


class Annotation(Base):
    __tablename__ = "annotations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Always store geo in EPSG:4326 for web maps
    geometry = Column(Geometry(srid=4326), nullable=False)

    annotation_type = Column(SQLEnum(AnnotationType), nullable=False)
    class_label = Column(String, nullable=False)

    # HUMAN vs MODEL (quick filter)
    source = Column(SQLEnum(AnnotationSource), nullable=False, default=AnnotationSource.HUMAN)

    # Flexible attrs: pixel bbox, chip window, notes, etc.
    properties = Column(JSONB, nullable=True)

    # Dual FKs for aggregation + traceability
    dataset_id = Column(UUID(as_uuid=True), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    dataset_item_id = Column(UUID(as_uuid=True), ForeignKey("dataset_items.id", ondelete="CASCADE"), nullable=False)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    dataset = relationship("Dataset", back_populates="annotations")
    dataset_item = relationship("DatasetItem", back_populates="annotations")
    project = relationship("Project", back_populates="annotations")
    creator = relationship("User", back_populates="annotations")

    def __repr__(self):
        return f"<Annotation {self.class_label} ({self.annotation_type})>"


# Indexes
Index('idx_annotation_geometry', Annotation.geometry, postgresql_using='gist')
Index('idx_annotation_project_dataset', Annotation.project_id, Annotation.dataset_id)
Index('idx_annotation_dataset_item', Annotation.dataset_item_id)
Index('idx_annotation_class', Annotation.class_label)
Index('idx_annotation_source', Annotation.source)
