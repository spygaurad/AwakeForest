from pydantic import BaseModel, UUID4
from datetime import datetime
from typing import Optional, Dict, Any
from app.models.job import JobType, JobStatus


class JobBase(BaseModel):
    job_type: JobType
    params: Optional[Dict[str, Any]] = None


class JobCreate(JobBase):
    ml_model_id: Optional[UUID4] = None
    dataset_id: UUID4
    project_id: UUID4


class JobResponse(JobBase):
    id: UUID4
    status: JobStatus
    progress: int
    ml_model_id: Optional[UUID4] = None
    dataset_id: UUID4
    project_id: UUID4
    created_by: UUID4
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class JobItemResponse(BaseModel):
    id: UUID4
    project_id: UUID4
    job_id: UUID4
    dataset_item_id: UUID4
    status: JobStatus
    progress: int
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True