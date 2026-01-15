"""
HOSPIGLOBAL - Admin Module Service (God Mode Business Logic)
=============================================================
Business logic for Super Admin Backoffice operations.

CRITICAL SECURITY NOTES:
- All functions assume caller has been verified as SUPER_ADMIN
- All modifying operations are audit-logged
- Cross-tenant queries are INTENTIONAL here (not a security bug)

Sections:
    - Audit Logger (Internal)
    - Dashboard & Stats
    - Tenant Management
    - Global User Operations
    - Catalogue Management
    - System & Infrastructure
"""

import logging
import json
import uuid
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple

import boto3
from botocore.exceptions import ClientError
import redis.asyncio as redis
from jose import jwt

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, update, delete
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import db_manager
from app.module.admin.models import Tenant, Plan, MarketAddon, CatalogFeature
from app.module.auth.models import User, UserRole
from app.module.admin.schemas import (
    GlobalStats, ServiceHealth, SystemHealthStatus,
    ActivityFeedItem, ActivityType, ActivityFeedResponse,
    TenantAdminRead, TenantCreate, TenantUpdate, TenantSuspend, TenantListResponse,
    ImpersonationToken, GlobalUserRead, GlobalUserListResponse,
    UserAction, UserActionResult, PlanRead, PlanUpdate, AddonRead, AddonUpdate,
    MaintenanceState, MaintenanceToggle, CacheClearRequest, CacheClearResult,
    AuditLogRead, AuditAction, AuditLogListResponse
)

logger = logging.getLogger(__name__)

# Redis client (lazy initialization)
_redis_client: Optional[redis.Redis] = None


async def _get_redis() -> redis.Redis:
    """Get Redis client (singleton)."""
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client


# =============================================================================
# AUDIT LOGGER (Internal - All admin actions are logged)
# =============================================================================

class AuditLogger:
    """
    Centralized audit logging for all Super Admin actions.
    Stores in Redis for real-time querying, with optional persistence to DB.
    """
    
    REDIS_KEY = "admin:audit_logs"
    MAX_LOGS = 10000  # Keep last 10k entries in Redis
    
    @classmethod
    async def log(
        cls,
        action: AuditAction,
        admin_id: str,
        admin_email: str,
        target_type: Optional[str] = None,
        target_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        ip_address: str = "unknown",
        user_agent: Optional[str] = None
    ) -> str:
        """
        Log an admin action.
        
        Returns:
            str: The generated log ID
        """
        log_id = str(uuid.uuid4())
        
        log_entry = {
            "id": log_id,
            "action": action.value if isinstance(action, AuditAction) else action,
            "admin_id": admin_id,
            "admin_email": admin_email,
            "target_type": target_type,
            "target_id": target_id,
            "details": details or {},
            "ip_address": ip_address,
            "user_agent": user_agent,
            "created_at": datetime.utcnow().isoformat()
        }
        
        try:
            r = await _get_redis()
            # Store as sorted set with timestamp score for efficient querying
            score = datetime.utcnow().timestamp()
            await r.zadd(cls.REDIS_KEY, {json.dumps(log_entry): score})
            
            # Trim to max logs
            await r.zremrangebyrank(cls.REDIS_KEY, 0, -cls.MAX_LOGS - 1)
            
            logger.info(f"📝 AUDIT: {action} by {admin_email} on {target_type}:{target_id}")
            
        except Exception as e:
            # Audit logging should never break the main flow
            logger.error(f"Failed to write audit log: {e}")
        
        return log_id
    
    @classmethod
    async def query(
        cls,
        page: int = 1,
        per_page: int = 50,
        action_filter: Optional[AuditAction] = None,
        admin_id_filter: Optional[str] = None,
        target_type_filter: Optional[str] = None,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None
    ) -> Tuple[List[AuditLogRead], int]:
        """Query audit logs with filters."""
        try:
            r = await _get_redis()
            
            # Get time range scores
            min_score = from_date.timestamp() if from_date else "-inf"
            max_score = to_date.timestamp() if to_date else "+inf"
            
            # Fetch all matching entries (Redis doesn't support complex filtering)
            raw_logs = await r.zrevrangebyscore(
                cls.REDIS_KEY,
                max_score,
                min_score,
                withscores=False
            )
            
            # Parse and filter in Python
            logs = []
            for raw in raw_logs:
                try:
                    log_data = json.loads(raw)
                    
                    # Apply filters
                    if action_filter and log_data.get("action") != action_filter.value:
                        continue
                    if admin_id_filter and log_data.get("admin_id") != admin_id_filter:
                        continue
                    if target_type_filter and log_data.get("target_type") != target_type_filter:
                        continue
                    
                    logs.append(AuditLogRead(
                        id=log_data["id"],
                        action=log_data["action"],
                        admin_id=log_data["admin_id"],
                        admin_email=log_data["admin_email"],
                        target_type=log_data.get("target_type"),
                        target_id=log_data.get("target_id"),
                        details=log_data.get("details", {}),
                        ip_address=log_data["ip_address"],
                        user_agent=log_data.get("user_agent"),
                        created_at=datetime.fromisoformat(log_data["created_at"])
                    ))
                except Exception:
                    continue
            
            # Pagination
            total = len(logs)
            start = (page - 1) * per_page
            end = start + per_page
            
            return logs[start:end], total
            
        except Exception as e:
            logger.error(f"Audit log query failed: {e}")
            return [], 0


