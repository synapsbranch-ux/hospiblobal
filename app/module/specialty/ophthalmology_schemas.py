"""
HOSPIGLOBAL - Ophthalmology Schemas
====================================
Pydantic DTOs for ophthalmology module.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, date
from uuid import UUID


# =============================================================================
# OPHTHALMIC EXAM SCHEMAS
# =============================================================================

class VisualAcuity(BaseModel):
    """Visual acuity measurement."""
    od_uncorrected: Optional[str] = None  # Right eye uncorrected
    os_uncorrected: Optional[str] = None  # Left eye uncorrected
    od_corrected: Optional[str] = None    # Right eye corrected
    os_corrected: Optional[str] = None    # Left eye corrected
    od_near: Optional[str] = None
    os_near: Optional[str] = None


class Refraction(BaseModel):
    """Refraction measurements."""
    od_sphere: Optional[float] = None
    od_cylinder: Optional[float] = None
    od_axis: Optional[int] = None
    od_add: Optional[float] = None
    os_sphere: Optional[float] = None
    os_cylinder: Optional[float] = None
    os_axis: Optional[int] = None
    os_add: Optional[float] = None
    pd: Optional[float] = None  # Pupillary distance


class IntraocularPressure(BaseModel):
    """IOP measurements."""
    od_iop: Optional[float] = None
    os_iop: Optional[float] = None
    method: Optional[str] = None  # Goldmann, NCT, etc.
    time: Optional[str] = None


class OphExamCreate(BaseModel):
    """Schema for creating an ophthalmic exam."""
    encounter_id: UUID
    patient_id: UUID
    visual_acuity: Optional[VisualAcuity] = None
    refraction: Optional[Refraction] = None
    iop: Optional[IntraocularPressure] = None
    pupil_exam: Optional[Dict[str, Any]] = None
    slit_lamp_od: Optional[str] = None
    slit_lamp_os: Optional[str] = None
    fundoscopy_od: Optional[str] = None
    fundoscopy_os: Optional[str] = None
    oct_findings: Optional[str] = None
    visual_field_findings: Optional[str] = None
    diagnosis: Optional[str] = None
    plan: Optional[str] = None


class OphExamUpdate(BaseModel):
    """Schema for updating an ophthalmic exam."""
    visual_acuity: Optional[VisualAcuity] = None
    refraction: Optional[Refraction] = None
    iop: Optional[IntraocularPressure] = None
    slit_lamp_od: Optional[str] = None
    slit_lamp_os: Optional[str] = None
    fundoscopy_od: Optional[str] = None
    fundoscopy_os: Optional[str] = None
    oct_findings: Optional[str] = None
    visual_field_findings: Optional[str] = None
    diagnosis: Optional[str] = None
    plan: Optional[str] = None


class OphExamRead(BaseModel):
    """Schema for reading an ophthalmic exam."""
    id: UUID
    encounter_id: UUID
    patient_id: UUID
    examiner_id: UUID
    visual_acuity: Optional[Dict[str, Any]]
    refraction: Optional[Dict[str, Any]]
    iop: Optional[Dict[str, Any]]
    pupil_exam: Optional[Dict[str, Any]]
    slit_lamp_od: Optional[str]
    slit_lamp_os: Optional[str]
    fundoscopy_od: Optional[str]
    fundoscopy_os: Optional[str]
    oct_findings: Optional[str]
    visual_field_findings: Optional[str]
    diagnosis: Optional[str]
    plan: Optional[str]
    exam_date: datetime
    
    class Config:
        from_attributes = True


# =============================================================================
# EYEGLASS PRESCRIPTION SCHEMAS
# =============================================================================

class OphPrescriptionCreate(BaseModel):
    """Schema for creating an eyeglass/contact lens prescription."""
    patient_id: UUID
    exam_id: Optional[UUID] = None
    prescription_type: str = Field("eyeglasses", description="eyeglasses or contact_lenses")
    od_sphere: Optional[float] = None
    od_cylinder: Optional[float] = None
    od_axis: Optional[int] = None
    od_add: Optional[float] = None
    od_prism: Optional[str] = None
    os_sphere: Optional[float] = None
    os_cylinder: Optional[float] = None
    os_axis: Optional[int] = None
    os_add: Optional[float] = None
    os_prism: Optional[str] = None
    pd: Optional[float] = None
    lens_type: Optional[str] = None
    lens_material: Optional[str] = None
    lens_coating: Optional[str] = None
    frame_recommendation: Optional[str] = None
    notes: Optional[str] = None
    valid_until: Optional[date] = None


class OphPrescriptionRead(BaseModel):
    """Schema for reading an eyeglass prescription."""
    id: UUID
    patient_id: UUID
    prescriber_id: UUID
    exam_id: Optional[UUID]
    prescription_type: str
    od_sphere: Optional[float]
    od_cylinder: Optional[float]
    od_axis: Optional[int]
    od_add: Optional[float]
    od_prism: Optional[str]
    os_sphere: Optional[float]
    os_cylinder: Optional[float]
    os_axis: Optional[int]
    os_add: Optional[float]
    os_prism: Optional[str]
    pd: Optional[float]
    lens_type: Optional[str]
    lens_material: Optional[str]
    lens_coating: Optional[str]
    frame_recommendation: Optional[str]
    notes: Optional[str]
    prescribed_at: datetime
    valid_until: Optional[date]
    
    class Config:
        from_attributes = True


# =============================================================================
# LIST RESPONSES
# =============================================================================

class OphExamListResponse(BaseModel):
    """Paginated list of exams."""
    items: List[OphExamRead]
    total: int


class OphPrescriptionListResponse(BaseModel):
    """List of prescriptions."""
    items: List[OphPrescriptionRead]
    total: int
