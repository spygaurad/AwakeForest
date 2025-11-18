from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.annotation import AnnotationSource
from app.schemas.annotation import AnnotationCreate, AnnotationResponse, AnnotationUpdate
from app.services.annotation_service import annotation_service

# router = APIRouter()
router = APIRouter(prefix="/{dataset_id}/items/{item_id}/annotate", tags=["annotations"])


@router.post("", response_model=dict)
def create_annotation(
    annotation_data: AnnotationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new annotation"""
    try:
        annotation = annotation_service.create_annotation(
            annotation_data=annotation_data,
            user_id=current_user.id,
            db=db
        )
        return annotation_service.annotation_to_dict(annotation)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=List[dict])
def list_annotations(
    project_id: Optional[str] = None,
    dataset_id: Optional[str] = None,
    dataset_item_id: Optional[str] = None,
    class_label: Optional[str] = None,
    source: Optional[AnnotationSource] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List annotations with filters"""
    annotations = annotation_service.list_annotations(
        project_id=project_id,
        dataset_id=dataset_id,
        dataset_item_id=dataset_item_id,
        class_label=class_label,
        source=source,
        skip=skip,
        limit=limit,
        db=db
    )
    
    return [annotation_service.annotation_to_dict(a) for a in annotations]


@router.get("/{annotation_id}", response_model=dict)
def get_annotation(
    annotation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get annotation by ID"""
    annotation = annotation_service.get_annotation(annotation_id, db)
    if not annotation:
        raise HTTPException(status_code=404, detail="Annotation not found")
    
    return annotation_service.annotation_to_dict(annotation)


@router.patch("/{annotation_id}", response_model=dict)
def update_annotation(
    annotation_id: str,
    annotation_data: AnnotationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update annotation"""
    try:
        annotation = annotation_service.update_annotation(
            annotation_id=annotation_id,
            annotation_data=annotation_data,
            db=db
        )
        if not annotation:
            raise HTTPException(status_code=404, detail="Annotation not found")
        
        return annotation_service.annotation_to_dict(annotation)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{annotation_id}")
def delete_annotation(
    annotation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete annotation"""
    success = annotation_service.delete_annotation(annotation_id, db)
    if not success:
        raise HTTPException(status_code=404, detail="Annotation not found")
    
    return {"message": "Annotation deleted successfully"}