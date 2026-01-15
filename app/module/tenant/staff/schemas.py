"""
HOSPIGLOBAL - Staff Management Schemas
======================================
Pydantic schemas for staff onboarding and management.
"""

from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List
from datetime import datetime
from enum import Enum

from app.module.auth.models import UserRole


# =============================================================================
# STAFF INVITE SCHEMAS
# =============================================================================

class StaffInviteSchema(BaseModel):
    """Schema for inviting a new staff member."""
    email: EmailStr = Field(..., description="Staff email address")
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    role: UserRole = Field(UserRole.RECEPTIONIST, description="Role to assign")
    department_id: Optional[str] = Field(None, description="Department to assign")


class StaffInviteResponse(BaseModel):
    """Response after inviting staff."""
    user_id: str
    email: str
    first_name: str
    last_name: str
    role: UserRole
    status: str = "invited"
    message: str


# =============================================================================
# STAFF READ SCHEMAS
# =============================================================================

class StaffReadSchema(BaseModel):
    """Complete view of a staff member."""
    id: str
    email: str
    first_name: str
    last_name: str
    role: UserRole
    department_id: Optional[str]
    department_name: Optional[str] = None
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime]
    
    class Config:
        from_attributes = True


class StaffListResponse(BaseModel):
    """Paginated staff list response."""
    items: List[StaffReadSchema]
    total: int
    page: int
    per_page: int


# =============================================================================
# STAFF UPDATE SCHEMAS
# =============================================================================

class StaffRoleUpdate(BaseModel):
    """Schema for updating staff role (promotion/demotion)."""
    role: UserRole


class StaffDepartmentUpdate(BaseModel):
    """Schema for changing staff department."""
    department_id: Optional[str] = None
