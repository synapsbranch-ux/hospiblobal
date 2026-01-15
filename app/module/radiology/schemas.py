"""
HOSPIGLOBAL - Radiology Schemas
================================
Pydantic DTOs for radiology module.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID

from app.module.radiology.models import Modality, StudyStatus


# =============================================================================
# RAD STUDY SCHEMAS
# =============================================================================

class RadStudyCreate(BaseModel):
    """Schema for creating a radiology study order."""
    encounter_id: UUID
    patient_id: UUID
    modality: Modality
    study_description: str = Field(..., max_length=500)
    body_part: str = Field(..., max_length=100)
    clinical_indication: Optional[str] = None
    is_urgent: bool = False


class RadStudyUpdate(BaseModel):
    """Schema for updating a study."""
    status: Optional[StudyStatus] = None
    study_instance_uid: Optional[str] = None
    pacs_url: Optional[str] = None
    report_content: Optional[str] = None
    report_impression: Optional[str] = None
    has_critical_findings: Optional[bool] = None


class RadStudyRead(BaseModel):
    """Schema for reading a study."""
    id: UUID
    accession_number: str
    encounter_id: UUID
    patient_id: UUID
    patient_name: Optional[str] = None
    ordering_doctor_id: UUID
    ordering_doctor_name: Optional[str] = None
    modality: Modality
    study_description: str
    body_part: str
    clinical_indication: Optional[str]
    status: StudyStatus
    is_urgent: bool
    study_instance_uid: Optional[str]
    pacs_url: Optional[str]
    performed_by_id: Optional[UUID]
    performed_at: Optional[datetime]
    radiologist_id: Optional[UUID]
    radiologist_name: Optional[str] = None
    report_content: Optional[str]
    report_impression: Optional[str]
    reported_at: Optional[datetime]
    has_critical_findings: bool
    critical_findings_communicated: bool
    dose_area_product: Optional[float]
    effective_dose: Optional[float]
    num_images: Optional[int]
    ordered_at: datetime
    created_at: datetime
    
    class Config:
        from_attributes = True


class RadStudySummary(BaseModel):
    """Summary for listing."""
    id: UUID
    accession_number: str
    patient_name: Optional[str] = None
    modality: Modality
    study_description: str
    status: StudyStatus
    is_urgent: bool
    ordered_at: datetime


class RadStudyListResponse(BaseModel):
    """Paginated list."""
    items: List[RadStudySummary]
    total: int
    page: int
    per_page: int


# =============================================================================
# REPORTING
# =============================================================================

class RadReportCreate(BaseModel):
    """Schema for creating/updating a radiology report."""
    report_content: str
    report_impression: str
    has_critical_findings: bool = False


class CriticalFindingCommunication(BaseModel):
    """Schema for documenting critical finding communication."""
    communicated_to: str = Field(..., max_length=200)
    notes: Optional[str] = None


# =============================================================================
# DASHBOARD
# =============================================================================

class RadiologyDashboard(BaseModel):
    """Radiology dashboard summary."""
    pending_orders: int
    in_progress: int
    awaiting_report: int
    completed_today: int
    critical_findings: int
    by_modality: Dict[str, int] = {}
