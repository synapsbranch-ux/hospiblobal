"""
HOSPIGLOBAL - Tenant Settings Router
====================================
API endpoints for tenant configuration and branding.
ADMIN ONLY - Requires ADMIN role.
"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.module.auth.dependencies import require_role
from app.module.auth.models import User, UserRole
from app.module.tenant.settings import service
from app.module.tenant.settings.schemas import (
    TenantConfigUpdate,
    TenantConfigResponse,
    LogoUploadResponse,
    BusinessHours
)

router = APIRouter(
    prefix="/settings",
    tags=["Tenant Settings"],
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Not authorized - Admin required"}
    }
)

# Dependency for admin-only access
require_admin = require_role(UserRole.TENANT_ADMIN)


@router.get("", response_model=TenantConfigResponse)
async def get_settings(
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get current tenant configuration."""
    config = await service.get_settings(db, user.tenant_id)
    
    # Convert business_hours dict to model if present
    if config.get("business_hours") and isinstance(config["business_hours"], dict):
        config["business_hours"] = BusinessHours(**config["business_hours"])
    
    return TenantConfigResponse(**config)


@router.patch("", response_model=TenantConfigResponse)
async def update_settings(
    payload: TenantConfigUpdate,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """Update tenant configuration."""
    try:
        config = await service.update_settings(db, user.tenant_id, payload)
        
        # Convert business_hours dict to model if present
        if config.get("business_hours") and isinstance(config["business_hours"], dict):
            config["business_hours"] = BusinessHours(**config["business_hours"])
        
        return TenantConfigResponse(**config)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/logo", response_model=LogoUploadResponse)
async def upload_logo(
    file: UploadFile = File(..., description="Logo image (PNG, JPEG, SVG, WebP)"),
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Upload hospital logo.
    
    Accepted formats: PNG, JPEG, SVG, WebP
    Max size: 5MB
    """
    # Validate file size (5MB max)
    MAX_SIZE = 5 * 1024 * 1024
    content = await file.read()
    
    if len(content) > MAX_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {MAX_SIZE // (1024*1024)}MB"
        )
    
    try:
        logo_url = await service.upload_logo(
            db,
            user.tenant_id,
            content,
            file.filename or "logo.png",
            file.content_type or "image/png"
        )
        
        return LogoUploadResponse(
            logo_url=logo_url,
            message="Logo uploaded successfully"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
