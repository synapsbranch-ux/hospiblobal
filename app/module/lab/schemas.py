"""
HOSPIGLOBAL - Lab Schemas
==========================
Pydantic DTOs for lab module.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime
from uuid import UUID

from app.module.lab.models import LabOrderStatus, SampleStatus, AnalyzerProtocol


# =============================================================================
# LAB ORDER SCHEMAS
# =============================================================================

class LabOrderCreate(BaseModel):
    """Schema for creating a lab order."""
    encounter_id: UUID
    patient_id: UUID
    tests_ordered: List[str] = Field(..., description="List of test codes")
    clinical_info: Optional[str] = None
    diagnosis_code: Optional[str] = None
    is_urgent: bool = False
    fasting_required: bool = False
    special_instructions: Optional[str] = None


class LabOrderUpdate(BaseModel):
    """Schema for updating a lab order."""
    status: Optional[LabOrderStatus] = None
    clinical_info: Optional[str] = None
    special_instructions: Optional[str] = None
    notes: Optional[str] = None


class LabOrderRead(BaseModel):
    """Schema for reading a lab order."""
    id: UUID
    human_id: str
    encounter_id: UUID
    patient_id: UUID
    patient_name: Optional[str] = None
    ordering_doctor_id: UUID
    ordering_doctor_name: Optional[str] = None
    status: LabOrderStatus
    is_urgent: bool
    clinical_info: Optional[str]
    diagnosis_code: Optional[str]
    tests_ordered: List[str]
    fasting_required: bool
    special_instructions: Optional[str]
    ordered_at: datetime
    collected_at: Optional[datetime]
    received_at: Optional[datetime]
    verified_at: Optional[datetime]
    released_at: Optional[datetime]
    report_s3_key: Optional[str]
    notes: Optional[str]
    
    class Config:
        from_attributes = True


class LabOrderSummary(BaseModel):
    """Summary for listing."""
    id: UUID
    human_id: str
    patient_name: Optional[str] = None
    tests_count: int
    status: LabOrderStatus
    is_urgent: bool
    ordered_at: datetime


class LabOrderListResponse(BaseModel):
    """Paginated list."""
    items: List[LabOrderSummary]
    total: int
    page: int
    per_page: int


# =============================================================================
# LAB RESULT SCHEMAS
# =============================================================================

class LabResultCreate(BaseModel):
    """Schema for creating a lab result."""
    order_id: UUID
    test_code: str = Field(..., max_length=50)
    test_name: str = Field(..., max_length=200)
    value: str = Field(..., max_length=100)
    numeric_value: Optional[float] = None
    unit: Optional[str] = Field(None, max_length=30)
    reference_range: Optional[str] = Field(None, max_length=100)
    reference_low: Optional[float] = None
    reference_high: Optional[float] = None
    is_abnormal: bool = False
    is_critical: bool = False
    abnormal_flag: Optional[str] = Field(None, max_length=10)
    method: Optional[str] = Field(None, max_length=100)
    analyzer_id: Optional[UUID] = None
    comments: Optional[str] = None


class LabResultRead(BaseModel):
    """Schema for reading a lab result."""
    id: UUID
    order_id: UUID
    test_code: str
    test_name: str
    value: str
    numeric_value: Optional[float]
    unit: Optional[str]
    reference_range: Optional[str]
    reference_low: Optional[float]
    reference_high: Optional[float]
    is_abnormal: bool
    is_critical: bool
    abnormal_flag: Optional[str]
    method: Optional[str]
    analyzer_id: Optional[UUID]
    comments: Optional[str]
    performed_by_id: Optional[UUID]
    analyzed_at: datetime
    
    class Config:
        from_attributes = True


# =============================================================================
# SAMPLE TRACKING
# =============================================================================

class SampleCreate(BaseModel):
    """Schema for registering a sample."""
    order_id: UUID
    barcode: str = Field(..., max_length=100)
    sample_type: str = Field(..., max_length=50)
    container_type: Optional[str] = Field(None, max_length=50)
    volume_ml: Optional[float] = None


class SampleUpdate(BaseModel):
    """Schema for updating sample status."""
    status: Optional[SampleStatus] = None
    storage_location: Optional[str] = None
    storage_temperature: Optional[str] = None
    is_rejected: Optional[bool] = None
    rejection_reason: Optional[str] = None


class SampleRead(BaseModel):
    """Schema for reading sample tracking."""
    id: UUID
    order_id: UUID
    barcode: str
    sample_type: str
    container_type: Optional[str]
    volume_ml: Optional[float]
    status: SampleStatus
    storage_location: Optional[str]
    storage_temperature: Optional[str]
    collected_by_id: UUID
    collected_at: datetime
    received_by_id: Optional[UUID]
    received_at: Optional[datetime]
    is_rejected: bool
    rejection_reason: Optional[str]
    
    class Config:
        from_attributes = True


# =============================================================================
# LAB ANALYZER
# =============================================================================

class AnalyzerRead(BaseModel):
    """Schema for reading analyzer info."""
    id: UUID
    name: str
    manufacturer: Optional[str]
    model: Optional[str]
    protocol: AnalyzerProtocol
    is_active: bool
    last_connected_at: Optional[datetime]
    
    class Config:
        from_attributes = True


# =============================================================================
# REPORTS
# =============================================================================

class LabDashboard(BaseModel):
    """Lab dashboard summary."""
    pending_orders: int
    in_progress: int
    completed_today: int
    critical_results: int
    average_tat_hours: float
