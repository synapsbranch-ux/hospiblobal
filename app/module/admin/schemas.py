"""
HOSPIGLOBAL - Admin Module Schemas (God Mode DTOs)
===================================================
Comprehensive Pydantic DTOs for Super Admin Backoffice operations.

Sections:
    - Dashboard & Stats
    - Tenant Management (CRUD + Overrides)
    - Global User Management
    - Catalogue (Plans & Addons)
    - System & Infrastructure
    - Audit Logging
"""

from pydantic import BaseModel, Field, EmailStr, field_validator
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from uuid import UUID
from enum import Enum

from app.module.auth.models import UserRole


# =============================================================================
# DASHBOARD & STATS
# =============================================================================

class SystemHealthStatus(str, Enum):
    """System component health status."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"


class ServiceHealth(BaseModel):
    """Health status for a single service."""
    name: str
    status: SystemHealthStatus = SystemHealthStatus.HEALTHY
    latency_ms: Optional[float] = None
    message: Optional[str] = None


class GlobalStats(BaseModel):
    """
    Dashboard KPIs for Super Admin.
    All financial values in cents to avoid float precision issues.
    """
    # Financial KPIs
    mrr_cents: int = Field(description="Monthly Recurring Revenue in cents")
    arr_cents: int = Field(description="Annual Recurring Revenue in cents")
    arpu_cents: int = Field(description="Average Revenue Per User in cents")
    
    # Growth KPIs
    total_tenants: int
    active_tenants: int
    trial_tenants: int
    suspended_tenants: int
    new_tenants_this_month: int
    
    # User Stats
    total_users: int
    active_users_today: int
    
    # System Health
    services: List[ServiceHealth] = Field(default_factory=list)
    
    # Timestamp
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class ActivityType(str, Enum):
    """Types of activities in the feed."""
    TENANT_CREATED = "tenant_created"
    TENANT_UPGRADED = "tenant_upgraded"
    TENANT_SUSPENDED = "tenant_suspended"
    PAYMENT_RECEIVED = "payment_received"
    PAYMENT_FAILED = "payment_failed"
    USER_REGISTERED = "user_registered"
    ADMIN_LOGIN = "admin_login"
    SYSTEM_ALERT = "system_alert"


class ActivityFeedItem(BaseModel):
    """Single item in the live activity feed."""
    id: str
    type: ActivityType
    message: str
    tenant_id: Optional[UUID] = None
    tenant_name: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ActivityFeedResponse(BaseModel):
    """Paginated activity feed response."""
    items: List[ActivityFeedItem]
    total: int
    page: int
    per_page: int


# =============================================================================
# TENANT MANAGEMENT
# =============================================================================

class TenantBase(BaseModel):
    """Base tenant fields."""
    name: str = Field(min_length=1, max_length=100, description="Institution Name")
    domains: List[str] = Field(default_factory=list, description="Associated domains")
    plan_id: str = Field(description="Subscription Plan ID")


class TenantCreate(TenantBase):
    """Payload for creating a new tenant (Provisioning)."""
    config_overrides: Dict[str, Any] = Field(default_factory=dict)
    timezone: str = Field(default="UTC", description="Tenant timezone")
    country_code: str = Field(default="US", max_length=2)
    
    # Optional first admin user
    admin_email: Optional[EmailStr] = None
    admin_first_name: Optional[str] = None
    admin_last_name: Optional[str] = None


class TenantUpdate(BaseModel):
    """Payload for updating a tenant (partial update)."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    domains: Optional[List[str]] = None
    plan_id: Optional[str] = None
    is_active: Optional[bool] = None
    config_overrides: Optional[Dict[str, Any]] = None
    timezone: Optional[str] = None
    country_code: Optional[str] = Field(None, max_length=2)


class TenantSuspend(BaseModel):
    """Payload for suspending a tenant (Kill Switch)."""
    reason: str = Field(min_length=1, max_length=500, description="Suspension reason")
    notify_admin: bool = Field(default=True, description="Send email to tenant admin")
    scheduled_deletion_days: Optional[int] = Field(
        default=None, 
        description="Days until hard delete (GDPR). None = indefinite suspension."
    )


