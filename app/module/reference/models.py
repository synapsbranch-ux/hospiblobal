"""
HOSPIGLOBAL - Reference Models
===============================
Global reference data (not tenant-specific).

These tables contain shared data used across all tenants:
    - Medical specialties
    - ICD-10 codes (future)
    - Drug database (future)
"""

from sqlmodel import SQLModel, Field
from sqlalchemy import Column, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from typing import Optional
from datetime import datetime
import uuid


# =============================================================================
# MEDICAL SPECIALTY
# =============================================================================

class Specialty(SQLModel, table=True):
    """
    Medical specialty reference.
    
    Used for:
        - Categorizing doctors (User.specialty_id)
        - Loading appropriate clinical templates
        - Filtering in appointment booking
    
    Examples:
        - General Medicine (GP)
        - Cardiology
        - Ophthalmology
        - Dentistry
        - Gynecology
        - Pediatrics
    
    Note: This is a GLOBAL table (no tenant_id).
    """
    __tablename__ = "ref_specialties"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Code (unique identifier)
    code: str = Field(
        max_length=50,
        sa_column_kwargs={"unique": True, "index": True},
        description="Unique code (e.g., 'GP', 'CARDIO', 'OPHTALMO')"
    )
    
    # Display name
    name: str = Field(
        max_length=100,
        description="Display name (e.g., 'Cardiologie')"
    )
    
    name_en: Optional[str] = Field(
        default=None,
        max_length=100,
        description="English name (e.g., 'Cardiology')"
    )
    
    # Description
    description: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Specialty description"
    )
    
    # Icon (for UI)
    icon: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Icon name (e.g., 'heart', 'eye', 'tooth')"
    )
    
    # Color (for UI)
    color: Optional[str] = Field(
        default=None,
        max_length=20,
        description="Color hex code (e.g., '#FF5733')"
    )
    
    # Default consultation duration
    default_duration_minutes: int = Field(
        default=30,
        description="Default appointment duration for this specialty"
    )
    
    # Status
    is_active: bool = Field(default=True)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<Specialty {self.code}: {self.name}>"


# =============================================================================
# ICD-10 CODES (Future)
# =============================================================================

# class ICD10Code(SQLModel, table=True):
#     """
#     ICD-10 diagnosis codes reference.
#     
#     This is a large table (~70,000 codes) that should be
#     imported from official WHO/CDC data.
#     """
#     __tablename__ = "ref_icd10_codes"
#     
#     code: str = Field(primary_key=True, max_length=20)
#     description: str = Field(max_length=500)
#     description_fr: Optional[str] = None
#     category: str = Field(max_length=100)
#     is_billable: bool = Field(default=True)
