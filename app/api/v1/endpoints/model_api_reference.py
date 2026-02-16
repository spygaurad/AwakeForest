from fastapi import FastAPI, File, UploadFile, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os
import tempfile
import json
import numpy as np
import torch
import torchvision
from ultralytics import YOLO, SAM
from ultralytics.models.sam import SAM3Predictor, SAM3SemanticPredictor
from typing import List, Optional, Dict
import torch.nn.functional as F
from fastapi.middleware.gzip import GZipMiddleware
from pycocotools import mask as mask_utils


app = FastAPI(title="YOLO + SAM2/SAM3 Inference Service")

app.add_middleware(GZipMiddleware, minimum_size=1000)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load models
MODEL_PATH = "/home/prass25/projects/GreenMark/models/yolo11x-ortho.pt"
model = YOLO(MODEL_PATH)
MODEL_NAME = "yolo11x-ortho"

# SAM2 model
SAM2_MODEL_PATH = "/home/prass25/projects/GreenMark/models/sam2.1_b.pt"
sam2_model = SAM(SAM2_MODEL_PATH)
SAM2_MODEL_NAME = "sam2.1_b"

# SAM3 model (initialized lazily)
SAM3_MODEL_PATH = "/home/prass25/projects/GreenMark/models/sam3.pt"
BPE_PATH = "/home/prass25/projects/GreenMark/models/bpe_simple_vocab_16e6.txt.gz"
SAM3_MODEL_NAME = "sam3"

sam3_predictor = None


def get_sam3_predictor():
    """Lazily initialize SAM3 semantic predictor"""
    global sam3_predictor
    if sam3_predictor is None:
        overrides = dict(
            conf=0.25,
            task="segment",
            mode="predict",
            model=SAM3_MODEL_PATH,
            half=True,
            verbose=False,
        )
        sam3_predictor = SAM3SemanticPredictor(
            overrides=overrides,
            bpe_path=BPE_PATH,
        )
    return sam3_predictor

def mask_to_coco_rle(binary_mask: np.ndarray) -> dict:
    # COCO expects Fortran order arrays for RLE encode [web:21]
    rle = mask_utils.encode(np.asfortranarray(binary_mask.astype(np.uint8)))
    # rle["counts"] is bytes -> make JSON serializable [web:8]
    rle["counts"] = rle["counts"].decode("ascii")
    return rle

def binary_mask_to_uncompressed_rle(binary_mask: np.ndarray) -> dict:
    """
    Returns COCO-style uncompressed RLE:
      { "size": [h, w], "counts": [z0, o0, z1, o1, ...] }
    where counts alternate background/foreground runs and start with background [web:22].
    Mask is flattened in Fortran (column-major) order [web:43].
    """
    h, w = binary_mask.shape
    flat = binary_mask.astype(np.uint8).ravel(order="F")  # COCO expects this ordering [web:43]

    # Find run boundaries
    diff = np.diff(flat)
    run_starts = np.where(diff != 0)[0] + 1
    run_lengths = np.diff(np.concatenate(([0], run_starts, [flat.size])))

    # Ensure starts with background run (0). If first pixel is 1, prepend 0. [web:22]
    if flat.size > 0 and flat[0] == 1:
        run_lengths = np.concatenate(([0], run_lengths))

    return {"size": [h, w], "counts": run_lengths.astype(int).tolist()}

# Response models
class Detection(BaseModel):
    longitude: float
    latitude: float
    width: float
    height: float
    class_name: str
    item_name: str
    confidence: float
    x: float
    y: float
    center_x: float
    center_y: float
    class_id: int
    bbox_xyxy: List[float]
    bbox_xyxyn: Optional[List[float]] = None  # Normalized coordinates


# class MaskResult(BaseModel):
#     bbox: List[float]
#     class_name: str
#     item_name: str
#     confidence: float
#     segmentation: List[List[int]]
#     mask_quality: Optional[float] = None  # IoU prediction or quality score
#     stability_score: Optional[float] = None
#     area: Optional[int] = None

class UncompressedRLE(BaseModel):
    size: List[int]        # [h, w]
    counts: List[int]      # run lengths (starts with background run) [web:22]

class MaskResult(BaseModel):
    bbox: List[float]
    class_name: str
    item_name: str
    confidence: float
    rle: UncompressedRLE   # now JS-friendly
    mask_quality: Optional[float] = None
    stability_score: Optional[float] = None
    area: Optional[int] = None

