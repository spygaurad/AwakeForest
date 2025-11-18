from sqlalchemy import Column, String, Text, Boolean, DateTime, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
import enum

from app.core.database import Base


class ModelType(str, enum.Enum):
    DETECTION = "detection"
    SEGMENTATION = "segmentation"
    CLASSIFICATION = "classification"


class MLModel(Base):
    __tablename__ = "ml_models"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, unique=True, nullable=False, index=True)  # e.g., "yolo-v8"
    display_name = Column(String, nullable=False)  # e.g., "YOLO v8"
    description = Column(Text, nullable=True)
    version = Column(String, nullable=False)  # e.g., "1.0.0"
    model_type = Column(SQLEnum(ModelType), nullable=False)
    is_public = Column(Boolean, default=True, nullable=False)
    endpoint_url = Column(String, nullable=False)  # URL to ML service endpoint
    supported_classes = Column(JSONB, nullable=True)  # ["tree", "building", "road"]
    config = Column(JSONB, nullable=True)  # Model-specific configuration
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    predictions = relationship("Prediction", back_populates="ml_model")
    jobs = relationship("Job", back_populates="ml_model")

    def __repr__(self):
        return f"<MLModel {self.display_name} v{self.version}>"