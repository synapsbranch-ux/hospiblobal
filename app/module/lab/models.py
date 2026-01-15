"""
HOSPIGLOBAL - Lab Models (Add-on)
==================================
Database models for laboratory operations.

Tables:
    - lab_orders: Lab test orders
    - lab_results: Individual test results
    - lab_analyzers: Lab machine configuration
    - lab_sample_tracking: Sample chain of custody
"""

from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, String, ForeignKey, Text, Integer, Float, Boolean
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid


# =============================================================================
# ENUMS
# =============================================================================

class LabOrderStatus(str, Enum):
    """Lab order lifecycle status."""
    ORDERED = "ordered"         # Requested by doctor
    COLLECTED = "collected"     # Sample collected
    IN_TRANSIT = "in_transit"   # Sample being transported
    RECEIVED = "received"       # Received at lab
    IN_PROGRESS = "in_progress" # Analysis ongoing
    ANALYZED = "analyzed"       # Analysis complete, pending review
    VERIFIED = "verified"       # Results verified by pathologist
    RELEASED = "released"       # Results released to doctor
    CANCELLED = "cancelled"     # Order cancelled


class SampleStatus(str, Enum):
    """Sample tracking status."""
    COLLECTED = "collected"
    IN_TRANSIT = "in_transit"
    RECEIVED = "received"
    PROCESSING = "processing"
    STORED = "stored"
    DISCARDED = "discarded"
    REJECTED = "rejected"


class AnalyzerProtocol(str, Enum):
    """Lab analyzer communication protocols."""
    HL7_V2 = "hl7_v2"
    ASTM = "astm"
    LIS2_A2 = "lis2_a2"
    POCT1_A = "poct1_a"
    FHIR = "fhir"
    SERIAL = "serial"
    FILE = "file"


# =============================================================================
# LAB ORDER
# =============================================================================

class LabOrder(SQLModel, table=True):
    """
    Lab test order.
    
    Groups multiple tests ordered together.
    Links to the encounter and tracks workflow.
    """
    __tablename__ = "lab_orders"
    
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
        description="Human-readable ID (LAB-2025-0001)"
    )
    
    # Encounter
    encounter_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("med_encounters.id"), nullable=False, index=True)
    )
    
    # Patient (denormalized for quick lookup)
    patient_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("emr_patients.id"), nullable=False, index=True)
    )
    
    # Ordering doctor
    ordering_doctor_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # Status
    status: LabOrderStatus = Field(
        default=LabOrderStatus.ORDERED,
        sa_column=Column(String(20), nullable=False)
    )
    
    # Priority
    is_urgent: bool = Field(
        default=False,
        description="STAT/urgent order"
    )
    
    # Clinical info
    clinical_info: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Clinical context for the lab"
    )
    
    diagnosis_code: Optional[str] = Field(
        default=None,
        max_length=20,
        description="ICD-10 code"
    )
    
    # Tests ordered (list of test codes)
    tests_ordered: List[str] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default="[]"),
        description="List of test codes ordered"
    )
    
    # Special instructions
    special_instructions: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Fasting required
    fasting_required: bool = Field(default=False)
    
    # Timestamps
    ordered_at: datetime = Field(default_factory=datetime.utcnow)
    collected_at: Optional[datetime] = Field(default=None)
    received_at: Optional[datetime] = Field(default=None)
    verified_at: Optional[datetime] = Field(default=None)
    released_at: Optional[datetime] = Field(default=None)
    
    # Verified by (pathologist)
    verified_by_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    )
    
    # PDF report
    report_s3_key: Optional[str] = Field(
        default=None,
        max_length=500
    )
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Relationships
    results: List["LabResult"] = Relationship(back_populates="order")
    sample_tracking: Optional["LabSampleTracking"] = Relationship(back_populates="order")
    
    def __repr__(self) -> str:
        return f"<LabOrder {self.human_id} ({self.status})>"


# =============================================================================
# LAB RESULT
# =============================================================================

