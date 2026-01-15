"""
HOSPIGLOBAL - Patient Billing Models (Add-on)
==============================================
Database models for patient invoicing and payments.

NOTE: This is PATIENT billing (medical services to patients).
The existing billing module handles TENANT billing (SaaS subscriptions).

Tables:
    - fin_services: Medical service catalog
    - fin_invoices: Patient invoices
    - fin_invoice_items: Invoice line items
    - fin_payments: Payment records
    - fin_insurance_policies: Patient insurance coverage
"""

from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, String, ForeignKey, Text, Integer, Date
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from datetime import datetime, date
from enum import Enum
import uuid

if TYPE_CHECKING:
    from app.module.emr.models import Patient


# =============================================================================
# ENUMS
# =============================================================================

class InvoiceStatus(str, Enum):
    """Invoice lifecycle status."""
    DRAFT = "draft"           # Being prepared
    POSTED = "posted"         # Finalized, awaiting payment
    PARTIAL = "partial"       # Partially paid
    PAID = "paid"             # Fully paid
    OVERDUE = "overdue"       # Past due date
    CANCELLED = "cancelled"   # Cancelled
    REFUNDED = "refunded"     # Refunded


class ItemType(str, Enum):
    """Type of invoice line item."""
    SERVICE = "service"       # Medical service
    PRODUCT = "product"       # Drug/consumable
    PROCEDURE = "procedure"   # Medical procedure
    LAB = "lab"               # Lab test
    IMAGING = "imaging"       # Radiology
    ROOM = "room"             # Hospital room
    OTHER = "other"


class PaymentMethod(str, Enum):
    """Payment method."""
    CASH = "cash"
    CARD = "card"
    CHECK = "check"
    BANK_TRANSFER = "bank_transfer"
    MOBILE_MONEY = "mobile_money"
    INSURANCE = "insurance"
    OTHER = "other"


# =============================================================================
# SERVICE (Catalog)
# =============================================================================

class Service(SQLModel, table=True):
    """
    Medical service catalog.
    
    Defines billable services like:
        - Consultation (general, specialist)
        - Procedures (surgery, biopsy)
        - Lab tests
        - Imaging
    """
    __tablename__ = "fin_services"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Service info
    name: str = Field(
        max_length=200,
        description="Service name"
    )
    
    code: str = Field(
        max_length=50,
        description="Service code (for billing)"
    )
    
    description: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Category
    category: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Service category"
    )
    
    # Pricing (in cents)
    base_price_cents: int = Field(
        default=0,
        ge=0,
        description="Base price in cents"
    )
    
    # Duration (for appointments)
    duration_minutes: Optional[int] = Field(
        default=None,
        description="Default duration"
    )
    
    # Tax
    tax_rate: float = Field(
        default=0.0,
        description="Tax rate"
    )
    
    # Insurance
    insurance_code: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Insurance billing code"
    )
    
    # Status
    is_active: bool = Field(default=True)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    def __repr__(self) -> str:
        return f"<Service {self.code}: {self.name}>"


# =============================================================================
# INVOICE
# =============================================================================

class Invoice(SQLModel, table=True):
    """
    Patient invoice.
    
    Tracks billing for medical services, with support for:
        - Insurance split (patient share vs insurance share)
        - Multiple payment methods
        - PDF generation
    
    Human IDs: INV-2025-0001
    """
    __tablename__ = "fin_invoices"
    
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
        description="Human-readable ID (INV-2025-0001)"
    )
    
    # Patient
    patient_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("emr_patients.id"), nullable=False, index=True)
    )
    
    # Encounter (optional - can invoice without encounter)
    encounter_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True),
        description="Related encounter"
    )
    
    # Amounts (in cents)
    subtotal_cents: int = Field(
        default=0,
        description="Subtotal before tax"
    )
    
    tax_amount_cents: int = Field(
        default=0,
        description="Total tax"
    )
    
    discount_cents: int = Field(
        default=0,
        description="Discount amount"
    )
    
    total_amount_cents: int = Field(
        default=0,
        description="Total amount"
    )
    
    # Insurance split
    insurance_share_cents: int = Field(
        default=0,
        description="Amount covered by insurance"
    )
    
    patient_share_cents: int = Field(
        default=0,
        description="Amount patient must pay"
    )
    
    # Payment tracking
    amount_paid_cents: int = Field(
        default=0,
        description="Amount already paid"
    )
    
    balance_due_cents: int = Field(
        default=0,
        description="Remaining balance"
    )
    
    # Status
    status: InvoiceStatus = Field(
        default=InvoiceStatus.DRAFT,
        sa_column=Column(String(20), nullable=False, default=InvoiceStatus.DRAFT)
    )
    
    # Dates
    issue_date: date = Field(
        default_factory=date.today,
        sa_column=Column(Date, nullable=False)
    )
    
    due_date: Optional[date] = Field(
        default=None,
        sa_column=Column(Date, nullable=True)
    )
    
    paid_at: Optional[datetime] = Field(default=None)
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # PDF
    pdf_s3_key: Optional[str] = Field(
        default=None,
        max_length=500,
        description="S3 key for generated PDF"
    )
    
    # Created by
    created_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    # Relationships
    items: List["InvoiceItem"] = Relationship(back_populates="invoice")
    payments: List["Payment"] = Relationship(back_populates="invoice")
    
    def __repr__(self) -> str:
        return f"<Invoice {self.human_id}: {self.total_amount_cents / 100:.2f}>"


