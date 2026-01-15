"""
HOSPIGLOBAL - Tenant Structure Router
=====================================
API endpoints for Department and Location management.
ADMIN ONLY - Requires ADMIN role.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from uuid import UUID

from app.core.database import get_session
from app.module.auth.dependencies import get_current_active_user, require_role
from app.module.auth.models import User, UserRole
from app.module.tenant.structure import service
from app.module.tenant.structure.models import LocationType
from app.module.tenant.structure.schemas import (
    DepartmentCreate, DepartmentUpdate, DepartmentRead, DepartmentListResponse,
    LocationCreate, LocationUpdate, LocationRead, LocationListResponse
)

router = APIRouter(
    prefix="/structure",
    tags=["Tenant Structure"],
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Not authorized - Admin required"}
    }
)

# Dependency for admin-only access
require_admin = require_role(UserRole.TENANT_ADMIN)


# =============================================================================
# DEPARTMENT ENDPOINTS
# =============================================================================

@router.get("/departments", response_model=DepartmentListResponse)
async def list_departments(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    include_inactive: bool = Query(False),
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """List all departments for the current tenant."""
    items, total = await service.list_departments(
        db, user.tenant_id, page, per_page, include_inactive
    )
    return DepartmentListResponse(
        items=[DepartmentRead.model_validate({
            **d.__dict__,
            "id": str(d.id),
            "tenant_id": str(d.tenant_id),
            "head_of_dept_id": str(d.head_of_dept_id) if d.head_of_dept_id else None
        }) for d in items],
        total=total,
        page=page,
        per_page=per_page
    )


@router.post("/departments", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
async def create_department(
    payload: DepartmentCreate,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Create a new department."""
    department = await service.create_department(db, user.tenant_id, payload)
    return DepartmentRead.model_validate({
        **department.__dict__,
        "id": str(department.id),
        "tenant_id": str(department.tenant_id),
        "head_of_dept_id": str(department.head_of_dept_id) if department.head_of_dept_id else None
    })


@router.get("/departments/{department_id}", response_model=DepartmentRead)
async def get_department(
    department_id: str,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get department by ID."""
    try:
        dept_uuid = UUID(department_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid department ID format")
    
    department = await service.get_department(db, user.tenant_id, dept_uuid)
    if not department:
        raise HTTPException(status_code=404, detail="Department not found")
    
    return DepartmentRead.model_validate({
        **department.__dict__,
        "id": str(department.id),
        "tenant_id": str(department.tenant_id),
        "head_of_dept_id": str(department.head_of_dept_id) if department.head_of_dept_id else None
    })


@router.patch("/departments/{department_id}", response_model=DepartmentRead)
async def update_department(
    department_id: str,
    payload: DepartmentUpdate,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Update a department."""
    try:
        dept_uuid = UUID(department_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid department ID format")
    
    department = await service.update_department(db, user.tenant_id, dept_uuid, payload)
    if not department:
        raise HTTPException(status_code=404, detail="Department not found")
    
    return DepartmentRead.model_validate({
        **department.__dict__,
        "id": str(department.id),
        "tenant_id": str(department.tenant_id),
        "head_of_dept_id": str(department.head_of_dept_id) if department.head_of_dept_id else None
    })


@router.delete("/departments/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_department(
    department_id: str,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Soft delete a department."""
    try:
        dept_uuid = UUID(department_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid department ID format")
    
    success = await service.delete_department(db, user.tenant_id, dept_uuid)
    if not success:
        raise HTTPException(status_code=404, detail="Department not found")


# =============================================================================
# LOCATION ENDPOINTS
# =============================================================================

@router.get("/locations", response_model=LocationListResponse)
async def list_locations(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    type: Optional[LocationType] = Query(None, description="Filter by location type"),
    parent_id: Optional[str] = Query(None, description="Filter by parent location"),
    include_inactive: bool = Query(False),
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """List all locations for the current tenant."""
    parent_uuid = UUID(parent_id) if parent_id else None
    
    items, total = await service.list_locations(
        db, user.tenant_id, page, per_page, type, parent_uuid, include_inactive
    )
    
    return LocationListResponse(
        items=[LocationRead.model_validate({
            **loc.__dict__,
            "id": str(loc.id),
            "tenant_id": str(loc.tenant_id),
            "parent_id": str(loc.parent_id) if loc.parent_id else None,
            "department_id": str(loc.department_id) if loc.department_id else None
        }) for loc in items],
        total=total,
        page=page,
        per_page=per_page
    )


@router.get("/locations/tree")
async def get_location_tree(
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get hierarchical location tree."""
    return await service.get_location_tree(db, user.tenant_id)


@router.post("/locations", response_model=LocationRead, status_code=status.HTTP_201_CREATED)
async def create_location(
    payload: LocationCreate,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Create a new location."""
    # Validate parent exists if provided
    if payload.parent_id:
        parent = await service.get_location(db, user.tenant_id, UUID(payload.parent_id))
        if not parent:
            raise HTTPException(status_code=400, detail="Parent location not found")
    
    # Validate department exists if provided
    if payload.department_id:
        from app.module.tenant.structure.service import get_department
        dept = await service.get_department(db, user.tenant_id, UUID(payload.department_id))
        if not dept:
            raise HTTPException(status_code=400, detail="Department not found")
    
    location = await service.create_location(db, user.tenant_id, payload)
    
    return LocationRead.model_validate({
        **location.__dict__,
        "id": str(location.id),
        "tenant_id": str(location.tenant_id),
        "parent_id": str(location.parent_id) if location.parent_id else None,
        "department_id": str(location.department_id) if location.department_id else None
    })


@router.get("/locations/{location_id}", response_model=LocationRead)
async def get_location(
    location_id: str,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get location by ID."""
    try:
        loc_uuid = UUID(location_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid location ID format")
    
    location = await service.get_location(db, user.tenant_id, loc_uuid)
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    return LocationRead.model_validate({
        **location.__dict__,
        "id": str(location.id),
        "tenant_id": str(location.tenant_id),
        "parent_id": str(location.parent_id) if location.parent_id else None,
        "department_id": str(location.department_id) if location.department_id else None
    })


@router.patch("/locations/{location_id}", response_model=LocationRead)
async def update_location(
    location_id: str,
    payload: LocationUpdate,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Update a location (including printer mapping)."""
    try:
        loc_uuid = UUID(location_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid location ID format")
    
    location = await service.update_location(db, user.tenant_id, loc_uuid, payload)
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    return LocationRead.model_validate({
        **location.__dict__,
        "id": str(location.id),
        "tenant_id": str(location.tenant_id),
        "parent_id": str(location.parent_id) if location.parent_id else None,
        "department_id": str(location.department_id) if location.department_id else None
    })


@router.delete("/locations/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_location(
    location_id: str,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Soft delete a location."""
    try:
        loc_uuid = UUID(location_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid location ID format")
    
    success = await service.delete_location(db, user.tenant_id, loc_uuid)
    if not success:
        raise HTTPException(status_code=404, detail="Location not found")
