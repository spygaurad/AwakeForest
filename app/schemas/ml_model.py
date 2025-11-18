from __future__ import annotations

from typing import Optional, Dict, Any, List
from datetime import datetime
from pydantic import BaseModel, UUID4
from app.models.ml_model import ModelType


# -------- Base (shared fields) --------
class MLModelBase(BaseModel):
    name: str
    display_name: str
    description: Optional[str] = None
    version: str
    model_type: ModelType
    endpoint_url: str
    supported_classes: Optional[List[str]] = None
    config: Optional[Dict[str, Any]] = None


# -------- Create --------
class MLModelCreate(MLModelBase):
    # allow client to set visibility; defaults True in DB if omitted
    is_public: bool = False


# -------- Read / Response --------
class MLModelResponse(MLModelBase):
    id: UUID4
    is_public: bool
    created_at: datetime
    updated_at: datetime

    # Pydantic v2 style:
    # from pydantic import ConfigDict
    # model_config = ConfigDict(from_attributes=True)

    class Config:  # Pydantic v1 compat; Pydantic v2 also accepts from_attributes
        from_attributes = True  # same effect as orm_mode=True in v1


# -------- Partial Update (PATCH) --------
class MLModelUpdate(BaseModel):
    # all fields optional for partial update
    display_name: Optional[str] = None
    description: Optional[str] = None
    version: Optional[str] = None
    model_type: Optional[ModelType] = None
    endpoint_url: Optional[str] = None
    supported_classes: Optional[List[str]] = None
    config: Optional[Dict[str, Any]] = None
    is_public: Optional[bool] = None

    # Pydantic v2:
    # model_config = ConfigDict(from_attributes=True)
    class Config:
        from_attributes = True
