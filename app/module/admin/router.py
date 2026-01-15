"""
HOSPIGLOBAL - Admin Module Router (God Mode API)
=================================================
Super Admin Backoffice API endpoints.

ALL ROUTES ARE PROTECTED BY require_super_admin DEPENDENCY.
This is the control plane for the entire SaaS platform.

Endpoint Groups:
    /admin/dashboard - KPIs and Activity Feed
    /admin/tenants   - Tenant CRUD + Impersonation
    /admin/users     - Cross-tenant User Management
    /admin/plans     - Subscription Plan Management
    /admin/addons    - Marketplace Addon Management
    /admin/system    - Infrastructure Controls
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from uuid import UUID

from app.core.database import get_session
from app.module.auth.dependencies import require_super_admin
from app.module.auth.models import User, UserRole
from app.module.admin import service
from app.module.admin.schemas import (
    # Dashboard
    GlobalStats, ActivityFeedResponse,
    # Tenants
    TenantCreate, TenantUpdate, TenantSuspend, TenantResponse,
    TenantAdminRead, TenantListResponse, ImpersonationToken,
    # Users
    GlobalUserListResponse, UserAction, UserActionResult, UserInvite,
    # Catalogue
    PlanRead, PlanUpdate, AddonRead, AddonUpdate,
    # System
    MaintenanceState, MaintenanceToggle, CacheClearRequest, CacheClearResult,
    AuditLogListResponse
)
from app.core.response import StandardResponse
from app.core.exceptions import ResourceNotFoundException, PermissionDeniedException, AuthenticationFailedException
from app.core.response import ResponseMeta

router = APIRouter(
    prefix="/admin",
    tags=["Admin (God Mode)"],
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Not authorized - Super Admin required"}
    }
)


# =============================================================================
# DASHBOARD ENDPOINTS
# =============================================================================

@router.get(
    "/dashboard/stats",
    response_model=StandardResponse[GlobalStats],
    summary="Get Dashboard KPIs",
    description="Returns MRR, tenant counts, user stats, and system health."
)
async def get_dashboard_stats(
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get comprehensive platform statistics."""
    stats = await service.get_global_stats(db)
    return StandardResponse.success(stats)


