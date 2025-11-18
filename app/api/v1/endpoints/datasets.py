# app/api/routes/datasets.py

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Tuple, Iterable, Dict, Any

import boto3
from botocore.client import Config

from app.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.dataset import Dataset, DatasetStatus
from app.models.dataset_item import DatasetItem
from app.models.organization import OrganizationMember
from app.schemas.dataset import (
    DatasetCreate,
    DatasetResponse,
    DatasetUploadInit,
    DatasetUploadFinalize,
    DatasetItemResponse,
)
from app.services.storage_service import storage_service

router = APIRouter()

# ---------- S3 / MinIO client via central settings ----------
s3 = boto3.client(
    "s3",
    endpoint_url=settings.AWS_ENDPOINT_URL,  # e.g. http://localhost:9000 for MinIO; None for AWS
    aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
    aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
    region_name=settings.AWS_REGION,
    config=Config(signature_version="s3v4"),
)

# ---------- Helpers ----------

def parse_s3_url(url: str) -> Tuple[str, str]:
    """
    Parse 's3://bucket/some/prefix/' into (bucket, 'some/prefix/').
    Returns prefix with trailing '/' (or '' if none).
    """
    if not url.startswith("s3://"):
        raise ValueError("storage_path must start with s3://")
    rest = url[len("s3://") :]
    parts = rest.split("/", 1)
    bucket = parts[0].strip()
    if not bucket:
        raise ValueError("storage_path missing bucket name (s3://<bucket>/...)")
    prefix = ""
    if len(parts) == 2:
        prefix = parts[1].strip()
    if prefix and not prefix.endswith("/"):
        prefix += "/"
    return bucket, prefix


def assert_bucket_accessible(bucket: str) -> None:
    try:
        s3.head_bucket(Bucket=bucket)
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Bucket not accessible or does not exist: {bucket}. {e}",
        )


def list_objects_paginated(bucket: str, prefix: str) -> Iterable[Dict[str, Any]]:
    """
    Yield objects under bucket/prefix using paginator. Skips directory markers (keys ending in '/').
    """
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if key.endswith("/"):
                continue
            yield obj


def upsert_dataset_items_for_prefix(
    db: Session,
    dataset: Dataset,
    bucket: str,
    prefix: str,
    batch_size: int = 500,
) -> int:
    """
    Create DatasetItem rows for all S3 objects under bucket/prefix for 'dataset'.
    Idempotent: skips keys already present for this dataset.
    Returns count of inserted items.
    """
    # Collect existing keys for this dataset to avoid duplicates
    existing_keys = {
        k
        for (k,) in db.query(DatasetItem.key)
        .filter(DatasetItem.dataset_id == dataset.id)
        .all()
    }

    to_add: List[DatasetItem] = []
    inserted = 0

    for obj in list_objects_paginated(bucket, prefix):
        object_key = obj["Key"]
        if object_key in existing_keys:
            continue

        size_bytes = int(obj.get("Size", 0))
        etag = (obj.get("ETag") or "").strip('"')
        uri = f"s3://{bucket}/{object_key}"

        # Build ORM object (adjust field names to your model)
        item = DatasetItem(
            dataset_id=dataset.id,
            key=object_key,  # <-- e.g. rename to 'key' or 'path' if your model differs
            uri=uri,                # <-- drop if you don't store this
            size_bytes=size_bytes,  # <-- rename to 'size' if needed
            mime_type="image/tiff",              # <-- drop if you don't track etag
            meta=None,      # <-- set via head_object if you track it (slower)
        )
        to_add.append(item)

        if len(to_add) >= batch_size:
            db.add_all(to_add)
            db.commit()
            inserted += len(to_add)
            to_add.clear()

    if to_add:
        db.add_all(to_add)
        db.commit()
        inserted += len(to_add)

    return inserted


# ---------- Routes ----------

