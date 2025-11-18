from pydantic import BaseModel, UUID4
from datetime import datetime
from typing import Optional
from app.models.organization import OrganizationRole


class OrganizationBase(BaseModel):
    name: str


class OrganizationCreate(OrganizationBase):
    pass


class OrganizationUpdate(BaseModel):
    name: Optional[str] = None


class OrganizationResponse(OrganizationBase):
    id: UUID4
    created_by: UUID4
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OrganizationMemberCreate(BaseModel):
    user_id: UUID4
    role: OrganizationRole = OrganizationRole.MEMBER


class OrganizationMemberResponse(BaseModel):
    id: UUID4
    organization_id: UUID4
    user_id: UUID4
    role: OrganizationRole
    joined_at: datetime

    class Config:
        from_attributes = True