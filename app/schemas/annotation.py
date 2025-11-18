from pydantic import BaseModel, UUID4
from datetime import datetime
from typing import Optional, Dict, Any
from app.models.annotation import AnnotationType, AnnotationSource


class AnnotationBase(BaseModel):
    geometry: Dict[str, Any]  # GeoJSON geometry
    annotation_type: AnnotationType
    class_label: str
    properties: Optional[Dict[str, Any]] = None


class AnnotationCreate(AnnotationBase):
    dataset_id: UUID4
    dataset_item_id: UUID4
    project_id: UUID4
    source: AnnotationSource = AnnotationSource.HUMAN


class AnnotationUpdate(BaseModel):
    geometry: Optional[Dict[str, Any]] = None
    class_label: Optional[str] = None
    properties: Optional[Dict[str, Any]] = None


class AnnotationResponse(AnnotationBase):
    id: UUID4
    source: AnnotationSource
    dataset_id: UUID4
    dataset_item_id: UUID4
    project_id: UUID4
    created_by: Optional[UUID4] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True