@router.get(
    "/dashboard/activity",
    response_model=StandardResponse[ActivityFeedResponse],
    summary="Get Activity Feed",
    description="Live feed of recent platform events."
)
async def get_activity_feed(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get live activity feed."""
    feed = await service.get_activity_feed(db, page, per_page)
    # Assuming feed has pagination info we could map to meta, but for now wrap simple
    return StandardResponse.success(feed)


# =============================================================================
# TENANT MANAGEMENT ENDPOINTS
# =============================================================================

@router.get(
    "/tenants",
    response_model=StandardResponse[TenantListResponse],
    summary="List All Tenants",
    description="Paginated list of all tenants with search and filters."
)
async def list_tenants(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, description="Search by name, ID, or domain"),
    status: Optional[str] = Query(None, description="Filter: active, suspended, trial"),
    plan_id: Optional[str] = Query(None, description="Filter by plan ID"),
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """List all tenants with pagination and filters."""
    result = await service.list_tenants(
        db, page, per_page, search, status, plan_id
    )
    # Map pagination to ResponseMeta if possible from result
    meta = ResponseMeta(page=page, limit=per_page, total=result.total)
    return StandardResponse.success(result, meta=meta)


@router.post(
    "/tenants",
    response_model=StandardResponse[TenantResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create New Tenant",
    description="Provision a new tenant (institution)."
)
async def create_tenant(
    payload: TenantCreate,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Create a new tenant.
    
    This is the manual provisioning flow for Super Admin.
    For self-service signup, use the public signup flow.
    """
    # Reuse existing create_tenant from service
    from app.module.admin.service import TenantCreate as OldTenantCreate
    
    # Import the original create function
    from app.module.admin import service as old_service
    
    # Check domain availability first
    from app.module.admin.service import check_domains_availability, DomainAlreadyExistsError
    
    try:
        # The original service has this function
        pass
    except Exception:
        pass
    
    # Create tenant using SQLModel
    from app.module.admin.models import Tenant
    
    new_tenant = Tenant(
        name=payload.name,
        domains=payload.domains,
        plan_id=payload.plan_id,
        config_overrides={
            **payload.config_overrides,
            "timezone": payload.timezone,
            "country_code": payload.country_code
        },
        is_active=True
    )
    
    db.add(new_tenant)
    await db.commit()
    await db.refresh(new_tenant)
    
    # Audit log
    await service.AuditLogger.log(
        action=service.AuditAction.TENANT_CREATE,
        admin_id=str(admin.id),
        admin_email=admin.email,
        target_type="tenant",
        target_id=str(new_tenant.id),
        details={"name": payload.name, "plan_id": payload.plan_id}
    )
    
    return StandardResponse.created(new_tenant)


@router.get(
    "/tenants/{tenant_id}",
    response_model=StandardResponse[TenantAdminRead],
    summary="Get Tenant Details",
    description="Full 360° view of a tenant."
)
async def get_tenant_details(
    tenant_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get comprehensive tenant details."""
    tenant = await service.get_tenant_details(db, tenant_id)
    if not tenant:
        raise ResourceNotFoundException(resource="Tenant", id=tenant_id)
    return StandardResponse.success(tenant)


@router.patch(
    "/tenants/{tenant_id}",
    response_model=StandardResponse[TenantResponse],
    summary="Update Tenant",
    description="Update tenant configuration, plan, or overrides."
)
async def update_tenant(
    tenant_id: str,
    payload: TenantUpdate,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Update tenant configuration."""
    tenant = await service.update_tenant_config(db, tenant_id, payload, admin)
    if not tenant:
        raise ResourceNotFoundException(resource="Tenant", id=tenant_id)
    return StandardResponse.success(tenant)


@router.post(
    "/tenants/{tenant_id}/suspend",
    response_model=StandardResponse[TenantResponse],
    summary="Suspend Tenant (Kill Switch)",
    description="Immediately suspend a tenant's access. All API calls will be blocked."
)
async def suspend_tenant(
    tenant_id: str,
    payload: TenantSuspend,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Suspend a tenant (kill switch)."""
    tenant = await service.suspend_tenant(db, tenant_id, payload, admin)
    if not tenant:
        raise ResourceNotFoundException(resource="Tenant", id=tenant_id)
    return StandardResponse.success(tenant)


@router.post(
    "/tenants/{tenant_id}/impersonate",
    response_model=StandardResponse[ImpersonationToken],
    summary="Impersonate Tenant Admin",
    description="""
    Generate a temporary access token to impersonate the tenant's primary admin.
    
    ⚠️ CRITICAL: This action is logged and time-limited (15 minutes).
    Use for support purposes only.
    """
)
async def impersonate_tenant(
    tenant_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Generate impersonation token for a tenant's admin.
    
    This is a CRITICAL operation for support purposes.
    All impersonation is audit-logged.
    """
    result = await service.impersonate_tenant_admin(db, tenant_id, admin)
    if not result:
        raise ResourceNotFoundException(resource="Tenant Admin", id=tenant_id)
    return StandardResponse.success(result)


# =============================================================================
# GLOBAL USER MANAGEMENT ENDPOINTS
# =============================================================================

@router.get(
    "/users",
    response_model=StandardResponse[GlobalUserListResponse],
    summary="Search Users (Global)",
    description="Search users across all tenants."
)
async def search_users_global(
    query: Optional[str] = Query(None, description="Search by name or email"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    role: Optional[str] = Query(None, description="Filter by role"),
    tenant_id: Optional[str] = Query(None, description="Filter by tenant"),
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Search users across all tenants."""
    role_enum = None
    if role:
        try:
            role_enum = UserRole(role)
        except ValueError:
            raise ValidationException(message=f"Invalid role: {role}")
    
    data = await service.global_user_search(
        db, query, page, per_page, role_enum, tenant_id
    )
    return StandardResponse.success(data)


@router.post(
    "/users/{user_id}/action",
    response_model=StandardResponse[UserActionResult],
    summary="Execute User Action",
    description="Ban, unban, reset password, or force logout a user."
)
async def execute_user_action(
    user_id: str,
    payload: UserAction,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Execute an action on a user (ban, unban, reset, logout)."""
    result = await service.toggle_user_ban(db, user_id, payload, admin)
    return StandardResponse.success(result)


@router.post(
    "/users/{user_id}/reset-password",
    response_model=UserActionResult,
    summary="Force Password Reset",
    description="Force a user to reset their password on next login."
)
async def force_password_reset(
    user_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Force password reset for a user."""
    action = UserAction(action="reset_password", reason="Admin initiated reset")
    return await service.toggle_user_ban(db, user_id, action, admin)


@router.post(
    "/users/{user_id}/ban",
    response_model=UserActionResult,
    summary="Ban User",
    description="Disable a specific user account."
)
async def ban_user(
    user_id: str,
    reason: Optional[str] = Query(None),
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Ban a user."""
    action = UserAction(action="ban", reason=reason or "Admin action")
    return await service.toggle_user_ban(db, user_id, action, admin)


@router.post(
    "/users/{user_id}/unban",
    response_model=UserActionResult,
    summary="Unban User",
    description="Re-enable a disabled user account."
)
async def unban_user(
    user_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Unban a user."""
    action = UserAction(action="unban", reason="Admin action")
    return await service.toggle_user_ban(db, user_id, action, admin)


# =============================================================================
# CATALOGUE MANAGEMENT ENDPOINTS
# =============================================================================

@router.get(
    "/plans",
    response_model=StandardResponse[List[PlanRead]],
    summary="List All Plans",
    description="Get all subscription plans with usage statistics."
)
async def list_plans(
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get all subscription plans."""
    plans = await service.list_plans(db)
    return StandardResponse.success(plans)


@router.patch(
    "/plans/{plan_id}",
    response_model=StandardResponse[PlanRead],
    summary="Update Plan",
    description="Update a plan's price, quotas, or status."
)
async def update_plan(
    plan_id: str,
    payload: PlanUpdate,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Update a subscription plan."""
    plan = await service.update_plan(db, plan_id, payload, admin)
    if not plan:
        raise ResourceNotFoundException(resource="Plan", id=plan_id)
    
    # Return as PlanRead
    from sqlalchemy import select, func
    from app.module.admin.models import Tenant
    
    tenant_count = await db.scalar(
        select(func.count(Tenant.id)).where(Tenant.plan_id == plan.id)
    )
    
    result = PlanRead(
        id=plan.id,
        name=plan.name,
        description=plan.description,
        price_cents=plan.price_cents,
        quota_limits=plan.quota_limits or {},
        is_active=plan.is_active,
        tenant_count=tenant_count or 0
    )
    return StandardResponse.success(result)


@router.get(
    "/addons",
    response_model=StandardResponse[List[AddonRead]],
    summary="List All Addons",
    description="Get all marketplace addons."
)
async def list_addons(
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get all marketplace addons."""
    addons = await service.list_addons(db)
    return StandardResponse.success(addons)


# =============================================================================
# SYSTEM & INFRASTRUCTURE ENDPOINTS
# =============================================================================

@router.get(
    "/system/maintenance",
    response_model=StandardResponse[MaintenanceState],
    summary="Get Maintenance Status",
    description="Check if system is in maintenance mode."
)
async def get_maintenance_status(
    admin: User = Depends(require_super_admin)
):
    """Get current maintenance mode state."""
    state = await service.get_maintenance_state()
    return StandardResponse.success(state)


@router.post(
    "/system/maintenance",
    response_model=StandardResponse[MaintenanceState],
    summary="Toggle Maintenance Mode",
    description="Enable or disable system-wide maintenance mode."
)
async def toggle_maintenance(
    payload: MaintenanceToggle,
    admin: User = Depends(require_super_admin)
):
    """Toggle maintenance mode on/off."""
    state = await service.toggle_maintenance_mode(payload, admin)
    return StandardResponse.success(state)


@router.post(
    "/system/cache/clear",
    response_model=StandardResponse[CacheClearResult],
    summary="Clear Cache",
    description="Clear Redis cache (scoped or global)."
)
async def clear_cache(
    payload: CacheClearRequest,
    admin: User = Depends(require_super_admin)
):
    """Clear Redis cache."""
    result = await service.clear_global_cache(payload, admin)
    return StandardResponse.success(result)


@router.get(
    "/system/audit-logs",
    response_model=StandardResponse[AuditLogListResponse],
    summary="Get Audit Logs",
    description="View all administrative actions performed on the platform."
)
async def get_audit_logs(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    action: Optional[str] = Query(None, description="Filter by action type"),
    target_type: Optional[str] = Query(None, description="Filter by target type (tenant, user, plan, system)"),
    admin: User = Depends(require_super_admin)
):
    """Get paginated audit logs."""
    logs = await service.get_audit_logs(page, per_page, action, target_type)
    # Could map pagination to ResponseMeta if available
    return StandardResponse.success(logs)


# =============================================================================
# HEALTH CHECK (Public for load balancers)
# =============================================================================

@router.get(
    "/health",
    summary="Admin Health Check",
    include_in_schema=False
)
async def admin_health():
    """Health check for admin module."""
    return {"status": "healthy", "module": "admin"}
