"""
HOSPIGLOBAL - Tenant Structure Service
======================================
Business logic for Department and Location management.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from typing import Optional, List
from uuid import UUID
from datetime import datetime
import logging

from app.module.tenant.structure.models import Department, Location, LocationType
from app.module.tenant.structure.schemas import (
    DepartmentCreate, DepartmentUpdate,
    LocationCreate, LocationUpdate
)

logger = logging.getLogger(__name__)


# =============================================================================
# DEPARTMENT SERVICE
# =============================================================================

async def create_department(
    db: AsyncSession,
    tenant_id: UUID,
    data: DepartmentCreate
) -> Department:
    """Create a new department."""
    department = Department(
        tenant_id=tenant_id,
        name=data.name,
        code=data.code,
        description=data.description,
        head_of_dept_id=UUID(data.head_of_dept_id) if data.head_of_dept_id else None
    )
    db.add(department)
    await db.flush()
    await db.refresh(department)
    logger.info(f"Created department: {department.name} for tenant {tenant_id}")
    return department


async def get_department(
    db: AsyncSession,
    tenant_id: UUID,
    department_id: UUID
) -> Optional[Department]:
    """Get department by ID with tenant isolation."""
    stmt = select(Department).where(
        Department.id == department_id,
        Department.tenant_id == tenant_id
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def list_departments(
    db: AsyncSession,
    tenant_id: UUID,
    page: int = 1,
    per_page: int = 20,
    include_inactive: bool = False
) -> tuple[List[Department], int]:
    """List departments with pagination."""
    # Base query with tenant isolation
    base_query = select(Department).where(Department.tenant_id == tenant_id)
    
    if not include_inactive:
        base_query = base_query.where(Department.is_active == True)
    
    # Count total
    count_stmt = select(func.count()).select_from(base_query.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0
    
    # Paginate
    stmt = base_query.order_by(Department.name).offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(stmt)
    
    return list(result.scalars().all()), total


async def update_department(
    db: AsyncSession,
    tenant_id: UUID,
    department_id: UUID,
    data: DepartmentUpdate
) -> Optional[Department]:
    """Update department."""
    department = await get_department(db, tenant_id, department_id)
    if not department:
        return None
    
    update_data = data.model_dump(exclude_unset=True)
    
    # Convert head_of_dept_id to UUID if provided
    if "head_of_dept_id" in update_data and update_data["head_of_dept_id"]:
        update_data["head_of_dept_id"] = UUID(update_data["head_of_dept_id"])
    
    for key, value in update_data.items():
        setattr(department, key, value)
    
    department.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(department)
    
    logger.info(f"Updated department: {department.id}")
    return department


async def delete_department(
    db: AsyncSession,
    tenant_id: UUID,
    department_id: UUID,
    soft: bool = True
) -> bool:
    """Delete (soft or hard) a department."""
    department = await get_department(db, tenant_id, department_id)
    if not department:
        return False
    
    if soft:
        department.is_active = False
        department.updated_at = datetime.utcnow()
        await db.flush()
    else:
        await db.delete(department)
        await db.flush()
    
    logger.info(f"{'Soft' if soft else 'Hard'} deleted department: {department_id}")
    return True


# =============================================================================
# LOCATION SERVICE
# =============================================================================

async def create_location(
    db: AsyncSession,
    tenant_id: UUID,
    data: LocationCreate
) -> Location:
    """Create a new location."""
    location = Location(
        tenant_id=tenant_id,
        name=data.name,
        code=data.code,
        type=data.type,
        parent_id=UUID(data.parent_id) if data.parent_id else None,
        printer_ip=data.printer_ip,
        printer_name=data.printer_name,
        department_id=UUID(data.department_id) if data.department_id else None
    )
    db.add(location)
    await db.flush()
    await db.refresh(location)
    logger.info(f"Created location: {location.name} for tenant {tenant_id}")
    return location


async def get_location(
    db: AsyncSession,
    tenant_id: UUID,
    location_id: UUID
) -> Optional[Location]:
    """Get location by ID with tenant isolation."""
    stmt = select(Location).where(
        Location.id == location_id,
        Location.tenant_id == tenant_id
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def list_locations(
    db: AsyncSession,
    tenant_id: UUID,
    page: int = 1,
    per_page: int = 50,
    location_type: Optional[LocationType] = None,
    parent_id: Optional[UUID] = None,
    include_inactive: bool = False
) -> tuple[List[Location], int]:
    """List locations with filters."""
    # Base query
    base_query = select(Location).where(Location.tenant_id == tenant_id)
    
    if not include_inactive:
        base_query = base_query.where(Location.is_active == True)
    
    if location_type:
        base_query = base_query.where(Location.type == location_type)
    
    if parent_id:
        base_query = base_query.where(Location.parent_id == parent_id)
    
    # Count
    count_stmt = select(func.count()).select_from(base_query.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0
    
    # Paginate
    stmt = base_query.order_by(Location.type, Location.name).offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(stmt)
    
    return list(result.scalars().all()), total


async def get_location_tree(
    db: AsyncSession,
    tenant_id: UUID
) -> List[dict]:
    """Get hierarchical location tree (buildings with floors with rooms)."""
    # Get all active locations for tenant
    stmt = select(Location).where(
        Location.tenant_id == tenant_id,
        Location.is_active == True
    ).order_by(Location.type, Location.name)
    
    result = await db.execute(stmt)
    locations = list(result.scalars().all())
    
    # Build tree
    location_map = {str(loc.id): {
        "id": str(loc.id),
        "name": loc.name,
        "code": loc.code,
        "type": loc.type,
        "printer_ip": loc.printer_ip,
        "parent_id": str(loc.parent_id) if loc.parent_id else None,
        "children": []
    } for loc in locations}
    
    tree = []
    for loc_data in location_map.values():
        parent_id = loc_data.pop("parent_id")
        if parent_id and parent_id in location_map:
            location_map[parent_id]["children"].append(loc_data)
        else:
            tree.append(loc_data)
    
    return tree


async def update_location(
    db: AsyncSession,
    tenant_id: UUID,
    location_id: UUID,
    data: LocationUpdate
) -> Optional[Location]:
    """Update location."""
    location = await get_location(db, tenant_id, location_id)
    if not location:
        return None
    
    update_data = data.model_dump(exclude_unset=True)
    
    # Convert UUID strings
    for uuid_field in ["parent_id", "department_id"]:
        if uuid_field in update_data and update_data[uuid_field]:
            update_data[uuid_field] = UUID(update_data[uuid_field])
    
    for key, value in update_data.items():
        setattr(location, key, value)
    
    location.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(location)
    
    logger.info(f"Updated location: {location.id}")
    return location


async def delete_location(
    db: AsyncSession,
    tenant_id: UUID,
    location_id: UUID,
    soft: bool = True
) -> bool:
    """Delete (soft or hard) a location."""
    location = await get_location(db, tenant_id, location_id)
    if not location:
        return False
    
    if soft:
        location.is_active = False
        location.updated_at = datetime.utcnow()
        await db.flush()
    else:
        await db.delete(location)
        await db.flush()
    
    logger.info(f"{'Soft' if soft else 'Hard'} deleted location: {location_id}")
    return True
