from typing import List, Optional
from uuid import UUID
from sqlalchemy.orm import Session
from geoalchemy2.shape import from_shape, to_shape
from shapely.geometry import shape, mapping

from app.models.annotation import Annotation, AnnotationType, AnnotationSource
from app.schemas.annotation import AnnotationCreate, AnnotationUpdate
from app.core.geospatial import validate_geometry


class AnnotationService:
    """Service for handling annotation operations"""
    
    @staticmethod
    def create_annotation(
        annotation_data: AnnotationCreate,
        user_id: UUID,
        db: Session
    ) -> Annotation:
        """Create a new annotation"""
        
        # Validate geometry
        if not validate_geometry(annotation_data.geometry):
            raise ValueError("Invalid geometry")
        
        # Convert GeoJSON to PostGIS geometry
        geom = shape(annotation_data.geometry)
        
        annotation = Annotation(
            geometry=from_shape(geom, srid=4326),
            annotation_type=annotation_data.annotation_type,
            class_label=annotation_data.class_label,
            source=annotation_data.source,
            properties=annotation_data.properties,
            dataset_id=annotation_data.dataset_id,
            dataset_item_id=annotation_data.dataset_item_id,
            project_id=annotation_data.project_id,
            created_by=user_id
        )
        
        db.add(annotation)
        db.commit()
        db.refresh(annotation)
        
        return annotation
    
    @staticmethod
    def get_annotation(annotation_id: UUID, db: Session) -> Optional[Annotation]:
        """Get annotation by ID"""
        return db.query(Annotation).filter(Annotation.id == annotation_id).first()
    
    @staticmethod
    def list_annotations(
        project_id: Optional[UUID] = None,
        dataset_id: Optional[UUID] = None,
        dataset_item_id: Optional[UUID] = None,
        class_label: Optional[str] = None,
        source: Optional[AnnotationSource] = None,
        skip: int = 0,
        limit: int = 100,
        db: Session = None
    ) -> List[Annotation]:
        """List annotations with filters"""
        query = db.query(Annotation)
        
        if project_id:
            query = query.filter(Annotation.project_id == project_id)
        if dataset_id:
            query = query.filter(Annotation.dataset_id == dataset_id)
        if dataset_item_id:
            query = query.filter(Annotation.dataset_item_id == dataset_item_id)
        if class_label:
            query = query.filter(Annotation.class_label == class_label)
        if source:
            query = query.filter(Annotation.source == source)
        
        return query.offset(skip).limit(limit).all()
    
    @staticmethod
    def update_annotation(
        annotation_id: UUID,
        annotation_data: AnnotationUpdate,
        db: Session
    ) -> Optional[Annotation]:
        """Update annotation"""
        annotation = db.query(Annotation).filter(Annotation.id == annotation_id).first()
        if not annotation:
            return None
        
        if annotation_data.geometry:
            if not validate_geometry(annotation_data.geometry):
                raise ValueError("Invalid geometry")
            geom = shape(annotation_data.geometry)
            annotation.geometry = from_shape(geom, srid=4326)
        
        if annotation_data.class_label:
            annotation.class_label = annotation_data.class_label
        
        if annotation_data.properties is not None:
            annotation.properties = annotation_data.properties
        
        db.commit()
        db.refresh(annotation)
        
        return annotation
    
    @staticmethod
    def delete_annotation(annotation_id: UUID, db: Session) -> bool:
        """Delete annotation"""
        annotation = db.query(Annotation).filter(Annotation.id == annotation_id).first()
        if not annotation:
            return False
        
        db.delete(annotation)
        db.commit()
        
        return True
    
    @staticmethod
    def annotation_to_dict(annotation: Annotation) -> dict:
        """Convert annotation to dictionary with GeoJSON geometry"""
        geom_shape = to_shape(annotation.geometry)
        
        return {
            "id": str(annotation.id),
            "geometry": mapping(geom_shape),
            "annotation_type": annotation.annotation_type.value,
            "class_label": annotation.class_label,
            "source": annotation.source.value,
            "properties": annotation.properties,
            "dataset_id": str(annotation.dataset_id),
            "dataset_item_id": str(annotation.dataset_item_id),
            "project_id": str(annotation.project_id),
            "created_by": str(annotation.created_by) if annotation.created_by else None,
            "created_at": annotation.created_at.isoformat(),
            "updated_at": annotation.updated_at.isoformat()
        }


annotation_service = AnnotationService()