class SegmentationResponse(BaseModel):
    detections: List[Detection]
    masks: List[MaskResult]
    image_shape: Optional[List[int]] = None
    processing_time_ms: Optional[float] = None


def expand_bbox_for_palm(bbox: List[float], expansion_factor: float = 0.15) -> List[float]:
    """Expand bounding box to capture palm tree boundaries better"""
    x1, y1, x2, y2 = bbox
    width = x2 - x1
    height = y2 - y1
    
    x_expand = width * expansion_factor
    y_expand = height * (expansion_factor * 1.5)
    
    return [
        max(0, x1 - x_expand),
        max(0, y1 - y_expand),
        x2 + x_expand,
        y2 + y_expand
    ]


def apply_nms(detections: List[dict], iou_threshold: float = 0.5) -> List[dict]:
    """Apply Non-Maximum Suppression to detections"""
    if not detections:
        return []
    
    # Extract boxes and scores
    boxes = torch.tensor(
        [[d['center_x'] - d['width']/2, 
          d['center_y'] - d['height']/2,
          d['center_x'] + d['width']/2,
          d['center_y'] + d['height']/2] for d in detections],
        dtype=torch.float32
    )
    scores = torch.tensor([d['confidence'] for d in detections], dtype=torch.float32)
    
    keep_indices = torchvision.ops.nms(boxes, scores, iou_threshold)
    
    return [detections[i] for i in keep_indices.numpy()]


def extract_masks_from_results(result, filtered_detections: List[dict], bboxes_xyxy: List[List[float]]) -> List[MaskResult]:
    """Extract segmentation masks from SAM/SAM3 results with ALL available outputs"""
    masks_response = []
    
    if result.masks is None or result.masks.data is None:
        return masks_response
    
    masks_data = result.masks.data.cpu().numpy()
    
    # Extract IoU predictions if available
    iou_preds = None
    if hasattr(result.masks, 'iou') and result.masks.iou is not None:
        iou_preds = result.masks.iou.cpu().numpy()
    
    # Extract stability scores if available
    stability_scores = None
    if hasattr(result.masks, 'stability_score') and result.masks.stability_score is not None:
        stability_scores = result.masks.stability_score.cpu().numpy()
    
    for i, mask in enumerate(masks_data):
        binary_mask = (mask > 0.5).astype(np.uint8)
        mask_area = int(np.sum(binary_mask))
        
        bbox = bboxes_xyxy[i] if i < len(bboxes_xyxy) else [0.0, 0.0, 0.0, 0.0]
        det = filtered_detections[i] if i < len(filtered_detections) else {}
        
        # Get quality metrics
        mask_quality = float(iou_preds[i]) if iou_preds is not None and i < len(iou_preds) else None
        stability = float(stability_scores[i]) if stability_scores is not None and i < len(stability_scores) else None
        
        # rle = mask_to_coco_rle(binary_mask)
        rle = binary_mask_to_uncompressed_rle(binary_mask)

        masks_response.append({
            "bbox": bbox,
            "class_name": det.get('class_name', f'object_{i}'),
            "item_name": det.get('item_name', f'object_{i}'),
            "confidence": det.get('confidence', 1.0),
            "rle": rle, #segmentation,
            "mask_quality": mask_quality,
            "stability_score": stability,
            "area": mask_area
        })
    
    return masks_response


