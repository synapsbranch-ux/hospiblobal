"""
HOSPIGLOBAL - Tenant Structure Models
=====================================
Physical hospital layout: Departments, Locations, and Printer mapping.

ARCHITECTURE:
- Department: Organizational units (Cardiology, ER, Admin)
- Location: Physical spaces (Buildings, Floors, Rooms) with hierarchy
- Printer mapping allows each location to have a designated printer

All entities are strictly tenant-isolated.
"""

from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, String, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from typing import Optional, List, TYPE_CHECKING
from datetime import datetime
from enum import Enum
import uuid

if TYPE_CHECKING:
    from app.module.auth.models import User


# =============================================================================
# ENUMS
# =============================================================================

class LocationType(str, Enum):
    """Type of physical location."""
    BUILDING = "building"
    FLOOR = "floor"
    ROOM = "room"
    ZONE = "zone"  # Waiting area, parking, etc.


# =============================================================================
# DEPARTMENT MODEL
# =============================================================================

class Department(SQLModel, table=True):
    """
    Hospital department/service.
    
    Examples: Cardiology, Emergency, Radiology, Administration.
    Each department can have a head (manager) and contains users.
    """
    __tablename__ = "departments"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation (CRITICAL)
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True),
        description="Tenant this department belongs to"
    )
    
    # Department info
    name: str = Field(
        max_length=100,
        description="Department name (e.g., 'Cardiology')"
    )
    
    code: Optional[str] = Field(
        default=None,
        max_length=20,
        description="Short code (e.g., 'CARDIO')"
    )
    
    description: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Department description"
    )
    
    # Head of department (optional FK to User)
    head_of_dept_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True),
        description="User ID of department head"
    )
    
    # Status
    is_active: bool = Field(default=True)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    def __repr__(self) -> str:
        return f"<Department {self.name} ({self.code})>"


# =============================================================================
# LOCATION MODEL (Hierarchical)
# =============================================================================

class Location(SQLModel, table=True):
    """
    Physical location within the hospital.
    
    Supports hierarchy: Building -> Floor -> Room
    Each location can have an associated printer for document routing.
    """
    __tablename__ = "locations"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation (CRITICAL)
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True),
        description="Tenant this location belongs to"
    )
    
    # Hierarchy (self-referential)
    parent_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("locations.id"), nullable=True),
        description="Parent location (e.g., Floor belongs to Building)"
    )
    
    # Location info
    name: str = Field(
        max_length=100,
        description="Location name (e.g., 'Building A', 'Room 204')"
    )
    
    code: Optional[str] = Field(
        default=None,
        max_length=20,
        description="Short code (e.g., 'A-2-204')"
    )
    
    type: LocationType = Field(
        sa_column=Column(String, nullable=False, default=LocationType.ROOM),
        description="Type of location"
    )
    
    # Printer mapping (Critical for document routing)
    printer_ip: Optional[str] = Field(
        default=None,
        max_length=45,  # IPv6 compatible
        description="Network printer IP for this location"
    )
    
    printer_name: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Friendly printer name (e.g., 'PRT-RECEPTION')"
    )
    
    # Department association (optional)
    department_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("departments.id"), nullable=True),
        description="Primary department for this location"
    )
    
    # Status
    is_active: bool = Field(default=True)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    def __repr__(self) -> str:
        return f"<Location {self.name} ({self.type})>"
