"""
HOSPIGLOBAL - Tenant Admin Service
==================================
Business logic for the Tenant Admin Portal.

Services:
1. SubscriptionService - Plan management
2. MarketplaceService - Add-on purchases
3. OverviewService - Aggregated dashboard

All operations are tenant-isolated using tenant_id from the authenticated user.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from typing import Optional, List, Tuple
from uuid import UUID
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
from dataclasses import dataclass
import logging
import uuid as uuid_module

from app.module.admin.models import Tenant, Plan, MarketAddon, CatalogFeature
from app.module.auth.models import User, UserRole
from app.module.tenant_admin.models import TenantAddon, TenantSubscriptionHistory, ChangeType
from app.module.tenant_admin.schemas import (
    CurrentPlanResponse, AvailablePlanResponse, PlanChangeResponse,
    MarketplaceAddonResponse, AddonFeature, AddonPurchaseResponse, AddonCancelResponse,
    TenantOverviewResponse, QuotaUsage, StaffSummary, StructureSummary,
    SettingsPreview, ActiveAddonSummary, SubscriptionHistoryItem,
    QuotaRequest, QuotaRequestResponse
)

# Use existing billing providers when available
from app.module.billing.providers import stripe_provider

# TODO: Uncomment when fastapi_limiter is installed (dependency issue in core/utils/__init__.py)
# from app.core.utils.audit import log_action, AuditAction

# Import Tenant OS services for overview aggregation
from app.module.tenant.structure.models import Department, Location, LocationType
from app.module.support import service as support_service
from app.module.support.schemas import TicketCreate, TicketPriority

logger = logging.getLogger(__name__)


# =============================================================================
# PAYMENT HELPERS (Uses Stripe when configured, otherwise mock)
# =============================================================================

@dataclass
class PaymentResult:
    """Result of a payment operation."""
    is_success: bool
    payment_id: Optional[str]
    message: str


async def process_plan_change_payment(
    db: AsyncSession,
    tenant: Tenant,
    new_plan: Plan,
    prorate: bool = True
) -> PaymentResult:
    """
    Process payment for plan change.
    Uses Stripe if configured, otherwise returns mock success.
    """
    if stripe_provider.is_configured:
        try:
            # Use real Stripe subscription update
            subscription = await stripe_provider.create_subscription(
                db=db,
                tenant=tenant,
                plan=new_plan
            )
            return PaymentResult(
                is_success=True,
                payment_id=subscription.stripe_subscription_id,
                message="Subscription updated via Stripe"
            )
        except Exception as e:
            logger.error(f"Stripe subscription failed: {e}")
            return PaymentResult(
                is_success=False,
                payment_id=None,
                message=str(e)
            )
    else:
        # Mock mode - always succeeds
        logger.info("[MOCK] Plan change payment - Stripe not configured")
        return PaymentResult(
            is_success=True,
            payment_id=f"mock_plan_{uuid_module.uuid4().hex[:8]}",
            message="Plan changed (mock - Stripe not configured)"
        )


async def process_addon_purchase_payment(
    db: AsyncSession,
    tenant: Tenant,
    addon: MarketAddon
) -> PaymentResult:
    """
    Process payment for addon purchase.
    Uses Stripe checkout if configured, otherwise returns mock success.
    """
    if stripe_provider.is_configured:
        try:
            # For addons, we could use a checkout session
            # For MVP, we'll use mock until proper addon billing is set up
            logger.info(f"[STRIPE] Addon purchase for {addon.name} - using mock for MVP")
            return PaymentResult(
                is_success=True,
                payment_id=f"stripe_addon_{uuid_module.uuid4().hex[:8]}",
                message="Addon purchased (Stripe configured, using mock for addon billing)"
            )
        except Exception as e:
            logger.error(f"Stripe addon purchase failed: {e}")
            return PaymentResult(
                is_success=False,
                payment_id=None,
                message=str(e)
            )
    else:
        # Mock mode
        logger.info("[MOCK] Addon purchase payment - Stripe not configured")
        return PaymentResult(
            is_success=True,
            payment_id=f"mock_addon_{uuid_module.uuid4().hex[:8]}",
            message="Addon purchased (mock - Stripe not configured)"
        )




# =============================================================================
# SUBSCRIPTION SERVICE
# =============================================================================

async def get_tenant_with_plan(db: AsyncSession, tenant_id: UUID) -> Optional[Tenant]:
    """Get tenant with plan relationship loaded."""
    stmt = select(Tenant).where(Tenant.id == tenant_id).options(selectinload(Tenant.plan))
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_current_plan(db: AsyncSession, tenant_id: UUID) -> CurrentPlanResponse:
    """
    Get current tenant subscription plan with full details.
    
    Returns plan info, quota limits, and features.
    """
    tenant = await get_tenant_with_plan(db, tenant_id)
    
    if not tenant:
        raise ValueError("Tenant not found")
    
    if not tenant.plan:
        # No plan assigned - return free/default
        return CurrentPlanResponse(
            plan_id="free",
            plan_name="Free Plan",
            description="No plan assigned",
            price_cents=0,
            billing_period="monthly",
            renewal_date=None,
            quota_limits={},
            features=[]
        )
    
    plan = tenant.plan
    
    # Get features for this plan
    features = await get_plan_features(db, plan.id)
    
    # Calculate next renewal date (1 month from now for monthly)
    renewal_date = date.today() + relativedelta(months=1)
    
    return CurrentPlanResponse(
        plan_id=plan.id,
        plan_name=plan.name,
        description=plan.description,
        price_cents=plan.price_cents,
        billing_period="monthly",
        renewal_date=renewal_date,
        quota_limits=plan.quota_limits or {},
        features=[f.name for f in features]
    )


async def get_plan_features(db: AsyncSession, plan_id: str) -> List[CatalogFeature]:
    """Get features included in a plan."""
    stmt = (
        select(CatalogFeature)
        .join(Plan.features)
        .where(Plan.id == plan_id)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_available_plans(
    db: AsyncSession, 
    tenant_id: UUID
) -> List[AvailablePlanResponse]:
    """
    List all available plans for subscription.
    
    Marks current plan and indicates upgrade/downgrade status.
    """
    # Get current tenant plan
    tenant = await get_tenant_with_plan(db, tenant_id)
    current_plan_id = tenant.plan_id if tenant else None
    current_price = tenant.plan.price_cents if tenant and tenant.plan else 0
    
    # Get all active plans
    stmt = select(Plan).where(Plan.is_active == True).order_by(Plan.price_cents)
    result = await db.execute(stmt)
    plans = result.scalars().all()
    
    available_plans = []
    for plan in plans:
        features = await get_plan_features(db, plan.id)
        
        available_plans.append(AvailablePlanResponse(
            id=plan.id,
            name=plan.name,
            description=plan.description,
            price_cents=plan.price_cents,
            quota_limits=plan.quota_limits or {},
            features=[f.name for f in features],
            is_current=(plan.id == current_plan_id),
            is_upgrade=(plan.price_cents > current_price)
        ))
    
    return available_plans


async def request_plan_change(
    db: AsyncSession,
    tenant_id: UUID,
    new_plan_id: str,
    changed_by: User,
    notes: Optional[str] = None
) -> PlanChangeResponse:
    """
    Change tenant's subscription plan.
    
    Flow:
    1. Validate new plan exists and is active
    2. Call PaymentProvider.update_subscription() (mock)
    3. Update tenant.plan_id in DB
    4. Create TenantSubscriptionHistory record
    5. Return result
    """
    # 1. Get current state
    tenant = await get_tenant_with_plan(db, tenant_id)
    if not tenant:
        raise ValueError("Tenant not found")
    
    old_plan_id = tenant.plan_id
    
    # 2. Validate new plan
    stmt = select(Plan).where(Plan.id == new_plan_id, Plan.is_active == True)
    result = await db.execute(stmt)
    new_plan = result.scalar_one_or_none()
    
    if not new_plan:
        raise ValueError(f"Plan '{new_plan_id}' not found or inactive")
    
    if old_plan_id == new_plan_id:
        raise ValueError("Already subscribed to this plan")
    
    # 3. Determine change type
    old_price = tenant.plan.price_cents if tenant.plan else 0
    if old_plan_id is None:
        change_type = ChangeType.INITIAL
    elif new_plan.price_cents > old_price:
        change_type = ChangeType.UPGRADE
    else:
        change_type = ChangeType.DOWNGRADE
    
    # 4. Process payment (uses Stripe if configured, otherwise mock)
    payment_result = await process_plan_change_payment(
        db=db,
        tenant=tenant,
        new_plan=new_plan,
        prorate=True
    )
    
    if not payment_result.is_success:
        raise ValueError(f"Payment failed: {payment_result.message}")
    
    # 5. Update tenant
    tenant.plan_id = new_plan_id
    await db.flush()
    
    # 6. Create history record
    history = TenantSubscriptionHistory(
        tenant_id=tenant_id,
        old_plan_id=old_plan_id,
        new_plan_id=new_plan_id,
        change_type=change_type,
        changed_by_id=changed_by.id,
        effective_at=datetime.utcnow(),
        notes=notes,
        payment_id=payment_result.payment_id,
        price_cents=new_plan.price_cents
    )
    db.add(history)
    await db.flush()
    
    logger.info(
        f"Plan changed: tenant={tenant_id}, {old_plan_id} -> {new_plan_id}, "
        f"type={change_type.value}, by={changed_by.email}"
    )
    
    return PlanChangeResponse(
        success=True,
        old_plan_id=old_plan_id,
        new_plan_id=new_plan_id,
        effective_at=history.effective_at,
        message=f"Successfully changed to {new_plan.name}",
        payment_id=payment_result.payment_id
    )


async def get_subscription_history(
    db: AsyncSession,
    tenant_id: UUID,
    limit: int = 20
) -> List[SubscriptionHistoryItem]:
    """Get subscription change history for audit."""
    stmt = (
        select(TenantSubscriptionHistory, User.email)
        .join(User, TenantSubscriptionHistory.changed_by_id == User.id)
        .where(TenantSubscriptionHistory.tenant_id == tenant_id)
        .order_by(TenantSubscriptionHistory.effective_at.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    rows = result.all()
    
    return [
        SubscriptionHistoryItem(
            id=str(history.id),
            old_plan_id=history.old_plan_id,
            new_plan_id=history.new_plan_id,
            change_type=history.change_type.value,
            changed_by_email=email,
            effective_at=history.effective_at,
            notes=history.notes
        )
        for history, email in rows
    ]


# =============================================================================
# MARKETPLACE SERVICE
# =============================================================================

async def get_available_addons(
    db: AsyncSession,
    tenant_id: UUID
) -> List[MarketplaceAddonResponse]:
    """
    Get all marketplace addons with purchase status.
    
    Enriches each addon with is_purchased flag based on TenantAddon records.
    """
    # Get all active addons
    stmt = select(MarketAddon).where(MarketAddon.is_active == True)
    result = await db.execute(stmt)
    addons = result.scalars().all()
    
    # Get tenant's purchased addons
    purchased_stmt = select(TenantAddon).where(
        TenantAddon.tenant_id == tenant_id,
        TenantAddon.is_active == True
    )
    purchased_result = await db.execute(purchased_stmt)
    purchased = {ta.addon_id: ta for ta in purchased_result.scalars().all()}
    
    marketplace = []
    for addon in addons:
        tenant_addon = purchased.get(addon.id)
        
        # Get addon features (if relationship exists)
        features = []
        if hasattr(addon, 'features') and addon.features:
            features = [
                AddonFeature(id=f.id, name=f.name, description=f.description)
                for f in addon.features
            ]
        
        marketplace.append(MarketplaceAddonResponse(
            id=addon.id,
            name=addon.name,
            description=addon.description,
            price_cents=addon.price_cents,
            category="addon",
            is_active=addon.is_active,
            is_purchased=(tenant_addon is not None),
            purchased_at=tenant_addon.purchased_at if tenant_addon else None,
            features=features
        ))
    
    return marketplace


async def purchase_addon(
    db: AsyncSession,
    tenant_id: UUID,
    addon_id: str,
    purchased_by: User
) -> AddonPurchaseResponse:
    """
    Purchase an addon.
    
    Flow:
    1. Verify addon exists and is active
    2. Verify tenant doesn't already have it
    3. Call PaymentProvider.charge_addon() (mock)
    4. Create TenantAddon record
    5. Return result
    """
    # 1. Get addon
    stmt = select(MarketAddon).where(MarketAddon.id == addon_id, MarketAddon.is_active == True)
    result = await db.execute(stmt)
    addon = result.scalar_one_or_none()
    
    if not addon:
        raise ValueError(f"Addon '{addon_id}' not found or inactive")
    
    # 2. Check if already purchased
    existing_stmt = select(TenantAddon).where(
        TenantAddon.tenant_id == tenant_id,
        TenantAddon.addon_id == addon_id,
        TenantAddon.is_active == True
    )
    existing_result = await db.execute(existing_stmt)
    existing = existing_result.scalar_one_or_none()
    
    if existing:
        raise ValueError(f"Addon '{addon.name}' is already active")
    
    # 3. Process payment (uses Stripe if configured, otherwise mock)
    # Need to get tenant for payment processing
    tenant = await get_tenant_with_plan(db, tenant_id)
    if not tenant:
        raise ValueError("Tenant not found")
    
    payment_result = await process_addon_purchase_payment(
        db=db,
        tenant=tenant,
        addon=addon
    )
    
    if not payment_result.is_success:
        raise ValueError(f"Payment failed: {payment_result.message}")
    
    # 4. Create TenantAddon record
    tenant_addon = TenantAddon(
        tenant_id=tenant_id,
        addon_id=addon_id,
        purchased_by_id=purchased_by.id,
        purchased_at=datetime.utcnow(),
        is_active=True,
        payment_id=payment_result.payment_id
    )
    db.add(tenant_addon)
    await db.flush()
    
    logger.info(
        f"Addon purchased: tenant={tenant_id}, addon={addon_id}, "
        f"by={purchased_by.email}, payment={payment_result.payment_id}"
    )
    
    return AddonPurchaseResponse(
        success=True,
        addon_id=addon_id,
        addon_name=addon.name,
        purchased_at=tenant_addon.purchased_at,
        message=f"Successfully purchased {addon.name}",
        payment_id=payment_result.payment_id
    )


async def get_active_addons(db: AsyncSession, tenant_id: UUID) -> List[TenantAddon]:
    """Get tenant's active addons."""
    stmt = select(TenantAddon).where(
        TenantAddon.tenant_id == tenant_id,
        TenantAddon.is_active == True
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


# =============================================================================
# OVERVIEW SERVICE (AGGREGATOR)
# =============================================================================

async def get_tenant_overview(db: AsyncSession, tenant_id: UUID) -> TenantOverviewResponse:
    """
    Get complete tenant admin dashboard.
    
    Aggregates:
    - Plan info and quotas
    - Active add-ons
    - Staff summary (from tenant.staff)
    - Structure summary (from tenant.structure)
    - Settings preview (from tenant.settings)
    """
    # Get tenant
    tenant = await get_tenant_with_plan(db, tenant_id)
    if not tenant:
        raise ValueError("Tenant not found")
    
    # Get current plan
    current_plan = await get_current_plan(db, tenant_id)
    
    # Calculate quota usage
    quotas = await get_quota_usage(db, tenant_id, current_plan.quota_limits)
    
    # Get active addons
    active_addons_records = await get_active_addons(db, tenant_id)
    active_addons = []
    for ta in active_addons_records:
        # Get addon name
        addon_stmt = select(MarketAddon).where(MarketAddon.id == ta.addon_id)
        addon_result = await db.execute(addon_stmt)
        addon = addon_result.scalar_one_or_none()
        
        active_addons.append(ActiveAddonSummary(
            id=ta.addon_id,
            name=addon.name if addon else ta.addon_id,
            purchased_at=ta.purchased_at,
            expires_at=ta.expires_at
        ))
    
    # Get staff summary
    staff_summary = await get_staff_summary(db, tenant_id)
    
    # Get structure summary
    structure_summary = await get_structure_summary(db, tenant_id)
    
    # Get settings preview
    settings_preview = await get_settings_preview(db, tenant_id, tenant.name)
    
    return TenantOverviewResponse(
        tenant_id=str(tenant_id),
        tenant_name=tenant.name,
        current_plan=current_plan,
        quotas=quotas,
        active_addons=active_addons,
        addon_count=len(active_addons),
        staff=staff_summary,
        structure=structure_summary,
        settings=settings_preview,
        generated_at=datetime.utcnow()
    )


async def get_quota_usage(
    db: AsyncSession, 
    tenant_id: UUID,
    quota_limits: dict
) -> List[QuotaUsage]:
    """
    Calculate current quota usage.
    
    Compares actual usage against plan limits:
    - quota:users → COUNT(users)
    - quota:departments → COUNT(departments)
    - quota:locations → COUNT(locations)
    - quota:storage → Future: S3 usage
    """
    quotas = []
    
    # Users quota
    if "quota:users" in quota_limits:
        user_count_stmt = select(func.count(User.id)).where(
            User.tenant_id == tenant_id,
            User.is_active == True
        )
        user_count = (await db.execute(user_count_stmt)).scalar() or 0
        
        quotas.append(QuotaUsage(
            quota_id="quota:users",
            name="Users",
            used=user_count,
            limit=quota_limits["quota:users"],
            unit="users"
        ))
    
    # Departments quota
    if "quota:departments" in quota_limits:
        dept_count_stmt = select(func.count(Department.id)).where(
            Department.tenant_id == tenant_id,
            Department.is_active == True
        )
        dept_count = (await db.execute(dept_count_stmt)).scalar() or 0
        
        quotas.append(QuotaUsage(
            quota_id="quota:departments",
            name="Departments",
            used=dept_count,
            limit=quota_limits["quota:departments"],
            unit="departments"
        ))
    
    # Locations quota
    if "quota:locations" in quota_limits:
        loc_count_stmt = select(func.count(Location.id)).where(
            Location.tenant_id == tenant_id,
            Location.is_active == True
        )
        loc_count = (await db.execute(loc_count_stmt)).scalar() or 0
        
        quotas.append(QuotaUsage(
            quota_id="quota:locations",
            name="Locations",
            used=loc_count,
            limit=quota_limits["quota:locations"],
            unit="locations"
        ))
    
    # Storage quota (future - placeholder)
    if "quota:storage" in quota_limits:
        quotas.append(QuotaUsage(
            quota_id="quota:storage",
            name="Storage",
            used=0,  # TODO: Calculate from S3
            limit=quota_limits["quota:storage"],
            unit="GB"
        ))
    
    return quotas


async def get_staff_summary(db: AsyncSession, tenant_id: UUID) -> StaffSummary:
    """Get staff statistics for overview."""
    # Total and active users
    total_stmt = select(func.count(User.id)).where(User.tenant_id == tenant_id)
    total = (await db.execute(total_stmt)).scalar() or 0
    
    active_stmt = select(func.count(User.id)).where(
        User.tenant_id == tenant_id,
        User.is_active == True
    )
    active = (await db.execute(active_stmt)).scalar() or 0
    
    # Admins count
    admin_stmt = select(func.count(User.id)).where(
        User.tenant_id == tenant_id,
        User.role == UserRole.TENANT_ADMIN,
        User.is_active == True
    )
    admins = (await db.execute(admin_stmt)).scalar() or 0
    
    # Count by role
    by_role_stmt = (
        select(User.role, func.count(User.id))
        .where(User.tenant_id == tenant_id, User.is_active == True)
        .group_by(User.role)
    )
    by_role_result = await db.execute(by_role_stmt)
    by_role = {role.value if hasattr(role, 'value') else role: count for role, count in by_role_result.all()}
    
    return StaffSummary(
        total_users=total,
        active_users=active,
        inactive_users=total - active,
        admins=admins,
        by_role=by_role
    )


async def get_structure_summary(db: AsyncSession, tenant_id: UUID) -> StructureSummary:
    """Get organizational structure statistics for overview."""
    # Departments
    dept_total_stmt = select(func.count(Department.id)).where(Department.tenant_id == tenant_id)
    dept_total = (await db.execute(dept_total_stmt)).scalar() or 0
    
    dept_active_stmt = select(func.count(Department.id)).where(
        Department.tenant_id == tenant_id,
        Department.is_active == True
    )
    dept_active = (await db.execute(dept_active_stmt)).scalar() or 0
    
    # Locations total
    loc_total_stmt = select(func.count(Location.id)).where(
        Location.tenant_id == tenant_id,
        Location.is_active == True
    )
    loc_total = (await db.execute(loc_total_stmt)).scalar() or 0
    
    # Locations by type
    loc_by_type_stmt = (
        select(Location.type, func.count(Location.id))
        .where(Location.tenant_id == tenant_id, Location.is_active == True)
        .group_by(Location.type)
    )
    loc_by_type_result = await db.execute(loc_by_type_stmt)
    loc_by_type = {t.value if hasattr(t, 'value') else t: c for t, c in loc_by_type_result.all()}
    
    return StructureSummary(
        total_departments=dept_total,
        active_departments=dept_active,
        total_locations=loc_total,
        buildings=loc_by_type.get("building", 0),
        floors=loc_by_type.get("floor", 0),
        rooms=loc_by_type.get("room", 0),
        zones=loc_by_type.get("zone", 0)
    )


async def get_settings_preview(
    db: AsyncSession, 
    tenant_id: UUID,
    tenant_name: str
) -> SettingsPreview:
    """Get settings preview for overview."""
    # Get tenant for config_overrides
    stmt = select(Tenant).where(Tenant.id == tenant_id)
    result = await db.execute(stmt)
    tenant = result.scalar_one_or_none()
    
    if not tenant:
        return SettingsPreview(tenant_name=tenant_name)
    
    config = tenant.config_overrides or {}
    
        tenant_name=tenant_name
    )


