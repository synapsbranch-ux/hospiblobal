"""
HOSPIGLOBAL - Clinical Schemas (Pydantic DTOs)
===============================================
Request/Response schemas for clinical operations.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID

from app.module.clinical.models import (
    AppointmentStatus,
    AppointmentSource,
    EncounterType,
    EncounterStatus,
    DiagnosisType,
)


# =============================================================================
# APPOINTMENT SCHEMAS
# =============================================================================

class AppointmentCreate(BaseModel):
    """Create a new appointment."""
    patient_id: UUID
    doctor_id: UUID
    location_id: Optional[UUID] = None
    scheduled_at: datetime
    duration_minutes: int = Field(default=30, ge=5, le=480)
    source: AppointmentSource = AppointmentSource.PHONE
    reason: Optional[str] = Field(None, max_length=500)
    notes: Optional[str] = None


class AppointmentUpdate(BaseModel):
    """Update an appointment."""
    doctor_id: Optional[UUID] = None
    location_id: Optional[UUID] = None
    scheduled_at: Optional[datetime] = None
    duration_minutes: Optional[int] = Field(None, ge=5, le=480)
    reason: Optional[str] = Field(None, max_length=500)
    notes: Optional[str] = None


class AppointmentCancel(BaseModel):
    """Cancel an appointment."""
    reason: str = Field(..., max_length=500)


class AppointmentRead(BaseModel):
    """Read an appointment."""
    id: UUID
    tenant_id: UUID
    patient_id: UUID
    doctor_id: UUID
    location_id: Optional[UUID] = None
    scheduled_at: datetime
    duration_minutes: int
    status: AppointmentStatus
    source: AppointmentSource
    reason: Optional[str] = None
    notes: Optional[str] = None
    encounter_id: Optional[UUID] = None
    reminder_sent: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    cancellation_reason: Optional[str] = None
    
    # Enriched fields (populated by service)
    patient_name: Optional[str] = None
    doctor_name: Optional[str] = None
    location_name: Optional[str] = None
    
    class Config:
        from_attributes = True


class AppointmentListResponse(BaseModel):
    """Paginated appointment list."""
    items: List[AppointmentRead]
    total: int
    page: int
    per_page: int


# =============================================================================
# ENCOUNTER SCHEMAS
# =============================================================================

class EncounterCreate(BaseModel):
    """Create a new encounter."""
    patient_id: UUID
    doctor_id: Optional[UUID] = None  # Defaults to current user
    location_id: Optional[UUID] = None
    appointment_id: Optional[UUID] = None
    encounter_type: EncounterType = EncounterType.ROUTINE
    chief_complaint: Optional[str] = Field(None, max_length=500)


class EncounterUpdate(BaseModel):
    """Update an encounter."""
    encounter_type: Optional[EncounterType] = None
    chief_complaint: Optional[str] = Field(None, max_length=500)
    location_id: Optional[UUID] = None


class EncounterFinalize(BaseModel):
    """Finalize an encounter."""
    notes: Optional[str] = None  # Final notes


class EncounterRead(BaseModel):
    """Read an encounter."""
    id: UUID
    tenant_id: UUID
    patient_id: UUID
    doctor_id: UUID
    location_id: Optional[UUID] = None
    appointment_id: Optional[UUID] = None
    encounter_type: EncounterType
    status: EncounterStatus
    start_time: datetime
    end_time: Optional[datetime] = None
    chief_complaint: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    finalized_at: Optional[datetime] = None
    finalized_by_id: Optional[UUID] = None
    
    # Enriched fields
    patient_name: Optional[str] = None
    patient_human_id: Optional[str] = None
    doctor_name: Optional[str] = None
    location_name: Optional[str] = None
    
    class Config:
        from_attributes = True


class EncounterSummary(BaseModel):
    """Minimal encounter info for lists."""
    id: UUID
    patient_id: UUID
    patient_name: str
    patient_human_id: str
    doctor_id: UUID
    doctor_name: str
    encounter_type: EncounterType
    status: EncounterStatus
    start_time: datetime
    chief_complaint: Optional[str] = None


class EncounterListResponse(BaseModel):
    """Paginated encounter list."""
    items: List[EncounterSummary]
    total: int
    page: int
    per_page: int


# =============================================================================
# CLINICAL NOTES SCHEMAS
# =============================================================================

class ClinicalNoteCreate(BaseModel):
    """Create or update clinical notes."""
    subjective: Optional[str] = None
    objective: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    specialty_data: Dict[str, Any] = Field(default_factory=dict)
    template_id: Optional[UUID] = None


class ClinicalNoteUpdate(BaseModel):
    """Update clinical notes (partial)."""
    subjective: Optional[str] = None
    objective: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    specialty_data: Optional[Dict[str, Any]] = None


class ClinicalNoteRead(BaseModel):
    """Read clinical notes."""
    id: UUID
    encounter_id: UUID
    subjective: Optional[str] = None
    objective: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    specialty_data: Dict[str, Any]
    template_id: Optional[UUID] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


# =============================================================================
# VITALS SCHEMAS
# =============================================================================

class VitalsCreate(BaseModel):
    """Record patient vitals."""
    height_cm: Optional[float] = Field(None, ge=0, le=300)
    weight_kg: Optional[float] = Field(None, ge=0, le=500)
    temperature_c: Optional[float] = Field(None, ge=30, le=45)
    systolic_bp: Optional[int] = Field(None, ge=50, le=300)
    diastolic_bp: Optional[int] = Field(None, ge=30, le=200)
    heart_rate: Optional[int] = Field(None, ge=20, le=300)
    spo2: Optional[int] = Field(None, ge=50, le=100)
    respiratory_rate: Optional[int] = Field(None, ge=5, le=60)
    pain_level: Optional[int] = Field(None, ge=0, le=10)


class VitalsUpdate(BaseModel):
    """Update vitals (partial)."""
    height_cm: Optional[float] = Field(None, ge=0, le=300)
    weight_kg: Optional[float] = Field(None, ge=0, le=500)
    temperature_c: Optional[float] = Field(None, ge=30, le=45)
    systolic_bp: Optional[int] = Field(None, ge=50, le=300)
    diastolic_bp: Optional[int] = Field(None, ge=30, le=200)
    heart_rate: Optional[int] = Field(None, ge=20, le=300)
    spo2: Optional[int] = Field(None, ge=50, le=100)
    respiratory_rate: Optional[int] = Field(None, ge=5, le=60)
    pain_level: Optional[int] = Field(None, ge=0, le=10)


class VitalsRead(BaseModel):
    """Read vitals."""
    id: UUID
    encounter_id: UUID
    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    bmi: Optional[float] = None
    temperature_c: Optional[float] = None
    systolic_bp: Optional[int] = None
    diastolic_bp: Optional[int] = None
    heart_rate: Optional[int] = None
    spo2: Optional[int] = None
    respiratory_rate: Optional[int] = None
    pain_level: Optional[int] = None
    recorded_by_id: UUID
    recorded_at: datetime
    
    # Alerts
    is_fever: bool = False  # temp > 38
    is_hypertensive: bool = False  # systolic > 140 or diastolic > 90
    is_hypoxic: bool = False  # spo2 < 95
    
    class Config:
        from_attributes = True


# =============================================================================
# DIAGNOSIS SCHEMAS
# =============================================================================

class DiagnosisCreate(BaseModel):
    """Add a diagnosis."""
    icd10_code: str = Field(..., max_length=20)
    description: str = Field(..., max_length=500)
    diagnosis_type: DiagnosisType = DiagnosisType.PRINCIPAL
    notes: Optional[str] = None


class DiagnosisRead(BaseModel):
    """Read a diagnosis."""
    id: UUID
    encounter_id: UUID
    icd10_code: str
    description: str
    diagnosis_type: DiagnosisType
    notes: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


# =============================================================================
# PRESCRIPTION SCHEMAS
# =============================================================================

class PrescriptionCreate(BaseModel):
    """Create a prescription."""
    product_id: Optional[UUID] = None
    drug_name: str = Field(..., max_length=200)
    dosage: str = Field(..., max_length=100)
    frequency: str = Field(..., max_length=100)
    duration: str = Field(..., max_length=100)
    route: Optional[str] = Field(None, max_length=50)
    quantity: Optional[int] = Field(None, ge=1)
    instructions: Optional[str] = None


class PrescriptionDispense(BaseModel):
    """Dispense a prescription."""
    quantity: int = Field(..., ge=1)


class PrescriptionRead(BaseModel):
    """Read a prescription."""
    id: UUID
    encounter_id: UUID
    product_id: Optional[UUID] = None
    drug_name: str
    dosage: str
    frequency: str
    duration: str
    route: Optional[str] = None
    quantity: Optional[int] = None
    instructions: Optional[str] = None
    dispensed: bool
    dispensed_at: Optional[datetime] = None
    dispensed_by_id: Optional[UUID] = None
    dispensed_quantity: Optional[int] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


# =============================================================================
# ENCOUNTER FULL (Aggregated View)
# =============================================================================

class EncounterFull(BaseModel):
    """Complete encounter with all clinical data."""
    encounter: EncounterRead
    clinical_note: Optional[ClinicalNoteRead] = None
    vitals: Optional[VitalsRead] = None
    diagnoses: List[DiagnosisRead] = []
    prescriptions: List[PrescriptionRead] = []
    
    # Patient context
    patient_allergies: List[str] = []  # For alerts
    patient_conditions: List[str] = []  # Active conditions
