# app/api/routes/predictions.py

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, File, UploadFile, Query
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
from app.models.ml_model import MLModel, ModelType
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
from shapely.geometry import Point, Polygon as ShapelyPolygon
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
    expand_bbox: bool = True  # For segmentation mode

# ==================== Helper Functions ====================

async def process_dataset_item_inference(
    dataset_item_id: UUID,
    job_id: UUID,
    ml_model_id: UUID,
    ml_model_endpoint: str,
    ml_model_type: ModelType,
    tile_size: int = 800,
    stride: int = 400,
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.7,
    expand_bbox: bool = True
):
    """
    Process a single dataset item by:
    1. Reading tiles directly from COG in MinIO using s3:// paths
    2. Sending each tile to ML service endpoint (detection or segmentation)
    3. Storing predictions with masks (if segmentation) in database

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

                            # Add expand_bbox param for segmentation mode
                            if ml_model_type == ModelType.SEGMENTATION:
                                params['expand_bbox'] = expand_bbox

                            try:
                                # Call the ML endpoint (endpoint_url should be full URL like http://localhost:8000/segment/upload)
                                response = await client.post(
                                    ml_model_endpoint,
                                    files=files,
                                    params=params
                                )

                                if response.status_code != 200:
                                    logger.error(f"ML service error for tile {x},{y}: {response.text}")
                                    continue

                                response_data = response.json()

                                # Extract detections and masks based on model type
                                if ml_model_type == ModelType.SEGMENTATION:
                                    # Segmentation response has {detections: [], masks: [], ...}
                                    detections = response_data.get('detections', [])
                                    masks = response_data.get('masks', [])
                                else:
                                    # Detection response is just a list of detections
                                    detections = response_data
                                    masks = []

                            except Exception as e:
                                logger.error(f"Error calling ML service for tile {x},{y}: {e}")
                                continue
                            
                            # Transform detections to global coordinates and save
                            window_transform = src.window_transform(window)

                            for idx, det in enumerate(detections):
                                # Convert tile-local coordinates to geographic coordinates
                                lon, lat = rasterio.transform.xy(
                                    window_transform,
                                    det['center_y'],
                                    det['center_x'],
                                    offset='center'
                                )

                                # Default to Point geometry and properties
                                geometry = Point(lon, lat)
                                prediction_type = "point"
                                properties = {
                                    "width": det['width'],
                                    "height": det['height'],
                                    "tile_x": x,
                                    "tile_y": y,
                                    "local_center_x": det['center_x'],
                                    "local_center_y": det['center_y'],
                                    "item_name": det['item_name'],
                                    "bbox_xyxy": det.get('bbox_xyxy'),
                                    "bbox_xyxyn": det.get('bbox_xyxyn')
                                }

                                # If segmentation mode and we have a corresponding mask
                                if ml_model_type == ModelType.SEGMENTATION and idx < len(masks):
                                    mask_data = masks[idx]

                                    # Store mask RLE and additional segmentation data
                                    properties.update({
                                        "segmentation_rle": mask_data.get('rle'),
                                        "pixel_bbox": mask_data.get('bbox'),
                                        "mask_quality": mask_data.get('mask_quality'),
                                        "stability_score": mask_data.get('stability_score'),
                                        "mask_area": mask_data.get('area')
                                    })

                                    # Convert bbox to polygon geometry
                                    # bbox format: [x1, y1, x2, y2] in tile coordinates
                                    if mask_data.get('bbox'):
                                        bbox = mask_data['bbox']
                                        # Transform bbox corners to geographic coordinates
                                        nw_lon, nw_lat = rasterio.transform.xy(window_transform, bbox[1], bbox[0], offset='ul')
                                        ne_lon, ne_lat = rasterio.transform.xy(window_transform, bbox[1], bbox[2], offset='ul')
                                        se_lon, se_lat = rasterio.transform.xy(window_transform, bbox[3], bbox[2], offset='ul')
                                        sw_lon, sw_lat = rasterio.transform.xy(window_transform, bbox[3], bbox[0], offset='ul')

                                        # Create polygon from bbox
                                        polygon = ShapelyPolygon([
                                            (nw_lon, nw_lat),
                                            (ne_lon, ne_lat),
                                            (se_lon, se_lat),
                                            (sw_lon, sw_lat),
                                            (nw_lon, nw_lat)  # Close the ring
                                        ])
                                        geometry = polygon
                                        prediction_type = "polygon"

                                # Create prediction record
                                prediction = Prediction(
                                    geometry=from_shape(geometry, srid=4326),
                                    prediction_type=prediction_type,
                                    class_label=det['class_name'],
                                    confidence_score=det['confidence'],
                                    properties=properties,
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


# ==================== API Endpoints ====================

@router.post("/run-inference/{dataset_id}/{item_id}")
async def run_inference_on_geotiff_item(
    dataset_id: UUID,
    item_id: UUID,
    params: InferenceParams,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Run inference on a whole GeoTIFF image using sliding window patches.

    Processes the entire GeoTIFF with tile_size x tile_size patches and stride overlap.
    All detected objects/segments are stored in the database as predictions.

    Args:
        dataset_id: UUID of the dataset
        item_id: UUID of the dataset item (GeoTIFF image)
        params: InferenceParams with ml_model_id, project_id, tile_size, stride, etc.

    Returns:
        Job information and results
    """
    # Verify dataset exists
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Verify dataset item exists and belongs to dataset
    dataset_item = db.query(DatasetItem).filter(
        DatasetItem.id == item_id,
        DatasetItem.dataset_id == dataset_id
    ).first()

    if not dataset_item:
        raise HTTPException(status_code=404, detail="Dataset item not found in this dataset")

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
        dataset_item_id=item_id,
        job_id=job.id,
        ml_model_id=ml_model.id,
        ml_model_endpoint=ml_model.endpoint_url,
        ml_model_type=ml_model.model_type,
        tile_size=params.tile_size,
        stride=params.stride,
        conf_threshold=params.conf_threshold,
        iou_threshold=params.iou_threshold,
        expand_bbox=params.expand_bbox
    )

    # Get results
    with get_db_context() as fresh_db:
        job_item = fresh_db.query(JobItem).filter(
            JobItem.job_id == job.id,
            JobItem.dataset_item_id == item_id
        ).first()

        if job_item and job_item.result:
            return job_item.result

    return {"status": "completed", "job_id": str(job.id)}


