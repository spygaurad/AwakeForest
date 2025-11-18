from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Integer, Enum as SQLEnum, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
import enum

from app.core.database import Base


class JobType(str, enum.Enum):
    INFERENCE = "inference"
    UPLOAD = "upload"
    EXPORT = "export"


class JobStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Job(Base):
    """
    One job per dataset (e.g., run model X over dataset Y).
    Progress is aggregated from JobItems.
    """
    __tablename__ = "jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_type = Column(SQLEnum(JobType), nullable=False)
    status = Column(SQLEnum(JobStatus, values_callable=lambda obj: [e.value for e in obj]), nullable=False, default=JobStatus.QUEUED)
    progress = Column(Integer, default=0, nullable=False)  # 0-100 (aggregated)
    params = Column(JSONB, nullable=True)                  # optional job config

    ml_model_id = Column(UUID(as_uuid=True), ForeignKey("ml_models.id"), nullable=True)
    dataset_id = Column(UUID(as_uuid=True), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    ml_model = relationship("MLModel", back_populates="jobs")
    dataset = relationship("Dataset", back_populates="jobs")
    project = relationship("Project", back_populates="jobs")
    creator = relationship("User", back_populates="jobs")

    predictions = relationship("Prediction", back_populates="job", cascade="all, delete-orphan")
    items = relationship("JobItem", back_populates="job", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Job {self.job_type} ({self.status})>"


Index('idx_job_status', Job.status)
Index('idx_job_created_by', Job.created_by)
Index('idx_job_dataset', Job.dataset_id)


class JobItem(Base):
    """
    Per-file execution unit for a Job.
    """
    __tablename__ = "job_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    dataset_item_id = Column(UUID(as_uuid=True), ForeignKey("dataset_items.id", ondelete="CASCADE"), nullable=False)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)

    params = Column(JSONB, nullable=True) 

    status = Column(SQLEnum(JobStatus, values_callable=lambda obj: [e.value for e in obj]), nullable=False, default=JobStatus.QUEUED)
    progress = Column(Integer, default=0, nullable=False)  # 0-100 at file level
    result = Column(JSONB, nullable=True)                 # optional: metrics, counts, artifacts
    error_message = Column(Text, nullable=True)

    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    job = relationship("Job", back_populates="items")
    dataset_item = relationship("DatasetItem", back_populates="job_items")

    def __repr__(self):
        return f"<JobItem job={self.job_id} item={self.dataset_item_id} status={self.status}>"


Index('idx_jobitem_job', JobItem.job_id)
Index('idx_jobitem_item', JobItem.dataset_item_id)
Index('idx_jobitem_status', JobItem.status)
