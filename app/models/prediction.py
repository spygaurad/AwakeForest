from sqlalchemy import Column, String, Float, DateTime, ForeignKey, Enum as SQLEnum, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from datetime import datetime
import uuid
import enum

from app.core.database import Base


class PredictionStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    geometry = Column(Geometry(srid=4326), nullable=False)
    prediction_type = Column(String, nullable=False)  # "point" | "line" | "polygon"
    class_label = Column(String, nullable=False)
    confidence_score = Column(Float, nullable=False)  # 0..1
    properties = Column(JSONB, nullable=True)         # raw box, mask stats, etc.

    ml_model_id = Column(UUID(as_uuid=True), ForeignKey("ml_models.id"), nullable=False)
    dataset_id = Column(UUID(as_uuid=True), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    dataset_item_id = Column(UUID(as_uuid=True), ForeignKey("dataset_items.id", ondelete="CASCADE"), nullable=False)
    job_id = Column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)

    status = Column(SQLEnum(PredictionStatus), nullable=False, default=PredictionStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    ml_model = relationship("MLModel", back_populates="predictions")
    dataset = relationship("Dataset", back_populates="predictions")
    dataset_item = relationship("DatasetItem", back_populates="predictions")
    job = relationship("Job", back_populates="predictions")

    def __repr__(self):
        return f"<Prediction {self.class_label} ({self.confidence_score:.2f})>"


# Indexes
Index('idx_prediction_geometry', Prediction.geometry, postgresql_using='gist')
Index('idx_prediction_dataset', Prediction.dataset_id)
Index('idx_prediction_dataset_item', Prediction.dataset_item_id)
Index('idx_prediction_dataset_job', Prediction.dataset_id, Prediction.job_id)
Index('idx_prediction_status', Prediction.status)
Index('idx_prediction_confidence', Prediction.confidence_score)