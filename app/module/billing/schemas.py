"""
HOSPIGLOBAL - Billing Module Schemas
=====================================
Pydantic DTOs for billing operations.

Covers:
    - Invoice CRUD
    - Payment processing
    - Manual payment confirmation
    - Subscription management
"""

from pydantic import BaseModel, Field, EmailStr, field_validator
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime, date
from uuid import UUID
from enum import Enum

from app.module.billing.models import (
    PaymentMethodType, InvoiceStatus, PaymentStatus,
    BillingPeriod, SubscriptionStatus, QuoteStatus
)


# =============================================================================
# LINE ITEMS
# =============================================================================

class LineItem(BaseModel):
    """Single invoice line item."""
    description: str = Field(max_length=500)
    quantity: int = Field(default=1, ge=1)
    unit_price_cents: int = Field(ge=0, description="Price per unit in cents")
    amount_cents: int = Field(ge=0, description="Total = quantity * unit_price")
    
    # Optional metadata
    item_type: Optional[str] = Field(None, description="plan, addon, usage, one_time, discount")
    reference_id: Optional[str] = Field(None, description="Plan ID, Addon ID, etc.")
    
    @field_validator("amount_cents", mode="before")
    @classmethod
    def calculate_amount(cls, v, info):
        """Auto-calculate if not provided."""
        if v is None or v == 0:
            qty = info.data.get("quantity", 1)
            unit = info.data.get("unit_price_cents", 0)
            return qty * unit
        return v


# =============================================================================
# PAYMENT METHOD SCHEMAS
# =============================================================================

class PaymentMethodCreate(BaseModel):
    """Create a payment method for a tenant."""
    type: PaymentMethodType
    display_name: str = Field(max_length=100)
    instructions: Optional[str] = Field(None, max_length=2000, description="For manual methods")
    provider_config: Dict[str, Any] = Field(default_factory=dict)
    is_default: bool = False


class PaymentMethodUpdate(BaseModel):
    """Update a payment method."""
    display_name: Optional[str] = Field(None, max_length=100)
    instructions: Optional[str] = Field(None, max_length=2000)
    provider_config: Optional[Dict[str, Any]] = None
    is_default: Optional[bool] = None
    is_active: Optional[bool] = None


class PaymentMethodRead(BaseModel):
    """Payment method response."""
    id: UUID
    tenant_id: UUID
    type: PaymentMethodType
    display_name: str
    instructions: Optional[str] = None
    is_default: bool
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


# =============================================================================
# INVOICE SCHEMAS
# =============================================================================

class InvoiceCreate(BaseModel):
    """Create a new invoice."""
    tenant_id: UUID
    
    # Billing period
    period_start: date
    period_end: date
    due_date: date
    
    # Items
    line_items: List[LineItem] = Field(min_length=1)
    
    # Optional
    tax_rate: Optional[float] = Field(None, ge=0, le=100, description="Tax percentage")
    discount_cents: int = Field(default=0, ge=0)
    discount_description: Optional[str] = Field(None, max_length=200)
    currency: str = Field(default="USD", max_length=3)
    notes: Optional[str] = Field(None, max_length=2000)
    
    # Auto-send after creation
    send_immediately: bool = Field(default=False)


class InvoiceUpdate(BaseModel):
    """Update an invoice (only while DRAFT)."""
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    due_date: Optional[date] = None
    line_items: Optional[List[LineItem]] = None
    tax_rate: Optional[float] = Field(None, ge=0, le=100)
    discount_cents: Optional[int] = Field(None, ge=0)
    discount_description: Optional[str] = Field(None, max_length=200)
    notes: Optional[str] = Field(None, max_length=2000)


class InvoiceRead(BaseModel):
    """Invoice response (summary)."""
    id: UUID
    tenant_id: UUID
    invoice_number: str
    
    period_start: date
    period_end: date
    issue_date: date
    due_date: date
    
    subtotal_cents: int
    tax_cents: int
    discount_cents: int
    total_cents: int
    currency: str
    
    status: InvoiceStatus
    paid_amount_cents: int
    amount_due_cents: int
    
    created_at: datetime
    sent_at: Optional[datetime] = None
    paid_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class InvoiceDetailRead(InvoiceRead):
    """Invoice with full details."""
    line_items: List[LineItem]
    tax_rate: Optional[float] = None
    discount_description: Optional[str] = None
    notes: Optional[str] = None
    payment_method_type: Optional[PaymentMethodType] = None
    pdf_url: Optional[str] = None
    
    # Related tenant info (enriched)
    tenant_name: Optional[str] = None
    tenant_email: Optional[str] = None