class TenantResponse(TenantBase):
    """Standard Tenant Response."""
    id: UUID
    is_active: bool
    config_overrides: Dict[str, Any]
    created_at: datetime
    
    class Config:
        from_attributes = True


class TenantAdminRead(BaseModel):
    """
    Full Tenant details for Admin view (360° view).
    Includes computed stats and relationships.
    """
    id: UUID
    name: str
    domains: List[str]
    plan_id: str
    plan_name: Optional[str] = None
    is_active: bool
    
    # Configuration
    config_overrides: Dict[str, Any]
    timezone: str = "UTC"
    country_code: str = "US"
    
    # Stats
    user_count: int = 0
    storage_used_bytes: int = 0
    api_calls_this_month: int = 0
    
    # Billing
    subscription_status: Optional[str] = None
    last_payment_at: Optional[datetime] = None
    mrr_cents: int = 0
    
    # Primary Admin
    primary_admin_email: Optional[str] = None
    primary_admin_name: Optional[str] = None
    
    # Timestamps
    created_at: datetime
    suspended_at: Optional[datetime] = None
    suspension_reason: Optional[str] = None
    
    class Config:
        from_attributes = True


class TenantListResponse(BaseModel):
    """Paginated tenant list response."""
    items: List[TenantAdminRead]
    total: int
    page: int
    per_page: int
    filters_applied: Dict[str, Any] = Field(default_factory=dict)


class ImpersonationToken(BaseModel):
    """Response for impersonation request."""
    access_token: str
    token_type: str = "Bearer"
    expires_in: int = Field(description="Token validity in seconds")
    impersonated_user_id: str
    impersonated_user_email: str
    tenant_id: str
    tenant_name: str
    warning: str = "This token is for support purposes only. All actions are logged."


# =============================================================================
# GLOBAL USER MANAGEMENT
# =============================================================================

class GlobalUserRead(BaseModel):
    """
    User details for cross-tenant admin view.
    Includes tenant information.
    """
    id: UUID
    email: str
    first_name: str
    last_name: str
    full_name: str
    role: UserRole
    is_active: bool
    
    # Tenant Info
    tenant_id: UUID
    tenant_name: str
    
    # Activity
    created_at: datetime
    last_login: Optional[datetime] = None
    login_count: int = 0
    
    # Cognito
    cognito_sub: str
    mfa_enabled: bool = False
    
    class Config:
        from_attributes = True


class GlobalUserListResponse(BaseModel):
    """Paginated global user list response."""
    items: List[GlobalUserRead]
    total: int
    page: int
    per_page: int


class UserAction(BaseModel):
    """Payload for user actions (ban, reset, etc.)."""
    action: Literal["ban", "unban", "reset_password", "force_logout"]
    reason: Optional[str] = Field(None, max_length=500)
    notify_user: bool = Field(default=True)


class UserActionResult(BaseModel):
    """Result of a user action."""
    success: bool
    action: str
    user_id: str
    message: str
    cognito_synced: bool = False


# =============================================================================
# USER ONBOARDING SCHEMAS
# =============================================================================

class UserInvite(BaseModel):
    """
    Payload for inviting a new user (Onboarding).
    Trigger: Cognito User Creation + DB Link.
    """
    email: EmailStr
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    tenant_id: UUID = Field(description="Target Tenant ID")
    role: UserRole = Field(default=UserRole.RECEPTIONIST, description="Initial Role")


# =============================================================================
# CATALOGUE MANAGEMENT
# =============================================================================

class PlanRead(BaseModel):
    """Plan details for admin view."""
    id: str
    name: str
    description: Optional[str] = None
    price_cents: int
    billing_period: str = "monthly"
    quota_limits: Dict[str, Any]
    features: List[str] = Field(default_factory=list)
    is_active: bool
    tenant_count: int = 0
    
    class Config:
        from_attributes = True


