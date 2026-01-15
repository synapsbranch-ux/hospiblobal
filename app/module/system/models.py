"""
HOSPIGLOBAL - System Models
============================
System-level database models.

Tables:
    - sys_sequences: Human-readable ID generators per tenant
    - sys_clinical_templates: Dynamic form definitions by specialty
    - sys_audit_logs: Compliance audit trail
    - sys_ai_usage: AI feature usage and cost tracking
"""

from sqlmodel import SQLModel, Field
from sqlalchemy import Column, String, ForeignKey, Text, Integer, Float
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum
import uuid


# =============================================================================
# ENUMS
# =============================================================================

class AuditAction(str, Enum):
    """Types of auditable actions."""
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    LOGIN = "login"
    LOGOUT = "logout"
    EXPORT = "export"
    PRINT = "print"


class AIFeature(str, Enum):
    """AI features for usage tracking."""
    SCRIBE = "scribe"           # Clinical note transcription
    DOC_PARSER = "doc_parser"   # Document OCR/parsing
    SUMMARY = "summary"         # Patient summary generation
    CODING = "coding"           # ICD-10 code suggestion
    TRANSLATION = "translation" # Multi-language translation
    CHATBOT = "chatbot"         # Patient chatbot


# =============================================================================
# SEQUENCES (Human ID Generators)
# =============================================================================

class Sequence(SQLModel, table=True):
    """
    Human-readable ID sequence generator.
    
    Each tenant has its own sequences for different entity types.
    This allows generating IDs like:
        - PAT-2025-0001 (patients)
        - INV-2025-0001 (invoices)
        - ENC-2025-0001 (encounters)
    
    The sequence is per-tenant to ensure each hospital has
    its own numbering starting from 1.
    """
    __tablename__ = "sys_sequences"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant (per-tenant sequences)
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Sequence identifier
    code: str = Field(
        max_length=50,
        description="Sequence code (e.g., 'PATIENT', 'INVOICE')"
    )
    
    # Prefix for generated IDs
    prefix: str = Field(
        max_length=20,
        description="ID prefix (e.g., 'PAT-', 'INV-')"
    )
    
    # Include year in ID
    include_year: bool = Field(
        default=True,
        description="Include year in ID (PAT-2025-0001 vs PAT-0001)"
    )
    
    # Current value
    current_value: int = Field(
        default=0,
        description="Current sequence value"
    )
    
    # Padding (number of digits)
    padding: int = Field(
        default=4,
        description="Zero-padding for number (4 = 0001)"
    )
    
    # Year tracking (reset sequence each year if needed)
    current_year: Optional[int] = Field(
        default=None,
        description="Current year (for yearly reset)"
    )
    
    reset_yearly: bool = Field(
        default=True,
        description="Reset sequence at start of new year"
    )
    
    class Config:
        # Unique constraint: one sequence per tenant per code
        pass
    
    def __repr__(self) -> str:
        return f"<Sequence {self.tenant_id}/{self.code}: {self.current_value}>"


# =============================================================================
# CLINICAL TEMPLATES (Dynamic Forms)
# =============================================================================

