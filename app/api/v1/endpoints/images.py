from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
import uuid
from datetime import datetime
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.storage import s3_storage
from app.models.user import User
from app.models.image import Image
from app.models.project import Project
from app.schemas.image import ImageResponse, ImageWithUrl, ImageUploadResponse
from app.config import settings

router = APIRouter(prefix="/images", tags=["Images"])


@router.post("", response_model=ImageUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_image(
    file: UploadFile = File(...),
    project_id: int = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Upload an image file to S3 and create database record."""
    # Verify project exists and user owns it
    if project_id:
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.owner_id == current_user.id
        ).first()
        
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found"
            )
    
    # Read file
    file_content = await file.read()
    file_size = len(file_content)
    
    # Check file size
    if file_size > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Max size: {settings.MAX_UPLOAD_SIZE} bytes"
        )
    
    # Generate unique S3 key
    file_extension = file.filename.split('.')[-1] if '.' in file.filename else 'tif'
    s3_key = f"images/{current_user.id}/{uuid.uuid4()}.{file_extension}"
    
    # Upload to S3
    content_type = file.content_type or "image/tiff"
    success = s3_storage.upload_file(file_content, s3_key, content_type)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload file to storage"
        )
    
    # Create database record
    new_image = Image(
        project_id=project_id,
        uploaded_by=current_user.id,
        filename=file.filename,
        s3_key=s3_key,
        file_size=file_size
    )
    
    db.add(new_image)
    db.commit()
    db.refresh(new_image)
    
    return ImageUploadResponse(
        id=new_image.id,
        filename=new_image.filename,
        s3_key=new_image.s3_key,
        message="Image uploaded successfully"
    )


@router.get("", response_model=List[ImageResponse])
async def list_images(
    project_id: int = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 100
):
    """List images, optionally filtered by project."""
    query = db.query(Image).filter(Image.uploaded_by == current_user.id)
    
    if project_id:
        # Verify project ownership
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.owner_id == current_user.id
        ).first()
        
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found"
            )
        
        query = query.filter(Image.project_id == project_id)
    
    images = query.offset(skip).limit(limit).all()
    return images


@router.get("/{image_id}", response_model=ImageWithUrl)
async def get_image(
    image_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    include_url: bool = True
):
    """Get a specific image with optional presigned URL."""
    image = db.query(Image).filter(
        Image.id == image_id,
        Image.uploaded_by == current_user.id
    ).first()
    
    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found"
        )
    
    # Convert to response model
    image_dict = ImageWithUrl.model_validate(image).model_dump()
    
    # Add presigned URL if requested
    if include_url:
        presigned_url = s3_storage.generate_presigned_url(image.s3_key)
        image_dict['presigned_url'] = presigned_url
    
    return ImageWithUrl(**image_dict)


@router.delete("/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_image(
    image_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete an image and its S3 file."""
    image = db.query(Image).filter(
        Image.id == image_id,
        Image.uploaded_by == current_user.id
    ).first()
    
    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found"
        )
    
    # Delete from S3
    s3_storage.delete_file(image.s3_key)
    
    # Delete from database
    db.delete(image)
    db.commit()
    
    return None
