"""
HOSPIGLOBAL - Dental Schemas
=============================
Pydantic DTOs for dental module.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID
from enum import Enum


class ToothSurface(str, Enum):
    """Tooth surfaces."""
    MESIAL = "mesial"
    DISTAL = "distal"
    BUCCAL = "buccal"
    LINGUAL = "lingual"
    OCCLUSAL = "occlusal"
    INCISAL = "incisal"


class ToothCondition(str, Enum):
    """Tooth conditions."""
    HEALTHY = "healthy"
    DECAY = "decay"
    FILLING = "filling"
    CROWN = "crown"
    MISSING = "missing"
    IMPLANT = "implant"
    ROOT_CANAL = "root_canal"
    EXTRACTION_NEEDED = "extraction_needed"
    BRIDGE = "bridge"
    VENEER = "veneer"


# =============================================================================
# DENTAL CHART SCHEMAS
# =============================================================================

class ToothStatus(BaseModel):
    """Status of a single tooth."""
    tooth_number: int = Field(..., ge=1, le=32)
    condition: ToothCondition = ToothCondition.HEALTHY
    surfaces: List[ToothSurface] = []
    notes: Optional[str] = None
    last_treatment_date: Optional[datetime] = None


class DentalChartCreate(BaseModel):
    """Schema for creating a dental chart."""
    patient_id: UUID
    encounter_id: Optional[UUID] = None
    teeth: List[ToothStatus] = []
    periodontal_status: Optional[Dict[str, Any]] = None
    occlusion_notes: Optional[str] = None
    tmj_notes: Optional[str] = None
    oral_hygiene_score: Optional[int] = Field(None, ge=1, le=5)
    general_notes: Optional[str] = None


class DentalChartUpdate(BaseModel):
    """Schema for updating dental chart."""
    teeth: Optional[List[ToothStatus]] = None
    periodontal_status: Optional[Dict[str, Any]] = None
    occlusion_notes: Optional[str] = None
    tmj_notes: Optional[str] = None
    oral_hygiene_score: Optional[int] = None
    general_notes: Optional[str] = None


class DentalChartRead(BaseModel):
    """Schema for reading a dental chart."""
    id: UUID
    patient_id: UUID
    encounter_id: Optional[UUID]
    examiner_id: UUID
    teeth: List[Dict[str, Any]]
    periodontal_status: Optional[Dict[str, Any]]
    occlusion_notes: Optional[str]
    tmj_notes: Optional[str]
    oral_hygiene_score: Optional[int]
    general_notes: Optional[str]
    exam_date: datetime
    
    class Config:
        from_attributes = True


# =============================================================================
# DENTAL TREATMENT SCHEMAS
# =============================================================================

class TreatmentType(str, Enum):
    """Types of dental treatments."""
    CLEANING = "cleaning"
    FILLING = "filling"
    EXTRACTION = "extraction"
    ROOT_CANAL = "root_canal"
    CROWN = "crown"
    BRIDGE = "bridge"
    IMPLANT = "implant"
    VENEER = "veneer"
    WHITENING = "whitening"
    SCALING = "scaling"
    FLUORIDE = "fluoride"
    SEALANT = "sealant"
    DENTURE = "denture"
    ORTHODONTICS = "orthodontics"
    OTHER = "other"


class DentalTreatmentCreate(BaseModel):
    """Schema for creating a dental treatment."""
    patient_id: UUID
    encounter_id: Optional[UUID] = None
    chart_id: Optional[UUID] = None
    tooth_number: Optional[int] = Field(None, ge=1, le=32)
    surfaces: List[ToothSurface] = []
    treatment_type: TreatmentType
    treatment_code: Optional[str] = Field(None, max_length=20)
    description: str = Field(..., max_length=500)
    materials_used: Optional[str] = None
    anesthesia_type: Optional[str] = None
    anesthesia_quantity: Optional[str] = None
    complications: Optional[str] = None
    post_op_instructions: Optional[str] = None
    follow_up_needed: bool = False
    follow_up_date: Optional[datetime] = None
    fee_cents: Optional[int] = None


class DentalTreatmentRead(BaseModel):
    """Schema for reading a dental treatment."""
    id: UUID
    patient_id: UUID
    encounter_id: Optional[UUID]
    chart_id: Optional[UUID]
    dentist_id: UUID
    tooth_number: Optional[int]
    surfaces: List[str]
    treatment_type: str
    treatment_code: Optional[str]
    description: str
    materials_used: Optional[str]
    anesthesia_type: Optional[str]
    complications: Optional[str]
    post_op_instructions: Optional[str]
    follow_up_needed: bool
    follow_up_date: Optional[datetime]
    fee_cents: Optional[int]
    treatment_date: datetime
    
    class Config:
        from_attributes = True


# =============================================================================
# LIST RESPONSES
# =============================================================================

class DentalChartListResponse(BaseModel):
    """List of dental charts."""
    items: List[DentalChartRead]
    total: int


class DentalTreatmentListResponse(BaseModel):
    """List of treatments."""
    items: List[DentalTreatmentRead]
    total: int
