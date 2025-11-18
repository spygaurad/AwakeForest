from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.ml_model import (
    MLModelCreate,
    MLModelUpdate,         # <- add this Pydantic schema (partial update) if you don't have it yet
    MLModelResponse,
)
from app.services.ml_model_service import ml_model_service
from app.models.ml_model import ModelType  # enum for filtering

router = APIRouter()
public_router = APIRouter()

# ---------- Public (no auth) ----------
@public_router.get("/ml-models", response_model=List[MLModelResponse])
def list_public_models(
    model_type: Optional[ModelType] = Query(None, description="Filter by model type"),
    q: Optional[str] = Query(None, description="Search in name/display_name"),
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """
    List publicly visible ML models.
    """
    return ml_model_service.list_models(
        db=db,
        skip=skip,
        limit=limit,
        is_public=True,
        model_type=model_type,
        query=q,
    )

# ---------- Authenticated (owner/admin area) ----------
@router.post("", response_model=MLModelResponse, status_code=201)
def create_ml_model(
    model_data: MLModelCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Register a new ML model.
    - Name must be unique.
    """
    existing = ml_model_service.get_model_by_name(model_data.name, db)
    if existing:
        raise HTTPException(status_code=400, detail="Model with this name already exists")

    model = ml_model_service.create_model(model_data, db)
    return model


@router.get("", response_model=List[MLModelResponse])
def list_ml_models(
    is_public: Optional[bool] = Query(None, description="Filter by visibility"),
    model_type: Optional[ModelType] = Query(None, description="Filter by model type"),
    q: Optional[str] = Query(None, description="Search in name/display_name"),
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List ML models with optional filters.
    """
    return ml_model_service.list_models(
        db=db,
        skip=skip,
        limit=limit,
        is_public=is_public,
        model_type=model_type,
        query=q,
    )


@router.get("/{model_id}", response_model=MLModelResponse)
def get_ml_model(
    model_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get a single ML model by ID.
    """
    model = ml_model_service.get_model(model_id, db)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    return model


@router.patch("/{model_id}", response_model=MLModelResponse)
def update_ml_model(
    model_id: UUID,
    updates: MLModelUpdate = Body(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Partially update model metadata (e.g., display_name, description, version,
    model_type, is_public, endpoint_url, supported_classes, config).
    """
    model = ml_model_service.update_model(model_id, updates, db)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    return model


@router.patch("/{model_id}/visibility", response_model=MLModelResponse)
def set_model_visibility(
    model_id: UUID,
    is_public: bool = Body(..., embed=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Toggle model visibility (public/private).
    """
    model = ml_model_service.set_visibility(model_id, is_public, db)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    return model


@router.delete("/{model_id}", status_code=204)
def delete_ml_model(
    model_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Delete an ML model by ID.
    """
    success = ml_model_service.delete_model(model_id, db)
    if not success:
        raise HTTPException(status_code=404, detail="Model not found")
    return
