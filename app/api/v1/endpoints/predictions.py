# app/api/routes/predictions.py

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
from uuid import UUID
import io
import numpy as np
from datetime import datetime
import contextlib
import logging

from app.core.database import get_db, SessionLocal
from app.core.security import get_current_user
from app.models.user import User
from app.models.prediction import Prediction, PredictionStatus
from app.models.dataset_item import DatasetItem
from app.models.dataset import Dataset
from app.models.ml_model import MLModel
from app.models.job import Job, JobItem, JobStatus, JobType
from app.schemas.prediction import (
    PredictionResponse,
    InferenceJobResponse
)


# For async HTTP requests to ML service
import httpx

# Rasterio for reading COG tiles - uses environment variables set in main.py
import rasterio
from rasterio.windows import Window
from PIL import Image

# PostGIS geometry handling
from geoalchemy2.shape import from_shape
from shapely.geometry import Point
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()


# ==================== Database Session Management ====================

# Context manager for background tasks - creates new session
get_db_context = contextlib.contextmanager(get_db)


class InferenceParams(BaseModel):
    ml_model_id: UUID
    project_id: UUID
    tile_size: int = 800
    stride: int = 400
    conf_threshold: float = 0.25
    iou_threshold: float = 0.7

# ==================== Helper Functions ====================

