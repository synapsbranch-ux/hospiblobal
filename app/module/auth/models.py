"""
HOSPIGLOBAL - Auth Module Models
=================================
Modèles SQLModel pour l'authentification multi-tenant.
"""

from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, String, ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid  # <--- On utilise ce module pour les types


# =============================================================================
# ENUMS
# =============================================================================

class UserRole(str, Enum):
    """
    Rôles disponibles dans le système Hospiglobal.
    
    Hiérarchie:
        - SUPER_ADMIN: Propriétaire SaaS (toi)
        - TENANT_ADMIN: Directeur d'hôpital/clinique
        - Rôles métier: DOCTOR, NURSE, RECEPTIONIST, etc.
    """
    SUPER_ADMIN = "SUPER_ADMIN"       # SaaS Owner (cross-tenant)
    TENANT_ADMIN = "TENANT_ADMIN"     # Directeur Hôpital/Clinique
    DOCTOR = "DOCTOR"                 # Médecin
    NURSE = "NURSE"                   # Infirmier
    RECEPTIONIST = "RECEPTIONIST"     # Accueil/Secrétaire
    BILLING_AGENT = "BILLING_AGENT"   # Caissier/Comptable
    LAB_TECH = "LAB_TECH"             # Technicien Labo
    PHARMACIST = "PHARMACIST"         # Pharmacien
    RADIOLOGIST = "RADIOLOGIST"       # Radiologue/Technicien Radio
    PATIENT = "PATIENT"               # Portail patient futur


# =============================================================================
# USER MODEL
# =============================================================================

class User(SQLModel, table=True):
    """
    User account linked to AWS Cognito identity.
    """
    __tablename__ = "users"
    
    # Primary key (Internal ID)
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # AWS Cognito Link (Immutable Identity ID)
    cognito_sub: str = Field(
        sa_column=Column(String, unique=True, index=True, nullable=False),
        description="AWS Cognito Subject ID (Immutable)"
    )
    
    # Tenant Binding (Strict Isolation)
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True),
        description="Tenant this user belongs to"
    )
    
    # Profile Data
    email: str = Field(
        max_length=255,
        sa_column_kwargs={"index": True},
        description="Email address"
    )
    
    first_name: str = Field(max_length=100)
    last_name: str = Field(max_length=100)
    
    # RBAC
    role: UserRole = Field(
        sa_column=Column(String, nullable=False, default=UserRole.RECEPTIONIST),
        description="Role within the tenant"
    )
    
    # Permissions (JSONB for flexibility)
    permissions: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Custom permissions and feature flags"
    )
    
    # Status
    is_active: bool = Field(default=True)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = Field(default=None)
    
    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"
    
    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role}) - Tenant: {self.tenant_id}>"


# =============================================================================
# PYDANTIC SCHEMAS (API DTOs)
# =============================================================================

class UserCreate(SQLModel):
    """
    Schema for internal user creation (post-Cognito signup).
    """
    email: str = Field(max_length=255)
    cognito_sub: str = Field(description="Cognito Subject ID")
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    role: UserRole = Field(default=UserRole.RECEPTIONIST)


class UserResponse(SQLModel):
    """Schema for user API responses."""
    # === CORRECTION ICI : Utilisation de uuid.UUID au lieu de str ===
    id: uuid.UUID
    cognito_sub: str
    tenant_id: uuid.UUID
    # ================================================================
    
    email: str
    first_name: str
    last_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime]
    
    class Config:
        from_attributes = True


class UserUpdate(SQLModel):
    """Schema for updating user profile."""
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None