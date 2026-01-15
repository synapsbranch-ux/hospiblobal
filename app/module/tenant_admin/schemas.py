"""
HOSPIGLOBAL - Tenant Admin Schemas
==================================
Pydantic schemas for the Tenant Admin Portal API.

Covers:
- Subscription management
- Marketplace add-ons
- Unified overview dashboard
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, date
from uuid import UUID
from enum import Enum

from app.module.system.models import AuditAction


# =============================================================================
# SUBSCRIPTION SCHEMAS
# =============================================================================

class CurrentPlanResponse(BaseModel):
    """Current tenant subscription plan details."""
    plan_id: str
    plan_name: str
    description: Optional[str] = None
    price_cents: int
    billing_period: str = "monthly"
    renewal_date: Optional[date] = None
    quota_limits: Dict[str, Any] = Field(default_factory=dict)
    features: List[str] = Field(default_factory=list)
    
    class Config:
        from_attributes = True


class AvailablePlanResponse(BaseModel):
    """Plan available for subscription."""
    id: str
    name: str
    description: Optional[str] = None
    price_cents: int
    quota_limits: Dict[str, Any] = Field(default_factory=dict)
    features: List[str] = Field(default_factory=list)
    is_current: bool = False
    is_upgrade: bool = False  # True if this plan costs more than current
    
    class Config:
        from_attributes = True


class PlanChangeRequest(BaseModel):
    """Request to change subscription plan."""
    new_plan_id: str = Field(..., description="Target plan ID")
    notes: Optional[str] = Field(None, max_length=500, description="Optional notes")


class PlanChangeResponse(BaseModel):
    """Response after plan change."""
    success: bool
    old_plan_id: Optional[str]
    new_plan_id: str
    effective_at: datetime
    message: str
    payment_id: Optional[str] = None


class SubscriptionHistoryItem(BaseModel):
    """Single entry in subscription history."""
    id: str
    old_plan_id: Optional[str]
    new_plan_id: str
    change_type: str
    changed_by_email: str
    effective_at: datetime
    notes: Optional[str] = None


class SubscriptionHistoryResponse(BaseModel):
    """Subscription change history."""
    items: List[SubscriptionHistoryItem]
    total: int


# =============================================================================
# MARKETPLACE SCHEMAS
# =============================================================================

class AddonFeature(BaseModel):
    """Feature provided by an addon."""
    id: str
    name: str
    description: Optional[str] = None


class MarketplaceAddonResponse(BaseModel):
    """Addon in the marketplace."""
    id: str
    name: str
    description: Optional[str] = None
    price_cents: int
    category: str = "addon"
    is_active: bool = True  # Whether addon is available in marketplace
    is_purchased: bool = False  # Whether tenant has purchased this
    purchased_at: Optional[datetime] = None
    features: List[AddonFeature] = Field(default_factory=list)
    
    class Config:
        from_attributes = True


class AddonPurchaseRequest(BaseModel):
    """Request to purchase an addon."""
    addon_id: str = Field(..., description="Addon to purchase")


class AddonPurchaseResponse(BaseModel):
    """Response after addon purchase."""
    success: bool
    addon_id: str
    addon_name: str
    purchased_at: datetime
    message: str
    payment_id: Optional[str] = None


# =============================================================================
# OVERVIEW SCHEMAS (Aggregated Dashboard)
# =============================================================================

class QuotaUsage(BaseModel):
    """Single quota usage indicator."""
    quota_id: str
    name: str
    used: int
    limit: int
    unit: str
    percentage: float = 0.0  # Calculated usage percentage
    
    def __init__(self, **data):
        super().__init__(**data)
        if self.limit > 0:
            self.percentage = round((self.used / self.limit) * 100, 1)


class StaffSummary(BaseModel):
    """Staff statistics summary."""
    total_users: int = 0
    active_users: int = 0
    inactive_users: int = 0
    admins: int = 0
    by_role: Dict[str, int] = Field(default_factory=dict)


class StructureSummary(BaseModel):
    """Organizational structure summary."""
    total_departments: int = 0
    active_departments: int = 0
    total_locations: int = 0
    buildings: int = 0
    floors: int = 0
    rooms: int = 0
    zones: int = 0


class SettingsPreview(BaseModel):
    """Quick preview of tenant settings."""
    timezone: str = "UTC"
    currency: str = "USD"
    date_format: str = "YYYY-MM-DD"
    logo_url: Optional[str] = None
    tenant_name: str = ""


class ActiveAddonSummary(BaseModel):
    """Summary of an active addon."""
    id: str
    name: str
    purchased_at: datetime
    expires_at: Optional[datetime] = None


class TenantOverviewResponse(BaseModel):
    """
    Complete tenant admin dashboard.
    
    Aggregates all tenant information in one response:
    - Subscription/Plan info
    - Quota usage
    - Active add-ons
    - Staff summary
    - Structure summary
    - Settings preview
    """
    # Tenant Identity
    tenant_id: str
    tenant_name: str
    
    # Plan Info
    current_plan: CurrentPlanResponse
    
    # Quota Usage
    quotas: List[QuotaUsage] = Field(default_factory=list)
    
    # Add-ons
    active_addons: List[ActiveAddonSummary] = Field(default_factory=list)
    addon_count: int = 0
    
    # Staff (from tenant.staff module)
    staff: StaffSummary = Field(default_factory=StaffSummary)
    
    # Structure (from tenant.structure module)
    structure: StructureSummary = Field(default_factory=StructureSummary)
    
    # Settings (from tenant.settings module)
    settings: SettingsPreview = Field(default_factory=SettingsPreview)
    
    # Timestamps
    generated_at: datetime = Field(default_factory=datetime.utcnow)


# =============================================================================
# AUDIT LOG SCHEMAS
# =============================================================================

class AuditLogRead(BaseModel):
    """Audit log entry for tenant admin view."""
    id: UUID
    action: AuditAction
    user_id: UUID
    target_table: str
    target_id: Optional[UUID] = None
    changes: Dict[str, Any] = Field(default_factory=dict)
    ip_address: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class AuditLogListResponse(BaseModel):
    """Paginated audit log response."""
    items: List[AuditLogRead]
    total: int
    page: int
    per_page: int

