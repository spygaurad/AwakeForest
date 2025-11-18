# app/services/storage_service.py
from typing import Tuple, Optional, Set, List, Dict
from uuid import UUID
from sqlalchemy.orm import Session
from datetime import datetime
import os

import boto3
from botocore.client import Config

from app.core.storage import storage_client
from app.models.dataset import Dataset, DatasetStatus
from app.models.dataset_item import DatasetItem


class StorageService:
    """Service for handling storage operations"""

    def __init__(self) -> None:
        """
        Create a direct S3 client for listing/presigning. This coexists with your
        existing storage_client abstraction (used for uploads, size checks, etc.).
        """
        endpoint_url = os.getenv("AWS_ENDPOINT_URL")  # e.g., http://127.0.0.1:9100
        region = os.getenv("AWS_REGION", "us-east-1")
        access_key = os.getenv("AWS_ACCESS_KEY_ID")
        secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")

        # MinIO usually runs without SSL locally
        use_ssl = str(os.getenv("AWS_USE_SSL", "false")).lower() == "true"

        self._s3 = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
            use_ssl=use_ssl,
            config=Config(signature_version="s3v4"),
        )

    @staticmethod
    def generate_upload_url(
        dataset_id: UUID,
        item_key: str,
        db: Session
    ) -> Tuple[str, UUID]:
        """
        Generate presigned upload URL and create pending dataset item

        Returns:
            Tuple of (presigned_url, dataset_item_id)
        """
        # Check if dataset exists
        dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not dataset:
            raise ValueError("Dataset not found")

        # Create dataset item record
        dataset_item = DatasetItem(
            dataset_id=dataset_id,
            key=item_key,
            uri=storage_client.get_s3_uri(item_key),
            mime_type ="image/tiff"
        )
        db.add(dataset_item)
        db.commit()
        db.refresh(dataset_item)

        # Generate presigned URL (PUT)
        upload_url = storage_client.generate_presigned_upload_url(item_key)
        return upload_url, dataset_item.id

    @staticmethod
    def verify_upload(
        dataset_item_id: UUID,
        db: Session
    ) -> bool:
        """
        Verify that file was uploaded successfully
        """
        dataset_item = db.query(DatasetItem).filter(DatasetItem.id == dataset_item_id).first()
        if not dataset_item:
            raise ValueError("Dataset item not found")

        # Check if file exists in storage
        exists = storage_client.check_file_exists(dataset_item.key)

        if exists:
            # Update file size
            size = storage_client.get_file_size(dataset_item.key)
            dataset_item.size_bytes = size
            dataset_item.updated_at = datetime.utcnow()
            db.commit()

        return exists

    @staticmethod
    def get_download_url(item_key: str, expiration: int = 3600) -> str:
        """Generate presigned download URL (GET) via storage_client"""
        return storage_client.generate_presigned_download_url(item_key, expiration)

    @staticmethod
    def delete_dataset_item(dataset_item_id: UUID, db: Session) -> bool:
        """Delete dataset item from storage and database"""
        dataset_item = db.query(DatasetItem).filter(DatasetItem.id == dataset_item_id).first()
        if not dataset_item:
            return False

        # Delete from storage
        storage_client.delete_file(dataset_item.key)

        # Delete from database
        db.delete(dataset_item)
        db.commit()

        return True


    @staticmethod
    def _keep_ext(key: str, extensions: Optional[Set[str]]) -> bool:
        if not extensions:
            return True
        lower = key.lower()
        return any(lower.endswith(f".{ext}") for ext in extensions)

    def list_objects(
        self,
        bucket: str,
        prefix: str = "",
        extensions: Optional[Set[str]] = None,
        include_url: bool = True,
        url_expires_seconds: int = 900,
    ) -> List[Dict]:
        """
        List objects in a bucket/prefix (MinIO/S3), optionally filter by extensions.
        Returns: [{ key, size_bytes, last_modified, presigned_url? }] sorted by key.
        """
        paginator = self._s3.get_paginator("list_objects_v2")
        page_it = paginator.paginate(Bucket=bucket, Prefix=prefix)

        out: List[Dict] = []
        for page in page_it:
            for obj in page.get("Contents", []) or []:
                key = obj["Key"]
                if not self._keep_ext(key, extensions):
                    continue

                row = {
                    "key": key,
                    "size_bytes": int(obj.get("Size", 0)),
                    "last_modified": obj.get("LastModified").isoformat() if obj.get("LastModified") else None,
                }
                if include_url:
                    url = self._s3.generate_presigned_url(
                        "get_object",
                        Params={"Bucket": bucket, "Key": key},
                        ExpiresIn=url_expires_seconds,
                    )
                    row["presigned_url"] = url
                out.append(row)

        out.sort(key=lambda r: r["key"])
        return out

    def presign_get_url(self, bucket: str, key: str, expires_in: int = 900) -> str:
        """
        Presign a GET URL for any object by bucket/key.
        Prefer this when you have bucket+key; otherwise use get_download_url(item_key).
        """
        return self._s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expires_in,
        )


storage_service = StorageService()