class ClinicalTemplate(SQLModel, table=True):
    """
    Dynamic clinical form template.
    
    Defines what fields appear in the clinical notes UI
    based on specialty or encounter type.
    
    structure JSONB example:
    [
        {
            "field": "chief_complaint",
            "type": "text",
            "label": "Chief Complaint",
            "required": true
        },
        {
            "field": "vision_od",
            "type": "number",
            "label": "Vision OD",
            "step": 0.25,
            "section": "Ophthalmology"
        },
        {
            "field": "dental_chart",
            "type": "dental_chart",
            "label": "Dental Chart",
            "section": "Dentistry"
        }
    ]
    
    Field types:
        - text, textarea: Free text
        - number: Numeric input
        - select: Dropdown
        - checkbox: Boolean
        - date: Date picker
        - dental_chart: Special dental odontogram
        - vision_chart: Special vision fields
        - body_diagram: Clickable body diagram
    """
    __tablename__ = "sys_clinical_templates"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant (optional - null = global template)
    tenant_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=True, index=True),
        description="Tenant-specific template (null = global)"
    )
    
    # Specialty link
    specialty_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("ref_specialties.id"), nullable=True),
        description="Medical specialty this template is for"
    )
    
    # Template info
    name: str = Field(
        max_length=100,
        description="Template name"
    )
    
    description: Optional[str] = Field(
        default=None,
        max_length=500
    )
    
    # Form structure
    structure: List[Dict[str, Any]] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default="[]"),
        description="Form field definitions"
    )
    
    # Default values
    defaults: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Default values for fields"
    )
    
    # Status
    is_active: bool = Field(default=True)
    is_default: bool = Field(
        default=False,
        description="Default template for this specialty"
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    def __repr__(self) -> str:
        return f"<ClinicalTemplate {self.name}>"


# =============================================================================
# AUDIT LOGS (Compliance)
# =============================================================================

class AuditLog(SQLModel, table=True):
    """
    Compliance audit log.
    
    Records all significant actions for legal and security compliance:
        - Data access (who viewed what patient)
        - Data modifications (what was changed)
        - Authentication events (logins, logouts)
        - Exports and prints
    
    changes JSONB example:
    {
        "old": {"status": "active"},
        "new": {"status": "suspended"},
        "fields_changed": ["status"]
    }
    """
    __tablename__ = "sys_audit_logs"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Who
    user_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    )
    
    # What action
    action: AuditAction = Field(
        sa_column=Column(String(20), nullable=False)
    )
    
    # What entity
    target_table: str = Field(
        max_length=100,
        description="Table name (e.g., 'emr_patients')"
    )
    
    target_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True),
        description="Primary key of the affected record"
    )
    
    # Changes (for UPDATE actions)
    changes: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Old/new values for updates"
    )
    
    # Context
    ip_address: Optional[str] = Field(
        default=None,
        max_length=45,  # IPv6 compatible
        description="Client IP address"
    )
    
    user_agent: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Browser user agent"
    )
    
    # Additional context
    extra_data: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Additional context"
    )
    
    # When
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column_kwargs={"index": True}
    )
    
    def __repr__(self) -> str:
        return f"<AuditLog {self.action} on {self.target_table}>"


# =============================================================================
# AI USAGE (Cost Tracking)
# =============================================================================

class AIUsage(SQLModel, table=True):
    """
    AI feature usage and cost tracking.
    
    Records each AI API call for:
        - Cost accounting per tenant
        - Usage analytics
        - Billing (if AI is charged separately)
    """
    __tablename__ = "sys_ai_usage"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # User (optional)
    user_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    )
    
    # Feature
    feature: AIFeature = Field(
        sa_column=Column(String(30), nullable=False)
    )
    
    # Model used
    model: str = Field(
        max_length=100,
        description="AI model name (e.g., 'gpt-4', 'claude-3')"
    )
    
    # Token usage
    tokens_input: int = Field(
        default=0,
        description="Input tokens consumed"
    )
    
    tokens_output: int = Field(
        default=0,
        description="Output tokens consumed"
    )
    
    # Cost
    cost_usd: float = Field(
        default=0.0,
        sa_column=Column(Float, nullable=False, default=0.0),
        description="Estimated cost in USD"
    )
    
    # Request metadata
    request_metadata: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Request context"
    )
    
    # Response time
    latency_ms: Optional[int] = Field(
        default=None,
        description="Response time in milliseconds"
    )
    
    # Success
    success: bool = Field(default=True)
    error_message: Optional[str] = Field(default=None, max_length=500)
    
    # When
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column_kwargs={"index": True}
    )
    
    def __repr__(self) -> str:
        return f"<AIUsage {self.feature}: {self.tokens_input + self.tokens_output} tokens>"
