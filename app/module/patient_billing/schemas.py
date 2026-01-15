"""
HOSPIGLOBAL - Patient Billing Schemas
======================================
Pydantic DTOs for patient billing module.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime
from uuid import UUID
from enum import Enum

from app.module.patient_billing.models import InvoiceStatus, ItemType, PaymentMethod


# =============================================================================
# SERVICE SCHEMAS
# =============================================================================

class ServiceBase(BaseModel):
    """Base schema for medical services."""
    name: str = Field(..., max_length=200)
    code: str = Field(..., max_length=50)
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=100)
    base_price_cents: int = Field(0, ge=0)
    duration_minutes: Optional[int] = Field(None, ge=0)
    tax_rate: float = Field(0.0, ge=0.0, le=1.0)
    insurance_code: Optional[str] = Field(None, max_length=50)


class ServiceCreate(ServiceBase):
    """Schema for creating a service."""
    pass


class ServiceUpdate(BaseModel):
    """Schema for updating a service."""
    name: Optional[str] = Field(None, max_length=200)
    description: Optional[str] = None
    category: Optional[str] = None
    base_price_cents: Optional[int] = Field(None, ge=0)
    duration_minutes: Optional[int] = None
    tax_rate: Optional[float] = Field(None, ge=0.0, le=1.0)
    insurance_code: Optional[str] = None
    is_active: Optional[bool] = None


class ServiceRead(ServiceBase):
    """Schema for reading a service."""
    id: UUID
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class ServiceListResponse(BaseModel):
    """Paginated list of services."""
    items: List[ServiceRead]
    total: int
    page: int
    per_page: int


# =============================================================================
# INVOICE ITEM SCHEMAS
# =============================================================================

class InvoiceItemCreate(BaseModel):
    """Schema for creating an invoice line item."""
    item_type: ItemType = ItemType.SERVICE
    item_id: Optional[UUID] = None  # Service or Product ID
    code: Optional[str] = Field(None, max_length=50)
    description: str = Field(..., max_length=500)
    quantity: int = Field(1, ge=1)
    unit_price_cents: int = Field(..., ge=0)
    discount_cents: int = Field(0, ge=0)
    tax_rate: float = Field(0.0, ge=0.0, le=1.0)


class InvoiceItemRead(BaseModel):
    """Schema for reading an invoice line item."""
    id: UUID
    item_type: ItemType
    item_id: Optional[UUID]
    code: Optional[str]
    description: str
    quantity: int
    unit_price_cents: int
    discount_cents: int
    tax_rate: float
    tax_amount_cents: int
    total_cents: int
    
    class Config:
        from_attributes = True


# =============================================================================
# INVOICE SCHEMAS
# =============================================================================

class InvoiceCreate(BaseModel):
    """Schema for creating an invoice."""
    patient_id: UUID
    encounter_id: Optional[UUID] = None
    items: List[InvoiceItemCreate]
    discount_cents: int = Field(0, ge=0)
    notes: Optional[str] = None
    due_date: Optional[date] = None


class InvoiceUpdate(BaseModel):
    """Schema for updating an invoice."""
    discount_cents: Optional[int] = Field(None, ge=0)
    notes: Optional[str] = None
    due_date: Optional[date] = None
    status: Optional[InvoiceStatus] = None


class InvoiceRead(BaseModel):
    """Schema for reading an invoice."""
    id: UUID
    human_id: str
    patient_id: UUID
    patient_name: Optional[str] = None
    encounter_id: Optional[UUID] = None
    subtotal_cents: int
    tax_amount_cents: int
    discount_cents: int
    total_amount_cents: int
    insurance_share_cents: int
    patient_share_cents: int
    amount_paid_cents: int
    balance_due_cents: int
    status: InvoiceStatus
    issue_date: date
    due_date: Optional[date]
    paid_at: Optional[datetime]
    notes: Optional[str]
    items: List[InvoiceItemRead] = []
    created_at: datetime
    
    class Config:
        from_attributes = True


class InvoiceSummary(BaseModel):
    """Summary schema for invoice listing."""
    id: UUID
    human_id: str
    patient_id: UUID
    patient_name: Optional[str] = None
    total_amount_cents: int
    balance_due_cents: int
    status: InvoiceStatus
    issue_date: date
    due_date: Optional[date]


class InvoiceListResponse(BaseModel):
    """Paginated list of invoices."""
    items: List[InvoiceSummary]
    total: int
    page: int
    per_page: int


# =============================================================================
# PAYMENT SCHEMAS
# =============================================================================

class PaymentCreate(BaseModel):
    """Schema for recording a payment."""
    invoice_id: UUID
    amount_cents: int = Field(..., gt=0)
    payment_method: PaymentMethod
    reference_number: Optional[str] = Field(None, max_length=100)
    insurance_policy_id: Optional[UUID] = None
    insurance_claim_number: Optional[str] = None
    notes: Optional[str] = None


class PaymentRead(BaseModel):
    """Schema for reading a payment."""
    id: UUID
    invoice_id: UUID
    amount_cents: int
    payment_method: PaymentMethod
    reference_number: Optional[str]
    insurance_policy_id: Optional[UUID]
    insurance_claim_number: Optional[str]
    notes: Optional[str]
    received_by_id: UUID
    paid_at: datetime
    
    class Config:
        from_attributes = True


class PaymentListResponse(BaseModel):
    """Paginated list of payments."""
    items: List[PaymentRead]
    total: int


# =============================================================================
# INSURANCE POLICY SCHEMAS
# =============================================================================

class InsurancePolicyCreate(BaseModel):
    """Schema for creating an insurance policy."""
    patient_id: UUID
    insurer_name: str = Field(..., max_length=200)
    policy_number: str = Field(..., max_length=100)
    group_number: Optional[str] = Field(None, max_length=100)
    coverage_percent: int = Field(80, ge=0, le=100)
    deductible_cents: Optional[int] = Field(None, ge=0)
    max_coverage_cents: Optional[int] = Field(None, ge=0)
    valid_from: date
    valid_until: date
    holder_name: Optional[str] = Field(None, max_length=200)
    holder_relationship: Optional[str] = Field(None, max_length=50)
    insurer_phone: Optional[str] = Field(None, max_length=20)
    is_primary: bool = True


class InsurancePolicyUpdate(BaseModel):
    """Schema for updating an insurance policy."""
    coverage_percent: Optional[int] = Field(None, ge=0, le=100)
    deductible_cents: Optional[int] = None
    deductible_met_cents: Optional[int] = None
    max_coverage_cents: Optional[int] = None
    valid_until: Optional[date] = None
    is_active: Optional[bool] = None
    is_primary: Optional[bool] = None
    verified: Optional[bool] = None


class InsurancePolicyRead(BaseModel):
    """Schema for reading an insurance policy."""
    id: UUID
    patient_id: UUID
    insurer_name: str
    policy_number: str
    group_number: Optional[str]
    coverage_percent: int
    deductible_cents: Optional[int]
    deductible_met_cents: int
    max_coverage_cents: Optional[int]
    valid_from: date
    valid_until: date
    holder_name: Optional[str]
    holder_relationship: Optional[str]
    is_active: bool
    is_primary: bool
    verified: bool
    verified_at: Optional[datetime]
    
    class Config:
        from_attributes = True


# =============================================================================
# DASHBOARD / REPORTS
# =============================================================================

class BillingSummary(BaseModel):
    """Billing summary for dashboard."""
    total_invoiced_cents: int
    total_collected_cents: int
    outstanding_balance_cents: int
    invoices_count: int
    pending_count: int
    overdue_count: int
    insurance_pending_cents: int


class DailyRevenue(BaseModel):
    """Daily revenue data point."""
    date: date
    revenue_cents: int
    payments_count: int
