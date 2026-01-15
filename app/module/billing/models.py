"""
HOSPIGLOBAL - Billing Module Models
====================================
Database models for invoicing and payment processing.

Supports multiple payment methods:
    - Manual (Cash/Bank Transfer) - Admin confirmation
    - Stripe - Credit card & subscriptions
    - Wise - International transfers
    - Payoneer - B2B payments
    - Airwallex - Multi-currency

Architecture:
    Invoice (1) -> (*) Payment
    Tenant (1) -> (*) Invoice
    Tenant (1) -> (*) PaymentMethod (configured methods)
"""

from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, String, ForeignKey, Text, Boolean, Integer, Date
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB, ARRAY
from typing import Optional, List, Dict, Any
from datetime import datetime, date
from enum import Enum
import uuid


# =============================================================================
# ENUMS
# =============================================================================

class PaymentMethodType(str, Enum):
    """Available payment method types."""
    # Manual (Admin confirmation required)
    MANUAL_CASH = "manual_cash"
    MANUAL_BANK = "manual_bank"
    
    # API-based providers
    STRIPE = "stripe"
    WISE = "wise"
    PAYONEER = "payoneer"
    AIRWALLEX = "airwallex"


class InvoiceStatus(str, Enum):
    """Invoice lifecycle status."""
    DRAFT = "draft"           # Being prepared
    SENT = "sent"             # Sent to client
    PENDING = "pending"       # Awaiting payment
    PROCESSING = "processing" # Payment in progress
    PAID = "paid"             # Fully paid
    PARTIAL = "partial"       # Partially paid
    OVERDUE = "overdue"       # Past due date
    CANCELLED = "cancelled"   # Voided
    REFUNDED = "refunded"     # Money returned
    
    
class QuoteStatus(str, Enum):
    """Quote lifecycle status."""
    DRAFT = "draft"
    SENT = "sent"             # Sent to client
    ACCEPTED = "accepted"     # Client accepted
    DECLINED = "declined"     # Client declined
    EXPIRED = "expired"       # Past validity date
    CONVERTED = "converted"   # Converted to invoice


class PaymentStatus(str, Enum):
    """Payment transaction status."""
    INITIATED = "initiated"   # Payment started
    PENDING = "pending"       # Waiting for confirmation
    PROCESSING = "processing" # Being processed by provider
    COMPLETED = "completed"   # Successfully completed
    FAILED = "failed"         # Payment failed
    CANCELLED = "cancelled"   # Cancelled by user/admin
    REFUNDED = "refunded"     # Refunded


class BillingPeriod(str, Enum):
    """Billing frequency."""
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"
    ONE_TIME = "one_time"


# =============================================================================
# PAYMENT METHOD (Tenant's configured payment options)
# =============================================================================

class PaymentMethod(SQLModel, table=True):
    """
    Payment methods configured for a tenant.
    
    Each tenant can have multiple payment methods (e.g., bank transfer for local,
    Stripe for international). Admin can set which methods are available for billing.
    """
    __tablename__ = "payment_methods"
    
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant relationship
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Method type
    type: PaymentMethodType = Field(
        sa_column=Column(String(50), nullable=False),
        description="Payment method type"
    )
    
    # Display
    display_name: str = Field(
        max_length=100,
        description="Human-readable name (e.g., 'Virement BNC', 'Carte Visa')"
    )
    
    # For manual methods: instructions visible to client
    instructions: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Payment instructions (bank details, address, etc.)"
    )
    
    # Provider-specific config (encrypted in production)
    # For Stripe: {customer_id, payment_method_id}
    # For Wise: {recipient_id, account_id}
    provider_config: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}")
    )
    
    # Status
    is_default: bool = Field(default=False, description="Default method for this tenant")
    is_active: bool = Field(default=True)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    def __repr__(self) -> str:
        return f"<PaymentMethod {self.type} for Tenant {self.tenant_id}>"


# =============================================================================
# INVOICE
# =============================================================================