class LabResult(SQLModel, table=True):
    """
    Individual lab test result.
    
    Each result represents a single test parameter
    (e.g., Hemoglobin, Glucose, TSH).
    """
    __tablename__ = "lab_results"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Order
    order_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("lab_orders.id"), nullable=False, index=True)
    )
    order: LabOrder = Relationship(back_populates="results")
    
    # Test info
    test_code: str = Field(
        max_length=50,
        description="Test code (e.g., 'HGB')"
    )
    
    test_name: str = Field(
        max_length=200,
        description="Test name (e.g., 'Hemoglobin')"
    )
    
    # Result
    value: str = Field(
        max_length=100,
        description="Result value"
    )
    
    numeric_value: Optional[float] = Field(
        default=None,
        sa_column=Column(Float, nullable=True),
        description="Numeric value for trending"
    )
    
    unit: Optional[str] = Field(
        default=None,
        max_length=30,
        description="Unit (g/dL, mmol/L)"
    )
    
    # Reference range
    reference_range: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Normal range (e.g., '12.0 - 16.0')"
    )
    
    reference_low: Optional[float] = Field(default=None)
    reference_high: Optional[float] = Field(default=None)
    
    # Flags
    is_abnormal: bool = Field(
        default=False,
        description="Outside reference range"
    )
    
    is_critical: bool = Field(
        default=False,
        description="Critical value requiring immediate action"
    )
    
    abnormal_flag: Optional[str] = Field(
        default=None,
        max_length=10,
        description="H (high), L (low), HH (critical high), LL (critical low)"
    )
    
    # Method
    method: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Analysis method"
    )
    
    # Analyzer that produced this result
    analyzer_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("lab_analyzers.id"), nullable=True)
    )
    
    # Comments
    comments: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Performed by
    performed_by_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    )
    
    # Timestamps
    analyzed_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<LabResult {self.test_name}: {self.value} {self.unit or ''}>"


# =============================================================================
# LAB ANALYZER
# =============================================================================

class LabAnalyzer(SQLModel, table=True):
    """
    Lab analyzer/machine configuration.
    
    Stores connection info for automated result import.
    """
    __tablename__ = "lab_analyzers"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Analyzer info
    name: str = Field(
        max_length=200,
        description="Analyzer name (e.g., 'Roche Cobas 6000')"
    )
    
    manufacturer: Optional[str] = Field(
        default=None,
        max_length=100
    )
    
    model: Optional[str] = Field(
        default=None,
        max_length=100
    )
    
    serial_number: Optional[str] = Field(
        default=None,
        max_length=100
    )
    
    # Location
    location_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("locations.id"), nullable=True)
    )
    
    # Communication
    protocol: AnalyzerProtocol = Field(
        default=AnalyzerProtocol.HL7_V2,
        sa_column=Column(String(20), nullable=False)
    )
    
    ip_address: Optional[str] = Field(
        default=None,
        max_length=45
    )
    
    port: Optional[int] = Field(default=None)
    
    # Configuration
    config: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Protocol-specific configuration"
    )
    
    # Tests this analyzer can perform
    supported_tests: List[str] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default="[]")
    )
    
    # Status
    is_active: bool = Field(default=True)
    last_connected_at: Optional[datetime] = Field(default=None)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    def __repr__(self) -> str:
        return f"<LabAnalyzer {self.name}>"


# =============================================================================
# LAB SAMPLE TRACKING
# =============================================================================

class LabSampleTracking(SQLModel, table=True):
    """
    Sample chain of custody.
    
    Tracks a sample from collection to disposal
    for quality and compliance.
    """
    __tablename__ = "lab_sample_tracking"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Order (one-to-one)
    order_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("lab_orders.id"), nullable=False, unique=True)
    )
    order: LabOrder = Relationship(back_populates="sample_tracking")
    
    # Barcode
    barcode: str = Field(
        max_length=100,
        sa_column_kwargs={"index": True},
        description="Sample barcode"
    )
    
    # Sample type
    sample_type: str = Field(
        max_length=50,
        description="Blood, Urine, Stool, etc."
    )
    
    # Container
    container_type: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Tube type (EDTA, serum, etc.)"
    )
    
    # Volume
    volume_ml: Optional[float] = Field(
        default=None,
        description="Sample volume in mL"
    )
    
    # Status
    status: SampleStatus = Field(
        default=SampleStatus.COLLECTED,
        sa_column=Column(String(20), nullable=False)
    )
    
    # Storage
    storage_location: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Storage location (Fridge 1, Rack A)"
    )
    
    storage_temperature: Optional[str] = Field(
        default=None,
        max_length=20,
        description="Storage temperature (Room, 4C, -20C)"
    )
    
    # Temperature monitoring
    temperature_log: List[Dict[str, Any]] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default="[]"),
        description="Temperature readings during transport"
    )
    
    # Chain of custody
    collected_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    collected_at: datetime = Field(default_factory=datetime.utcnow)
    
    received_by_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    )
    received_at: Optional[datetime] = Field(default=None)
    
    # Rejection info
    is_rejected: bool = Field(default=False)
    rejection_reason: Optional[str] = Field(
        default=None,
        max_length=500
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<LabSampleTracking {self.barcode} ({self.status})>"
