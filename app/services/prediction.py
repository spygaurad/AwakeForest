from pydantic import BaseModel
from uuid import UUID
from typing import Optional
from app.models.job import JobStatus
from app.models.prediction import PredictionStatus

class InferenceJobResponse(BaseModel):
    job_id: UUID
    status: JobStatus
    dataset_id: UUID
    ml_model_id: UUID
    progress: int = 0
    total_items: Optional[int] = None
    completed_items: Optional[int] = 0
    failed_items: Optional[int] = 0
    message: Optional[str] = None
    error_message: Optional[str] = None
    
    class Config:
        from_attributes = True


class PredictionResponse(BaseModel):
    id: UUID
    geometry: dict  # GeoJSON
    prediction_type: str
    class_label: str
    confidence_score: float
    properties: Optional[dict] = None
    ml_model_id: UUID
    dataset_id: UUID
    dataset_item_id: UUID
    job_id: UUID
    status: PredictionStatus
    created_at: datetime
    
    class Config:
        from_attributes = True
