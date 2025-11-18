import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from typing import Optional
from datetime import timedelta
import logging

from app.config import settings

logger = logging.getLogger(__name__)


class StorageClient:
    """S3/MinIO storage client wrapper"""
    
    def __init__(self):
        """Initialize S3/MinIO client based on environment"""
        self.client = self._create_client()
        self.bucket_name = self._get_bucket_name()
    
    def _create_client(self):
        """Create boto3 client for S3 or MinIO"""
        config = Config(signature_version='s3v4')
        
        client_kwargs = {
            'service_name': 's3',
            'aws_access_key_id': settings.AWS_ACCESS_KEY_ID,
            'aws_secret_access_key': settings.AWS_SECRET_ACCESS_KEY,
            'region_name': settings.AWS_REGION,
            'config': config
        }
        
        # MinIO specific configuration
        if settings.AWS_ENDPOINT_URL:
            client_kwargs['endpoint_url'] = settings.AWS_ENDPOINT_URL
        
        return boto3.client(**client_kwargs)
    
    def _get_bucket_name(self) -> str:
        """Get bucket name based on environment"""
        # For now, use a default bucket name
        # You can make this configurable in settings later
        return "geotiffs"
    
    def generate_presigned_upload_url(
        self,
        object_key: str,
        expiration: int = 900  # 15 minutes
    ) -> str:
        """Generate presigned URL for uploading a file"""
        try:
            url = self.client.generate_presigned_url(
                'put_object',
                Params={
                    'Bucket': self.bucket_name,
                    'Key': object_key,
                    'ContentType': 'image/tiff'
                },
                ExpiresIn=expiration
            )
            return url
        except ClientError as e:
            logger.error(f"Error generating presigned upload URL: {e}")
            raise
    
    def generate_presigned_download_url(
        self,
        object_key: str,
        expiration: int = 3600  # 1 hour
    ) -> str:
        """Generate presigned URL for downloading a file"""
        try:
            url = self.client.generate_presigned_url(
                'get_object',
                Params={
                    'Bucket': self.bucket_name,
                    'Key': object_key
                },
                ExpiresIn=expiration
            )
            return url
        except ClientError as e:
            logger.error(f"Error generating presigned download URL: {e}")
            raise
    
    def check_file_exists(self, object_key: str) -> bool:
        """Check if a file exists in storage"""
        try:
            self.client.head_object(Bucket=self.bucket_name, Key=object_key)
            return True
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                return False
            logger.error(f"Error checking file existence: {e}")
            raise
    
    def get_file_size(self, object_key: str) -> Optional[int]:
        """Get file size in bytes"""
        try:
            response = self.client.head_object(Bucket=self.bucket_name, Key=object_key)
            return response['ContentLength']
        except ClientError as e:
            logger.error(f"Error getting file size: {e}")
            return None
    
    def delete_file(self, object_key: str) -> bool:
        """Delete a file from storage"""
        try:
            self.client.delete_object(Bucket=self.bucket_name, Key=object_key)
            return True
        except ClientError as e:
            logger.error(f"Error deleting file: {e}")
            return False
    
    def list_files(self, prefix: str = "") -> list:
        """List files with a given prefix"""
        try:
            response = self.client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=prefix
            )
            if 'Contents' in response:
                return [obj['Key'] for obj in response['Contents']]
            return []
        except ClientError as e:
            logger.error(f"Error listing files: {e}")
            return []
    
    def get_s3_uri(self, object_key: str) -> str:
        """Get S3 URI for a file"""
        return f"s3://{self.bucket_name}/{object_key}"


# Singleton instance
storage_client = StorageClient()