# =============================================================================
# INVOICE ITEM
# =============================================================================

class InvoiceItem(SQLModel, table=True):
    """
    Invoice line item.
    
    Can be:
        - A service (from fin_services)
        - A product (from stk_products)
        - A custom item
    """
    __tablename__ = "fin_invoice_items"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Invoice
    invoice_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("fin_invoices.id"), nullable=False, index=True)
    )
    invoice: Invoice = Relationship(back_populates="items")
    
    # Item type
    item_type: ItemType = Field(
        default=ItemType.SERVICE,
        sa_column=Column(String(20), nullable=False)
    )
    
    # Reference (service_id or product_id)
    item_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True),
        description="Reference to service or product"
    )
    
    # Item details (denormalized for history)
    code: Optional[str] = Field(
        default=None,
        max_length=50
    )
    
    description: str = Field(
        max_length=500,
        description="Item description"
    )
    
    # Quantity and pricing
    quantity: int = Field(
        default=1,
        ge=1
    )
    
    unit_price_cents: int = Field(
        default=0,
        description="Price per unit"
    )
    
    discount_cents: int = Field(
        default=0,
        description="Discount for this item"
    )
    
    tax_rate: float = Field(
        default=0.0
    )
    
    tax_amount_cents: int = Field(
        default=0
    )
    
    total_cents: int = Field(
        default=0,
        description="Line total"
    )
    
    # Order
    sort_order: int = Field(default=0)
    
    def __repr__(self) -> str:
        return f"<InvoiceItem {self.description}: {self.total_cents / 100:.2f}>"


# =============================================================================
# PAYMENT
# =============================================================================

class Payment(SQLModel, table=True):
    """
    Payment record.
    
    Tracks payments against invoices, supporting:
        - Multiple payments per invoice
        - Multiple payment methods
        - Insurance payments
    """
    __tablename__ = "fin_payments"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Invoice
    invoice_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("fin_invoices.id"), nullable=False, index=True)
    )
    invoice: Invoice = Relationship(back_populates="payments")
    
    # Amount
    amount_cents: int = Field(
        ge=1,
        description="Payment amount"
    )
    
    # Method
    payment_method: PaymentMethod = Field(
        default=PaymentMethod.CASH,
        sa_column=Column(String(20), nullable=False)
    )
    
    # Reference
    reference_number: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Check number, transaction ID, etc."
    )
    
    # For insurance payments
    insurance_policy_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True)
    )
    
    insurance_claim_number: Optional[str] = Field(
        default=None,
        max_length=100
    )
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Received by
    received_by_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    )
    
    # When
    paid_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<Payment {self.payment_method}: {self.amount_cents / 100:.2f}>"


# =============================================================================
# INSURANCE POLICY
# =============================================================================

class InsurancePolicy(SQLModel, table=True):
    """
    Patient insurance coverage.
    
    Tracks active insurance policies for automatic
    co-pay calculation.
    """
    __tablename__ = "fin_insurance_policies"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Patient
    patient_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("emr_patients.id"), nullable=False, index=True)
    )
    
    # Insurance info
    insurer_name: str = Field(
        max_length=200,
        description="Insurance company name"
    )
    
    policy_number: str = Field(
        max_length=100,
        description="Policy/member number"
    )
    
    group_number: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Group number (for employer plans)"
    )
    
    # Coverage
    coverage_percent: int = Field(
        default=80,
        ge=0,
        le=100,
        description="Percentage covered by insurance"
    )
    
    deductible_cents: Optional[int] = Field(
        default=None,
        description="Annual deductible in cents"
    )
    
    deductible_met_cents: int = Field(
        default=0,
        description="Amount of deductible already met"
    )
    
    max_coverage_cents: Optional[int] = Field(
        default=None,
        description="Annual max coverage"
    )
    
    # Validity
    valid_from: date = Field(
        sa_column=Column(Date, nullable=False)
    )
    
    valid_until: date = Field(
        sa_column=Column(Date, nullable=False)
    )
    
    # Holder info (if different from patient)
    holder_name: Optional[str] = Field(
        default=None,
        max_length=200
    )
    
    holder_relationship: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Relationship to patient (self, spouse, child)"
    )
    
    # Contact
    insurer_phone: Optional[str] = Field(
        default=None,
        max_length=20
    )
    
    # Status
    is_active: bool = Field(default=True)
    is_primary: bool = Field(
        default=True,
        description="Primary insurance"
    )
    
    # Verification
    verified: bool = Field(default=False)
    verified_at: Optional[datetime] = Field(default=None)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    @property
    def is_valid(self) -> bool:
        """Check if policy is currently valid."""
        today = date.today()
        return self.valid_from <= today <= self.valid_until and self.is_active
    
    def __repr__(self) -> str:
        return f"<InsurancePolicy {self.insurer_name}: {self.policy_number}>"
