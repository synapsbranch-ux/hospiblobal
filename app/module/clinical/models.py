"""
HOSPIGLOBAL - Clinical Models
==============================
Database models for clinical operations.

Tables:
    - med_appointments: Scheduled appointments
    - med_encounters: Medical visits/consultations
    - med_clinical_notes: SOAP notes with specialty data
    - med_vitals: Patient vital signs
    - med_diagnoses: ICD-10 diagnoses
    - med_prescriptions: Drug prescriptions

All tables include tenant_id for strict multi-tenant isolation.
"""

from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, String, ForeignKey, Text, Integer, Float
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from datetime import datetime
from enum import Enum
import uuid

if TYPE_CHECKING:
    from app.module.auth.models import User
    from app.module.emr.models import Patient


# =============================================================================
# ENUMS - APPOINTMENTS
# =============================================================================

class AppointmentStatus(str, Enum):
    """Appointment lifecycle status."""
    SCHEDULED = "scheduled"     # Booked
    CONFIRMED = "confirmed"     # Patient confirmed
    ARRIVED = "arrived"         # Patient checked in
    IN_PROGRESS = "in_progress" # With doctor
    COMPLETED = "completed"     # Finished
    NO_SHOW = "no_show"         # Patient didn't come
    CANCELLED = "cancelled"     # Cancelled


class AppointmentSource(str, Enum):
    """How the appointment was created."""
    PORTAL = "portal"       # Patient self-booking
    PHONE = "phone"         # Phone call
    WALK_IN = "walk_in"     # Walk-in
    REFERRAL = "referral"   # Doctor referral
    SYSTEM = "system"       # Auto-generated (follow-up)


# =============================================================================
# ENUMS - ENCOUNTERS
# =============================================================================

class EncounterType(str, Enum):
    """Type of medical encounter."""
    ROUTINE = "routine"         # Regular consultation
    FOLLOW_UP = "follow_up"     # Follow-up visit
    URGENT = "urgent"           # Urgent care
    EMERGENCY = "emergency"     # Emergency
    PREVENTIVE = "preventive"   # Preventive care / Check-up
    PROCEDURE = "procedure"     # Medical procedure
    TELEMEDICINE = "telemedicine"  # Remote consultation


class EncounterStatus(str, Enum):
    """Encounter lifecycle status."""
    PLANNED = "planned"         # Scheduled but not started
    IN_PROGRESS = "in_progress" # Currently happening
    FINALIZED = "finalized"     # Completed, notes locked
    BILLED = "billed"           # Invoice generated
    CANCELLED = "cancelled"     # Cancelled


class DiagnosisType(str, Enum):
    """Type of diagnosis."""
    PRINCIPAL = "principal"     # Main reason for visit
    SECONDARY = "secondary"     # Additional findings
    PROVISIONAL = "provisional" # Working diagnosis
    DIFFERENTIAL = "differential"  # To rule out


# =============================================================================
# APPOINTMENT
# =============================================================================

class Appointment(SQLModel, table=True):
    """
    Scheduled medical appointment.
    
    An appointment represents a planned visit. When the patient arrives
    and the consultation starts, an Encounter is created from the appointment.
    
    Workflow:
        SCHEDULED -> CONFIRMED -> ARRIVED -> IN_PROGRESS -> COMPLETED
                                                    |
                                                    v
                                            (creates Encounter)
    """
    __tablename__ = "med_appointments"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Patient
    patient_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("emr_patients.id"), nullable=False, index=True)
    )
    
    # Doctor
    doctor_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    )
    
    # Location (optional)
    location_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("locations.id"), nullable=True)
    )
    
    # Scheduling
    scheduled_at: datetime = Field(
        description="Appointment date and time"
    )
    
    duration_minutes: int = Field(
        default=30,
        ge=5,
        le=480,
        description="Expected duration in minutes"
    )
    
    # Status
    status: AppointmentStatus = Field(
        default=AppointmentStatus.SCHEDULED,
        sa_column=Column(String(20), nullable=False, default=AppointmentStatus.SCHEDULED)
    )
    
    source: AppointmentSource = Field(
        default=AppointmentSource.PHONE,
        sa_column=Column(String(20), nullable=False, default=AppointmentSource.PHONE)
    )
    
    # Reason
    reason: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Reason for visit"
    )
    
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Internal notes"
    )
    
    # Link to encounter (created when appointment starts)
    encounter_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("med_encounters.id"), nullable=True)
    )
    
    # Reminders
    reminder_sent: bool = Field(default=False)
    reminder_sent_at: Optional[datetime] = Field(default=None)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    cancelled_at: Optional[datetime] = Field(default=None)
    cancellation_reason: Optional[str] = Field(default=None, max_length=500)
    
    def __repr__(self) -> str:
        return f"<Appointment {self.id} - {self.scheduled_at}>"


