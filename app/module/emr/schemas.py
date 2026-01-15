"""
HOSPIGLOBAL - EMR Schemas (Pydantic DTOs)
==========================================
Request/Response schemas for EMR API operations.
"""

from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime, date
from uuid import UUID

from app.module.emr.models import (
    PatientSex,
    BloodType,
    MedicalHistoryStatus,
    AllergySeverity,
    DocumentType,
)


# =============================================================================
# ADDRESS & EMERGENCY CONTACT (Embedded Objects)
# =============================================================================

class AddressSchema(BaseModel):
    """Structured address."""
    street: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip: Optional[str] = None
    country: str = "HT"


class EmergencyContactSchema(BaseModel):
    """Emergency contact information."""
    name: str
    relationship: Optional[str] = None
    phone: str
    email: Optional[str] = None


# =============================================================================
# PATIENT SCHEMAS
# =============================================================================

class PatientCreate(BaseModel):
    """Schema for creating a new patient."""
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    date_of_birth: date
    sex: PatientSex = PatientSex.UNKNOWN
    blood_type: BloodType = BloodType.UNKNOWN
    phone: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
    address: Optional[AddressSchema] = None
    emergency_contact: Optional[EmergencyContactSchema] = None
    national_id: Optional[str] = Field(None, max_length=50)


class PatientUpdate(BaseModel):
    """Schema for updating a patient (partial update)."""
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    date_of_birth: Optional[date] = None
    sex: Optional[PatientSex] = None
    blood_type: Optional[BloodType] = None
    phone: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
    address: Optional[AddressSchema] = None
    emergency_contact: Optional[EmergencyContactSchema] = None
    national_id: Optional[str] = Field(None, max_length=50)
    is_active: Optional[bool] = None


class PatientRead(BaseModel):
    """Schema for reading a patient."""
    id: UUID
    tenant_id: UUID
    human_id: str
    first_name: str
    last_name: str
    full_name: str
    date_of_birth: date
    age: int
    sex: PatientSex
    blood_type: BloodType
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Dict[str, Any]
    emergency_contact: Dict[str, Any]
    national_id: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class PatientSummary(BaseModel):
    """Minimal patient info for lists and references."""
    id: UUID
    human_id: str
    first_name: str
    last_name: str
    full_name: str
    date_of_birth: date
    age: int
    sex: PatientSex
    is_active: bool
    
    class Config:
        from_attributes = True


class PatientListResponse(BaseModel):
    """Paginated patient list."""
    items: List[PatientSummary]
    total: int
    page: int
    per_page: int


class PatientSearchResult(BaseModel):
    """Search result with match info."""
    patient: PatientSummary
    match_field: str  # "name", "human_id", "phone", "national_id"


# =============================================================================
# MEDICAL HISTORY SCHEMAS
# =============================================================================

class MedicalHistoryCreate(BaseModel):
    """Create a medical history entry."""
    condition_name: str = Field(..., min_length=1, max_length=200)
    icd_code: Optional[str] = Field(None, max_length=20)
    status: MedicalHistoryStatus = MedicalHistoryStatus.ACTIVE
    diagnosed_date: Optional[date] = None
    notes: Optional[str] = None


class MedicalHistoryUpdate(BaseModel):
    """Update a medical history entry."""
    condition_name: Optional[str] = Field(None, min_length=1, max_length=200)
    icd_code: Optional[str] = Field(None, max_length=20)
    status: Optional[MedicalHistoryStatus] = None
    diagnosed_date: Optional[date] = None
    notes: Optional[str] = None


class MedicalHistoryRead(BaseModel):
    """Read a medical history entry."""
    id: UUID
    patient_id: UUID
    condition_name: str
    icd_code: Optional[str] = None
    status: MedicalHistoryStatus
    diagnosed_date: Optional[date] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


# =============================================================================
# ALLERGY SCHEMAS
# =============================================================================

class AllergyCreate(BaseModel):
    """Create an allergy entry."""
    allergen: str = Field(..., min_length=1, max_length=200)
    reaction: Optional[str] = Field(None, max_length=500)
    severity: AllergySeverity = AllergySeverity.MODERATE


class AllergyUpdate(BaseModel):
    """Update an allergy entry."""
    allergen: Optional[str] = Field(None, min_length=1, max_length=200)
    reaction: Optional[str] = Field(None, max_length=500)
    severity: Optional[AllergySeverity] = None
    verified: Optional[bool] = None


class AllergyRead(BaseModel):
    """Read an allergy entry."""
    id: UUID
    patient_id: UUID
    allergen: str
    reaction: Optional[str] = None
    severity: AllergySeverity
    verified: bool
    verified_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


# =============================================================================
# DOCUMENT SCHEMAS
# =============================================================================

class DocumentUploadRequest(BaseModel):
    """Request to get a presigned URL for upload."""
    filename: str = Field(..., max_length=255)
    content_type: str = Field(..., max_length=100)
    document_type: DocumentType = DocumentType.OTHER
    title: str = Field(..., max_length=200)
    description: Optional[str] = None


class DocumentUploadResponse(BaseModel):
    """Response with presigned URL for upload."""
    document_id: UUID
    upload_url: str
    expires_in: int = 3600  # seconds


class DocumentCreate(BaseModel):
    """Create a document record (after upload)."""
    document_type: DocumentType = DocumentType.OTHER
    title: str = Field(..., max_length=200)
    description: Optional[str] = None
    s3_key: str
    original_filename: str
    mime_type: str
    file_size_bytes: int


class DocumentRead(BaseModel):
    """Read a document record."""
    id: UUID
    patient_id: UUID
    document_type: DocumentType
    title: str
    description: Optional[str] = None
    original_filename: str
    mime_type: str
    file_size_bytes: int
    created_at: datetime
    uploaded_by_id: UUID
    
    # Download URL (generated on request)
    download_url: Optional[str] = None
    
    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    """Paginated document list."""
    items: List[DocumentRead]
    total: int


# =============================================================================
# PATIENT FULL PROFILE (Aggregated View)
# =============================================================================

class PatientFullProfile(BaseModel):
    """Complete patient profile with all related data."""
    patient: PatientRead
    medical_history: List[MedicalHistoryRead]
    allergies: List[AllergyRead]
    documents_count: int
    
    # Alerts
    has_fatal_allergies: bool = False
    active_conditions_count: int = 0