@router.post("/run-inference/{dataset_id}/{item_id}/{patch_x}/{patch_y}")
async def run_inference_on_geotiff_patch(
    dataset_id: UUID,
    item_id: UUID,
    patch_x: int,
    patch_y: int,
    ml_model_id: UUID = Query(...),
    tile_size: int = Query(800),
    conf_threshold: float = Query(0.25),
    iou_threshold: float = Query(0.7),
    expand_bbox: bool = Query(True),
    save_to_db: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Run inference on a specific patch of a GeoTIFF image.

    Extracts a single tile_size x tile_size patch from the GeoTIFF at coordinates (patch_x, patch_y)
    and runs inference on it.

    Args:
        dataset_id: UUID of the dataset
        item_id: UUID of the dataset item (GeoTIFF image)
        patch_x: X pixel coordinate of the patch
        patch_y: Y pixel coordinate of the patch
        ml_model_id: ML model to use
        tile_size: Size of the patch (default: 800x800)
        conf_threshold: Confidence threshold (0.0-1.0)
        iou_threshold: IoU threshold for NMS (0.0-1.0)
        expand_bbox: Whether to expand bboxes for segmentation
        save_to_db: Whether to save predictions to database (default: False)

    Returns:
        Inference results (detections and masks if segmentation)
    """
    # Verify dataset exists
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Verify dataset item exists and belongs to dataset
    dataset_item = db.query(DatasetItem).filter(
        DatasetItem.id == item_id,
        DatasetItem.dataset_id == dataset_id
    ).first()

    if not dataset_item:
        raise HTTPException(status_code=404, detail="Dataset item not found in this dataset")

    # Verify ML model exists
    ml_model = db.query(MLModel).filter(MLModel.id == ml_model_id).first()
    if not ml_model:
        raise HTTPException(status_code=404, detail="ML model not found")

    try:
        # Parse bucket from dataset storage_path
        storage_path = dataset.storage_path
        if not storage_path.startswith("s3://"):
            raise ValueError("Invalid storage path")

        # Get bucket name
        bucket = storage_path[5:].split("/")[0]
        object_key = dataset_item.key

        # Construct S3 path
        s3_path = f"s3://{bucket}/{object_key}"

        logger.info(f"Reading patch ({patch_x}, {patch_y}) from {s3_path}")

        # Open COG and read specific patch
        with rasterio.open(s3_path) as src:
            image_width = src.width
            image_height = src.height

            # Validate patch coordinates
            if patch_x < 0 or patch_y < 0:
                raise HTTPException(status_code=400, detail="Patch coordinates must be non-negative")

            if patch_x >= image_width or patch_y >= image_height:
                raise HTTPException(
                    status_code=400,
                    detail=f"Patch coordinates out of bounds (image size: {image_width}x{image_height})"
                )

            # Read patch window
            window = Window(patch_x, patch_y, tile_size, tile_size)
            tile_data = src.read(window=window)

            # Handle different band configurations
            if tile_data.shape[0] >= 3:
                # RGB - transpose from (C, H, W) to (H, W, C)
                tile_rgb = np.transpose(tile_data[:3], (1, 2, 0))
            else:
                # Grayscale - replicate to 3 channels
                tile_rgb = np.stack([tile_data[0]] * 3, axis=-1)

            # Normalize if needed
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

            # Prepare request to ML service
            files = {
                'file': (f'patch_{patch_x}_{patch_y}.png', img_byte_arr, 'image/png')
            }
            params = {
                'conf_threshold': conf_threshold,
                'iou_threshold': iou_threshold
            }

            # Add expand_bbox param for segmentation mode
            if ml_model.model_type == ModelType.SEGMENTATION:
                params['expand_bbox'] = expand_bbox

            # Call ML service
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    ml_model.endpoint_url,
                    files=files,
                    params=params
                )

                if response.status_code != 200:
                    logger.error(f"ML service error: {response.text}")
                    raise HTTPException(
                        status_code=500,
                        detail=f"ML service error: {response.text}"
                    )

                response_data = response.json()

                # Extract detections and masks based on model type
                if ml_model.model_type == ModelType.SEGMENTATION:
                    detections = response_data.get('detections', [])
                    masks = response_data.get('masks', [])
                else:
                    detections = response_data
                    masks = []

            # Optionally save to database
            if save_to_db:
                # Create a job for tracking
                job = Job(
                    job_type=JobType.INFERENCE,
                    status=JobStatus.COMPLETED,
                    progress=100,
                    params={
                        "tile_size": tile_size,
                        "patch_x": patch_x,
                        "patch_y": patch_y,
                        "conf_threshold": conf_threshold,
                        "iou_threshold": iou_threshold,
                        "expand_bbox": expand_bbox,
                        "model_type": ml_model.model_type.value
                    },
                    ml_model_id=ml_model_id,
                    dataset_id=dataset_id,
                    project_id=dataset_item.dataset_id,  # Use dataset as project context
                    created_by=current_user.id,
                    started_at=datetime.utcnow(),
                    completed_at=datetime.utcnow()
                )
                db.add(job)
                db.commit()
                db.refresh(job)

                # Transform detections to global coordinates and save
                window_transform = src.window_transform(window)

                for idx, det in enumerate(detections):
                    # Convert tile-local coordinates to geographic coordinates
                    lon, lat = rasterio.transform.xy(
                        window_transform,
                        det['center_y'],
                        det['center_x'],
                        offset='center'
                    )

                    # Default to Point geometry and properties
                    geometry = Point(lon, lat)
                    prediction_type = "point"
                    properties = {
                        "width": det['width'],
                        "height": det['height'],
                        "tile_x": patch_x,
                        "tile_y": patch_y,
                        "local_center_x": det['center_x'],
                        "local_center_y": det['center_y'],
                        "item_name": det['item_name'],
                        "bbox_xyxy": det.get('bbox_xyxy'),
                        "bbox_xyxyn": det.get('bbox_xyxyn')
                    }

                    # If segmentation mode and we have a corresponding mask
                    if ml_model.model_type == ModelType.SEGMENTATION and idx < len(masks):
                        mask_data = masks[idx]

                        # Store mask RLE and additional segmentation data
                        properties.update({
                            "segmentation_rle": mask_data.get('rle'),
                            "pixel_bbox": mask_data.get('bbox'),
                            "mask_quality": mask_data.get('mask_quality'),
                            "stability_score": mask_data.get('stability_score'),
                            "mask_area": mask_data.get('area')
                        })

                        # Convert bbox to polygon geometry
                        if mask_data.get('bbox'):
                            bbox = mask_data['bbox']
                            # Transform bbox corners to geographic coordinates
                            nw_lon, nw_lat = rasterio.transform.xy(window_transform, bbox[1], bbox[0], offset='ul')
                            ne_lon, ne_lat = rasterio.transform.xy(window_transform, bbox[1], bbox[2], offset='ul')
                            se_lon, se_lat = rasterio.transform.xy(window_transform, bbox[3], bbox[2], offset='ul')
                            sw_lon, sw_lat = rasterio.transform.xy(window_transform, bbox[3], bbox[0], offset='ul')

                            # Create polygon from bbox
                            polygon = ShapelyPolygon([
                                (nw_lon, nw_lat),
                                (ne_lon, ne_lat),
                                (se_lon, se_lat),
                                (sw_lon, sw_lat),
                                (nw_lon, nw_lat)
                            ])
                            geometry = polygon
                            prediction_type = "polygon"

                    # Create prediction record
                    prediction = Prediction(
                        geometry=from_shape(geometry, srid=4326),
                        prediction_type=prediction_type,
                        class_label=det['class_name'],
                        confidence_score=det['confidence'],
                        properties=properties,
                        ml_model_id=ml_model_id,
                        dataset_id=dataset_id,
                        dataset_item_id=item_id,
                        job_id=job.id,
                        status=PredictionStatus.PENDING
                    )
                    db.add(prediction)

                db.commit()

            # Return result based on model type
            if ml_model.model_type == ModelType.SEGMENTATION:
                return {
                    "model_type": "segmentation",
                    "detections": detections,
                    "masks": masks,
                    "image_shape": response_data.get('image_shape'),
                    "processing_time_ms": response_data.get('processing_time_ms', 0),
                    "patch_coordinates": {"x": patch_x, "y": patch_y},
                    "saved_to_db": save_to_db
                }
            else:
                return {
                    "model_type": "detection",
                    "detections": detections,
                    "masks": [],
                    "image_shape": None,
                    "patch_coordinates": {"x": patch_x, "y": patch_y},
                    "saved_to_db": save_to_db
                }

    except rasterio.errors.RasterioIOError as e:
        logger.error(f"Error reading GeoTIFF: {e}")
        raise HTTPException(status_code=500, detail=f"Error reading GeoTIFF: {str(e)}")
    except httpx.HTTPError as e:
        logger.error(f"HTTP error calling ML service: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to call ML service: {str(e)}")
    except Exception as e:
        logger.error(f"Error processing patch: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing patch: {str(e)}")


@router.post("/run-inference/patch")
async def run_inference_on_patch(
    file: UploadFile = File(...),
    ml_model_id: UUID = Query(...),
    conf_threshold: float = Query(0.25),
    iou_threshold: float = Query(0.7),
    expand_bbox: bool = Query(True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Run inference on a single uploaded patch image (800x800).
    Returns predictions directly without storing in database.

    This is useful for quick testing and UI preview without creating jobs.

    Args:
        file: Image file (PNG, JPG, TIF)
        ml_model_id: ML model to use
        conf_threshold: Confidence threshold (0.0-1.0)
        iou_threshold: IoU threshold for NMS (0.0-1.0)
        expand_bbox: Whether to expand bboxes for segmentation

    Returns:
        For DETECTION models: List of detections with bboxes
        For SEGMENTATION models: {detections: [], masks: [], image_shape: [h, w]}
    """
    # Verify ML model exists
    ml_model = db.query(MLModel).filter(MLModel.id == ml_model_id).first()
    if not ml_model:
        raise HTTPException(status_code=404, detail="ML model not found")

    # Validate file type
    if not file.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.tif', '.tiff')):
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Use PNG, JPG, or TIF"
        )

    try:
        # Read file content
        content = await file.read()

        # Prepare request to ML service
        files = {
            'file': (file.filename, io.BytesIO(content), file.content_type)
        }
        params = {
            'conf_threshold': conf_threshold,
            'iou_threshold': iou_threshold
        }

        # Add expand_bbox param for segmentation mode
        if ml_model.model_type == ModelType.SEGMENTATION:
            params['expand_bbox'] = expand_bbox

        # Call ML service
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                ml_model.endpoint_url,
                files=files,
                params=params
            )

            if response.status_code != 200:
                logger.error(f"ML service error: {response.text}")
                raise HTTPException(
                    status_code=500,
                    detail=f"ML service error: {response.text}"
                )

            result = response.json()

        # Return result based on model type
        if ml_model.model_type == ModelType.SEGMENTATION:
            # Segmentation response: {detections: [], masks: [], image_shape: [h, w], ...}
            return {
                "model_type": "segmentation",
                "detections": result.get('detections', []),
                "masks": result.get('masks', []),
                "image_shape": result.get('image_shape'),
                "processing_time_ms": result.get('processing_time_ms', 0)
            }
        else:
            # Detection response: list of detections
            return {
                "model_type": "detection",
                "detections": result,
                "masks": [],
                "image_shape": None
            }

    except httpx.HTTPError as e:
        logger.error(f"HTTP error calling ML service: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to call ML service: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Error processing patch: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error processing patch: {str(e)}"
        )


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