class PlanUpdate(BaseModel):
    """Payload for updating a plan."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    price_cents: Optional[int] = Field(None, ge=0)
    quota_limits: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class AddonRead(BaseModel):
    """Addon details for admin view."""
    id: str
    name: str
    description: Optional[str] = None
    price_cents: int
    features: List[str] = Field(default_factory=list)
    is_active: bool
    
    class Config:
        from_attributes = True


class AddonUpdate(BaseModel):
    """Payload for updating an addon."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    price_cents: Optional[int] = Field(None, ge=0)
    is_active: Optional[bool] = None


# =============================================================================
# SYSTEM & INFRASTRUCTURE
# =============================================================================

class MaintenanceState(BaseModel):
    """Maintenance mode state."""
    enabled: bool
    message: Optional[str] = Field(None, max_length=500)
    estimated_end: Optional[datetime] = None
    allowed_ips: List[str] = Field(default_factory=list, description="IPs that bypass maintenance")
    started_at: Optional[datetime] = None
    started_by: Optional[str] = None


class MaintenanceToggle(BaseModel):
    """Payload to toggle maintenance mode."""
    enabled: bool
    message: str = Field(default="System under maintenance. Please try again later.")
    estimated_duration_minutes: Optional[int] = None
    allowed_ips: List[str] = Field(default_factory=list)


class CacheClearRequest(BaseModel):
    """Payload for cache clear operation."""
    scope: Literal["all", "tenants", "users", "plans", "sessions"] = "all"
    tenant_id: Optional[UUID] = Field(None, description="Clear cache for specific tenant only")


class CacheClearResult(BaseModel):
    """Result of cache clear operation."""
    success: bool
    keys_deleted: int
    scope: str
    message: str


# =============================================================================
# AUDIT LOGGING
# =============================================================================

class AuditAction(str, Enum):
    """Types of auditable actions."""
    # Auth
    ADMIN_LOGIN = "admin_login"
    ADMIN_LOGOUT = "admin_logout"
    IMPERSONATION = "impersonation"
    
    # Tenant
    TENANT_CREATE = "tenant_create"
    TENANT_UPDATE = "tenant_update"
    TENANT_SUSPEND = "tenant_suspend"
    TENANT_DELETE = "tenant_delete"
    TENANT_PLAN_CHANGE = "tenant_plan_change"
    
    # User
    USER_BAN = "user_ban"
    USER_UNBAN = "user_unban"
    USER_PASSWORD_RESET = "user_password_reset"
    
    # System
    MAINTENANCE_ON = "maintenance_on"
    MAINTENANCE_OFF = "maintenance_off"
    CACHE_CLEAR = "cache_clear"
    
    # Catalogue
    PLAN_UPDATE = "plan_update"
    ADDON_UPDATE = "addon_update"


class AuditLogRead(BaseModel):
    """Audit log entry for admin view."""
    id: str
    action: AuditAction
    admin_id: str
    admin_email: str
    target_type: Optional[str] = None  # "tenant", "user", "plan", "system"
    target_id: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    ip_address: str
    user_agent: Optional[str] = None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    """Paginated audit log response."""
    items: List[AuditLogRead]
    total: int
    page: int
    per_page: int
    filters_applied: Dict[str, Any] = Field(default_factory=dict)


# =============================================================================
# ANNOUNCEMENTS & COMMUNICATION
# =============================================================================

class AnnouncementCreate(BaseModel):
    """Create a global announcement."""
    title: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=2000)
    type: Literal["info", "warning", "critical"] = "info"
    target: Literal["all", "admins", "specific_plans"] = "all"
    target_plan_ids: List[str] = Field(default_factory=list)
    expires_at: Optional[datetime] = None


class AnnouncementRead(BaseModel):
    """Announcement details."""
    id: str
    title: str
    message: str
    type: str
    target: str
    is_active: bool
    created_at: datetime
    expires_at: Optional[datetime] = None
    created_by: str