async def process_dataset_item_inference(
    dataset_item_id: UUID,
    job_id: UUID,
    ml_model_id: UUID,
    ml_model_endpoint: str,
    tile_size: int = 800,
    stride: int = 400,
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.7
):
    """
    Process a single dataset item by:
    1. Reading tiles directly from COG in MinIO using s3:// paths
    2. Sending each tile to ML service /predict/upload endpoint
    3. Storing predictions in database
    
    Note: Creates its own database session for background task execution.
    """
    # Create new database session for this background task
    with get_db_context() as db:
        try:
            # Fetch dataset item
            dataset_item = db.query(DatasetItem).filter(
                DatasetItem.id == dataset_item_id
            ).first()
            
            if not dataset_item:
                logger.error(f"Dataset item {dataset_item_id} not found")
                return
            
            # Get or create job item
            job_item = db.query(JobItem).filter(
                JobItem.job_id == job_id,
                JobItem.dataset_item_id == dataset_item_id
            ).first()
            
            if not job_item:
                parent_job = db.query(Job).filter(Job.id == job_id).first()
                if not parent_job:
                    logger.error(f"FATAL: Parent job {job_id} not found when creating job item.")
                    # Can't proceed without a parent job
                    return
                    
                job_item = JobItem(
                    job_id=job_id,
                    dataset_item_id=dataset_item_id,
                    project_id=parent_job.project_id,
                    status=JobStatus.RUNNING,
                    started_at=datetime.utcnow()
                )
                db.add(job_item)
                db.commit()
            else:
                job_item.status = JobStatus.RUNNING
                job_item.started_at = datetime.utcnow()
                db.commit()
            
            all_detections = []
            
            # Parse bucket from dataset storage_path
            dataset = db.query(Dataset).filter(
                Dataset.id == dataset_item.dataset_id
            ).first()
            
            storage_path = dataset.storage_path
            if not storage_path.startswith("s3://"):
                raise ValueError("Invalid storage path")
            
            # Get bucket name
            bucket = storage_path[5:].split("/")[0]
            object_key = dataset_item.key
            
            # Construct S3 path - rasterio will use environment variables from main.py
            s3_path = f"s3://{bucket}/{object_key}"
            
            logger.info(f"Processing {s3_path} for job {job_id}")
            
            # Open COG directly from S3/MinIO
            with rasterio.open(s3_path) as src:
                image_width = src.width
                image_height = src.height
                transform = src.transform
                
                # Calculate total tiles for progress tracking
                tiles_x = max(1, (image_width - tile_size) // stride + 1)
                tiles_y = max(1, (image_height - tile_size) // stride + 1)
                total_tiles = tiles_x * tiles_y
                processed_tiles = 0
                
                logger.info(f"Processing {total_tiles} tiles from {s3_path}")
                
                # Use async HTTP client for better performance
                async with httpx.AsyncClient(timeout=60.0) as client:
                    # Iterate through tiles with sliding window
                    for y in range(0, max(1, image_height - tile_size + 1), stride):
                        for x in range(0, max(1, image_width - tile_size + 1), stride):
                            # Read tile window
                            window = Window(x, y, tile_size, tile_size)
                            tile_data = src.read(window=window)
                            
                            # Handle different band configurations
                            if tile_data.shape[0] >= 3:
                                # RGB - transpose from (C, H, W) to (H, W, C)
                                tile_rgb = np.transpose(tile_data[:3], (1, 2, 0))
                            else:
                                # Grayscale - replicate to 3 channels
                                tile_rgb = np.stack([tile_data[0]] * 3, axis=-1)
                            
                            # Normalize if needed (handle different dtypes)
                            if tile_rgb.dtype == np.uint16:
                                tile_rgb = (tile_rgb / 256).astype(np.uint8)
                            elif tile_rgb.dtype != np.uint8:
                                tile_rgb = tile_rgb.astype(np.uint8)
                            
                            # Convert to PIL Image
                            tile_image = Image.fromarray(tile_rgb)
                            
                            # Convert to bytes
                            img_byte_arr = io.BytesIO()
                            tile_image.save(img_byte_arr, format='PNG')
                            img_byte_arr.seek(0)
                            
                            # Send to ML service
                            files = {
                                'file': (f'tile_{x}_{y}.png', img_byte_arr, 'image/png')
                            }
                            params = {
                                'conf_threshold': conf_threshold,
                                'iou_threshold': iou_threshold
                            }
                            
                            try:
                                response = await client.post(
                                    f"{ml_model_endpoint}/predict/upload",
                                    files=files,
                                    params=params
                                )
                                
                                if response.status_code != 200:
                                    logger.error(f"ML service error for tile {x},{y}: {response.text}")
                                    continue
                                
                                detections = response.json()
                                
                            except Exception as e:
                                logger.error(f"Error calling ML service for tile {x},{y}: {e}")
                                continue
                            
                            # Transform detections to global coordinates and save
                            window_transform = src.window_transform(window)
                            
                            for det in detections:
                                # Convert tile-local coordinates to geographic coordinates
                                lon, lat = rasterio.transform.xy(
                                    window_transform,
                                    det['center_y'],
                                    det['center_x'],
                                    offset='center'
                                )
                                
                                # Create Point geometry
                                point = Point(lon, lat)
                                
                                # Create prediction record
                                prediction = Prediction(
                                    geometry=from_shape(point, srid=4326),
                                    prediction_type="point",
                                    class_label=det['class_name'],
                                    confidence_score=det['confidence'],
                                    properties={
                                        "width": det['width'],
                                        "height": det['height'],
                                        "tile_x": x,
                                        "tile_y": y,
                                        "local_center_x": det['center_x'],
                                        "local_center_y": det['center_y'],
                                        "item_name": det['item_name']
                                    },
                                    ml_model_id=ml_model_id,
                                    dataset_id=dataset_item.dataset_id,
                                    dataset_item_id=dataset_item_id,
                                    job_id=job_id,
                                    status=PredictionStatus.PENDING
                                )
                                db.add(prediction)
                                all_detections.append(det)
                            
                            # Update progress
                            processed_tiles += 1
                            job_item.progress = int((processed_tiles / total_tiles) * 100)
                            
                            # Commit in batches to avoid memory issues
                            if processed_tiles % 10 == 0:
                                db.commit()
                                logger.info(f"Progress: {processed_tiles}/{total_tiles} tiles")
            
            # Final commit
            db.commit()
            
            # Update job item status
            job_item.status = JobStatus.COMPLETED
            job_item.completed_at = datetime.utcnow()
            job_item.progress = 100
            job_item.result = {
                "total_detections": len(all_detections),
                "tiles_processed": total_tiles,
                "image_dimensions": {
                    "width": image_width,
                    "height": image_height
                }
            }
            db.commit()
            
            logger.info(f"Completed processing {dataset_item_id}: {len(all_detections)} detections")
            
        except Exception as e:
            logger.error(f"Error processing dataset item {dataset_item_id}: {e}", exc_info=True)
            # Update job item with error
            db.rollback()

            job_item = db.query(JobItem).filter(
                JobItem.job_id == job_id,
                JobItem.dataset_item_id == dataset_item_id
            ).first()
            
            if job_item:
                job_item.status = JobStatus.FAILED
                job_item.error_message = str(e)
                job_item.completed_at = datetime.utcnow()
                db.commit()
        

        

def process_all_items_background(
    job_id: UUID,
    ml_model_id: UUID,
    ml_model_endpoint: str,
    tile_size: int,
    stride: int,
    conf_threshold: float,
    iou_threshold: float
):
    """
    Background function to process all dataset items in a job.
    Creates its own database session.
    """
    import asyncio
    
    with get_db_context() as db:
        try:
            # Get job and update status
            job = db.query(Job).filter(Job.id == job_id).first()
            if not job:
                logger.error(f"Job {job_id} not found")
                return
            
            job.status = JobStatus.RUNNING
            job.started_at = datetime.utcnow()
            db.commit()
            
            # Get all job items
            job_items = db.query(JobItem).filter(JobItem.job_id == job_id).all()
            total_items = len(job_items)
            
            logger.info(f"Starting job {job_id} with {total_items} items")
            
            # Process each item
            for idx, job_item in enumerate(job_items):
                logger.info(f"Processing item {idx+1}/{total_items}: {job_item.dataset_item_id}")
                
                # Run async function in sync context
                asyncio.run(
                    process_dataset_item_inference(
                        dataset_item_id=job_item.dataset_item_id,
                        job_id=job_id,
                        ml_model_id=ml_model_id,
                        ml_model_endpoint=ml_model_endpoint,
                        tile_size=tile_size,
                        stride=stride,
                        conf_threshold=conf_threshold,
                        iou_threshold=iou_threshold
                    )
                )
                
                # Update overall job progress
                completed = idx + 1
                job.progress = int((completed / total_items) * 100)
                db.commit()
            
            # Mark job complete
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            job.progress = 100
            db.commit()
            
            logger.info(f"Job {job_id} completed successfully")
            
        except Exception as e:
            logger.error(f"Error in background job {job_id}: {e}", exc_info=True)
            job = db.query(Job).filter(Job.id == job_id).first()
            if job:
                job.status = JobStatus.FAILED
                job.error_message = str(e)
                job.completed_at = datetime.utcnow()
                db.commit()


# ==================== API Endpoints ====================

@router.post("/run-inference", response_model=InferenceJobResponse)
async def run_inference_on_dataset(
    dataset_id: UUID,
    project_id: UUID,
    ml_model_id: UUID,
    background_tasks: BackgroundTasks,
    tile_size: int = 800,
    stride: int = 400,
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.7,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Run ML model inference on all items in a dataset.
    Creates a Job and processes each DatasetItem as a background task.
    
    Uses AWS/MinIO configuration from main.py lifespan.
    """
    # Verify dataset exists and user has access
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    # Verify ML model exists
    ml_model = db.query(MLModel).filter(MLModel.id == ml_model_id).first()
    if not ml_model:
        raise HTTPException(status_code=404, detail="ML model not found")
    
    # Get all dataset items
    dataset_items = db.query(DatasetItem).filter(
        DatasetItem.dataset_id == dataset_id
    ).all()
    
    if not dataset_items:
        raise HTTPException(status_code=400, detail="No items found in dataset")
    
    # Create Job
    job = Job(
        job_type=JobType.INFERENCE,
        status=JobStatus.QUEUED,
        progress=0,
        params={
            "tile_size": tile_size,
            "stride": stride,
            "conf_threshold": conf_threshold,
            "iou_threshold": iou_threshold
        },
        ml_model_id=ml_model_id,
        dataset_id=dataset_id,
        project_id=project_id,
        created_by=current_user.id
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    
    # Create JobItems for each dataset item
    for item in dataset_items:
        job_item = JobItem(
            job_id=job.id,
            dataset_item_id=item.id,
            project_id=job.project_id,
            status=JobStatus.QUEUED
        )
        db.add(job_item)
    db.commit()
    
    logger.info(f"Created job {job.id} for dataset {dataset_id} with {len(dataset_items)} items")
    
    # Add to background tasks - pass only serializable data
    background_tasks.add_task(
        process_all_items_background,
        job_id=job.id,
        ml_model_id=ml_model.id,
        ml_model_endpoint=ml_model.endpoint_url,
        tile_size=tile_size,
        stride=stride,
        conf_threshold=conf_threshold,
        iou_threshold=iou_threshold
    )
    
    return InferenceJobResponse(
        job_id=job.id,
        status=job.status,
        dataset_id=dataset_id,
        ml_model_id=ml_model_id,
        total_items=len(dataset_items),
        message="Inference job queued"
    )


@router.post("/run-inference/item/{dataset_item_id}")
async def run_inference_on_single_item(
    dataset_item_id: UUID,
    params: InferenceParams,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Run inference on a single dataset item (synchronous for testing/debugging).
    """
    dataset_item = db.query(DatasetItem).filter(
        DatasetItem.id == dataset_item_id
    ).first()

    if not dataset_item:
        raise HTTPException(status_code=404, detail="Dataset item not found")

    ml_model = db.query(MLModel).filter(MLModel.id == params.ml_model_id).first()
    if not ml_model:
        raise HTTPException(status_code=404, detail="ML model not found")

    # Create a temporary job
    job = Job(
        job_type=JobType.INFERENCE,
        status=JobStatus.RUNNING,
        ml_model_id=params.ml_model_id,
        dataset_id=dataset_item.dataset_id,
        project_id=params.project_id,
        created_by=current_user.id,
        started_at=datetime.utcnow()
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # Run inference synchronously
    await process_dataset_item_inference(
        dataset_item_id=dataset_item_id,
        job_id=job.id,
        ml_model_id=ml_model.id,
        ml_model_endpoint=ml_model.endpoint_url,
        tile_size=params.tile_size,
        stride=params.stride,
        conf_threshold=params.conf_threshold,
        iou_threshold=params.iou_threshold
    )

    # Get results
    with get_db_context() as fresh_db:
        job_item = fresh_db.query(JobItem).filter(
            JobItem.job_id == job.id,
            JobItem.dataset_item_id == dataset_item_id
        ).first()

        if job_item and job_item.result:
            return job_item.result

    return {"status": "completed", "job_id": str(job.id)}


@router.get("/jobs/{job_id}", response_model=InferenceJobResponse)
async def get_job_status(
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get status of an inference job."""
    job = db.query(Job).filter(Job.id == job_id).first()
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # Count items
    total_items = db.query(JobItem).filter(JobItem.job_id == job_id).count()
    completed_items = db.query(JobItem).filter(
        JobItem.job_id == job_id,
        JobItem.status == JobStatus.COMPLETED
    ).count()
    failed_items = db.query(JobItem).filter(
        JobItem.job_id == job_id,
        JobItem.status == JobStatus.FAILED
    ).count()
    
    return InferenceJobResponse(
        job_id=job.id,
        status=job.status,
        dataset_id=job.dataset_id,
        ml_model_id=job.ml_model_id,
        progress=job.progress,
        total_items=total_items,
        completed_items=completed_items,
        failed_items=failed_items,
        error_message=job.error_message
    )


@router.get("", response_model=List[PredictionResponse])
async def list_predictions(
    dataset_id: UUID = None,
    dataset_item_id: UUID = None,
    job_id: UUID = None,
    ml_model_id: UUID = None,
    class_label: str = None,
    min_confidence: float = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 1000
):
    """List predictions with optional filters."""
    query = db.query(Prediction)
    
    if dataset_id:
        query = query.filter(Prediction.dataset_id == dataset_id)
    
    if dataset_item_id:
        query = query.filter(Prediction.dataset_item_id == dataset_item_id)
    
    if job_id:
        query = query.filter(Prediction.job_id == job_id)
    
    if ml_model_id:
        query = query.filter(Prediction.ml_model_id == ml_model_id)
    
    if class_label:
        query = query.filter(Prediction.class_label == class_label)
    
    if min_confidence:
        query = query.filter(Prediction.confidence_score >= min_confidence)
    
    predictions = query.offset(skip).limit(limit).all()
    predictions = [PredictionResponse.model_validate(p) for p in predictions]
    return predictions


@router.get("/{prediction_id}", response_model=PredictionResponse)
async def get_prediction(
    prediction_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific prediction."""
    prediction = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    
    if not prediction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prediction not found"
        )
    
    return PredictionResponse.from_orm(prediction)


@router.patch("/{prediction_id}/status")
async def update_prediction_status(
    prediction_id: UUID,
    new_status: PredictionStatus,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update prediction status (e.g., PENDING -> ACCEPTED/REJECTED)."""
    prediction = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")
    
    prediction.status = new_status
    db.commit()
    db.refresh(prediction)
    
    return PredictionResponse.from_orm(prediction)


@router.delete("/{prediction_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_prediction(
    prediction_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a prediction."""
    prediction = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")
    
    db.delete(prediction)
    db.commit()
    
    return None
