"""
HOSPIGLOBAL - Ophthalmology Models (Add-on)
============================================
Eye examination and optical prescription models.

Tables:
    - oph_exams: Eye examination data
    - oph_prescriptions: Glasses/contact lens prescriptions
"""

from sqlmodel import SQLModel, Field
from sqlalchemy import Column, String, ForeignKey, Text, Date
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from typing import Optional, Dict, Any
from datetime import datetime, date
from enum import Enum
import uuid


# =============================================================================
# ENUMS
# =============================================================================

class OphExamType(str, Enum):
    """Type of eye examination."""
    REFRACTION = "refraction"       # Vision measurement
    TONOMETRY = "tonometry"         # Eye pressure (glaucoma)
    FUNDOSCOPY = "fundoscopy"       # Retina examination
    SLIT_LAMP = "slit_lamp"         # Anterior segment
    VISUAL_FIELD = "visual_field"   # Peripheral vision
    OCT = "oct"                     # Optical coherence tomography
    COLOR_VISION = "color_vision"   # Color blindness test
    OTHER = "other"


class OphPrescriptionType(str, Enum):
    """Type of optical prescription."""
    GLASSES = "glasses"
    CONTACT_LENS = "contact_lens"
    BOTH = "both"


# =============================================================================
# OPHTHALMOLOGY EXAM
# =============================================================================

class OphExam(SQLModel, table=True):
    """
    Ophthalmology examination results.
    
    Stores detailed eye exam data in JSONB for flexibility.
    Different exam types have different data structures.
    
    data JSONB examples:
    
    REFRACTION:
    {
        "od": {"sphere": -2.0, "cylinder": -0.5, "axis": 90, "add": 2.0, "va": "20/20"},
        "og": {"sphere": -1.75, "cylinder": 0.0, "axis": 0, "add": 2.0, "va": "20/25"},
        "pd": 64,
        "method": "auto_refractor"
    }
    
    TONOMETRY:
    {
        "od_pressure": 15,
        "og_pressure": 16,
        "method": "air_puff",
        "time": "10:30"
    }
    
    FUNDOSCOPY:
    {
        "od": {"optic_disc": "normal", "vessels": "normal", "macula": "normal"},
        "og": {"optic_disc": "normal", "vessels": "normal", "macula": "normal"},
        "dilated": true
    }
    """
    __tablename__ = "oph_exams"
    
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
    
    # Patient (denormalized)
    patient_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("emr_patients.id"), nullable=False, index=True)
    )
    
    # Exam type
    exam_type: OphExamType = Field(
        default=OphExamType.REFRACTION,
        sa_column=Column(String(20), nullable=False)
    )
    
    # Exam data (flexible JSONB)
    data: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Exam results in structured format"
    )
    
    # Equipment used
    equipment: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Equipment/machine used"
    )
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Performed by
    performed_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # Timestamp
    performed_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<OphExam {self.exam_type} for Encounter {self.encounter_id}>"


# =============================================================================
# OPHTHALMOLOGY PRESCRIPTION
# =============================================================================

class OphPrescription(SQLModel, table=True):
    """
    Glasses or contact lens prescription.
    
    Separate from drug prescriptions (med_prescriptions).
    Valid for a specific period (usually 1-3 years).
    
    visual_data JSONB example:
    {
        "od": {"sphere": -2.0, "cylinder": -0.5, "axis": 90, "add": 2.0},
        "og": {"sphere": -1.75, "cylinder": 0.0, "axis": 0, "add": 2.0},
        "pd": 64,
        "pd_od": 32,
        "pd_og": 32
    }
    
    For contact lenses, additional fields:
    {
        "od": {..., "base_curve": 8.6, "diameter": 14.2, "brand": "Acuvue Oasys"},
        "og": {..., "base_curve": 8.6, "diameter": 14.2, "brand": "Acuvue Oasys"},
        "wear_schedule": "daily",
        "replacement": "monthly"
    }
    """
    __tablename__ = "oph_prescriptions"
    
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
    
    # Prescription type
    prescription_type: OphPrescriptionType = Field(
        default=OphPrescriptionType.GLASSES,
        sa_column=Column(String(20), nullable=False)
    )
    
    # Visual data
    visual_data: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Prescription values"
    )
    
    # Validity
    issued_date: date = Field(
        default_factory=date.today,
        sa_column=Column(Date, nullable=False)
    )
    
    expiry_date: date = Field(
        sa_column=Column(Date, nullable=False),
        description="Prescription expiry (usually 1-3 years)"
    )
    
    # Lens recommendations
    lens_type: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Single vision, Bifocal, Progressive"
    )
    
    lens_material: Optional[str] = Field(
        default=None,
        max_length=100,
        description="CR39, Polycarbonate, High-index"
    )
    
    coatings: Optional[str] = Field(
        default=None,
        max_length=200,
        description="Anti-reflective, UV, Blue-light"
    )
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Prescribed by
    prescribed_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    @property
    def is_valid(self) -> bool:
        """Check if prescription is still valid."""
        return date.today() <= self.expiry_date
    
    def __repr__(self) -> str:
        return f"<OphPrescription {self.prescription_type} for Patient {self.patient_id}>"
