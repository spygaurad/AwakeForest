# app/api/v1/endpoints/storage.py
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.security import get_current_user
from app.models.user import User
from app.services.storage_service import storage_service

router = APIRouter()

@router.get("/objects")
def list_objects(
    bucket: str = Query(..., description="Bucket name, e.g., 'geotiffs'"),
    prefix: str = Query("", description="Optional key prefix"),
    ext: Optional[str] = Query(None, description="Comma-separated extensions, e.g. 'tif,tiff'"),
    include_url: bool = Query(True, description="Attach presigned_url for each object"),
    current_user: User = Depends(get_current_user),
):
    """
    List objects in a bucket/prefix, filtered by extension if provided.
    Returns: [{ key, size_bytes, last_modified, presigned_url? }]
    """
    try:
        exts = None
        if ext:
            exts = {e.strip().lower().lstrip(".") for e in ext.split(",") if e.strip()}
        return storage_service.list_objects(
            bucket=bucket,
            prefix=prefix,
            extensions=exts,
            include_url=include_url,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"List objects failed: {str(e)}")

@router.get("/presign/get")
def presign_get(
    bucket: str = Query(...),
    key: str = Query(...),
    expires_in: int = Query(900, ge=60, le=24 * 3600),  # default 15 minutes
    current_user: User = Depends(get_current_user),
):
    """
    Return a presigned GET URL for an arbitrary bucket/key.
    TODO: Add org/project prefix authorization checks before presigning.
    """
    try:
        url = storage_service.presign_get_url(bucket=bucket, key=key, expires_in=expires_in)
        return {"url": url}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Presign failed: {str(e)}")