class Invoice(SQLModel, table=True):
    """
    Invoice for a tenant.
    
    Contains line items as JSONB for flexibility.
    Tracks payment status and links to Payment records.
    """
    __tablename__ = "invoices"
    
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant (client) relationship
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Invoice identification
    invoice_number: str = Field(
        max_length=50,
        sa_column=Column(String(50), unique=True, index=True),
        description="Unique invoice number (INV-2025-0001)"
    )
    
    # Billing period
    period_start: date = Field(description="Billing period start")
    period_end: date = Field(description="Billing period end")
    issue_date: date = Field(default_factory=date.today, description="Invoice issue date")
    due_date: date = Field(description="Payment due date")
    
    # Amounts (all in cents to avoid float precision issues)
    subtotal_cents: int = Field(default=0, description="Subtotal before tax/discount")
    tax_cents: int = Field(default=0, description="Tax amount")
    tax_rate: Optional[float] = Field(default=None, description="Tax rate percentage")
    discount_cents: int = Field(default=0, description="Discount amount")
    discount_description: Optional[str] = Field(default=None, max_length=200)
    total_cents: int = Field(description="Final total amount")
    
    # Currency
    currency: str = Field(default="USD", max_length=3, description="ISO 4217 currency code")
    
    # Status
    status: InvoiceStatus = Field(
        default=InvoiceStatus.DRAFT,
        sa_column=Column(String(20), nullable=False, index=True)
    )
    
    # Line items as JSONB
    # Format: [{"description": "...", "quantity": 1, "unit_price_cents": 100, "amount_cents": 100}]
    line_items: List[Dict[str, Any]] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default="[]")
    )
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Internal notes or terms visible on invoice"
    )
    
    # Payment tracking
    payment_method_type: Optional[PaymentMethodType] = Field(
        default=None,
        sa_column=Column(String(50), nullable=True),
        description="Method used for payment"
    )
    paid_amount_cents: int = Field(default=0, description="Amount already paid")
    paid_at: Optional[datetime] = Field(default=None, description="When fully paid")
    
    # PDF storage
    pdf_url: Optional[str] = Field(default=None, max_length=500, description="S3 URL to PDF")
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    sent_at: Optional[datetime] = Field(default=None, description="When sent to client")
    
    # Relationships
    payments: List["Payment"] = Relationship(back_populates="invoice")
    
    @property
    def is_overdue(self) -> bool:
        """Check if invoice is past due."""
        return (
            self.status not in [InvoiceStatus.PAID, InvoiceStatus.CANCELLED, InvoiceStatus.REFUNDED]
            and date.today() > self.due_date
        )
    
    @property
    def amount_due_cents(self) -> int:
        """Remaining amount to pay."""
        return max(0, self.total_cents - self.paid_amount_cents)
    
    def __repr__(self) -> str:
        return f"<Invoice {self.invoice_number} - {self.status} - ${self.total_cents/100:.2f}>"


# =============================================================================
# QUOTE (Estimates)
# =============================================================================

class Quote(SQLModel, table=True):
    """
    Quote (Estimate) for a tenant.
    
    Can be converted to an Invoice upon acceptance.
    """
    __tablename__ = "quotes"
    
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Identification
    quote_number: str = Field(
        max_length=50,
        sa_column=Column(String(50), unique=True, index=True),
        description="Unique quote number (EST-2025-0001)"
    )
    
    # Dates
    issue_date: date = Field(default_factory=date.today)
    valid_until: date = Field(description="Validity expiration date")
    
    # Amounts
    subtotal_cents: int = Field(default=0)
    tax_cents: int = Field(default=0)
    tax_rate: Optional[float] = Field(default=None)
    discount_cents: int = Field(default=0)
    discount_description: Optional[str] = Field(default=None, max_length=200)
    total_cents: int = Field(description="Total estimated amount")
    
    currency: str = Field(default="USD", max_length=3)
    
    # Status
    status: QuoteStatus = Field(
        default=QuoteStatus.DRAFT,
        sa_column=Column(String(20), nullable=False, index=True)
    )
    
    # Content
    line_items: List[Dict[str, Any]] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default="[]")
    )
    
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Conversion link
    converted_invoice_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("invoices.id"), nullable=True)
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    sent_at: Optional[datetime] = Field(default=None)
    accepted_at: Optional[datetime] = Field(default=None)
    
    def __repr__(self) -> str:
        return f"<Quote {self.quote_number} - {self.status}>"


