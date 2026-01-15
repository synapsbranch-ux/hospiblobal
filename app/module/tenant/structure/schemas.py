"""
HOSPIGLOBAL - Tenant Structure Schemas
======================================
Pydantic schemas for Department and Location API operations.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum
import uuid


class LocationType(str, Enum):
    """Type of physical location."""
    BUILDING = "building"
    FLOOR = "floor"
    ROOM = "room"
    ZONE = "zone"


# =============================================================================
# DEPARTMENT SCHEMAS
# =============================================================================

class DepartmentCreate(BaseModel):
    """Schema for creating a department."""
    name: str = Field(..., min_length=1, max_length=100, description="Department name")
    code: Optional[str] = Field(None, max_length=20, description="Short code")
    description: Optional[str] = Field(None, description="Department description")
    head_of_dept_id: Optional[str] = Field(None, description="User ID of department head")


class DepartmentUpdate(BaseModel):
    """Schema for updating a department."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    code: Optional[str] = Field(None, max_length=20)
    description: Optional[str] = None
    head_of_dept_id: Optional[str] = None
    is_active: Optional[bool] = None


class DepartmentRead(BaseModel):
    """Schema for reading a department."""
    id: str
    tenant_id: str
    name: str
    code: Optional[str]
    description: Optional[str]
    head_of_dept_id: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class DepartmentListResponse(BaseModel):
    """Paginated department list response."""
    items: List[DepartmentRead]
    total: int
    page: int
    per_page: int


# =============================================================================
# LOCATION SCHEMAS
# =============================================================================

class LocationCreate(BaseModel):
    """Schema for creating a location."""
    name: str = Field(..., min_length=1, max_length=100, description="Location name")
    code: Optional[str] = Field(None, max_length=20, description="Location code")
    type: LocationType = Field(LocationType.ROOM, description="Location type")
    parent_id: Optional[str] = Field(None, description="Parent location ID")
    printer_ip: Optional[str] = Field(None, max_length=45, description="Printer IP address")
    printer_name: Optional[str] = Field(None, max_length=100, description="Printer display name")
    department_id: Optional[str] = Field(None, description="Associated department ID")


class LocationUpdate(BaseModel):
    """Schema for updating a location."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    code: Optional[str] = Field(None, max_length=20)
    type: Optional[LocationType] = None
    parent_id: Optional[str] = None
    printer_ip: Optional[str] = Field(None, max_length=45)
    printer_name: Optional[str] = Field(None, max_length=100)
    department_id: Optional[str] = None
    is_active: Optional[bool] = None


class LocationRead(BaseModel):
    """Schema for reading a location."""
    id: str
    tenant_id: str
    name: str
    code: Optional[str]
    type: LocationType
    parent_id: Optional[str]
    printer_ip: Optional[str]
    printer_name: Optional[str]
    department_id: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class LocationTree(BaseModel):
    """Location with children for tree view."""
    id: str
    name: str
    code: Optional[str]
    type: LocationType
    printer_ip: Optional[str]
    children: List["LocationTree"] = []
    
    class Config:
        from_attributes = True


class LocationListResponse(BaseModel):
    """Paginated location list response."""
    items: List[LocationRead]
    total: int
    page: int
    per_page: int
