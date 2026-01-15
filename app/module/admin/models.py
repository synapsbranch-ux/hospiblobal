"""
HOSPIGLOBAL - Admin Module Models (SaaS Core)
==============================================
Modèles SQLModel pour la gestion du SaaS Multi-Tenant.

ARCHITECTURE:
Ce module contient TOUS les modèles de données du noyau SaaS:
- Catalogues (référence): Features, Quotas
- Produits commerciaux: Plans, Addons
- Clients: Tenants

RELATIONS:
    Plan ──────────┐
         ├── M:N ──┼── CatalogFeature
    MarketAddon ───┘
         │
    Tenant ── N:1 ── Plan

PRÊT POUR ALEMBIC:
Tous les modèles utilisent SQLModel avec table=True,
ce qui les enregistre automatiquement dans SQLModel.metadata.
"""

from sqlmodel import SQLModel, Field, Relationship, Column
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from enum import Enum
import uuid


# =============================================================================
# ENUMS
# =============================================================================

class FeatureCategory(str, Enum):
    """Categories of features for organization and filtering."""
    
    MODULE = "module"           # Major system modules (LAB, RH, etc.)
    INTEGRATION = "integration" # External integrations (HL7, FHIR, etc.)
    SECURITY = "security"       # Security features (2FA, SSO, etc.)
    REPORTING = "reporting"     # Reporting & analytics features
    SUPPORT = "support"         # Support tiers (email, phone, dedicated)
    ADDON = "addon"             # Optional add-on features


# =============================================================================
# LINK TABLES (Many-to-Many Associations)
# =============================================================================

class PlanFeatureLink(SQLModel, table=True):
    """
    Association table: Plan <-> CatalogFeature (Many-to-Many).
    
    Links a subscription plan to its included features.
    """
    __tablename__ = "plan_feature_links"
    
    plan_id: str = Field(
        foreign_key="plans.id",
        primary_key=True,
        description="Plan ID"
    )
    feature_id: str = Field(
        foreign_key="catalog_features.id",
        primary_key=True,
        description="Feature ID"
    )


class AddonFeatureLink(SQLModel, table=True):
    """
    Association table: MarketAddon <-> CatalogFeature (Many-to-Many).
    
    Links a marketplace addon to the features it provides.
    """
    __tablename__ = "addon_feature_links"
    
    addon_id: str = Field(
        foreign_key="market_addons.id",
        primary_key=True,
        description="Addon ID"
    )
    feature_id: str = Field(
        foreign_key="catalog_features.id",
        primary_key=True,
        description="Feature ID"
    )


# =============================================================================
# CATALOG TABLES (Reference Data)
# =============================================================================

class CatalogFeature(SQLModel, table=True):
    """
    Reference table for all available features in the system.
    
    Features use a hierarchical ID format:
        - Module: "mod:{module}:{feature}" (e.g., "mod:lab:results")
        - Integration: "int:{system}" (e.g., "int:hl7_v2")
        - Security: "sec:{feature}" (e.g., "sec:sso_saml")
    
    Relationships:
        - Plans: Many-to-Many via PlanFeatureLink
        - Addons: Many-to-Many via AddonFeatureLink
    """
    __tablename__ = "catalog_features"
    
    id: str = Field(
        primary_key=True,
        max_length=100,
        description="Semantic feature ID (e.g., 'mod:lab:results')"
    )
    name: str = Field(
        max_length=200,
        description="Human-readable feature name"
    )
    description: Optional[str] = Field(
        default=None,
        max_length=1000,
        description="Detailed feature description"
    )
    category: FeatureCategory = Field(
        default=FeatureCategory.MODULE,
        description="Feature category"
    )
    is_core: bool = Field(
        default=False,
        description="True if included in all plans by default"
    )
    
    # Relationships (back-populates)
    plans: List["Plan"] = Relationship(
        back_populates="features",
        link_model=PlanFeatureLink
    )
    addons: List["MarketAddon"] = Relationship(
        back_populates="features",
        link_model=AddonFeatureLink
    )


class CatalogQuota(SQLModel, table=True):
    """
    Reference table for all quota types in the system.
    
    Quotas define measurable limits that can be applied to plans.
    The actual limits are stored in Plan.quota_limits as JSONB.
    
    Examples:
        - quota:storage (GB)
        - quota:users (count)
        - quota:api_requests (per month)
    """
    __tablename__ = "catalog_quotas"
    
    id: str = Field(
        primary_key=True,
        max_length=100,
        description="Semantic quota ID (e.g., 'quota:storage')"
    )
    name: str = Field(
        max_length=200,
        description="Human-readable quota name"
    )
    unit: str = Field(
        max_length=50,
        description="Unit of measurement (GB, users, etc.)"
    )
    description: Optional[str] = Field(
        default=None,
        max_length=1000,
        description="Detailed quota description"
    )
    default_value: Optional[int] = Field(
        default=None,
        description="Default limit if not specified in plan"
    )


