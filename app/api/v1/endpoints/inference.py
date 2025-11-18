from __future__ import annotations

import os
from typing import Optional, List
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Form
from pydantic import BaseModel, UUID4
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user_optional, get_current_user
from app.models.user import User
from app.models.ml_model import MLModel
from app.models.dataset_item import DatasetItem

router = APIRouter()

YOLO_SERVICE_URL = os.getenv("YOLO_SERVICE_URL", "http://localhost:8010")
YOLO_SERVICE_TIMEOUT = int(os.getenv("YOLO_SERVICE_TIMEOUT", "300"))  # seconds


# -------- Schemas --------
class InferenceResponse(BaseModel):
    """Response returned to client after inference."""
    detections: List[dict]
    total_detections: int
    model_id: UUID4
    model_name: str


class GeotiffInferenceRequest(BaseModel):
    """Request body for GeoTIFF inference."""
    dataset_item_id: UUID4
    model_id: UUID4
    crop_size: int = 800
    stride: int = 400
    conf_threshold: float = 0.25
    iou_threshold: float = 0.7


# -------- Helpers --------
def _validate_image_filename(filename: str) -> None:
    if not filename.lower().endswith((".png", ".jpg", ".jpeg", ".tif", ".tiff")):
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Supported: PNG, JPG, JPEG, TIF, TIFF",
        )


def _service_url_for(model: MLModel) -> str:
    """Prefer model-specific endpoint; fall back to global service."""
    return (model.endpoint_url or YOLO_SERVICE_URL).rstrip("/")


# -------- Routes --------
@router.post("/upload", response_model=InferenceResponse)
async def run_inference_on_upload(
    file: UploadFile = File(...),
    model_id: UUID4 = Form(...),
    conf_threshold: float = Form(0.25),
    iou_threshold: float = Form(0.7),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    Run inference on a single uploaded image (e.g., 800x800).

    - Public models: anyone can use (no login).
    - Private models: login required.
    - Proxies the request to the model's `endpoint_url` (or `YOLO_SERVICE_URL`).
    - **No DB writes.**
    """
    _validate_image_filename(file.filename)

    # Load model
    model: Optional[MLModel] = db.query(MLModel).filter(MLModel.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    # Visibility check
    if not model.is_public and not current_user:
        raise HTTPException(status_code=401, detail="Authentication required for private models")

    # Read file
    content = await file.read()

    files = {"file": (file.filename, content, file.content_type or "application/octet-stream")}
    data = {"conf_threshold": conf_threshold, "iou_threshold": iou_threshold}
    svc_url = _service_url_for(model)

    try:
        async with httpx.AsyncClient(timeout=YOLO_SERVICE_TIMEOUT) as client:
            resp = await client.post(f"{svc_url}/predict/upload", files=files, data=data)

        if resp.status_code != 200:
            raise HTTPException(status_code=resp.status_code, detail=f"Model service error: {resp.text}")

        detections = resp.json()

        return InferenceResponse(
            detections=detections,
            total_detections=len(detections),
            model_id=model.id,
            model_name=model.name,
        )

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Model service timeout.")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=f"Cannot connect to model service: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inference failed: {e}")


@router.post("/geotiff")
async def run_inference_on_geotiff(
    request: GeotiffInferenceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),  # requires login
):
    """
    Run inference on a full GeoTIFF from a DatasetItem.
    """
    # Fetch model
    model: Optional[MLModel] = db.query(MLModel).filter(MLModel.id == request.model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    # Fetch dataset item
    item: Optional[DatasetItem] = db.query(DatasetItem).filter(DatasetItem.id == request.dataset_item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Dataset item not found")

    # Determine tif_path
    tif_path = item.uri or f"s3://{os.getenv('S3_BUCKET_NAME')}/{item.key}"
    if not tif_path:
        raise HTTPException(status_code=400, detail="Dataset item has no valid URI or key path")

    # Build payload for ML model
    payload = {
        "tif_path": tif_path,
        "crop_size": request.crop_size,
        "stride": request.stride,
        "conf_threshold": request.conf_threshold,
        "iou_threshold": request.iou_threshold,
        "results_directory": f"/tmp/results_{current_user.id}",
    }

    svc_url = _service_url_for(model)

    try:
        async with httpx.AsyncClient(timeout=YOLO_SERVICE_TIMEOUT) as client:
            resp = await client.post(f"{svc_url}/predict/tif", json=payload)

        if resp.status_code != 200:
            raise HTTPException(status_code=resp.status_code, detail=f"Model service error: {resp.text}")

        result = resp.json()

        return {
            "status": "success",
            "message": f"Processed {result.get('total_detections', 0)} detections",
            "dataset_item_id": str(item.id),
            "model_id": str(model.id),
            "results": result,
        }

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Processing timeout. GeoTIFF might be too large.")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=f"Cannot connect to model service: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing failed: {e}")


@router.get("/health")
async def check_inference_health():
    """Check if the default model service is reachable."""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(f"{YOLO_SERVICE_URL.rstrip('/')}/health")
        return {
            "status": "healthy",
            "yolo_service": r.json(),
            "yolo_service_url": YOLO_SERVICE_URL,
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "yolo_service_url": YOLO_SERVICE_URL,
        }
