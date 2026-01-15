"""
HOSPIGLOBAL - Tenant Admin Models
=================================
Database models for tenant commercial operations:
- TenantAddon: Purchased add-ons per tenant
- TenantSubscriptionHistory: Audit trail for plan changes
"""

from sqlmodel import SQLModel, Field
from sqlalchemy import Column, String, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from typing import Optional
from datetime import datetime
from enum import Enum
import uuid


# =============================================================================
# ENUMS
# =============================================================================

class ChangeType(str, Enum):
    """Type of subscription change."""
    INITIAL = "initial"       # First subscription
    UPGRADE = "upgrade"       # Moving to higher tier
    DOWNGRADE = "downgrade"   # Moving to lower tier
    CANCEL = "cancel"         # Cancellation


# =============================================================================
# TENANT ADDON (Many-to-Many: Tenant <-> MarketAddon)
# =============================================================================

class TenantAddon(SQLModel, table=True):
    """
    Association table tracking purchased add-ons per tenant.
    
    An addon can be:
    - One-time purchase (expires_at = None)
    - Time-limited (expires_at set)
    - Recurring (linked to Stripe subscription item)
    """
    __tablename__ = "tenant_addons"
    
    # Primary Key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant relationship (CRITICAL: Tenant Isolation)
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True),
        description="Tenant that purchased the addon"
    )
    
    # Addon reference
    addon_id: str = Field(
        sa_column=Column(String(100), ForeignKey("market_addons.id"), nullable=False),
        description="Purchased addon ID"
    )
    
    # Purchase info
    purchased_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="When the addon was purchased"
    )
    
    purchased_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False),
        description="User who made the purchase"
    )
    
    # Expiration (for time-limited add-ons)
    expires_at: Optional[datetime] = Field(
        default=None,
        description="When the addon expires (null = permanent)"
    )
    
    # Status
    is_active: bool = Field(
        default=True,
        description="Whether the addon is currently active"
    )
    
    # Stripe integration (future)
    stripe_subscription_item_id: Optional[str] = Field(
        default=None,
        max_length=255,
        description="Stripe subscription item ID for recurring add-ons"
    )
    
    # Payment reference
    payment_id: Optional[str] = Field(
        default=None,
        max_length=255,
        description="External payment reference"
    )
    
    def __repr__(self) -> str:
        return f"<TenantAddon {self.addon_id} for Tenant {self.tenant_id}>"


# =============================================================================
# TENANT SUBSCRIPTION HISTORY (Audit Trail)
# =============================================================================

class TenantSubscriptionHistory(SQLModel, table=True):
    """
    Audit trail for subscription/plan changes.
    
    Records every plan change for compliance and debugging.
    """
    __tablename__ = "tenant_subscription_history"
    
    # Primary Key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant relationship
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True),
        description="Tenant whose plan changed"
    )
    
    # Plan change details
    old_plan_id: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Previous plan ID (null for initial subscription)"
    )
    
    new_plan_id: str = Field(
        max_length=100,
        description="New plan ID"
    )
    
    change_type: ChangeType = Field(
        sa_column=Column(String(20), nullable=False),
        description="Type of change"
    )
    
    # Who made the change
    changed_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False),
        description="User who initiated the change"
    )
    
    # When
    effective_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="When the change took effect"
    )
    
    # Additional info
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Optional notes about the change"
    )
    
    # Payment tracking
    payment_id: Optional[str] = Field(
        default=None,
        max_length=255,
        description="External payment reference (Stripe, etc.)"
    )
    
    # Price at time of change (snapshot)
    price_cents: Optional[int] = Field(
        default=None,
        description="Price in cents at time of change"
    )
    
    def __repr__(self) -> str:
        return f"<SubscriptionHistory {self.tenant_id}: {self.old_plan_id} -> {self.new_plan_id}>"