# =============================================================================
# COMMERCIAL PRODUCTS
# =============================================================================

class Plan(SQLModel, table=True):
    """
    Subscription plans available for purchase.
    
    Plans define:
        - Price (in cents for precision)
        - Included features (via relationship)
        - Quota limits (as JSONB for flexibility)
    
    ID format: "tier_{level}" (e.g., "tier_starter", "tier_hospital")
    
    JSONB quota_limits example:
        {
            "quota:storage": 100,
            "quota:users": 50,
            "quota:api_requests": 10000
        }
    """
    __tablename__ = "plans"
    
    id: str = Field(
        primary_key=True,
        max_length=100,
        description="Plan ID (e.g., 'tier_hospital')"
    )
    name: str = Field(
        max_length=200,
        description="Display name"
    )
    description: Optional[str] = Field(
        default=None,
        max_length=1000
    )
    price_cents: int = Field(
        default=0,
        ge=0,
        description="Monthly price in cents (e.g., 9900 = $99.00)"
    )
    is_active: bool = Field(
        default=True,
        description="Whether this plan is available for purchase"
    )
    
    # JSONB column for flexible quota storage
    quota_limits: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}")
    )
    
    # Relationships
    features: List[CatalogFeature] = Relationship(
        back_populates="plans",
        link_model=PlanFeatureLink
    )
    tenants: List["Tenant"] = Relationship(back_populates="plan")


class MarketAddon(SQLModel, table=True):
    """
    Marketplace add-ons that can be purchased separately.
    
    Addons provide additional features beyond the base plan.
    They can be added to any tenant regardless of their plan.
    
    ID format: "addon_{name}" (e.g., "addon_advanced_analytics")
    """
    __tablename__ = "market_addons"
    
    id: str = Field(
        primary_key=True,
        max_length=100,
        description="Addon ID (e.g., 'addon_advanced_analytics')"
    )
    name: str = Field(
        max_length=200,
        description="Display name"
    )
    description: Optional[str] = Field(
        default=None,
        max_length=1000
    )
    price_cents: int = Field(
        default=0,
        ge=0,
        description="Monthly price in cents"
    )
    is_active: bool = Field(
        default=True,
        description="Whether this addon is available for purchase"
    )
    
    # Relationships
    features: List[CatalogFeature] = Relationship(
        back_populates="addons",
        link_model=AddonFeatureLink
    )


# =============================================================================
# TENANT (Client/Customer)
# =============================================================================

class Tenant(SQLModel, table=True):
    """
    Multi-tenant customer (medical institution).
    
    Each tenant represents a hospital, clinic, or medical organization
    that uses the SaaS platform.
    
    CRITICAL: This is the core of the multi-tenant architecture.
    The TenantMiddleware resolves tenants by domain name.
    
    JSONB config_overrides example (exceptions to plan):
        {
            "quota:storage": 200,  # Override: More storage than plan
            "feature:beta_access": true  # Special flag
        }
    """
    __tablename__ = "tenants"
    
    # UUID primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Basic info
    name: str = Field(
        max_length=200,
        description="Institution name"
    )
    
    # Domain resolution for multi-tenancy
    domains: List[str] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default="[]"),
        description="List of domains that resolve to this tenant"
    )
    
    # Plan relationship
    plan_id: Optional[str] = Field(
        default=None,
        foreign_key="plans.id",
        description="Subscription plan"
    )
    plan: Optional[Plan] = Relationship(back_populates="tenants")
    
    # JSONB for flexible configuration overrides
    config_overrides: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Plan exceptions and custom configuration"
    )
    
    # Status
    is_active: bool = Field(
        default=True,
        description="Whether tenant is active"
    )
    
    # Timestamps - naive datetime (UTC assumed)
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Creation timestamp (UTC)"
    )
    
    def __repr__(self) -> str:
        return f"<Tenant {self.name} ({self.id})>"


# =============================================================================
# PYDANTIC SCHEMAS (API DTOs)
# =============================================================================

# Tenant DTOs moved to app.module.admin.schemas


class PlanResponse(SQLModel):
    """Schema for plan API responses."""
    id: str
    name: str
    description: Optional[str]
    price_cents: int
    quota_limits: Dict[str, Any]
    is_active: bool


class FeatureResponse(SQLModel):
    """Schema for feature API responses."""
    id: str
    name: str
    description: Optional[str]
    category: FeatureCategory
    is_core: bool