@app.post("/predict/upload", response_model=List[Detection])
async def predict_uploaded_image(
    file: UploadFile = File(...),
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.7
):
    """Detect objects in uploaded image using YOLO with ALL model outputs"""
    if not file.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.tif', '.tiff')):
        raise HTTPException(status_code=400, detail="Invalid file type. Use PNG, JPG, or TIF")
    
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
            content = await file.read()
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        # Run YOLO detection
        results = model.predict(tmp_path, save=False, imgsz=800, conf=conf_threshold, iou=iou_threshold)
        
        detections = []
        for result in results:
            if result.boxes is not None and len(result.boxes.xyxy) > 0:
                img_height, img_width = result.orig_shape
                
                for i, box in enumerate(result.boxes.xyxy):
                    x1, y1, x2, y2 = map(float, box.tolist()[:4])
                    center_x = (x1 + x2) / 2
                    center_y = (y1 + y2) / 2
                    width = x2 - x1
                    height = y2 - y1
                    confidence = float(result.boxes.conf[i].item())
                    class_id = int(result.boxes.cls[i].item())
                    class_name = result.names[class_id]
                    
                    # Normalized coordinates
                    bbox_xyxyn = [
                        x1 / img_width,
                        y1 / img_height,
                        x2 / img_width,
                        y2 / img_height
                    ]
                    
                    detections.append({
                        "longitude": 0.0,
                        "latitude": 0.0,
                        "width": width,
                        "height": height,
                        "class_name": class_name,
                        "item_name": f"{class_name}_{i}",
                        "confidence": confidence,
                        "x": 0.0,
                        "y": 0.0,
                        "center_x": center_x,
                        "center_y": center_y,
                        "class_id": class_id,
                        "bbox_xyxy": [x1, y1, x2, y2],
                        "bbox_xyxyn": bbox_xyxyn
                    })
        
        # Apply NMS
        filtered = apply_nms(detections, iou_threshold)
        return filtered
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inference error: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@app.post("/segment/upload", response_model=SegmentationResponse)
async def segment_upload(
    file: UploadFile = File(...),
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.7,
    expand_bbox: bool = True
):
    """Run YOLO detection + SAM2 segmentation with ALL outputs"""
    if not file.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.tif', '.tiff')):
        raise HTTPException(status_code=400, detail="Invalid file type")
    
    tmp_path = None
    try:
        import time
        start_time = time.time()
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
            content = await file.read()
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        # Step 1: Run YOLO detection
        results = model.predict(tmp_path, save=False, imgsz=800, conf=conf_threshold, iou=iou_threshold)
        
        detections = []
        img_shape = None
        for result in results:
            img_shape = list(result.orig_shape)
            img_height, img_width = result.orig_shape
            
            if result.boxes is not None and len(result.boxes.xyxy) > 0:
                for i, box in enumerate(result.boxes.xyxy):
                    x1, y1, x2, y2 = map(float, box.tolist()[:4])
                    center_x = (x1 + x2) / 2
                    center_y = (y1 + y2) / 2
                    width = x2 - x1
                    height = y2 - y1
                    confidence = float(result.boxes.conf[i].item())
                    class_id = int(result.boxes.cls[i].item())
                    class_name = result.names[class_id]
                    
                    bbox_xyxyn = [
                        x1 / img_width,
                        y1 / img_height,
                        x2 / img_width,
                        y2 / img_height
                    ]
                    
                    detections.append({
                        "longitude": 0.0,
                        "latitude": 0.0,
                        "width": width,
                        "height": height,
                        "class_name": class_name,
                        "item_name": f"{class_name}_{i}",
                        "confidence": confidence,
                        "x": 0.0,
                        "y": 0.0,
                        "center_x": center_x,
                        "center_y": center_y,
                        "class_id": class_id,
                        "bbox_xyxy": [x1, y1, x2, y2],
                        "bbox_xyxyn": bbox_xyxyn
                    })
        
        # Step 2: Apply NMS
        filtered = apply_nms(detections, iou_threshold)
        
        if not filtered:
            return {
                "detections": [],
                "masks": [],
                "image_shape": img_shape,
                "processing_time_ms": (time.time() - start_time) * 1000
            }
        
        # Step 3: Prepare bboxes for SAM2
        boxes_xyxy = []
        for det in filtered:
            cx, cy = det['center_x'], det['center_y']
            w, h = det['width'], det['height']
            x1 = cx - w/2
            y1 = cy - h/2
            x2 = cx + w/2
            y2 = cy + h/2
            
            if expand_bbox:
                bbox = expand_bbox_for_palm([x1, y1, x2, y2])
            else:
                bbox = [x1, y1, x2, y2]
            
            boxes_xyxy.append(bbox)
        
        # Step 4: Run SAM2 segmentation
        sam2_results = sam2_model(tmp_path, bboxes=boxes_xyxy)
        
        # Step 5: Extract masks with ALL available outputs
        masks_response = extract_masks_from_results(sam2_results[0], filtered, boxes_xyxy)
        
        processing_time = (time.time() - start_time) * 1000
        
        return {
            "detections": filtered,
            "masks": masks_response,
            "image_shape": img_shape,
            "processing_time_ms": processing_time
            
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"SAM2 segmentation error: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@app.post("/segment/sam3/multimodal", response_model=SegmentationResponse)
async def segment_sam3_multimodal(
    file: UploadFile = File(...),
    text_prompt: str = Query(..., description="Text concept, e.g., 'palm tree'"),
    bboxes: str = Query(..., description="JSON array of exemplar bboxes [[x1,y1,x2,y2], ...]")
):
    """Run SAM3 using both Text and Bbox exemplars for high-precision matching"""
    if not file.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.tif', '.tiff')):
        raise HTTPException(status_code=400, detail="Invalid file type")
    
    try:
        bbox_list = json.loads(bboxes)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid bboxes JSON format")
    
    tmp_path = None
    try:
        import time
        start_time = time.time()
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
            content = await file.read()
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        # 1. Initialize Predictor
        predictor = get_sam3_predictor()
        
        # 2. Combined High-Level Call
        # Passing both 'text' and 'bboxes' allows SAM3 to fuse these prompts.
        # This solves the 'Mask size mismatch' as the wrapper handles resizing.
        results = predictor(
            source=tmp_path, 
            text=[text_prompt], 
            bboxes=bbox_list, 
            save=False
        )
        
        if not results:
             return {"detections": [], "masks": [], "image_shape": None, "processing_time_ms": 0}

        result = results[0]
        img_shape = list(result.orig_shape)
        
        # 3. Parse Detections
        processed_detections = []
        bboxes_xyxy = []
        
        if result.boxes is not None:
            for i in range(len(result.boxes)):
                box = result.boxes[i]
                coords = box.xyxy[0].tolist()
                
                processed_detections.append({
                    "longitude": 0.0,
                    "latitude": 0.0,
                    "width": coords[2] - coords[0],
                    "height": coords[3] - coords[1],
                    "class_name": text_prompt,
                    "item_name": f"{text_prompt}_{i}",
                    "confidence": float(box.conf[0].item()) if box.conf is not None else 1.0,
                    "x": 0.0,
                    "y": 0.0,
                    "center_x": (coords[0] + coords[2]) / 2,
                    "center_y": (coords[1] + coords[3]) / 2,
                    "class_id": 0,
                    "bbox_xyxy": coords,
                })
                bboxes_xyxy.append(coords)

        # 4. Use your existing extract_masks_from_results utility
        masks_response = extract_masks_from_results(result, processed_detections, bboxes_xyxy)
        
        return {
            "detections": processed_detections,
            "masks": masks_response,
            "image_shape": img_shape,
            "processing_time_ms": (time.time() - start_time) * 1000
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"SAM3 Multimodal error: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)

@app.post("/segment/sam3/text", response_model=SegmentationResponse)
async def segment_sam3_text(
    file: UploadFile = File(...),
    text_prompts: List[str] = Query(...)
):
    """Run SAM3 semantic segmentation with text prompts using High-Level API"""
    if not file.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.tif', '.tiff')):
        raise HTTPException(status_code=400, detail="Invalid file type")
    
    if not text_prompts:
        raise HTTPException(status_code=400, detail="At least one text prompt required")
    
    tmp_path = None
    try:
        import time
        start_time = time.time()
        
        # Save uploaded file
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
            content = await file.read()
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        # 1. Use the high-level call (similar to how you called sam2_model)
        # This handles image loading, text encoding, and MASK RESIZING internally.
        predictor = get_sam3_predictor()
        sam3_results = predictor(source=tmp_path, text=text_prompts, save=False)
        
        if not sam3_results or len(sam3_results) == 0:
            return {"detections": [], "masks": [], "image_shape": None, "processing_time_ms": 0}

        result = sam3_results[0]
        img_shape = list(result.orig_shape)
        
        # 2. Build a "filtered" list to satisfy your extract_masks_from_results function
        # SAM3 creates detections automatically based on the text prompts
        processed_detections = []
        bboxes_for_masks = []
        
        if result.boxes is not None:
            for i in range(len(result.boxes)):
                box = result.boxes[i]
                coords = box.xyxy[0].tolist() # [x1, y1, x2, y2]
                
                # Get class name based on the class ID SAM3 assigned to the prompt
                class_id = int(box.cls[0].item())
                label = text_prompts[class_id] if class_id < len(text_prompts) else "object"
                
                det_dict = {
                    "longitude": 0.0,
                    "latitude": 0.0,
                    "width": coords[2] - coords[0],
                    "height": coords[3] - coords[1],
                    "class_name": label,
                    "item_name": f"{label}_{i}",
                    "confidence": float(box.conf[0].item()),
                    "x": 0.0,
                    "y": 0.0,
                    "center_x": (coords[0] + coords[2]) / 2,
                    "center_y": (coords[1] + coords[3]) / 2,
                    "class_id": class_id,
                    "bbox_xyxy": coords,
                }
                processed_detections.append(det_dict)
                bboxes_for_masks.append(coords)

        # 3. Extract masks using your utility (now sizes will match!)
        masks_response = extract_masks_from_results(result, processed_detections, bboxes_for_masks)
        
        processing_time = (time.time() - start_time) * 1000
        
        # Add this logging:
        print("\n=== SAM3 MASK DEBUG ===")
        print(f"Masks count: {len(masks_response)}")
        # if masks_response:
        #     first = masks_response[0]
        #     seg = first['rle']
        #     print(f"Segmentation type: {type(seg)}")
        #     print(f"Is string? {isinstance(seg, str)}")
        #     print(f"Is list? {isinstance(seg, list)}")
        #     if isinstance(seg, list):
        #         print(f"Shape: {len(seg)} rows x {len(seg[0]) if seg else 0} cols")
        #         print(f"First row sample: {seg[0][:10]}")
        # print("======================\n")

        return {
            "detections": processed_detections,
            "masks": masks_response,
            "image_shape": img_shape,
            "processing_time_ms": processing_time
        }
        
    except Exception as e:
        # Detailed error logging for debugging
        print(f"SAM3 Error Details: {str(e)}")
        raise HTTPException(status_code=500, detail=f"SAM3 text segmentation error: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@app.post("/segment/sam3/bbox", response_model=SegmentationResponse)
async def segment_sam3_bbox(
    file: UploadFile = File(...),
    bboxes: str = Query(..., description="JSON string of bboxes [[x1,y1,x2,y2], ...]")
):
    """Run SAM3 segmentation with user-provided bbox prompts (High-Level API)"""
    if not file.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.tif', '.tiff')):
        raise HTTPException(status_code=400, detail="Invalid file type")
    
    try:
        bbox_list = json.loads(bboxes)
        if not bbox_list or not isinstance(bbox_list, list):
            raise ValueError("Bboxes must be a list of lists")
    except (json.JSONDecodeError, ValueError) as e:
        raise HTTPException(status_code=400, detail=f"Invalid format: {str(e)}")
    
    tmp_path = None
    try:
        import time
        start_time = time.time()
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
            content = await file.read()
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        # 1. Initialize Predictor
        predictor = get_sam3_predictor()
        
        # 2. Use High-Level Call (Automatic resizing & post-processing)
        # We pass source and bboxes directly to the predictor object
        # SAM3 will treat these as 'exemplars' to find and segment the objects
        sam3_results = predictor(source=tmp_path, bboxes=bbox_list, save=False)
        
        if not sam3_results:
             return {"detections": [], "masks": [], "image_shape": None, "processing_time_ms": 0}

        result = sam3_results[0]
        img_shape = list(result.orig_shape)
        
        # 3. Process detections and masks using the Results object
        processed_detections = []
        bboxes_for_masks = []
        
        if result.boxes is not None:
            for i in range(len(result.boxes)):
                box = result.boxes[i]
                coords = box.xyxy[0].tolist()  # [x1, y1, x2, y2]
                
                det_dict = {
                    "longitude": 0.0,
                    "latitude": 0.0,
                    "width": coords[2] - coords[0],
                    "height": coords[3] - coords[1],
                    "class_name": f"object_{i}",
                    "item_name": f"sam3_bbox_{i}",
                    "confidence": float(box.conf[0].item()) if box.conf is not None else 1.0,
                    "x": 0.0,
                    "y": 0.0,
                    "center_x": (coords[0] + coords[2]) / 2,
                    "center_y": (coords[1] + coords[3]) / 2,
                    "class_id": 0,
                    "bbox_xyxy": coords,
                }
                processed_detections.append(det_dict)
                bboxes_for_masks.append(coords)

        # 4. Use your existing extract utility (it will now work because sizes match!)
        masks_response = extract_masks_from_results(result, processed_detections, bboxes_for_masks)
        
        return {
            "detections": processed_detections,
            "masks": masks_response,
            "image_shape": img_shape,
            "processing_time_ms": (time.time() - start_time) * 1000
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"SAM3 error: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)

@app.get("/")
async def root():
    return {
        "status": "online",
        "model": MODEL_NAME,
        "sam2_model": SAM2_MODEL_NAME,
        "sam3_model": SAM3_MODEL_NAME,
        "endpoints": {
            "/predict/upload": "YOLO detection only",
            "/segment/upload": "YOLO + SAM2 segmentation",
            "/segment/sam3/upload": "YOLO + SAM3 bbox segmentation",
            "/segment/sam3/text": "SAM3 text segmentation"
        }
    }