class InvoiceListResponse(BaseModel):
    """Paginated invoice list."""
    items: List[InvoiceRead]
    total: int
    page: int
    per_page: int
    filters_applied: Dict[str, Any] = Field(default_factory=dict)
    
    # Summary stats
    total_amount_cents: int = 0
    total_paid_cents: int = 0
    total_outstanding_cents: int = 0


class InvoiceSend(BaseModel):
    """Send invoice to client."""
    email_override: Optional[EmailStr] = Field(None, description="Override recipient email")
    message: Optional[str] = Field(None, max_length=1000, description="Custom message in email")


# =============================================================================
# QUOTE SCHEMAS
# =============================================================================

class QuoteCreate(BaseModel):
    """Create a new quote."""
    tenant_id: UUID
    
    valid_until: date
    issue_date: Optional[date] = None # Defaults to today
    
    line_items: List[LineItem] = Field(min_length=1)
    
    tax_rate: Optional[float] = Field(None, ge=0, le=100)
    discount_cents: int = Field(default=0, ge=0)
    discount_description: Optional[str] = Field(None, max_length=200)
    currency: str = Field(default="USD", max_length=3)
    notes: Optional[str] = Field(None, max_length=2000)


class QuoteUpdate(BaseModel):
    """Update a quote (only while DRAFT)."""
    valid_until: Optional[date] = None
    line_items: Optional[List[LineItem]] = None
    tax_rate: Optional[float] = Field(None, ge=0, le=100)
    discount_cents: Optional[int] = Field(None, ge=0)
    discount_description: Optional[str] = Field(None, max_length=200)
    notes: Optional[str] = Field(None, max_length=2000)


class QuoteRead(BaseModel):
    """Quote response."""
    id: UUID
    tenant_id: UUID
    quote_number: str
    
    issue_date: date
    valid_until: date
    
    subtotal_cents: int
    tax_cents: int
    discount_cents: int
    total_cents: int
    currency: str
    
    status: QuoteStatus
    line_items: List[LineItem]
    
    notes: Optional[str] = None
    converted_invoice_id: Optional[UUID] = None
    
    created_at: datetime
    sent_at: Optional[datetime] = None
    accepted_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class QuoteListResponse(BaseModel):
    """Paginated quote list."""
    items: List[QuoteRead]
    total: int
    page: int
    per_page: int


# =============================================================================
# PAYMENT SCHEMAS
# =============================================================================

class PaymentCreate(BaseModel):
    """Initiate a payment."""
    invoice_id: UUID
    amount_cents: int = Field(gt=0)
    method_type: PaymentMethodType
    
    # For manual payments
    reference_number: Optional[str] = Field(None, max_length=100)
    
    # Provider-specific
    return_url: Optional[str] = Field(None, description="Redirect URL after payment (for API providers)")


class ManualPaymentConfirm(BaseModel):
    """Confirm a manual payment (Admin action)."""
    amount_cents: int = Field(gt=0, description="Amount received")
    reference_number: Optional[str] = Field(None, max_length=100, description="Bank ref, check #, etc.")
    confirmation_notes: Optional[str] = Field(None, max_length=1000)
    proof_document_url: Optional[str] = Field(None, max_length=500, description="S3 URL to receipt scan")
    payment_date: Optional[date] = Field(None, description="Actual payment date (default: today)")


class PaymentRead(BaseModel):
    """Payment transaction response."""
    id: UUID
    invoice_id: UUID
    tenant_id: UUID
    
    amount_cents: int
    currency: str
    method_type: PaymentMethodType
    status: PaymentStatus
    
    reference_number: Optional[str] = None
    provider_payment_id: Optional[str] = None
    
    created_at: datetime
    completed_at: Optional[datetime] = None
    
    # For manual payments
    confirmed_by_id: Optional[UUID] = None
    confirmation_notes: Optional[str] = None
    
    class Config:
        from_attributes = True


class PaymentListResponse(BaseModel):
    """Paginated payment list."""
    items: List[PaymentRead]
    total: int
    page: int
    per_page: int