# =============================================================================
# DASHBOARD & STATS
# =============================================================================

async def get_global_stats(db: AsyncSession) -> GlobalStats:
    """
    Get comprehensive dashboard statistics.
    Uses optimized SQL COUNT queries - does NOT load full objects.
    """
    # Tenant counts
    total_tenants = await db.scalar(select(func.count(Tenant.id)))
    active_tenants = await db.scalar(
        select(func.count(Tenant.id)).where(Tenant.is_active == True)
    )
    
    # For trial/suspended, we'd check config_overrides or a status field
    # Mocked for now since we don't have subscription_status column
    trial_tenants = 0
    suspended_tenants = total_tenants - active_tenants if total_tenants else 0
    
    # New tenants this month
    first_of_month = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    new_tenants_this_month = await db.scalar(
        select(func.count(Tenant.id)).where(Tenant.created_at >= first_of_month)
    )
    
    # User counts
    total_users = await db.scalar(select(func.count(User.id)))
    
    first_of_today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    active_users_today = await db.scalar(
        select(func.count(User.id)).where(User.last_login >= first_of_today)
    )
    
    # Financial KPIs (mocked - would aggregate from subscription data)
    # In production, this would query Stripe/billing data
    plan_prices = await db.execute(
        select(Plan.price_cents, func.count(Tenant.id))
        .outerjoin(Tenant, Tenant.plan_id == Plan.id)
        .group_by(Plan.id)
    )
    
    mrr_cents = 0
    for price, count in plan_prices:
        if price and count:
            mrr_cents += price * count
    
    arr_cents = mrr_cents * 12
    arpu_cents = mrr_cents // total_users if total_users else 0
    
    
    # System health (Real checks)
    services = await _check_system_health(db)
    
    return GlobalStats(
        mrr_cents=mrr_cents,
        arr_cents=arr_cents,
        arpu_cents=arpu_cents,
        total_tenants=total_tenants or 0,
        active_tenants=active_tenants or 0,
        trial_tenants=trial_tenants,
        suspended_tenants=suspended_tenants,
        new_tenants_this_month=new_tenants_this_month or 0,
        total_users=total_users or 0,
        active_users_today=active_users_today or 0,
        services=services
    )