# =============================================================================
# ENCOUNTER (Medical Visit)
# =============================================================================

class Encounter(SQLModel, table=True):
    """
    Medical encounter/visit.
    
    This is the central entity for clinical documentation.
    All clinical data (notes, vitals, diagnoses, prescriptions) links here.
    
    An encounter can be:
        - Created from an appointment (scheduled visit)
        - Created directly (walk-in, emergency)
    """
    __tablename__ = "med_encounters"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Patient
    patient_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("emr_patients.id"), nullable=False, index=True)
    )
    
    # Doctor
    doctor_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    )
    
    # Location
    location_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("locations.id"), nullable=True)
    )
    
    # Link to appointment (if from scheduled visit)
    appointment_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True)
    )
    
    # Type and status
    encounter_type: EncounterType = Field(
        default=EncounterType.ROUTINE,
        sa_column=Column(String(20), nullable=False, default=EncounterType.ROUTINE)
    )
    
    status: EncounterStatus = Field(
        default=EncounterStatus.IN_PROGRESS,
        sa_column=Column(String(20), nullable=False, default=EncounterStatus.IN_PROGRESS)
    )
    
    # Timing
    start_time: datetime = Field(
        default_factory=datetime.utcnow,
        description="When the encounter started"
    )
    
    end_time: Optional[datetime] = Field(
        default=None,
        description="When the encounter ended"
    )
    
    # Chief complaint
    chief_complaint: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Main reason for visit"
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    finalized_at: Optional[datetime] = Field(default=None)
    finalized_by_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    )
    
    # Relationships
    clinical_note: Optional["ClinicalNote"] = Relationship(back_populates="encounter")
    vitals: Optional["Vitals"] = Relationship(back_populates="encounter")
    diagnoses: List["Diagnosis"] = Relationship(back_populates="encounter")
    prescriptions: List["Prescription"] = Relationship(back_populates="encounter")
    
    def __repr__(self) -> str:
        return f"<Encounter {self.id} - {self.encounter_type} ({self.status})>"


# =============================================================================
# CLINICAL NOTES (SOAP)
# =============================================================================

class ClinicalNote(SQLModel, table=True):
    """
    Clinical documentation using SOAP format.
    
    SOAP:
        - Subjective: Patient's complaints and history
        - Objective: Physical exam findings, observations
        - Assessment: Analysis and interpretation
        - Plan: Treatment plan
    
    specialty_data (JSONB):
        Flexible field for specialty-specific data:
        
        Ophthalmology:
            {"vision_od": "20/20", "vision_os": "20/40", "iop_od": 15, "iop_os": 16}
        
        Dentistry:
            {"dental_chart": {"18": "caries", "21": "crown"}}
        
        OB/GYN:
            {"gravida": 2, "para": 1, "lmp": "2024-01-15"}
    """
    __tablename__ = "med_clinical_notes"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Encounter (one-to-one)
    encounter_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("med_encounters.id"), nullable=False, unique=True)
    )
    encounter: Encounter = Relationship(back_populates="clinical_note")
    
    # SOAP Notes
    subjective: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Patient's complaints, symptoms, history (S)"
    )
    
    objective: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Physical exam findings, observations (O)"
    )
    
    assessment: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Clinical assessment, interpretation (A)"
    )
    
    plan: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Treatment plan, follow-up (P)"
    )
    
    # Specialty-specific data (JSONB)
    specialty_data: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Specialty-specific structured data"
    )
    
    # Template used (for form rendering)
    template_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True),
        description="Clinical template used (sys_clinical_templates)"
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    def __repr__(self) -> str:
        return f"<ClinicalNote for Encounter {self.encounter_id}>"


# =============================================================================
# VITALS
# =============================================================================

