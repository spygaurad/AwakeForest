from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from typing import List

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.project import Project, ProjectDataset
from app.models.organization import OrganizationMember
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate
from app.schemas.dataset import DatasetResponse, DatasetItemResponse
from app.models.dataset import Dataset
from app.models.dataset_item import DatasetItem  


router = APIRouter()


@router.post("", response_model=ProjectResponse)
def create_project(
    project_data: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new project"""
    # Check if user is member of organization
    member = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == project_data.organization_id,
        OrganizationMember.user_id == current_user.id
    ).first()
    
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this organization")
    
    project = Project(
        name=project_data.name,
        description=project_data.description,
        organization_id=project_data.organization_id,
        created_by=current_user.id
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    
    return project


@router.get("", response_model=List[ProjectResponse])
def list_projects(
    organization_id: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List projects"""
    query = db.query(Project)
    
    if organization_id:
        # Check membership
        member = db.query(OrganizationMember).filter(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == current_user.id
        ).first()
        
        if not member:
            raise HTTPException(status_code=403, detail="Not a member of this organization")
        
        query = query.filter(Project.organization_id == organization_id)
    else:
        # Get all orgs user is member of
        memberships = db.query(OrganizationMember).filter(
            OrganizationMember.user_id == current_user.id
        ).all()
        org_ids = [m.organization_id for m in memberships]
        query = query.filter(Project.organization_id.in_(org_ids))
    
    return query.all()


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get project by ID"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Check if user has access
    member = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == project.organization_id,
        OrganizationMember.user_id == current_user.id
    ).first()
    
    if not member:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str,
    project_data: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update project"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Check if user has access
    member = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == project.organization_id,
        OrganizationMember.user_id == current_user.id
    ).first()
    
    if not member:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if project_data.name:
        project.name = project_data.name
    if project_data.description is not None:
        project.description = project_data.description
    
    db.commit()
    db.refresh(project)
    
    return project


@router.delete("/{project_id}")
def delete_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete project"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Check if user is owner
    if project.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Only project owner can delete")
    
    db.delete(project)
    db.commit()
    
    return {"message": "Project deleted successfully"}

@router.get("/{project_id}/datasets", response_model=List[DatasetResponse])
def list_project_datasets(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List datasets linked to a project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Access check (org membership)
    member = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == project.organization_id,
        OrganizationMember.user_id == current_user.id,
    ).first()
    if not member:
        raise HTTPException(status_code=403, detail="Access denied")

    datasets = (
        db.query(Dataset)
        .join(ProjectDataset, ProjectDataset.dataset_id == Dataset.id)
        .filter(ProjectDataset.project_id == project_id)
        .all()
    )
    return datasets


@router.post("/{project_id}/datasets")
def link_dataset_to_project(
    project_id: str,
    payload: dict = Body(...),  # expects {"dataset_id": "<uuid>"}
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Link an existing dataset to a project."""
    dataset_id = payload.get("dataset_id")
    if not dataset_id:
        raise HTTPException(status_code=422, detail="dataset_id is required")

    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Access: must be member of the same org
    member = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == project.organization_id,
        OrganizationMember.user_id == current_user.id,
    ).first()
    if not member:
        raise HTTPException(status_code=403, detail="Access denied")

    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    if dataset.organization_id != project.organization_id:
        raise HTTPException(status_code=403, detail="Dataset belongs to a different organization")

    # Avoid duplicates
    existing = (
        db.query(ProjectDataset)
        .filter(ProjectDataset.project_id == project.id, ProjectDataset.dataset_id == dataset.id)
        .first()
    )
    if existing:
        return {"message": "Already linked"}

    link = ProjectDataset(project_id=project.id, dataset_id=dataset.id)
    db.add(link)
    db.commit()
    return {"message": "Linked"}

@router.get("/{project_id}/datasets/{dataset_id}/items", response_model=List[DatasetItemResponse])
def list_project_dataset_items(
    project_id: str,
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List items of a dataset linked to a project."""
    # Verify project exists
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Check organization membership
    member = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == project.organization_id,
        OrganizationMember.user_id == current_user.id,
    ).first()
    if not member:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Verify dataset exists and belongs to same org
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    if dataset.organization_id != project.organization_id:
        raise HTTPException(status_code=403, detail="Dataset belongs to different organization")
    
    # Verify dataset is linked to project
    link = db.query(ProjectDataset).filter(
        ProjectDataset.project_id == project_id,
        ProjectDataset.dataset_id == dataset_id
    ).first()
    if not link:
        raise HTTPException(status_code=404, detail="Dataset not linked to this project")
    
    # Get items
    items = (
        db.query(DatasetItem)
        .filter(DatasetItem.dataset_id == dataset_id)
        .order_by(DatasetItem.created_at.desc())
        .all()
    )
    
    return items


@router.delete("/{project_id}/datasets/{dataset_id}")
def unlink_dataset_from_project(
    project_id: str,
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Unlink a dataset from a project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Access check
    member = db.query(OrganizationMember).filter(
        OrganizationMember.organization_id == project.organization_id,
        OrganizationMember.user_id == current_user.id,
    ).first()
    if not member:
        raise HTTPException(status_code=403, detail="Access denied")

    link = (
        db.query(ProjectDataset)
        .filter(ProjectDataset.project_id == project_id, ProjectDataset.dataset_id == dataset_id)
        .first()
    )
    if not link:
        raise HTTPException(status_code=404, detail="Link not found")

    db.delete(link)
    db.commit()
    return {"message": "Unlinked"}