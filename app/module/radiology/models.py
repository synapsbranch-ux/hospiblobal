"""
HOSPIGLOBAL - Radiology Models (Add-on)
========================================
Database models for radiology and PACS integration.

Tables:
    - rad_studies: Radiology studies (X-ray, CT, MRI, etc.)
"""

from sqlmodel import SQLModel, Field
from sqlalchemy import Column, String, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum
import uuid


# =============================================================================
# ENUMS
# =============================================================================

class Modality(str, Enum):
    """Imaging modalities."""
    CR = "CR"           # Computed Radiography
    DX = "DX"           # Digital Radiography
    CT = "CT"           # Computed Tomography
    MR = "MR"           # Magnetic Resonance
    US = "US"           # Ultrasound
    NM = "NM"           # Nuclear Medicine
    PT = "PT"           # PET
    MG = "MG"           # Mammography
    XA = "XA"           # X-Ray Angiography
    RF = "RF"           # Fluoroscopy
    OT = "OT"           # Other


class StudyStatus(str, Enum):
    """Study workflow status."""
    ORDERED = "ordered"           # Exam ordered
    SCHEDULED = "scheduled"       # Patient scheduled
    IN_PROGRESS = "in_progress"   # Patient on table
    COMPLETED = "completed"       # Images acquired
    PRELIMINARY = "preliminary"   # Preliminary report
    FINAL = "final"               # Final report
    ADDENDUM = "addendum"         # Addendum added
    CANCELLED = "cancelled"


# =============================================================================
# RAD STUDY
# =============================================================================

class RadStudy(SQLModel, table=True):
    """
    Radiology study.
    
    Represents an imaging exam (X-ray, CT, MRI, etc.).
    Links to PACS for image retrieval.
    
    DICOM fields:
        - study_instance_uid: Unique DICOM study identifier
        - accession_number: Hospital-assigned order number
    """
    __tablename__ = "rad_studies"
    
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
    accession_number: str = Field(
        max_length=50,
        sa_column_kwargs={"unique": True, "index": True},
        description="Accession number (RAD-2025-0001)"
    )
    
    # Encounter
    encounter_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("med_encounters.id"), nullable=False, index=True)
    )
    
    # Patient
    patient_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("emr_patients.id"), nullable=False, index=True)
    )
    
    # Ordering doctor
    ordering_doctor_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # Modality
    modality: Modality = Field(
        default=Modality.DX,
        sa_column=Column(String(10), nullable=False)
    )
    
    # Study description
    study_description: str = Field(
        max_length=500,
        description="Study description (e.g., 'Chest X-Ray PA/Lateral')"
    )
    
    # Body part
    body_part: str = Field(
        max_length=100,
        description="Body part examined (e.g., 'Chest', 'Abdomen')"
    )
    
    # Clinical indication
    clinical_indication: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Reason for exam"
    )
    
    # Status
    status: StudyStatus = Field(
        default=StudyStatus.ORDERED,
        sa_column=Column(String(20), nullable=False)
    )
    
    # Priority
    is_urgent: bool = Field(default=False)
    
    # PACS integration
    study_instance_uid: Optional[str] = Field(
        default=None,
        max_length=100,
        sa_column_kwargs={"unique": True},
        description="DICOM Study Instance UID"
    )
    
    pacs_url: Optional[str] = Field(
        default=None,
        max_length=500,
        description="URL to view study in PACS viewer"
    )
    
    # Technologist
    performed_by_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    )
    
    performed_at: Optional[datetime] = Field(default=None)
    
    # Radiologist and report
    radiologist_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True),
        description="Reporting radiologist"
    )
    
    report_content: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Radiology report text"
    )
    
    report_impression: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Report impression/conclusion"
    )
    
    reported_at: Optional[datetime] = Field(default=None)
    
    # Dictation (for voice transcription)
    dictation_audio_key: Optional[str] = Field(
        default=None,
        max_length=500,
        description="S3 key for audio dictation"
    )
    
    # Critical findings
    has_critical_findings: bool = Field(
        default=False,
        description="Critical findings that need immediate notification"
    )
    
    critical_findings_communicated: bool = Field(default=False)
    critical_findings_communicated_to: Optional[str] = Field(default=None, max_length=200)
    critical_findings_communicated_at: Optional[datetime] = Field(default=None)
    
    # Dose tracking (for radiation)
    dose_area_product: Optional[float] = Field(
        default=None,
        description="DAP in mGy·cm²"
    )
    
    effective_dose: Optional[float] = Field(
        default=None,
        description="Effective dose in mSv"
    )
    
    # Technical parameters
    technical_params: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Modality-specific technical parameters"
    )
    
    # Number of images
    num_images: Optional[int] = Field(default=None)
    num_series: Optional[int] = Field(default=None)
    
    # Timestamps
    ordered_at: datetime = Field(default_factory=datetime.utcnow)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    def __repr__(self) -> str:
        return f"<RadStudy {self.accession_number}: {self.modality} {self.body_part}>"
