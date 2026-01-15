"""
HOSPIGLOBAL - Hospital Schemas
===============================
Pydantic DTOs for hospital inpatient module.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date
from uuid import UUID

from app.module.hospital.models import AdmissionType, BedStatus, DischargeDisposition


# =============================================================================
# BED SCHEMAS
# =============================================================================

class BedCreate(BaseModel):
    """Schema for creating a bed."""
    location_id: UUID
    bed_number: str = Field(..., max_length=20)
    display_name: Optional[str] = Field(None, max_length=100)
    bed_type: Optional[str] = Field(None, max_length=50)
    has_oxygen: bool = True
    has_suction: bool = True
    has_monitoring: bool = False
    is_isolation: bool = False
    daily_rate_cents: Optional[int] = None


class BedUpdate(BaseModel):
    """Schema for updating a bed."""
    display_name: Optional[str] = None
    bed_type: Optional[str] = None
    status: Optional[BedStatus] = None
    has_oxygen: Optional[bool] = None
    has_suction: Optional[bool] = None
    has_monitoring: Optional[bool] = None
    is_isolation: Optional[bool] = None
    daily_rate_cents: Optional[int] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class BedRead(BaseModel):
    """Schema for reading a bed."""
    id: UUID
    location_id: UUID
    location_name: Optional[str] = None
    bed_number: str
    display_name: Optional[str]
    bed_type: Optional[str]
    status: BedStatus
    has_oxygen: bool
    has_suction: bool
    has_monitoring: bool
    is_isolation: bool
    daily_rate_cents: Optional[int]
    is_active: bool
    current_patient_name: Optional[str] = None
    
    class Config:
        from_attributes = True


class BedListResponse(BaseModel):
    """Paginated list of beds."""
    items: List[BedRead]
    total: int


# =============================================================================
# ADMISSION SCHEMAS
# =============================================================================

class AdmissionCreate(BaseModel):
    """Schema for creating an admission."""
    patient_id: UUID
    encounter_id: Optional[UUID] = None
    admission_type: AdmissionType = AdmissionType.ELECTIVE
    attending_doctor_id: UUID
    department_id: Optional[UUID] = None
    admission_diagnosis: Optional[str] = Field(None, max_length=500)
    admission_diagnosis_code: Optional[str] = Field(None, max_length=20)
    expected_los_days: Optional[int] = None
    bed_id: Optional[UUID] = None  # Initial bed assignment


class AdmissionUpdate(BaseModel):
    """Schema for updating an admission."""
    attending_doctor_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    expected_los_days: Optional[int] = None
    discharge_notes: Optional[str] = None
    discharge_instructions: Optional[str] = None


class DischargeCreate(BaseModel):
    """Schema for discharging a patient."""
    discharge_disposition: DischargeDisposition
    discharge_diagnosis: Optional[str] = Field(None, max_length=500)
    discharge_diagnosis_code: Optional[str] = Field(None, max_length=20)
    discharge_notes: Optional[str] = None
    discharge_instructions: Optional[str] = None
    follow_up_date: Optional[datetime] = None
    follow_up_doctor_id: Optional[UUID] = None


class AdmissionRead(BaseModel):
    """Schema for reading an admission."""
    id: UUID
    human_id: str
    patient_id: UUID
    patient_name: Optional[str] = None
    encounter_id: Optional[UUID]
    admission_type: AdmissionType
    attending_doctor_id: UUID
    attending_doctor_name: Optional[str] = None
    department_id: Optional[UUID]
    department_name: Optional[str] = None
    admission_diagnosis: Optional[str]
    admission_diagnosis_code: Optional[str]
    admitted_at: datetime
    expected_los_days: Optional[int]
    actual_los_days: Optional[int] = None
    discharged_at: Optional[datetime]
    discharge_disposition: Optional[DischargeDisposition]
    discharge_diagnosis: Optional[str]
    discharge_notes: Optional[str]
    discharge_instructions: Optional[str]
    follow_up_date: Optional[datetime]
    is_active: bool
    current_bed: Optional[str] = None
    current_location: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class AdmissionSummary(BaseModel):
    """Summary for listing."""
    id: UUID
    human_id: str
    patient_name: Optional[str] = None
    admission_type: AdmissionType
    admitted_at: datetime
    current_bed: Optional[str] = None
    is_active: bool


class AdmissionListResponse(BaseModel):
    """Paginated list."""
    items: List[AdmissionSummary]
    total: int
    page: int
    per_page: int


# =============================================================================
# BED ASSIGNMENT
# =============================================================================

class BedAssignmentCreate(BaseModel):
    """Schema for assigning a bed."""
    bed_id: UUID
    assignment_reason: Optional[str] = Field(None, max_length=200)


class BedTransferCreate(BaseModel):
    """Schema for transferring to new bed."""
    new_bed_id: UUID
    transfer_reason: str = Field(..., max_length=500)


class BedAssignmentRead(BaseModel):
    """Schema for reading bed assignment."""
    id: UUID
    admission_id: UUID
    bed_id: UUID
    bed_number: Optional[str] = None
    location_name: Optional[str] = None
    start_time: datetime
    end_time: Optional[datetime]
    assignment_reason: Optional[str]
    transfer_reason: Optional[str]
    is_current: bool
    
    class Config:
        from_attributes = True


# =============================================================================
# DASHBOARD
# =============================================================================

class HospitalDashboard(BaseModel):
    """Hospital dashboard summary."""
    total_beds: int
    occupied_beds: int
    available_beds: int
    occupancy_rate: float
    admissions_today: int
    discharges_today: int
    expected_discharges: int
    average_los_days: float
