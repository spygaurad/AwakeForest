from pydantic import BaseModel, UUID4, Field, field_serializer
from datetime import datetime
from typing import Optional, Dict, Any
from app.models.dataset import DatasetStatus


class DatasetBase(BaseModel):
    name: str
    description: Optional[str] = None


class DatasetCreate(DatasetBase):
    organization_id: UUID4
    storage_path: str = Field(..., description="Full S3 URI like s3://geotiffs/orthomosaic/")


class DatasetUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class DatasetUploadInit(BaseModel):
    """Request to initialize dataset upload"""
    dataset_id: UUID4
    item_key: str


class DatasetUploadFinalize(BaseModel):
    """Request to finalize dataset item upload"""
    dataset_item_id: UUID4


class DatasetResponse(DatasetBase):
    id: UUID4
    storage_path: str
    bounds: Optional[Dict[str, Any]] = None
    crs: Optional[str] = None
    status: DatasetStatus
    file_size: Optional[int] = None
    organization_id: UUID4
    uploaded_by: UUID4
    created_at: datetime
    updated_at: datetime

    @field_serializer('bounds')
    def serialize_bounds(self, bounds: Any, _info):
        """Convert GeoAlchemy2 Geometry to GeoJSON dict"""
        if bounds is None:
            return None
        try:
            from geoalchemy2.shape import to_shape
            from shapely.geometry import mapping
            geom = to_shape(bounds)
            return mapping(geom)
        except Exception:
            return None

    class Config:
        from_attributes = True


class DatasetItemCreate(BaseModel):
    """Create a new dataset item"""
    dataset_id: UUID4
    key: str
    mime_type: str = "image/tiff"
    crs: Optional[str] = None
    bounds: Optional[Dict[str, Any]] = None
    meta: Optional[Dict[str, Any]] = None


class DatasetItemResponse(BaseModel):
    id: UUID4
    dataset_id: UUID4
    key: str
    uri: str
    mime_type: str
    size_bytes: Optional[int] = None
    crs: Optional[str] = None
    bounds: Optional[Dict[str, Any]] = None
    meta: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    @field_serializer('bounds')
    def serialize_bounds(self, bounds: Any, _info):
        """Convert GeoAlchemy2 Geometry to GeoJSON dict"""
        if bounds is None:
            return None
        try:
            from geoalchemy2.shape import to_shape
            from shapely.geometry import mapping
            geom = to_shape(bounds)
            return mapping(geom)  # Returns GeoJSON-like dict
        except Exception:
            return None

    class Config:
        from_attributes = True