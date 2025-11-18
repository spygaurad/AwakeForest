from __future__ import annotations

from typing import Optional, List
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.models.ml_model import MLModel, ModelType
from app.schemas.ml_model import MLModelCreate, MLModelUpdate


class MLModelService:
    # ---------- Create ----------
    def create_model(self, data: MLModelCreate, db: Session) -> MLModel:
        model = MLModel(
            name=data.name,
            display_name=data.display_name,
            description=data.description,
            version=data.version,
            model_type=data.model_type,
            is_public=True if data.is_public is None else data.is_public,
            endpoint_url=data.endpoint_url,
            supported_classes=data.supported_classes,
            config=data.config,
        )
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    # ---------- Read ----------
    def get_model(self, model_id: UUID | str, db: Session) -> Optional[MLModel]:
        return db.query(MLModel).filter(MLModel.id == model_id).first()

    def get_model_by_name(self, name: str, db: Session) -> Optional[MLModel]:
        return db.query(MLModel).filter(MLModel.name == name).first()

    def list_models(
        self,
        db: Session,
        *,
        skip: int = 0,
        limit: int = 100,
        is_public: Optional[bool] = None,
        model_type: Optional[ModelType] = None,
        query: Optional[str] = None,
    ) -> List[MLModel]:
        q = db.query(MLModel)

        if is_public is not None:
            q = q.filter(MLModel.is_public == is_public)

        if model_type is not None:
            q = q.filter(MLModel.model_type == model_type)

        if query:
            like = f"%{query}%"
            q = q.filter(or_(MLModel.name.ilike(like), MLModel.display_name.ilike(like)))

        return q.order_by(MLModel.created_at.desc()).offset(skip).limit(limit).all()

    # ---------- Update ----------
    def update_model(self, model_id: UUID | str, updates: MLModelUpdate, db: Session) -> Optional[MLModel]:
        model = self.get_model(model_id, db)
        if not model:
            return None

        # Only set provided fields
        data = updates.dict(exclude_unset=True)
        for k, v in data.items():
            setattr(model, k, v)

        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    def set_visibility(self, model_id: UUID | str, is_public: bool, db: Session) -> Optional[MLModel]:
        model = self.get_model(model_id, db)
        if not model:
            return None
        model.is_public = is_public
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    # ---------- Delete ----------
    def delete_model(self, model_id: UUID | str, db: Session) -> bool:
        model = self.get_model(model_id, db)
        if not model:
            return False
        db.delete(model)
        db.commit()
        return True


ml_model_service = MLModelService()
