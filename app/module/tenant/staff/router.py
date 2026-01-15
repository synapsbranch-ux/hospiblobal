"""
HOSPIGLOBAL - Staff Management Router
=====================================
API endpoints for staff onboarding and management.
ADMIN ONLY - Requires ADMIN role.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from uuid import UUID

from app.core.database import get_session
from app.module.auth.dependencies import require_role
from app.module.auth.models import User, UserRole
from app.module.tenant.staff import service
from app.module.tenant.staff.schemas import (
    StaffInviteSchema, StaffInviteResponse,
    StaffReadSchema, StaffListResponse,
    StaffRoleUpdate
)

router = APIRouter(
    prefix="/staff",
    tags=["Staff Management"],
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Not authorized - Admin required"}
    }
)

# Dependency for admin-only access
require_admin = require_role(UserRole.TENANT_ADMIN)


# =============================================================================
# STAFF LISTING
# =============================================================================

@router.get("", response_model=StaffListResponse)
async def list_staff(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    role: Optional[UserRole] = Query(None, description="Filter by role"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    search: Optional[str] = Query(None, description="Search by name or email"),
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """List all staff members for the current tenant."""
    items, total = await service.list_staff(
        db, user.tenant_id, page, per_page, role, is_active, search
    )
    
    return StaffListResponse(
        items=[StaffReadSchema(
            id=str(u.id),
            email=u.email,
            first_name=u.first_name,
            last_name=u.last_name,
            role=u.role,
            department_id=u.permissions.get("department_id") if u.permissions else None,
            is_active=u.is_active,
            created_at=u.created_at,
            last_login=u.last_login
        ) for u in items],
        total=total,
        page=page,
        per_page=per_page
    )


@router.get("/{user_id}", response_model=StaffReadSchema)
async def get_staff_member(
    user_id: str,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get a specific staff member."""
    try:
        uid = UUID(user_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    user = await service.get_staff_member(db, admin.tenant_id, uid)
    if not user:
        raise HTTPException(status_code=404, detail="Staff member not found")
    
    return StaffReadSchema(
        id=str(user.id),
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        role=user.role,
        department_id=user.permissions.get("department_id") if user.permissions else None,
        is_active=user.is_active,
        created_at=user.created_at,
        last_login=user.last_login
    )


# =============================================================================
# STAFF INVITE
# =============================================================================

@router.post("/invite", response_model=StaffInviteResponse, status_code=status.HTTP_201_CREATED)
async def invite_staff(
    payload: StaffInviteSchema,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Invite a new staff member.
    
    - Creates user in AWS Cognito
    - Sends invitation email with temporary password
    - Creates user record in local database
    """
    try:
        user, message = await service.invite_staff_member(
            db, admin.tenant_id, payload, admin
        )
        
        return StaffInviteResponse(
            user_id=str(user.id),
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            role=user.role,
            status="invited",
            message=message
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# =============================================================================
# ACCESS CONTROL
# =============================================================================

@router.patch("/{user_id}/revoke", status_code=status.HTTP_200_OK)
async def revoke_access(
    user_id: str,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Revoke staff access immediately (Kill Switch).
    
    - Disables user in local database
    - Disables user in AWS Cognito (kills active sessions)
    """
    try:
        uid = UUID(user_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    try:
        success = await service.revoke_staff_access(db, admin.tenant_id, uid, admin)
        if not success:
            raise HTTPException(status_code=404, detail="Staff member not found")
        
        return {"status": "revoked", "message": "Access has been revoked immediately"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/{user_id}/restore", status_code=status.HTTP_200_OK)
async def restore_access(
    user_id: str,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Restore previously revoked staff access."""
    try:
        uid = UUID(user_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    success = await service.restore_staff_access(db, admin.tenant_id, uid)
    if not success:
        raise HTTPException(status_code=404, detail="Staff member not found")
    
    return {"status": "restored", "message": "Access has been restored"}


# =============================================================================
# ROLE MANAGEMENT
# =============================================================================

@router.patch("/{user_id}/role", response_model=StaffReadSchema)
async def update_role(
    user_id: str,
    payload: StaffRoleUpdate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Update staff member's role (promotion/demotion)."""
    try:
        uid = UUID(user_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    try:
        user = await service.update_staff_role(
            db, admin.tenant_id, uid, payload.role, admin
        )
        if not user:
            raise HTTPException(status_code=404, detail="Staff member not found")
        
        return StaffReadSchema(
            id=str(user.id),
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            role=user.role,
            department_id=user.permissions.get("department_id") if user.permissions else None,
            is_active=user.is_active,
            created_at=user.created_at,
            last_login=user.last_login
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
