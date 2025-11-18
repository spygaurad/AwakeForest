# app/schemas/prediction.py

from pydantic import BaseModel, UUID4, field_serializer, field_validator
from datetime import datetime
from typing import Optional, Dict, Any

# Import everything needed for the robust serializer
from geoalchemy2.shape import to_shape
from shapely.geometry import mapping
from geoalchemy2.elements import WKBElement

from app.models.prediction import PredictionStatus
from app.models.job import JobStatus

# --- BASE SCHEMA (for input/creation) ---
class PredictionBase(BaseModel):
    geometry: Dict[str, Any]
    prediction_type: str
    class_label: str
    confidence_score: float
    properties: Optional[Dict[str, Any]] = None

# --- RESPONSE SCHEMA (for output) ---
class PredictionResponse(PredictionBase):
    id: UUID4
    ml_model_id: UUID4
    dataset_id: UUID4
    dataset_item_id: UUID4
    job_id: UUID4
    status: PredictionStatus
    created_at: datetime

    @field_validator('geometry', mode='before')
    @classmethod
    def validate_geometry(cls, value):
        """
        Converts WKBElement to GeoJSON dict during validation (before Pydantic processes it).
        """
        if value is None:
            return None
        
        # If it's already a dict, pass it through
        if isinstance(value, dict):
            return value
            
        # If it's a WKBElement, convert to Shapely then to GeoJSON dict
        if isinstance(value, WKBElement):
            return mapping(to_shape(value))
            
        # If it has the geo_interface (like a Shapely object), use it
        if hasattr(value, '__geo_interface__'):
            return value.__geo_interface__
            
        # Fallback: try to convert it
        try:
            return mapping(to_shape(value))
        except:
            raise ValueError(f"Cannot convert geometry of type {type(value)} to dict")

    class Config:
        from_attributes = True


# --- JOB RESPONSE SCHEMA ---
class InferenceJobResponse(BaseModel):
    job_id: UUID4
    status: JobStatus
    dataset_id: UUID4
    ml_model_id: UUID4
    progress: int = 0
    total_items: Optional[int] = None
    completed_items: Optional[int] = 0
    failed_items: Optional[int] = 0
    message: Optional[str] = None
    error_message: Optional[str] = None
    
    class Config:
        from_attributes = True