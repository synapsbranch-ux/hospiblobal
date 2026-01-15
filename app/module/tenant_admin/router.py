"""
HOSPIGLOBAL - Tenant Admin Router
=================================
API endpoints for the Tenant Admin Portal.

All endpoints require ADMIN role - this is the director's control panel.

Endpoints:
- /overview - Aggregated dashboard
- /subscription/* - Plan management
- /marketplace/* - Add-on store
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.core.database import get_session
from app.module.auth.dependencies import require_role
from app.module.auth.models import User, UserRole
from app.module.tenant_admin import service
from app.module.tenant_admin.schemas import (
    # Subscription
    CurrentPlanResponse,
    AvailablePlanResponse,
    PlanChangeRequest,
    PlanChangeResponse,
    SubscriptionHistoryItem,
    SubscriptionHistoryResponse,
    # Marketplace
    MarketplaceAddonResponse,
    AddonPurchaseResponse,
    AddonCancelResponse,
    # Quota
    QuotaRequest,
    QuotaRequestResponse,
    # Overview
    TenantOverviewResponse,
    # Audit
    AuditLogListResponse,
    AuditLogRead
)
from app.module.system import service as system_service
from app.module.system.models import AuditAction


router = APIRouter(
    prefix="/tenant-admin",
    tags=["Tenant Admin Portal"],
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Not authorized - Admin required"}
    }
)


# =============================================================================
# SECURITY DEPENDENCY
# =============================================================================

# STRICT: Only ADMIN role can access these endpoints
require_admin = require_role(UserRole.TENANT_ADMIN)


# =============================================================================
# OVERVIEW ENDPOINTS
# =============================================================================

@router.get("/overview", response_model=TenantOverviewResponse)
async def get_overview(
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Get complete tenant admin dashboard.
    
    Aggregates:
    - Current plan and quotas
    - Active add-ons
    - Staff summary (count by role)
    - Structure summary (departments, locations)
    - Settings preview (timezone, logo)
    
    This is the main dashboard for hospital directors.
    """
    try:
        return await service.get_tenant_overview(db, user.tenant_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# =============================================================================
# SUBSCRIPTION ENDPOINTS
# =============================================================================

@router.get("/subscription", response_model=CurrentPlanResponse)
async def get_current_subscription(
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Get current subscription plan details.
    
    Returns:
    - Plan name and price
    - Quota limits
    - Features included
    - Renewal date
    """
    try:
        return await service.get_current_plan(db, user.tenant_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/subscription/plans", response_model=List[AvailablePlanResponse])
async def list_available_plans(
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    List all available subscription plans.
    
    Each plan includes:
    - Price and quotas
    - Features
    - is_current flag
    - is_upgrade flag (for UI guidance)
    """
    return await service.list_available_plans(db, user.tenant_id)


@router.post("/subscription/change", response_model=PlanChangeResponse)
async def change_plan(
    payload: PlanChangeRequest,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Change subscription plan.
    
    Effect: IMMEDIATE
    - For upgrades: New features available immediately
    - For downgrades: Features restricted immediately
    
    Creates audit trail in subscription history.
    """
    try:
        result = await service.request_plan_change(
            db,
            user.tenant_id,
            payload.new_plan_id,
            user,
            payload.notes
        )
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/subscription/history", response_model=SubscriptionHistoryResponse)
async def get_subscription_history(
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Get subscription change history.
    
    Shows all plan changes for audit and compliance.
    """
    items = await service.get_subscription_history(db, user.tenant_id, limit)
    items = await service.get_subscription_history(db, user.tenant_id, limit)
    return SubscriptionHistoryResponse(items=items, total=len(items))


@router.post("/subscription/quota-request", response_model=QuotaRequestResponse)
async def request_quota_increase(
    payload: QuotaRequest,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Request an increase for a specific quota limit.
    
    Creates a support ticket for the admin to review.
    """
    return await service.request_quota_increase(db, user.tenant_id, payload, user)



@router.post("/subscription/quota-request", response_model=QuotaRequestResponse)
async def request_quota_increase(
    payload: QuotaRequest,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Request an increase for a specific quota limit.
    
    Creates a support ticket for the admin to review.
    """
    return await service.request_quota_increase(db, user.tenant_id, payload, user)



# =============================================================================
# MARKETPLACE ENDPOINTS
# =============================================================================

@router.get("/marketplace", response_model=List[MarketplaceAddonResponse])
async def list_marketplace(
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    List marketplace add-ons.
    
    Each addon includes:
    - Name, description, price
    - Features provided
    - is_purchased flag (whether tenant owns it)
    """
    return await service.get_available_addons(db, user.tenant_id)


@router.post(
    "/marketplace/{addon_id}/purchase",
    response_model=AddonPurchaseResponse,
    status_code=status.HTTP_201_CREATED
)
async def purchase_addon(
    addon_id: str,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Purchase an add-on from the marketplace.
    
    Effect: IMMEDIATE
    - Addon features become available immediately
    - Payment is processed (mock in MVP)
    
    Cannot purchase an addon that is already active.
    """
    try:
        result = await service.purchase_addon(db, user.tenant_id, addon_id, user)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post(
    "/marketplace/{addon_id}/cancel",
    response_model=AddonCancelResponse
)
async def cancel_addon(
    addon_id: str,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Cancel an active addon.
    """
    try:
        result = await service.cancel_addon(db, user.tenant_id, addon_id, user)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


# =============================================================================
# AUDIT LOG ENDPOINTS
# =============================================================================

@router.get("/audit-logs", response_model=AuditLogListResponse)
async def get_audit_logs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    action: Optional[AuditAction] = Query(None),
    user_id: Optional[str] = Query(None),
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Get audit logs for the current tenant.
    
    Allows filtering by action type and user.
    """
    user_uuid = None
    if user_id:
        try:
            user_uuid =  user_id # Service expects UUID if configured, or we convert here. 
            # Actually service expects UUID. Let's convert if string.
            from uuid import UUID
            user_uuid = UUID(user_id)
        except ValueError:
             raise HTTPException(status_code=400, detail="Invalid user_id format")

    items, total = await system_service.get_audit_logs(
        db, 
        user.tenant_id, 
        page, 
        per_page, 
        action, 
        user_uuid
    )
    
    return AuditLogListResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page
    )