async def _check_system_health(db: AsyncSession) -> List[ServiceHealth]:
    """Perform parallel health checks on all critical infrastructure."""
    import asyncio
    import time
    
    async def check_postgres():
        start = time.time()
        try:
            await db.execute(select(1))
            latency = (time.time() - start) * 1000
            return ServiceHealth(name="PostgreSQL", status=SystemHealthStatus.HEALTHY, latency_ms=latency)
        except Exception as e:
            return ServiceHealth(name="PostgreSQL", status=SystemHealthStatus.DOWN, message=str(e), latency_ms=0)

    async def check_redis():
        start = time.time()
        try:
            r = await _get_redis()
            await r.ping()
            latency = (time.time() - start) * 1000
            return ServiceHealth(name="Redis", status=SystemHealthStatus.HEALTHY, latency_ms=latency)
        except Exception as e:
            return ServiceHealth(name="Redis", status=SystemHealthStatus.DOWN, message=str(e), latency_ms=0)

    async def check_s3():
        start = time.time()
        try:
            # We run blocking boto3 calls in a thread executor
            def _s3_head():
                s3 = boto3.client('s3', region_name=settings.AWS_REGION)
                s3.head_bucket(Bucket=settings.S3_BUCKET)
            
            await asyncio.to_thread(_s3_head)
            latency = (time.time() - start) * 1000
            return ServiceHealth(name="AWS S3", status=SystemHealthStatus.HEALTHY, latency_ms=latency)
        except Exception as e:
            return ServiceHealth(name="AWS S3", status=SystemHealthStatus.DEGRADED, message=str(e), latency_ms=0)
            
    async def check_cognito():
        start = time.time()
        try:
            def _cognito_ping():
                c = boto3.client('cognito-idp', region_name=settings.COGNITO_REGION)
                c.describe_user_pool(UserPoolId=settings.COGNITO_USER_POOL_ID)
            
            await asyncio.to_thread(_cognito_ping)
            latency = (time.time() - start) * 1000
            return ServiceHealth(name="AWS Cognito", status=SystemHealthStatus.HEALTHY, latency_ms=latency)
        except Exception as e:
            return ServiceHealth(name="AWS Cognito", status=SystemHealthStatus.DEGRADED, message=str(e), latency_ms=0)

    # Execute all checks in parallel
    results = await asyncio.gather(
        check_postgres(),
        check_redis(),
        check_s3(),
        check_cognito(),
        return_exceptions=True
    )
    
    # Filter out any crash exceptions (though unlikely with try/except blocks)
    final_checks = []
    for res in results:
        if isinstance(res, ServiceHealth):
            final_checks.append(res)
        else:
            final_checks.append(ServiceHealth(name="Unknown", status=SystemHealthStatus.DOWN, message="Check Failed"))
            
    return final_checks


async def get_activity_feed(
    db: AsyncSession,
    page: int = 1,
    per_page: int = 20
) -> ActivityFeedResponse:
    """
    Get live activity feed (recent events across the platform).
    Sources data from real-time Audit Logs (Redis).
    """
    # 1. Fetch from Audit Logger (Redis)
    audit_logs, total = await AuditLogger.query(page=page, per_page=per_page)
    
    items = []
    
    # 2. Map AuditLog -> ActivityFeedItem
    for log in audit_logs:
        # Determine ActivityType based on AuditAction
        activity_type = ActivityType.SYSTEM_ALERT
        message = f"Action: {log.action}"
        
        # MAPPING LOGIC
        if log.action == AuditAction.TENANT_CREATE:
            activity_type = ActivityType.TENANT_CREATED
            name = log.details.get("name", "Unknown")
            message = f"New Instant Provisioning: {name}"
            
        elif log.action == AuditAction.TENANT_SUSPEND:
            activity_type = ActivityType.TENANT_SUSPENDED
            reason = log.details.get("reason", "No reason")
            message = f"Tenant Suspended: {log.target_id} ({reason})"
            
        elif log.action == AuditAction.ADMIN_LOGIN:
            activity_type = ActivityType.ADMIN_LOGIN
            message = f"Admin Login: {log.admin_email}"
            
        elif log.action == AuditAction.IMPERSONATION:
            activity_type = ActivityType.SYSTEM_ALERT
            target = log.details.get("impersonated_email", "User")
            message = f"Impersonation Session: {log.admin_email} as {target}"
            
        elif log.action in [AuditAction.USER_BAN, AuditAction.USER_UNBAN]:
            activity_type = ActivityType.SYSTEM_ALERT
            message = f"User Operation: {log.action} on {log.target_id}"
            
        # Fallback for others
        
        items.append(ActivityFeedItem(
            id=log.id,
            type=activity_type,
            message=message,
            tenant_id=uuid.UUID(log.details.get("tenant_id")) if log.details.get("tenant_id") else None,
            tenant_name=log.details.get("tenant_name"),
            metadata={
                "admin": log.admin_email,
                "ip": log.ip_address,
                **log.details
            },
            created_at=log.created_at
        ))
    
    return ActivityFeedResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page
    )


# =============================================================================
# TENANT MANAGEMENT
# =============================================================================