# =============================================================================
# PAYMENT (Transaction records)
# =============================================================================

class Payment(SQLModel, table=True):
    """
    Individual payment transaction.
    
    An invoice can have multiple payments (partial payments).
    Tracks provider-specific details and confirmation for manual payments.
    """
    __tablename__ = "payments"
    
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Relationships
    invoice_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("invoices.id"), nullable=False, index=True)
    )
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Amount
    amount_cents: int = Field(description="Payment amount")
    currency: str = Field(default="USD", max_length=3)
    
    # Payment method
    method_type: PaymentMethodType = Field(
        sa_column=Column(String(50), nullable=False)
    )
    
    # Status
    status: PaymentStatus = Field(
        default=PaymentStatus.INITIATED,
        sa_column=Column(String(20), nullable=False, index=True)
    )
    
    # Provider-specific
    provider_payment_id: Optional[str] = Field(
        default=None,
        max_length=255,
        description="External payment ID (Stripe charge ID, Wise transfer ID, etc.)"
    )
    provider_response: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Raw response from payment provider"
    )
    
    # Manual payment confirmation
    reference_number: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Bank transfer reference, check number, etc."
    )
    confirmed_by_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True),
        description="Admin who confirmed manual payment"
    )
    confirmation_notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Notes from admin during confirmation"
    )
    proof_document_url: Optional[str] = Field(
        default=None,
        max_length=500,
        description="S3 URL to payment proof (bank receipt scan, etc.)"
    )
    
    # Error handling
    failure_reason: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
        description="Reason for payment failure"
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = Field(default=None)
    
    # Audit
    ip_address: Optional[str] = Field(default=None, max_length=45)
    user_agent: Optional[str] = Field(default=None, max_length=500)
    
    # Relationship
    invoice: Invoice = Relationship(back_populates="payments")
    
    def __repr__(self) -> str:
        return f"<Payment {self.id} - {self.method_type} - {self.status} - ${self.amount_cents/100:.2f}>"


# =============================================================================
# SUBSCRIPTION (For recurring billing - Stripe-focused)
# =============================================================================

class SubscriptionStatus(str, Enum):
    """Subscription lifecycle status."""
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELLED = "cancelled"
    PAUSED = "paused"
    TRIALING = "trialing"
    INCOMPLETE = "incomplete"


class Subscription(SQLModel, table=True):
    """
    Recurring subscription for a tenant.
    
    Primarily for Stripe subscriptions, but can track any recurring billing.
    Links to the tenant's plan and tracks billing cycle.
    """
    __tablename__ = "subscriptions"
    
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, unique=True, index=True)
    )
    
    # Plan reference
    plan_id: str = Field(
        sa_column=Column(String(50), ForeignKey("plans.id"), nullable=False)
    )
    
    # Stripe-specific
    stripe_subscription_id: Optional[str] = Field(
        default=None,
        max_length=255,
        description="Stripe subscription ID (sub_xxx)"
    )
    stripe_customer_id: Optional[str] = Field(
        default=None,
        max_length=255,
        description="Stripe customer ID (cus_xxx)"
    )
    
    # Billing
    billing_period: BillingPeriod = Field(
        default=BillingPeriod.MONTHLY,
        sa_column=Column(String(20), nullable=False)
    )
    
    # Status
    status: SubscriptionStatus = Field(
        default=SubscriptionStatus.ACTIVE,
        sa_column=Column(String(20), nullable=False, index=True)
    )
    
    # Pricing (cached from plan, can be overridden)
    price_cents: int = Field(description="Current price per period")
    currency: str = Field(default="USD", max_length=3)
    
    # Dates
    current_period_start: date = Field(description="Current billing period start")
    current_period_end: date = Field(description="Current billing period end")
    trial_end: Optional[date] = Field(default=None, description="Trial period end date")
    cancelled_at: Optional[datetime] = Field(default=None)
    cancel_at_period_end: bool = Field(default=False, description="Cancel at end of period")
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    def __repr__(self) -> str:
        return f"<Subscription {self.tenant_id} - {self.plan_id} - {self.status}>"