# =============================================================================
# SUBSCRIPTION SCHEMAS
# =============================================================================

class SubscriptionCreate(BaseModel):
    """Create a subscription."""
    tenant_id: UUID
    plan_id: str
    billing_period: BillingPeriod = BillingPeriod.MONTHLY
    
    # Optional price override
    price_cents: Optional[int] = Field(None, gt=0)
    currency: str = Field(default="USD", max_length=3)
    
    # Trial
    trial_days: int = Field(default=0, ge=0)
    
    # For Stripe
    payment_method_id: Optional[str] = Field(None, description="Stripe payment method ID")
    coupon_code: Optional[str] = Field(None, description="Discount coupon code")


class SubscriptionUpdate(BaseModel):
    """Update a subscription."""
    plan_id: Optional[str] = None
    billing_period: Optional[BillingPeriod] = None
    price_cents: Optional[int] = Field(None, gt=0)
    cancel_at_period_end: Optional[bool] = None


class SubscriptionRead(BaseModel):
    """Subscription response."""
    id: UUID
    tenant_id: UUID
    plan_id: str
    
    billing_period: BillingPeriod
    status: SubscriptionStatus
    
    price_cents: int
    currency: str
    
    current_period_start: date
    current_period_end: date
    trial_end: Optional[date] = None
    
    cancel_at_period_end: bool
    cancelled_at: Optional[datetime] = None
    
    # Stripe info
    stripe_subscription_id: Optional[str] = None
    stripe_customer_id: Optional[str] = None
    
    created_at: datetime
    
    class Config:
        from_attributes = True


# =============================================================================
# BILLING DASHBOARD SCHEMAS
# =============================================================================

class BillingStats(BaseModel):
    """Billing dashboard statistics."""
    # Revenue
    mrr_cents: int = Field(description="Monthly Recurring Revenue")
    arr_cents: int = Field(description="Annual Recurring Revenue")
    
    # Invoices
    invoices_pending: int
    invoices_overdue: int
    invoices_paid_this_month: int
    
    # Amounts
    total_outstanding_cents: int
    collected_this_month_cents: int
    expected_this_month_cents: int
    
    # Subscriptions
    active_subscriptions: int
    churned_this_month: int
    new_this_month: int


class CloudCostRead(BaseModel):
    """Schema for AWS Cost Explorer response."""
    start_date: date
    end_date: date
    total_period_usd: float
    currency: str
    daily_costs: List[Dict[str, Any]]


class RevenueByPeriod(BaseModel):
    """Revenue data point for charts."""
    period: str  # "2025-01", "2025-02"
    revenue_cents: int
    invoice_count: int


class RevenueReport(BaseModel):
    """Revenue report with trends."""
    data: List[RevenueByPeriod]
    total_cents: int
    average_cents: int
    growth_rate: Optional[float] = None  # Month-over-month


# =============================================================================
# STRIPE-SPECIFIC SCHEMAS
# =============================================================================

class StripeCheckoutSession(BaseModel):
    """Response for Stripe checkout session creation."""
    session_id: str
    checkout_url: str
    expires_at: datetime


class StripePaymentIntent(BaseModel):
    """Stripe payment intent response."""
    client_secret: str
    payment_intent_id: str
    amount_cents: int
    currency: str
    status: str


class StripeWebhookEvent(BaseModel):
    """Stripe webhook event data."""
    event_id: str
    event_type: str
    livemode: bool
    created: datetime
    data: Dict[str, Any]


# =============================================================================
# CLIENT PORTAL SCHEMAS
# =============================================================================

class ClientInvoiceView(BaseModel):
    """Invoice view for tenant portal."""
    id: UUID
    invoice_number: str
    issue_date: date
    due_date: date
    total_cents: int
    currency: str
    status: InvoiceStatus
    amount_due_cents: int
    pdf_url: Optional[str] = None
    payment_url: Optional[str] = None  # Link to pay online


class ClientBillingSummary(BaseModel):
    """Billing summary for tenant portal."""
    current_plan: str
    current_plan_price_cents: int
    billing_period: BillingPeriod
    next_billing_date: date
    
    outstanding_amount_cents: int
    invoices_pending: int
    
    payment_methods: List[PaymentMethodRead]
    recent_invoices: List[ClientInvoiceView]