async def cancel_addon(
    db: AsyncSession,
    tenant_id: UUID,
    addon_id: str,
    cancelled_by: User
) -> AddonCancelResponse:
    """
    Cancel an active addon.
    
    1. Verify addon is owned and active
    2. Deactivate in DB
    3. Log action
    """
    # 1. Get existing purchase
    stmt = select(TenantAddon).where(
        TenantAddon.tenant_id == tenant_id,
        TenantAddon.addon_id == addon_id,
        TenantAddon.is_active == True
    )
    result = await db.execute(stmt)
    tenant_addon = result.scalar_one_or_none()
    
    if not tenant_addon:
        raise ValueError("Addon is not active or not purchased")
        
    # Get addon details for response
    addon_stmt = select(MarketAddon).where(MarketAddon.id == addon_id)
    addon_res = await db.execute(addon_stmt)
    addon = addon_res.scalar_one_or_none()
    addon_name = addon.name if addon else addon_id
    
    # 2. Deactivate
    tenant_addon.is_active = False
    tenant_addon.expires_at = datetime.utcnow() # Expire immediately or end of cycle? Immediate for now.
    
    await db.flush()
    
    logger.info(f"Addon cancelled: tenant={tenant_id}, addon={addon_id}, by={cancelled_by.email}")
    
    return AddonCancelResponse(
        success=True,
        addon_id=addon_id,
        addon_name=addon_name,
        cancelled_at=datetime.utcnow(),
        message=f"Successfully cancelled {addon_name}"
    )


async def request_quota_increase(
    db: AsyncSession,
    tenant_id: UUID,
    payload: QuotaRequest,
    user: User
) -> QuotaRequestResponse:
    """
    Request a quota limit increase via Support Ticket.
    """
    # Create a support ticket automatically
    ticket_payload = TicketCreate(
        subject=f"Quota Increase Request: {payload.quota_id}",
        params={
            "category": "billing",
            "priority": "normal"
        },
        content=(
            f"Automated Request for Quota Increase\n\n"
            f"Quota: {payload.quota_id}\n"
            f"Requested Limit: {payload.requested_limit}\n"
            f"Reason: {payload.reason}\n\n"
            f"Please review and upgrade our plan or adjust limits."
        )
    )
    
    ticket = await support_service.create_ticket(db, ticket_payload, user)
    
    return QuotaRequestResponse(
        success=True,
        ticket_id=str(ticket.id),
        message=f"Quota request submitted. Ticket #{ticket.ticket_number} created."
    )

