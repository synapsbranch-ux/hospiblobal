"""
HOSPIGLOBAL - Dental Models (Add-on)
=====================================
Dental chart and treatment models.

Tables:
    - dent_charts: Patient dental chart (odontogram)
    - dent_treatments: Dental procedures/treatments
"""

from sqlmodel import SQLModel, Field
from sqlalchemy import Column, String, ForeignKey, Text, Integer
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum
import uuid


# =============================================================================
# DENTAL CHART
# =============================================================================

class DentalChart(SQLModel, table=True):
    """
    Patient dental chart (Odontogram).
    
    Stores the state of all 32 adult teeth using ISO notation (11-48).
    Updated incrementally as treatments are performed.
    
    chart_data JSONB structure:
    {
        "11": {"status": "healthy"},
        "12": {"status": "filling", "surface": "MO", "material": "composite", "date": "2024-01-15"},
        "18": {"status": "missing", "reason": "extraction", "date": "2020-06-10"},
        "21": {"status": "caries", "surface": "D", "severity": "moderate"},
        "36": {"status": "crown", "material": "ceramic", "date": "2023-05-20"},
        "46": {"status": "root_canal", "posts": true, "crown": true}
    }
    
    Status values:
        - healthy: Normal tooth
        - caries: Cavity/decay
        - filling: Has filling
        - crown: Has crown
        - root_canal: Root canal treatment
        - bridge: Part of bridge
        - implant: Dental implant
        - missing: Tooth missing
        - impacted: Impacted (wisdom tooth)
        - primary: Primary/baby tooth still present
    
    Surface notation (for fillings/caries):
        M=Mesial, D=Distal, O=Occlusal, B=Buccal, L=Lingual
        Combined: MO, MOD, etc.
    """
    __tablename__ = "dent_charts"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Patient (one chart per patient)
    patient_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("emr_patients.id"), nullable=False, unique=True, index=True)
    )
    
    # Chart data (all teeth)
    chart_data: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="State of all teeth"
    )
    
    # Periodontal data (gum health)
    periodontal_data: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Periodontal pocket depths, bleeding points"
    )
    
    # Overall notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Last update
    last_updated_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<DentalChart for Patient {self.patient_id}>"


# =============================================================================
# DENTAL TREATMENT
# =============================================================================

class DentalTreatment(SQLModel, table=True):
    """
    Dental procedure/treatment record.
    
    Records each dental procedure performed,
    linking to specific tooth/teeth and service for billing.
    """
    __tablename__ = "dent_treatments"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Encounter
    encounter_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("med_encounters.id"), nullable=False, index=True)
    )
    
    # Patient
    patient_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("emr_patients.id"), nullable=False, index=True)
    )
    
    # Tooth (ISO number 11-48) or region
    tooth_number: Optional[int] = Field(
        default=None,
        ge=11,
        le=48,
        description="ISO tooth number"
    )
    
    region: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Dental region if not specific tooth (e.g., 'Upper Right Quadrant')"
    )
    
    surface: Optional[str] = Field(
        default=None,
        max_length=10,
        description="Tooth surface (M, D, O, B, L, or combinations)"
    )
    
    # Procedure
    procedure_code: Optional[str] = Field(
        default=None,
        max_length=50,
        description="CDT/ADA procedure code"
    )
    
    procedure_name: str = Field(
        max_length=200,
        description="Procedure name"
    )
    
    # Service (for billing)
    service_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True),
        description="Link to fin_services for billing"
    )
    
    # Treatment details
    material_used: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Material used (composite, amalgam, ceramic)"
    )
    
    shade: Optional[str] = Field(
        default=None,
        max_length=20,
        description="Tooth shade for restorations"
    )
    
    # Anesthesia
    anesthesia_used: bool = Field(default=False)
    anesthesia_type: Optional[str] = Field(
        default=None,
        max_length=100
    )
    
    # Treatment notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Performed by
    performed_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # Timestamps
    performed_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        tooth = f"Tooth {self.tooth_number}" if self.tooth_number else self.region
        return f"<DentalTreatment {self.procedure_name} on {tooth}>"
