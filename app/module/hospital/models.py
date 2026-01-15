"""
HOSPIGLOBAL - Hospital Models (Add-on)
=======================================
Database models for inpatient management.

Tables:
    - hosp_admissions: Patient admissions
    - hosp_beds: Bed inventory
    - hosp_bed_assignments: Bed occupancy
"""

from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, String, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from typing import Optional, List
from datetime import datetime
from enum import Enum
import uuid


# =============================================================================
# ENUMS
# =============================================================================

class DischargeDisposition(str, Enum):
    """Where the patient went after discharge."""
    HOME = "home"                   # Discharged home
    HOME_CARE = "home_care"         # Home with home care
    REHAB = "rehab"                 # Rehabilitation facility
    SNF = "snf"                     # Skilled nursing facility
    LTAC = "ltac"                   # Long-term acute care
    TRANSFER = "transfer"           # Transfer to another hospital
    AMA = "ama"                     # Against medical advice
    HOSPICE = "hospice"             # Hospice care
    EXPIRED = "expired"             # Death


class BedStatus(str, Enum):
    """Bed availability status."""
    AVAILABLE = "available"     # Ready for patient
    OCCUPIED = "occupied"       # Patient assigned
    RESERVED = "reserved"       # Reserved for incoming patient
    CLEANING = "cleaning"       # Being cleaned
    MAINTENANCE = "maintenance" # Under maintenance
    BLOCKED = "blocked"         # Blocked (construction, etc.)


class AdmissionType(str, Enum):
    """Type of admission."""
    EMERGENCY = "emergency"     # From ER
    ELECTIVE = "elective"       # Scheduled admission
    TRANSFER = "transfer"       # Transfer from another facility
    OBSERVATION = "observation" # Observation stay


# =============================================================================
# ADMISSION
# =============================================================================

class Admission(SQLModel, table=True):
    """
    Patient hospital admission.
    
    Tracks inpatient stays from admission to discharge.
    Links to the original encounter (often from ER).
    """
    __tablename__ = "hosp_admissions"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Human-readable ID
    human_id: str = Field(
        max_length=50,
        sa_column_kwargs={"unique": True, "index": True},
        description="Human-readable ID (ADM-2025-0001)"
    )
    
    # Patient
    patient_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("emr_patients.id"), nullable=False, index=True)
    )
    
    # Initial encounter (from ER, clinic, etc.)
    encounter_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("med_encounters.id"), nullable=True)
    )
    
    # Admission type
    admission_type: AdmissionType = Field(
        default=AdmissionType.EMERGENCY,
        sa_column=Column(String(20), nullable=False)
    )
    
    # Attending physician
    attending_doctor_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # Admitting department
    department_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("departments.id"), nullable=True)
    )
    
    # Admission diagnosis
    admission_diagnosis: Optional[str] = Field(
        default=None,
        max_length=500
    )
    
    admission_diagnosis_code: Optional[str] = Field(
        default=None,
        max_length=20
    )
    
    # Admission datetime
    admitted_at: datetime = Field(
        default_factory=datetime.utcnow
    )
    
    # Expected length of stay
    expected_los_days: Optional[int] = Field(
        default=None,
        description="Expected length of stay in days"
    )
    
    # Discharge
    discharged_at: Optional[datetime] = Field(default=None)
    
    discharge_disposition: Optional[DischargeDisposition] = Field(
        default=None,
        sa_column=Column(String(20), nullable=True)
    )
    
    discharge_diagnosis: Optional[str] = Field(
        default=None,
        max_length=500
    )
    
    discharge_diagnosis_code: Optional[str] = Field(
        default=None,
        max_length=20
    )
    
    discharge_notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    discharge_instructions: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Follow-up
    follow_up_date: Optional[datetime] = Field(default=None)
    follow_up_doctor_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True)
    )
    
    # Status
    is_active: bool = Field(
        default=True,
        description="Currently admitted"
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    # Relationships
    bed_assignments: List["BedAssignment"] = Relationship(back_populates="admission")
    
    @property
    def length_of_stay_days(self) -> Optional[int]:
        """Calculate actual length of stay."""
        if self.discharged_at:
            return (self.discharged_at - self.admitted_at).days
        return (datetime.utcnow() - self.admitted_at).days
    
    def __repr__(self) -> str:
        return f"<Admission {self.human_id} ({'active' if self.is_active else 'discharged'})>"


# =============================================================================
# BED
# =============================================================================

class Bed(SQLModel, table=True):
    """
    Hospital bed.
    
    Represents a physical bed in a room.
    Links to location (the room).
    """
    __tablename__ = "hosp_beds"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Room (location)
    location_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("locations.id"), nullable=False, index=True),
        description="Room this bed is in"
    )
    
    # Bed identifier
    bed_number: str = Field(
        max_length=20,
        description="Bed number within room (A, B, 1, 2)"
    )
    
    # Full name for display
    display_name: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Full display name (e.g., 'ICU-101-A')"
    )
    
    # Bed type
    bed_type: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Standard, ICU, Pediatric, Bariatric"
    )
    
    # Status
    status: BedStatus = Field(
        default=BedStatus.AVAILABLE,
        sa_column=Column(String(20), nullable=False)
    )
    
    # Features
    has_oxygen: bool = Field(default=True)
    has_suction: bool = Field(default=True)
    has_monitoring: bool = Field(default=False)
    is_isolation: bool = Field(default=False)
    
    # Cost per day (for billing)
    daily_rate_cents: Optional[int] = Field(
        default=None,
        description="Daily room rate in cents"
    )
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Status
    is_active: bool = Field(default=True)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    # Relationships
    assignments: List["BedAssignment"] = Relationship(back_populates="bed")
    
    def __repr__(self) -> str:
        return f"<Bed {self.display_name or self.bed_number} ({self.status})>"


# =============================================================================
# BED ASSIGNMENT
# =============================================================================

class BedAssignment(SQLModel, table=True):
    """
    Bed assignment/occupancy record.
    
    Tracks which patient is in which bed.
    Supports patient transfers between beds.
    """
    __tablename__ = "hosp_bed_assignments"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Admission
    admission_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("hosp_admissions.id"), nullable=False, index=True)
    )
    admission: Admission = Relationship(back_populates="bed_assignments")
    
    # Bed
    bed_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("hosp_beds.id"), nullable=False, index=True)
    )
    bed: Bed = Relationship(back_populates="assignments")
    
    # Time period
    start_time: datetime = Field(
        default_factory=datetime.utcnow,
        description="When patient was assigned to bed"
    )
    
    end_time: Optional[datetime] = Field(
        default=None,
        description="When patient left bed (transfer or discharge)"
    )
    
    # Reason for assignment
    assignment_reason: Optional[str] = Field(
        default=None,
        max_length=200,
        description="Initial, Transfer, etc."
    )
    
    # Transfer info
    transferred_from_bed_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True)
    )
    
    transfer_reason: Optional[str] = Field(
        default=None,
        max_length=500
    )
    
    # Assigned by
    assigned_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # Status
    is_current: bool = Field(
        default=True,
        description="Current bed assignment for this admission"
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<BedAssignment Admission {self.admission_id} -> Bed {self.bed_id}>"