@router.post("", response_model=DatasetResponse)
def create_dataset(
    dataset_data: DatasetCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Create a new dataset and immediately index existing objects under storage_path into DatasetItem.
    storage_path must be like: s3://<bucket>/<prefix>/
    """
    # Organization membership check
    member = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == dataset_data.organization_id,
            OrganizationMember.user_id == current_user.id,
        )
        .first()
    )
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this organization")

    # Normalize + validate storage_path
    storage_path = dataset_data.storage_path.strip()
    if not storage_path.startswith("s3://"):
        raise HTTPException(status_code=400, detail="storage_path must start with s3://")
    if not storage_path.endswith("/"):
        storage_path += "/"

    # Parse + verify bucket
    try:
        bucket, prefix = parse_s3_url(storage_path)
        assert_bucket_accessible(bucket)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    # Create dataset
    dataset = Dataset(
        name=dataset_data.name,
        description=dataset_data.description,
        storage_path=storage_path,
        status=DatasetStatus.PENDING,
        organization_id=dataset_data.organization_id,
        uploaded_by=current_user.id,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    # Index existing objects to DatasetItem
    try:
        inserted = upsert_dataset_items_for_prefix(db, dataset, bucket, prefix)
        # Optionally bump status if anything found
        if inserted > 0 and getattr(DatasetStatus, "READY", None):
            dataset.status = DatasetStatus.READY
            db.add(dataset)
            db.commit()
            db.refresh(dataset)
    except HTTPException:
        raise
    except Exception as e:
        # Dataset is created; indexing failed — surface a clear message
        raise HTTPException(
            status_code=500,
            detail=f"Dataset created but indexing failed: {e}",
        )

    return dataset


@router.post("/upload/init")
def initialize_upload(
    upload_data: DatasetUploadInit,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Initialize file upload and get presigned URL."""
    dataset = db.query(Dataset).filter(Dataset.id == upload_data.dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    member = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == dataset.organization_id,
            OrganizationMember.user_id == current_user.id,
        )
        .first()
    )
    if not member:
        raise HTTPException(status_code=403, detail="Access denied")

    try:
        upload_url, item_id = storage_service.generate_upload_url(
            dataset_id=upload_data.dataset_id,
            item_key=upload_data.item_key,
            db=db,
        )
        return {"upload_url": upload_url, "dataset_item_id": str(item_id)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload/finalize")
def finalize_upload(
    finalize_data: DatasetUploadFinalize,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Finalize file upload after client completes upload."""
    try:
        verified = storage_service.verify_upload(
            dataset_item_id=finalize_data.dataset_item_id, db=db
        )
        if not verified:
            raise HTTPException(status_code=400, detail="Upload verification failed")
        return {"message": "Upload completed successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("", response_model=List[DatasetResponse])
def list_datasets(
    organization_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List datasets user can access."""
    if organization_id:
        member = (
            db.query(OrganizationMember)
            .filter(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.user_id == current_user.id,
            )
            .first()
        )
        if not member:
            raise HTTPException(status_code=403, detail="Access denied")

        datasets = (
            db.query(Dataset).filter(Dataset.organization_id == organization_id).all()
        )
    else:
        memberships = (
            db.query(OrganizationMember)
            .filter(OrganizationMember.user_id == current_user.id)
            .all()
        )
        org_ids = [m.organization_id for m in memberships]
        if not org_ids:
            return []
        datasets = db.query(Dataset).filter(Dataset.organization_id.in_(org_ids)).all()

    return datasets


@router.get("/{dataset_id}", response_model=DatasetResponse)
def get_dataset(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get dataset by ID (with access check)."""
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    member = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == dataset.organization_id,
            OrganizationMember.user_id == current_user.id,
        )
        .first()
    )
    if not member:
        raise HTTPException(status_code=403, detail="Access denied")

    return dataset


@router.get("/{dataset_id}/items", response_model=List[DatasetItemResponse])
def list_dataset_items(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List items of a dataset (DB view)."""
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    member = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == dataset.organization_id,
            OrganizationMember.user_id == current_user.id,
        )
        .first()
    )
    if not member:
        raise HTTPException(status_code=403, detail="Access denied")

    items = (
        db.query(DatasetItem)
        .filter(DatasetItem.dataset_id == dataset_id)
        .order_by(DatasetItem.created_at.desc())
        .all()
    )
    return items