async def list_tenants(
    db: AsyncSession,
    page: int = 1,
    per_page: int = 20,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,  # "active", "suspended", "trial"
    plan_id_filter: Optional[str] = None
) -> TenantListResponse:
    """
    List all tenants with pagination and filters.
    CROSS-TENANT by design (admin view).
    """
    query = select(Tenant)
    
    # Apply filters
    conditions = []
    
    if search:
        search_pattern = f"%{search}%"
        conditions.append(
            or_(
                Tenant.name.ilike(search_pattern),
                Tenant.id.cast(str).ilike(search_pattern),
                Tenant.domains.cast(str).ilike(search_pattern)
            )
        )
    
    if status_filter == "active":
        conditions.append(Tenant.is_active == True)
    elif status_filter == "suspended":
        conditions.append(Tenant.is_active == False)
    
    if plan_id_filter:
        conditions.append(Tenant.plan_id == plan_id_filter)
    
    if conditions:
        query = query.where(and_(*conditions))
    
    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)
    
    # Paginate
    query = query.order_by(Tenant.created_at.desc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    
    result = await db.execute(query)
    tenants = result.scalars().all()
    
    # Enrich with stats
    items = []
    for tenant in tenants:
        # Count users for this tenant
        user_count = await db.scalar(
            select(func.count(User.id)).where(User.tenant_id == tenant.id)
        )
        
        # Get primary admin
        primary_admin = await db.scalar(
            select(User).where(
                and_(
                    User.tenant_id == tenant.id,
                    User.role == UserRole.TENANT_ADMIN
                )
            ).limit(1)
        )
        
        # Get plan name
        plan = await db.get(Plan, tenant.plan_id) if tenant.plan_id else None
        
        items.append(TenantAdminRead(
            id=tenant.id,
            name=tenant.name,
            domains=tenant.domains or [],
            plan_id=tenant.plan_id or "",
            plan_name=plan.name if plan else None,
            is_active=tenant.is_active,
            config_overrides=tenant.config_overrides or {},
            timezone=tenant.config_overrides.get("timezone", "UTC") if tenant.config_overrides else "UTC",
            country_code=tenant.config_overrides.get("country_code", "US") if tenant.config_overrides else "US",
            user_count=user_count or 0,
            storage_used_bytes=0,  # Would query S3 metrics
            api_calls_this_month=0,  # Would query API gateway metrics
            primary_admin_email=primary_admin.email if primary_admin else None,
            primary_admin_name=primary_admin.full_name if primary_admin else None,
            created_at=tenant.created_at,
            mrr_cents=plan.price_cents if plan else 0
        ))
    
    return TenantListResponse(
        items=items,
        total=total or 0,
        page=page,
        per_page=per_page,
        filters_applied={
            "search": search,
            "status": status_filter,
            "plan_id": plan_id_filter
        }
    )


async def get_tenant_details(db: AsyncSession, tenant_id: str) -> Optional[TenantAdminRead]:
    """Get full tenant details for 360° view."""
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        return None
    
    # Same enrichment as list
    user_count = await db.scalar(
        select(func.count(User.id)).where(User.tenant_id == tenant.id)
    )
    
    primary_admin = await db.scalar(
        select(User).where(
            and_(User.tenant_id == tenant.id, User.role == UserRole.TENANT_ADMIN)
        ).limit(1)
    )
    
    plan = await db.get(Plan, tenant.plan_id) if tenant.plan_id else None
    
    return TenantAdminRead(
        id=tenant.id,
        name=tenant.name,
        domains=tenant.domains or [],
        plan_id=tenant.plan_id or "",
        plan_name=plan.name if plan else None,
        is_active=tenant.is_active,
        config_overrides=tenant.config_overrides or {},
        timezone=tenant.config_overrides.get("timezone", "UTC") if tenant.config_overrides else "UTC",
        country_code=tenant.config_overrides.get("country_code", "US") if tenant.config_overrides else "US",
        user_count=user_count or 0,
        primary_admin_email=primary_admin.email if primary_admin else None,
        primary_admin_name=primary_admin.full_name if primary_admin else None,
        created_at=tenant.created_at,
        mrr_cents=plan.price_cents if plan else 0
    )


async def update_tenant_config(
    db: AsyncSession,
    tenant_id: str,
    payload: TenantUpdate,
    admin_user: User
) -> Optional[Tenant]:
    """
    Update tenant configuration (name, plan, overrides).
    All changes are audit-logged.
    """
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        return None
    
    changes = {}
    
    # Apply updates
    if payload.name is not None:
        changes["name"] = {"old": tenant.name, "new": payload.name}
        tenant.name = payload.name
    
    if payload.plan_id is not None:
        changes["plan_id"] = {"old": tenant.plan_id, "new": payload.plan_id}
        tenant.plan_id = payload.plan_id
    
    if payload.domains is not None:
        changes["domains"] = {"old": tenant.domains, "new": payload.domains}
        tenant.domains = payload.domains
    
    if payload.is_active is not None:
        changes["is_active"] = {"old": tenant.is_active, "new": payload.is_active}
        tenant.is_active = payload.is_active
    
    if payload.config_overrides is not None:
        # Merge with existing overrides
        current = tenant.config_overrides or {}
        current.update(payload.config_overrides)
        changes["config_overrides"] = payload.config_overrides
        tenant.config_overrides = current
    
    await db.commit()
    await db.refresh(tenant)
    
    # Audit log
    await AuditLogger.log(
        action=AuditAction.TENANT_UPDATE,
        admin_id=str(admin_user.id),
        admin_email=admin_user.email,
        target_type="tenant",
        target_id=str(tenant_id),
        details={"changes": changes}
    )
    
    return tenant


async def suspend_tenant(
    db: AsyncSession,
    tenant_id: str,
    payload: TenantSuspend,
    admin_user: User
) -> Optional[Tenant]:
    """
    Suspend a tenant (Kill Switch).
    This immediately blocks all API access for the tenant.
    """
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        return None
    
    tenant.is_active = False
    
    # Store suspension info in config_overrides
    config = tenant.config_overrides or {}
    config["suspended_at"] = datetime.utcnow().isoformat()
    config["suspension_reason"] = payload.reason
    if payload.scheduled_deletion_days:
        deletion_date = datetime.utcnow() + timedelta(days=payload.scheduled_deletion_days)
        config["scheduled_deletion_at"] = deletion_date.isoformat()
    tenant.config_overrides = config
    
    await db.commit()
    await db.refresh(tenant)
    
    # Audit log
    await AuditLogger.log(
        action=AuditAction.TENANT_SUSPEND,
        admin_id=str(admin_user.id),
        admin_email=admin_user.email,
        target_type="tenant",
        target_id=str(tenant_id),
        details={
            "reason": payload.reason,
            "scheduled_deletion_days": payload.scheduled_deletion_days
        }
    )
    
    # TODO: Notify tenant admin via email if payload.notify_admin
    
    logger.warning(f"🔒 TENANT SUSPENDED: {tenant.name} ({tenant_id}) by {admin_user.email}")
    
    return tenant


async def impersonate_tenant_admin(
    db: AsyncSession,
    tenant_id: str,
    admin_user: User
) -> Optional[ImpersonationToken]:
    """
    CRITICAL: Generate a temporary access token to impersonate a tenant's admin.
    
    This is for support purposes ONLY. All impersonation is:
    1. Audit-logged
    2. Time-limited (15 minutes)
    3. Marked in the token for transparency
    """
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        return None
    
    # Find the primary admin of this tenant
    primary_admin = await db.scalar(
        select(User).where(
            and_(
                User.tenant_id == tenant.id,
                User.role == UserRole.TENANT_ADMIN,
                User.is_active == True
            )
        ).order_by(User.created_at).limit(1)
    )
    
    if not primary_admin:
        logger.warning(f"No active admin found for tenant {tenant_id}")
        return None
    
    # Generate a local JWT (since we can't generate Cognito tokens)
    # This token is marked as impersonation and has limited scope
    expires_in = 900  # 15 minutes
    expiration = datetime.utcnow() + timedelta(seconds=expires_in)
    
    token_payload = {
        "sub": primary_admin.cognito_sub,
        "email": primary_admin.email,
        "tenant_id": str(tenant.id),
        "user_id": str(primary_admin.id),
        "role": primary_admin.role.value,
        "impersonation": True,
        "impersonated_by": str(admin_user.id),
        "impersonated_by_email": admin_user.email,
        "exp": expiration,
        "iat": datetime.utcnow()
    }
    
    # Sign with server secret (NOT Cognito - this is a local override token)
    access_token = jwt.encode(token_payload, settings.SECRET_KEY, algorithm="HS256")
    
    # Audit log (CRITICAL - always log impersonation)
    await AuditLogger.log(
        action=AuditAction.IMPERSONATION,
        admin_id=str(admin_user.id),
        admin_email=admin_user.email,
        target_type="user",
        target_id=str(primary_admin.id),
        details={
            "tenant_id": str(tenant.id),
            "tenant_name": tenant.name,
            "impersonated_email": primary_admin.email,
            "expires_at": expiration.isoformat()
        }
    )
    
    logger.warning(
        f"👤 IMPERSONATION: {admin_user.email} -> {primary_admin.email} "
        f"(Tenant: {tenant.name})"
    )
    
    return ImpersonationToken(
        access_token=access_token,
        expires_in=expires_in,
        impersonated_user_id=str(primary_admin.id),
        impersonated_user_email=primary_admin.email,
        tenant_id=str(tenant.id),
        tenant_name=tenant.name
    )


# =============================================================================
# GLOBAL USER OPERATIONS
# =============================================================================

async def global_user_search(
    db: AsyncSession,
    query: Optional[str] = None,
    page: int = 1,
    per_page: int = 20,
    role_filter: Optional[UserRole] = None,
    tenant_id_filter: Optional[str] = None
) -> GlobalUserListResponse:
    """
    Search users across ALL tenants.
    CROSS-TENANT by design (admin view).
    """
    stmt = select(User)
    
    conditions = []
    
    if query:
        search_pattern = f"%{query}%"
        conditions.append(
            or_(
                User.email.ilike(search_pattern),
                User.first_name.ilike(search_pattern),
                User.last_name.ilike(search_pattern),
                User.id.cast(str).ilike(search_pattern)
            )
        )
    
    if role_filter:
        conditions.append(User.role == role_filter)
    
    if tenant_id_filter:
        conditions.append(User.tenant_id == tenant_id_filter)
    
    if conditions:
        stmt = stmt.where(and_(*conditions))
    
    # Count total
    count_query = select(func.count()).select_from(stmt.subquery())
    total = await db.scalar(count_query)
    
    # Paginate
    stmt = stmt.order_by(User.created_at.desc())
    stmt = stmt.offset((page - 1) * per_page).limit(per_page)
    
    result = await db.execute(stmt)
    users = result.scalars().all()
    
    # Enrich with tenant info
    items = []
    for user in users:
        tenant = await db.get(Tenant, user.tenant_id)
        
        items.append(GlobalUserRead(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            tenant_id=user.tenant_id,
            tenant_name=tenant.name if tenant else "Unknown",
            created_at=user.created_at,
            last_login=user.last_login,
            cognito_sub=user.cognito_sub,
            mfa_enabled=False  # Would check Cognito
        ))
    
    return GlobalUserListResponse(
        items=items,
        total=total or 0,
        page=page,
        per_page=per_page
    )


async def toggle_user_ban(
    db: AsyncSession,
    user_id: str,
    action: UserAction,
    admin_user: User
) -> UserActionResult:
    """
    Ban/unban a user in both DB and Cognito.
    Transaction: If Cognito fails, DB changes are rolled back.
    """
    user = await db.get(User, user_id)
    if not user:
        return UserActionResult(
            success=False,
            action=action.action,
            user_id=user_id,
            message="User not found"
        )
    
    # Prevent banning super admins
    if user.role == UserRole.SUPER_ADMIN:
        return UserActionResult(
            success=False,
            action=action.action,
            user_id=user_id,
            message="Cannot modify SUPER_ADMIN users"
        )
    
    cognito_synced = False
    
    try:
        # 1. Update Cognito first (if it fails, we don't touch DB)
        cognito_client = boto3.client(
            'cognito-idp',
            region_name=settings.COGNITO_REGION
        )
        
        if action.action == "ban":
            cognito_client.admin_disable_user(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                Username=user.cognito_sub
            )
            user.is_active = False
            audit_action = AuditAction.USER_BAN
            
        elif action.action == "unban":
            cognito_client.admin_enable_user(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                Username=user.cognito_sub
            )
            user.is_active = True
            audit_action = AuditAction.USER_UNBAN
            
        elif action.action == "reset_password":
            cognito_client.admin_reset_user_password(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                Username=user.cognito_sub
            )
            audit_action = AuditAction.USER_PASSWORD_RESET
            
        elif action.action == "force_logout":
            cognito_client.admin_user_global_sign_out(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                Username=user.cognito_sub
            )
            audit_action = AuditAction.USER_BAN  # Reuse for now
        else:
            return UserActionResult(
                success=False,
                action=action.action,
                user_id=user_id,
                message=f"Unknown action: {action.action}"
            )
        
        cognito_synced = True
        
    except ClientError as e:
        logger.error(f"Cognito operation failed: {e}")
        # Rollback by not committing
        return UserActionResult(
            success=False,
            action=action.action,
            user_id=user_id,
            message=f"Cognito error: {e.response['Error']['Message']}",
            cognito_synced=False
        )
    
    # 2. Commit DB change
    await db.commit()
    await db.refresh(user)
    
    # 3. Audit log
    await AuditLogger.log(
        action=audit_action,
        admin_id=str(admin_user.id),
        admin_email=admin_user.email,
        target_type="user",
        target_id=str(user_id),
        details={"reason": action.reason, "action": action.action}
    )
    
    return UserActionResult(
        success=True,
        action=action.action,
        user_id=user_id,
        message=f"User {action.action} successful",
        cognito_synced=cognito_synced
    )


# =============================================================================
# CATALOGUE MANAGEMENT
# =============================================================================

async def list_plans(db: AsyncSession) -> List[PlanRead]:
    """Get all plans with usage stats."""
    result = await db.execute(select(Plan))
    plans = result.scalars().all()
    
    items = []
    for plan in plans:
        # Count tenants on this plan
        tenant_count = await db.scalar(
            select(func.count(Tenant.id)).where(Tenant.plan_id == plan.id)
        )
        
        items.append(PlanRead(
            id=plan.id,
            name=plan.name,
            description=plan.description,
            price_cents=plan.price_cents,
            quota_limits=plan.quota_limits or {},
            is_active=plan.is_active,
            tenant_count=tenant_count or 0
        ))
    
    return items


async def update_plan(
    db: AsyncSession,
    plan_id: str,
    payload: PlanUpdate,
    admin_user: User
) -> Optional[Plan]:
    """Update a plan's configuration."""
    plan = await db.get(Plan, plan_id)
    if not plan:
        return None
    
    changes = {}
    
    if payload.name is not None:
        changes["name"] = {"old": plan.name, "new": payload.name}
        plan.name = payload.name
    
    if payload.description is not None:
        changes["description"] = {"old": plan.description, "new": payload.description}
        plan.description = payload.description
    
    if payload.price_cents is not None:
        changes["price_cents"] = {"old": plan.price_cents, "new": payload.price_cents}
        plan.price_cents = payload.price_cents
    
    if payload.quota_limits is not None:
        changes["quota_limits"] = payload.quota_limits
        plan.quota_limits = payload.quota_limits
    
    if payload.is_active is not None:
        changes["is_active"] = {"old": plan.is_active, "new": payload.is_active}
        plan.is_active = payload.is_active
    
    await db.commit()
    await db.refresh(plan)
    
    # Audit log
    await AuditLogger.log(
        action=AuditAction.PLAN_UPDATE,
        admin_id=str(admin_user.id),
        admin_email=admin_user.email,
        target_type="plan",
        target_id=str(plan_id),
        details={"changes": changes}
    )
    
    return plan


async def list_addons(db: AsyncSession) -> List[AddonRead]:
    """Get all marketplace addons."""
    result = await db.execute(select(MarketAddon))
    addons = result.scalars().all()
    
    return [
        AddonRead(
            id=addon.id,
            name=addon.name,
            description=addon.description,
            price_cents=addon.price_cents,
            is_active=addon.is_active
        )
        for addon in addons
    ]


# =============================================================================
# SYSTEM & INFRASTRUCTURE
# =============================================================================

async def get_maintenance_state() -> MaintenanceState:
    """Get current maintenance mode state from Redis."""
    try:
        r = await _get_redis()
        raw = await r.get("system:maintenance_mode")
        
        if raw:
            data = json.loads(raw)
            return MaintenanceState(**data)
        
        return MaintenanceState(enabled=False)
        
    except Exception as e:
        logger.error(f"Failed to get maintenance state: {e}")
        return MaintenanceState(enabled=False)


async def toggle_maintenance_mode(
    payload: MaintenanceToggle,
    admin_user: User
) -> MaintenanceState:
    """Toggle maintenance mode (stores in Redis for instant effect)."""
    
    state = MaintenanceState(
        enabled=payload.enabled,
        message=payload.message,
        allowed_ips=payload.allowed_ips,
        started_at=datetime.utcnow() if payload.enabled else None,
        started_by=admin_user.email if payload.enabled else None
    )
    
    if payload.estimated_duration_minutes:
        state.estimated_end = datetime.utcnow() + timedelta(minutes=payload.estimated_duration_minutes)
    
    try:
        r = await _get_redis()
        await r.set("system:maintenance_mode", json.dumps(state.model_dump(mode="json")))
        
        # Audit log
        await AuditLogger.log(
            action=AuditAction.MAINTENANCE_ON if payload.enabled else AuditAction.MAINTENANCE_OFF,
            admin_id=str(admin_user.id),
            admin_email=admin_user.email,
            target_type="system",
            target_id="maintenance_mode",
            details={"enabled": payload.enabled, "message": payload.message}
        )
        
        status = "ENABLED" if payload.enabled else "DISABLED"
        logger.warning(f"🔧 MAINTENANCE MODE {status} by {admin_user.email}")
        
        return state
        
    except Exception as e:
        logger.error(f"Failed to toggle maintenance mode: {e}")
        raise


async def clear_global_cache(
    payload: CacheClearRequest,
    admin_user: User
) -> CacheClearResult:
    """Clear Redis cache (scoped or global)."""
    keys_deleted = 0
    
    try:
        r = await _get_redis()
        
        # Define patterns based on scope
        patterns = {
            "all": "*",
            "tenants": "tenant:*",
            "users": "user:*",
            "plans": "plan:*",
            "sessions": "session:*"
        }
        
        pattern = patterns.get(payload.scope, "*")
        
        if payload.tenant_id:
            pattern = f"tenant:{payload.tenant_id}:*"
        
        # Find and delete matching keys
        cursor = 0
        while True:
            cursor, keys = await r.scan(cursor, match=pattern, count=100)
            if keys:
                await r.delete(*keys)
                keys_deleted += len(keys)
            if cursor == 0:
                break
        
        # Audit log
        await AuditLogger.log(
            action=AuditAction.CACHE_CLEAR,
            admin_id=str(admin_user.id),
            admin_email=admin_user.email,
            target_type="system",
            target_id="cache",
            details={"scope": payload.scope, "keys_deleted": keys_deleted}
        )
        
        logger.info(f"🗑️ CACHE CLEARED: {keys_deleted} keys ({payload.scope}) by {admin_user.email}")
        
        return CacheClearResult(
            success=True,
            keys_deleted=keys_deleted,
            scope=payload.scope,
            message=f"Cleared {keys_deleted} keys"
        )
        
    except Exception as e:
        logger.error(f"Cache clear failed: {e}")
        return CacheClearResult(
            success=False,
            keys_deleted=0,
            scope=payload.scope,
            message=f"Error: {str(e)}"
        )


async def get_audit_logs(
    page: int = 1,
    per_page: int = 50,
    action_filter: Optional[str] = None,
    target_type_filter: Optional[str] = None
) -> AuditLogListResponse:
    """Get paginated audit logs."""
    action_enum = None
    if action_filter:
        try:
            action_enum = AuditAction(action_filter)
        except ValueError:
            pass
    
    logs, total = await AuditLogger.query(
        page=page,
        per_page=per_page,
        action_filter=action_enum,
        target_type_filter=target_type_filter
    )
    
    return AuditLogListResponse(
        items=logs,
        total=total,
        page=page,
        per_page=per_page,
        filters_applied={
            "action": action_filter,
            "target_type": target_type_filter
        }
    )


# =============================================================================
# TENANT RESOLUTION (Middleware Helper)
# =============================================================================

async def get_tenant_by_host(db: AsyncSession, host: str) -> Optional[Tenant]:
    """
    Find a tenant by one of its domains.
    Used by TenantMiddleware.
    """
    # Simple, non-optimized search for MVP
    # In production, use JSONB containment operator: Tenant.domains.contains([host])
    
    query = select(Tenant).where(Tenant.is_active == True)
    result = await db.execute(query)
    tenants = result.scalars().all()
    
    for tenant in tenants:
        if tenant.domains and host in tenant.domains:
            return tenant
            
    return None