class Vitals(SQLModel, table=True):
    """
    Patient vital signs recorded during an encounter.
    
    All measurements use metric units:
        - Height: cm
        - Weight: kg
        - Temperature: Celsius
        - Blood Pressure: mmHg
    """
    __tablename__ = "med_vitals"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Encounter (one-to-one)
    encounter_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("med_encounters.id"), nullable=False, unique=True)
    )
    encounter: Encounter = Relationship(back_populates="vitals")
    
    # Anthropometrics
    height_cm: Optional[float] = Field(
        default=None,
        sa_column=Column(Float, nullable=True),
        description="Height in centimeters"
    )
    
    weight_kg: Optional[float] = Field(
        default=None,
        sa_column=Column(Float, nullable=True),
        description="Weight in kilograms"
    )
    
    bmi: Optional[float] = Field(
        default=None,
        sa_column=Column(Float, nullable=True),
        description="Body Mass Index (calculated)"
    )
    
    # Temperature
    temperature_c: Optional[float] = Field(
        default=None,
        sa_column=Column(Float, nullable=True),
        description="Temperature in Celsius"
    )
    
    # Blood Pressure
    systolic_bp: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, nullable=True),
        description="Systolic blood pressure (mmHg)"
    )
    
    diastolic_bp: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, nullable=True),
        description="Diastolic blood pressure (mmHg)"
    )
    
    # Heart Rate & Oxygen
    heart_rate: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, nullable=True),
        description="Heart rate (BPM)"
    )
    
    spo2: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, nullable=True),
        description="Oxygen saturation (%)"
    )
    
    # Respiratory
    respiratory_rate: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, nullable=True),
        description="Respiratory rate (breaths/min)"
    )
    
    # Pain
    pain_level: Optional[int] = Field(
        default=None,
        ge=0,
        le=10,
        sa_column=Column(Integer, nullable=True),
        description="Pain level (0-10 scale)"
    )
    
    # Recorded by
    recorded_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # Timestamps
    recorded_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<Vitals for Encounter {self.encounter_id}>"


# =============================================================================
# DIAGNOSIS
# =============================================================================

class Diagnosis(SQLModel, table=True):
    """
    ICD-10 diagnosis recorded during an encounter.
    
    Each encounter can have multiple diagnoses:
        - One PRINCIPAL diagnosis (main reason for visit)
        - Multiple SECONDARY diagnoses (comorbidities, findings)
    """
    __tablename__ = "med_diagnoses"
    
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
    encounter: Encounter = Relationship(back_populates="diagnoses")
    
    # ICD-10 Code
    icd10_code: str = Field(
        max_length=20,
        description="ICD-10 diagnosis code (e.g., 'J06.9')"
    )
    
    description: str = Field(
        max_length=500,
        description="Diagnosis description"
    )
    
    # Type
    diagnosis_type: DiagnosisType = Field(
        default=DiagnosisType.PRINCIPAL,
        sa_column=Column(String(20), nullable=False, default=DiagnosisType.PRINCIPAL)
    )
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<Diagnosis {self.icd10_code}: {self.description}>"


# =============================================================================
# PRESCRIPTION
# =============================================================================

class Prescription(SQLModel, table=True):
    """
    Drug prescription.
    
    Links to the inventory (stk_products) if the drug is in the hospital's
    formulary. Falls back to drug_name for external prescriptions.
    
    When dispensed on-site, updates stock levels.
    """
    __tablename__ = "med_prescriptions"
    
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
    encounter: Encounter = Relationship(back_populates="prescriptions")
    
    # Drug (from inventory catalog, optional)
    product_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True),
        description="Reference to stk_products (if in formulary)"
    )
    
    # Drug name (always required, may duplicate product name)
    drug_name: str = Field(
        max_length=200,
        description="Drug name (can be external)"
    )
    
    # Posology
    dosage: str = Field(
        max_length=100,
        description="Dosage (e.g., '500mg', '1 tablet')"
    )
    
    frequency: str = Field(
        max_length=100,
        description="Frequency (e.g., '3 times daily', 'every 8 hours')"
    )
    
    duration: str = Field(
        max_length=100,
        description="Duration (e.g., '7 days', 'until finished')"
    )
    
    route: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Route of administration (oral, IV, topical)"
    )
    
    quantity: Optional[int] = Field(
        default=None,
        description="Quantity to dispense"
    )
    
    # Instructions
    instructions: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Special instructions (take with food, etc.)"
    )
    
    # Dispensing
    dispensed: bool = Field(
        default=False,
        description="Whether drug was dispensed on-site"
    )
    
    dispensed_at: Optional[datetime] = Field(default=None)
    
    dispensed_by_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    )
    
    dispensed_quantity: Optional[int] = Field(default=None)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<Prescription {self.drug_name} - {self.dosage}>"
