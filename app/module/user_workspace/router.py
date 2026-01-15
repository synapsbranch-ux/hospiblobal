"""
HOSPIGLOBAL - User Workspace Router
===================================
API endpoints for user profile, dashboard, and global search.
OPEN TO ALL AUTHENTICATED USERS.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from app.core.database import get_session
from app.module.auth.dependencies import get_current_active_user
from app.module.auth.models import User
from app.module.user_workspace import service
from app.module.user_workspace.schemas import (
    ProfileResponse, ProfileUpdate, UploadResponse,
    SearchResponse, DashboardConfig, DashboardWidget
)

router = APIRouter(
    tags=["User Workspace"],
    responses={
        401: {"description": "Not authenticated"}
    }
)


# =============================================================================
# PROFILE ENDPOINTS (/me)
# =============================================================================

@router.get("/me/profile", response_model=ProfileResponse)
async def get_my_profile(
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_session)
):
    """Get current user's profile."""
    profile = await service.get_my_profile(db, user)
    return ProfileResponse(**profile)


@router.patch("/me/profile", response_model=ProfileResponse)
async def update_my_profile(
    payload: ProfileUpdate,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_session)
):
    """Update current user's profile."""
    updated_user = await service.update_my_profile(
        db, user,
        first_name=payload.first_name,
        last_name=payload.last_name,
        preferences=payload.preferences
    )
    profile = await service.get_my_profile(db, updated_user)
    return ProfileResponse(**profile)


@router.post("/me/avatar", response_model=UploadResponse)
async def upload_avatar(
    file: UploadFile = File(..., description="Avatar image (PNG, JPEG, WebP)"),
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Upload profile avatar.
    
    Accepted formats: PNG, JPEG, WebP
    Max size: 2MB
    """
    MAX_SIZE = 2 * 1024 * 1024
    content = await file.read()
    
    if len(content) > MAX_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {MAX_SIZE // (1024*1024)}MB"
        )
    
    try:
        url = await service.upload_avatar(
            db, user, content,
            file.filename or "avatar.png",
            file.content_type or "image/png"
        )
        return UploadResponse(url=url, message="Avatar uploaded successfully")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/me/signature", response_model=UploadResponse)
async def upload_signature(
    file: UploadFile = File(..., description="Signature image (PNG, JPEG, SVG)"),
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Upload electronic signature.
    
    IMPORTANT: This signature will be used on legal documents (prescriptions).
    
    Accepted formats: PNG, JPEG, SVG
    Max size: 1MB
    """
    MAX_SIZE = 1 * 1024 * 1024
    content = await file.read()
    
    if len(content) > MAX_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {MAX_SIZE // (1024*1024)}MB"
        )
    
    try:
        url = await service.upload_signature(
            db, user, content,
            file.filename or "signature.png",
            file.content_type or "image/png"
        )
        return UploadResponse(url=url, message="Signature uploaded successfully")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# =============================================================================
# WORKSPACE ENDPOINTS
# =============================================================================

@router.get("/workspace/search", response_model=SearchResponse)
async def global_search(
    q: str = Query(..., min_length=2, description="Search query"),
    limit: int = Query(20, ge=1, le=50),
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Global search across all entities.
    
    Searches: Users, (future: Patients, Documents, etc.)
    Keyboard shortcut: Ctrl+K
    """
    results = await service.global_search(db, user.tenant_id, q, limit)
    return SearchResponse(query=q, results=results, total=len(results))


@router.get("/workspace/dashboard", response_model=DashboardConfig)
async def get_dashboard(
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_session)
):
    """Get user's dashboard widget configuration."""
    widgets = await service.get_dashboard_config(db, user)
    return DashboardConfig(widgets=widgets)


@router.put("/workspace/dashboard", response_model=DashboardConfig)
async def update_dashboard(
    config: DashboardConfig,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_session)
):
    """Update user's dashboard widget configuration."""
    widgets = await service.update_dashboard_config(db, user, config.widgets)
    return DashboardConfig(widgets=widgets)
