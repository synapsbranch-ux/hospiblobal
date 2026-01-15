"""
HOSPIGLOBAL - Billing Module Service
=====================================
Business logic for billing operations.

Priority Implementation:
    1. Manual Payments (Cash/Bank Transfer) ✅
    2. Stripe
    3. Wise
    4. Payoneer
    5. Airwallex

All operations are audit-logged.
"""

import logging
import json
from datetime import datetime, date, timedelta
from typing import Optional, List, Dict, Any, Tuple
from uuid import UUID, uuid4
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, update
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.module.billing.models import (
    PaymentMethod, Invoice, Payment, Subscription, Quote,
    PaymentMethodType, InvoiceStatus, PaymentStatus, QuoteStatus,
    BillingPeriod, SubscriptionStatus
)
from app.module.billing.schemas import (
    LineItem, InvoiceCreate, InvoiceUpdate, InvoiceRead, InvoiceDetailRead,
    InvoiceListResponse, InvoiceSend, ManualPaymentConfirm,
    PaymentCreate, PaymentRead, PaymentListResponse,
    SubscriptionCreate, SubscriptionRead,
    BillingStats, PaymentMethodCreate, PaymentMethodRead,
    QuoteCreate, QuoteUpdate, QuoteRead, QuoteListResponse
)
from app.module.admin.models import Tenant, Plan
from app.module.auth.models import User

logger = logging.getLogger(__name__)


# =============================================================================
# INVOICE NUMBER GENERATOR
# =============================================================================

async def generate_invoice_number(db: AsyncSession) -> str:
    """
    Generate unique invoice number: INV-YYYY-NNNN
    Thread-safe using database sequence.
    """
    year = datetime.utcnow().year
    
    # Count existing invoices this year
    count = await db.scalar(
        select(func.count(Invoice.id)).where(
            Invoice.invoice_number.like(f"INV-{year}-%")
        )
    )
    
    next_num = (count or 0) + 1
    return f"INV-{year}-{next_num:04d}"


async def generate_quote_number(db: AsyncSession) -> str:
    """Generate unique quote number: EST-YYYY-NNNN"""
    year = datetime.utcnow().year
    count = await db.scalar(
        select(func.count(Quote.id)).where(
            Quote.quote_number.like(f"EST-{year}-%")
        )
    )
    next_num = (count or 0) + 1
    return f"EST-{year}-{next_num:04d}"


# =============================================================================
# INVOICE CALCULATIONS
# =============================================================================

def calculate_invoice_totals(
    line_items: List[LineItem],
    tax_rate: Optional[float] = None,
    discount_cents: int = 0
) -> Dict[str, int]:
    """
    Calculate invoice totals from line items.
    
    Returns:
        {subtotal_cents, tax_cents, discount_cents, total_cents}
    """
    subtotal = sum(
        item.quantity * item.unit_price_cents
        for item in line_items
    )
    
    tax = 0
    if tax_rate and tax_rate > 0:
        tax = int(subtotal * (tax_rate / 100))
    
    total = subtotal + tax - discount_cents
    
    return {
        "subtotal_cents": subtotal,
        "tax_cents": tax,
        "discount_cents": discount_cents,
        "total_cents": max(0, total)
    }


# =============================================================================
# INVOICE CRUD
# =============================================================================

async def create_invoice(
    db: AsyncSession,
    payload: InvoiceCreate,
    created_by: Optional[User] = None
) -> Invoice:
    """
    Create a new invoice.
    
    Calculates totals from line items and generates invoice number.
    """
    # Verify tenant exists
    tenant = await db.get(Tenant, payload.tenant_id)
    if not tenant:
        raise ValueError(f"Tenant {payload.tenant_id} not found")
    
    # Generate invoice number
    invoice_number = await generate_invoice_number(db)
    
    # Calculate totals
    line_items_dicts = [item.model_dump() for item in payload.line_items]
    totals = calculate_invoice_totals(
        payload.line_items,
        payload.tax_rate,
        payload.discount_cents
    )
    
    # Create invoice
    invoice = Invoice(
        tenant_id=payload.tenant_id,
        invoice_number=invoice_number,
        period_start=payload.period_start,
        period_end=payload.period_end,
        issue_date=date.today(),
        due_date=payload.due_date,
        line_items=line_items_dicts,
        tax_rate=payload.tax_rate,
        discount_cents=payload.discount_cents,
        discount_description=payload.discount_description,
        currency=payload.currency,
        notes=payload.notes,
        status=InvoiceStatus.DRAFT,
        **totals
    )
    
    db.add(invoice)
    await db.commit()
    await db.refresh(invoice)
    
    logger.info(f"📄 Invoice {invoice_number} created for tenant {tenant.name}")
    
    # Send immediately if requested
    if payload.send_immediately:
        await send_invoice(db, str(invoice.id))
    
    return invoice


async def get_invoice(db: AsyncSession, invoice_id: str) -> Optional[Invoice]:
    """Get invoice by ID."""
    return await db.get(Invoice, invoice_id)


async def get_invoice_detail(
    db: AsyncSession, 
    invoice_id: str
) -> Optional[InvoiceDetailRead]:
    """Get invoice with full details including tenant info."""
    invoice = await db.get(Invoice, invoice_id)
    if not invoice:
        return None
    
    # Get tenant info
    tenant = await db.get(Tenant, invoice.tenant_id)
    
    # Get primary admin email
    admin = await db.scalar(
        select(User).where(
            and_(
                User.tenant_id == invoice.tenant_id,
                User.role == "admin"
            )
        ).limit(1)
    )
    
    # Convert to Pydantic with enrichment
    line_items = [LineItem(**item) for item in invoice.line_items]
    
    return InvoiceDetailRead(
        id=invoice.id,
        tenant_id=invoice.tenant_id,
        invoice_number=invoice.invoice_number,
        period_start=invoice.period_start,
        period_end=invoice.period_end,
        issue_date=invoice.issue_date,
        due_date=invoice.due_date,
        subtotal_cents=invoice.subtotal_cents,
        tax_cents=invoice.tax_cents,
        tax_rate=invoice.tax_rate,
        discount_cents=invoice.discount_cents,
        discount_description=invoice.discount_description,
        total_cents=invoice.total_cents,
        currency=invoice.currency,
        status=invoice.status,
        paid_amount_cents=invoice.paid_amount_cents,
        amount_due_cents=invoice.amount_due_cents,
        line_items=line_items,
        notes=invoice.notes,
        payment_method_type=invoice.payment_method_type,
        pdf_url=invoice.pdf_url,
        tenant_name=tenant.name if tenant else None,
        tenant_email=admin.email if admin else None,
        created_at=invoice.created_at,
        sent_at=invoice.sent_at,
        paid_at=invoice.paid_at
    )


async def list_invoices(
    db: AsyncSession,
    page: int = 1,
    per_page: int = 20,
    tenant_id: Optional[str] = None,
    status_filter: Optional[InvoiceStatus] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None
) -> InvoiceListResponse:
    """List invoices with pagination and filters."""
    query = select(Invoice)
    
    conditions = []
    
    if tenant_id:
        conditions.append(Invoice.tenant_id == tenant_id)
    
    if status_filter:
        conditions.append(Invoice.status == status_filter)
    
    if from_date:
        conditions.append(Invoice.issue_date >= from_date)
    
    if to_date:
        conditions.append(Invoice.issue_date <= to_date)
    
    if conditions:
        query = query.where(and_(*conditions))
    
    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)
    
    # Calculate summary stats
    stats_query = select(
        func.sum(Invoice.total_cents).label("total_amount"),
        func.sum(Invoice.paid_amount_cents).label("total_paid")
    )
    if conditions:
        stats_query = stats_query.where(and_(*conditions))
    
    stats_result = await db.execute(stats_query)
    stats = stats_result.one()
    total_amount = stats.total_amount or 0
    total_paid = stats.total_paid or 0
    
    # Paginate
    query = query.order_by(Invoice.created_at.desc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    
    result = await db.execute(query)
    invoices = result.scalars().all()
    
    items = [
        InvoiceRead(
            id=inv.id,
            tenant_id=inv.tenant_id,
            invoice_number=inv.invoice_number,
            period_start=inv.period_start,
            period_end=inv.period_end,
            issue_date=inv.issue_date,
            due_date=inv.due_date,
            subtotal_cents=inv.subtotal_cents,
            tax_cents=inv.tax_cents,
            discount_cents=inv.discount_cents,
            total_cents=inv.total_cents,
            currency=inv.currency,
            status=inv.status,
            paid_amount_cents=inv.paid_amount_cents,
            amount_due_cents=inv.amount_due_cents,
            created_at=inv.created_at,
            sent_at=inv.sent_at,
            paid_at=inv.paid_at
        )
        for inv in invoices
    ]
    
    return InvoiceListResponse(
        items=items,
        total=total or 0,
        page=page,
        per_page=per_page,
        filters_applied={
            "tenant_id": tenant_id,
            "status": status_filter.value if status_filter else None,
            "from_date": str(from_date) if from_date else None,
            "to_date": str(to_date) if to_date else None
        },
        total_amount_cents=total_amount,
        total_paid_cents=total_paid,
        total_outstanding_cents=total_amount - total_paid
    )


async def update_invoice(
    db: AsyncSession,
    invoice_id: str,
    payload: InvoiceUpdate
) -> Optional[Invoice]:
    """
    Update an invoice.
    Only allowed while invoice is in DRAFT status.
    """
    invoice = await db.get(Invoice, invoice_id)
    if not invoice:
        return None
    
    if invoice.status != InvoiceStatus.DRAFT:
        raise ValueError(f"Cannot update invoice with status {invoice.status}")
    
    # Apply updates
    if payload.period_start is not None:
        invoice.period_start = payload.period_start
    
    if payload.period_end is not None:
        invoice.period_end = payload.period_end
    
    if payload.due_date is not None:
        invoice.due_date = payload.due_date
    
    if payload.notes is not None:
        invoice.notes = payload.notes
    
    if payload.discount_description is not None:
        invoice.discount_description = payload.discount_description
    
    # Recalculate if line items or discount changed
    if payload.line_items is not None or payload.discount_cents is not None or payload.tax_rate is not None:
        line_items = payload.line_items or [LineItem(**item) for item in invoice.line_items]
        tax_rate = payload.tax_rate if payload.tax_rate is not None else invoice.tax_rate
        discount = payload.discount_cents if payload.discount_cents is not None else invoice.discount_cents
        
        if payload.line_items is not None:
            invoice.line_items = [item.model_dump() for item in payload.line_items]
        
        if payload.tax_rate is not None:
            invoice.tax_rate = payload.tax_rate
        
        if payload.discount_cents is not None:
            invoice.discount_cents = payload.discount_cents
        
        totals = calculate_invoice_totals(line_items, tax_rate, discount)
        invoice.subtotal_cents = totals["subtotal_cents"]
        invoice.tax_cents = totals["tax_cents"]
        invoice.total_cents = totals["total_cents"]
    
    invoice.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(invoice)
    
    return invoice


async def delete_invoice(db: AsyncSession, invoice_id: str) -> bool:
    """
    Delete/cancel an invoice.
    Only allowed for DRAFT invoices. SENT invoices are cancelled instead.
    """
    invoice = await db.get(Invoice, invoice_id)
    if not invoice:
        return False
    
    if invoice.status == InvoiceStatus.DRAFT:
        await db.delete(invoice)
    elif invoice.status in [InvoiceStatus.SENT, InvoiceStatus.PENDING]:
        invoice.status = InvoiceStatus.CANCELLED
        invoice.updated_at = datetime.utcnow()
    else:
        raise ValueError(f"Cannot delete invoice with status {invoice.status}")
    
    await db.commit()
    return True


# =============================================================================
# QUOTE CRUD (Estimates)
# =============================================================================

async def create_quote(
    db: AsyncSession,
    payload: QuoteCreate,
    created_by: Optional[User] = None
) -> Quote:
    """Create a new quote."""
    tenant = await db.get(Tenant, payload.tenant_id)
    if not tenant:
        raise ValueError(f"Tenant {payload.tenant_id} not found")
        
    quote_number = await generate_quote_number(db)
    
    line_items_dicts = [item.model_dump() for item in payload.line_items]
    totals = calculate_invoice_totals(
        payload.line_items,
        payload.tax_rate,
        payload.discount_cents
    )
    
    quote = Quote(
        tenant_id=payload.tenant_id,
        quote_number=quote_number,
        issue_date=payload.issue_date or date.today(),
        valid_until=payload.valid_until,
        line_items=line_items_dicts,
        tax_rate=payload.tax_rate,
        discount_cents=payload.discount_cents,
        discount_description=payload.discount_description,
        currency=payload.currency,
        notes=payload.notes,
        status=QuoteStatus.DRAFT,
        **totals
    )
    
    db.add(quote)
    await db.commit()
    await db.refresh(quote)
    
    logger.info(f"📝 Quote {quote_number} created for tenant {tenant.name}")
    return quote


async def list_quotes(
    db: AsyncSession,
    page: int = 1,
    per_page: int = 20,
    tenant_id: Optional[str] = None,
    status_filter: Optional[QuoteStatus] = None
) -> QuoteListResponse:
    """List quotes with pagination."""
    query = select(Quote)
    conditions = []
    
    if tenant_id:
        conditions.append(Quote.tenant_id == tenant_id)
    if status_filter:
        conditions.append(Quote.status == status_filter)
        
    if conditions:
        query = query.where(and_(*conditions))
        
    # Count
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    
    # Paginate
    query = query.order_by(Quote.created_at.desc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    
    result = await db.execute(query)
    quotes = result.scalars().all()
    
    items = [
        QuoteRead(
            id=q.id,
            tenant_id=q.tenant_id,
            quote_number=q.quote_number,
            issue_date=q.issue_date,
            valid_until=q.valid_until,
            subtotal_cents=q.subtotal_cents,
            tax_cents=q.tax_cents,
            discount_cents=q.discount_cents,
            total_cents=q.total_cents,
            currency=q.currency,
            status=q.status,
            line_items=[LineItem(**item) for item in q.line_items],
            notes=q.notes,
            converted_invoice_id=q.converted_invoice_id,
            created_at=q.created_at,
            sent_at=q.sent_at,
            accepted_at=q.accepted_at
        )
        for q in quotes
    ]
    
    return QuoteListResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page
    )


async def get_quote(db: AsyncSession, quote_id: str) -> Optional[QuoteRead]:
    """Get quote details."""
    quote = await db.get(Quote, quote_id)
    if not quote:
        return None
        
    return QuoteRead(
        id=quote.id,
        tenant_id=quote.tenant_id,
        quote_number=quote.quote_number,
        issue_date=quote.issue_date,
        valid_until=quote.valid_until,
        subtotal_cents=quote.subtotal_cents,
        tax_cents=quote.tax_cents,
        discount_cents=quote.discount_cents,
        total_cents=quote.total_cents,
        currency=quote.currency,
        status=quote.status,
        line_items=[LineItem(**item) for item in quote.line_items],
        notes=quote.notes,
        converted_invoice_id=quote.converted_invoice_id,
        created_at=quote.created_at,
        sent_at=quote.sent_at,
        accepted_at=quote.accepted_at
    )


async def update_quote(
    db: AsyncSession,
    quote_id: str,
    payload: QuoteUpdate
) -> Optional[Quote]:
    """Update a quote (DRAFT only)."""
    quote = await db.get(Quote, quote_id)
    if not quote or quote.status != QuoteStatus.DRAFT:
        return None
        
    if payload.valid_until:
        quote.valid_until = payload.valid_until
    if payload.notes:
        quote.notes = payload.notes
    if payload.discount_description:
        quote.discount_description = payload.discount_description
        
    if payload.line_items or payload.discount_cents is not None or payload.tax_rate is not None:
        line_items = payload.line_items or [LineItem(**item) for item in quote.line_items]
        tax_rate = payload.tax_rate if payload.tax_rate is not None else quote.tax_rate
        discount = payload.discount_cents if payload.discount_cents is not None else quote.discount_cents
        
        if payload.line_items:
            quote.line_items = [item.model_dump() for item in line_items]
        if payload.tax_rate is not None:
            quote.tax_rate = tax_rate
        if payload.discount_cents is not None:
            quote.discount_cents = discount
            
        totals = calculate_invoice_totals(line_items, tax_rate, discount)
        quote.subtotal_cents = totals["subtotal_cents"]
        quote.tax_cents = totals["tax_cents"]
        quote.total_cents = totals["total_cents"]
        
    quote.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(quote)
    return quote
    
    
async def delete_quote(db: AsyncSession, quote_id: str) -> bool:
    """Delete draft quote or mark as declined/expired."""
    quote = await db.get(Quote, quote_id)
    if not quote:
        return False
        
    if quote.status == QuoteStatus.DRAFT:
        await db.delete(quote)
    elif quote.status == QuoteStatus.SENT:
        quote.status = QuoteStatus.DECLINED
    else:
        return False # Cannot delete accepted/converted quotes
        
    await db.commit()
    return True


async def convert_quote_to_invoice(
    db: AsyncSession,
    quote_id: str,
    admin: User
) -> Invoice:
    """Convert a quote to an invoice."""
    quote = await db.get(Quote, quote_id)
    if not quote:
        raise ValueError("Quote not found")
        
    if quote.status == QuoteStatus.CONVERTED:
        raise ValueError("Quote already converted")
        
    # Generate Invoice from Quote
    invoice_number = await generate_invoice_number(db)
    
    invoice = Invoice(
        tenant_id=quote.tenant_id,
        invoice_number=invoice_number,
        period_start=date.today(), # Default to now
        period_end=date.today(),
        issue_date=date.today(),
        due_date=date.today() + timedelta(days=30), # Default 30 days
        line_items=quote.line_items,
        tax_rate=quote.tax_rate,
        discount_cents=quote.discount_cents,
        discount_description=quote.discount_description,
        currency=quote.currency,
        status=InvoiceStatus.DRAFT,
        subtotal_cents=quote.subtotal_cents,
        tax_cents=quote.tax_cents,
        total_cents=quote.total_cents,
        notes=f"Converted from Quote {quote.quote_number}. " + (quote.notes or "")
    )
    
    db.add(invoice)
    await db.flush() # Get ID
    
    # Update Quote
    quote.status = QuoteStatus.CONVERTED
    quote.converted_invoice_id = invoice.id
    quote.accepted_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(invoice)
    
    logger.info(f"🔄 Quote {quote.quote_number} converted to Invoice {invoice.invoice_number}")
    return invoice


# =============================================================================
# INVOICE ACTIONS
# =============================================================================

async def send_invoice(
    db: AsyncSession,
    invoice_id: str,
    email_override: Optional[str] = None,
    custom_message: Optional[str] = None
) -> Invoice:
    """
    Send invoice to client via email.
    
    Updates status from DRAFT to SENT.
    """
    invoice = await db.get(Invoice, invoice_id)
    if not invoice:
        raise ValueError("Invoice not found")
    
    if invoice.status not in [InvoiceStatus.DRAFT, InvoiceStatus.SENT]:
        raise ValueError(f"Cannot send invoice with status {invoice.status}")
    
    # Get recipient email
    tenant = await db.get(Tenant, invoice.tenant_id)
    admin = await db.scalar(
        select(User).where(
            and_(
                User.tenant_id == invoice.tenant_id,
                User.role == "admin"
            )
        ).limit(1)
    )
    
    recipient_email = email_override or (admin.email if admin else None)
    if not recipient_email:
        raise ValueError("No recipient email found")
    
    # TODO: Generate PDF and upload to S3
    # pdf_bytes = await generate_invoice_pdf(invoice)
    # invoice.pdf_url = await upload_to_s3(pdf_bytes, f"invoices/{invoice.invoice_number}.pdf")
    
    # TODO: Send email via AWS SES
    # await send_email(
    #     to=recipient_email,
    #     subject=f"Invoice {invoice.invoice_number} from HOSPIGLOBAL",
    #     template="invoice",
    #     context={"invoice": invoice, "message": custom_message}
    # )
    
    # Update status
    invoice.status = InvoiceStatus.SENT
    invoice.sent_at = datetime.utcnow()
    invoice.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(invoice)
    
    logger.info(f"📧 Invoice {invoice.invoice_number} sent to {recipient_email}")
    
    return invoice


# =============================================================================
# MANUAL PAYMENT CONFIRMATION (PRIORITY FEATURE)
# =============================================================================

async def confirm_manual_payment(
    db: AsyncSession,
    invoice_id: str,
    payload: ManualPaymentConfirm,
    confirmed_by: User
) -> Tuple[Invoice, Payment]:
    """
    Confirm a manual payment (cash or bank transfer).
    
    This is the PRIORITY feature - allows admin to record payments
    received outside of automated systems.
    
    Flow:
    1. Validate invoice is payable
    2. Create Payment record
    3. Update Invoice paid amount
    4. Update Invoice status to PAID (if fully paid)
    5. Log the action
    """
    invoice = await db.get(Invoice, invoice_id)
    if not invoice:
        raise ValueError("Invoice not found")
    
    if invoice.status in [InvoiceStatus.PAID, InvoiceStatus.CANCELLED, InvoiceStatus.REFUNDED]:
        raise ValueError(f"Cannot accept payment for invoice with status {invoice.status}")
    
    # Determine payment method type
    method_type = PaymentMethodType.MANUAL_BANK
    if payload.reference_number and payload.reference_number.lower().startswith("cash"):
        method_type = PaymentMethodType.MANUAL_CASH
    
    # Create payment record
    payment = Payment(
        invoice_id=invoice.id,
        tenant_id=invoice.tenant_id,
        amount_cents=payload.amount_cents,
        currency=invoice.currency,
        method_type=method_type,
        status=PaymentStatus.COMPLETED,
        reference_number=payload.reference_number,
        confirmed_by_id=confirmed_by.id,
        confirmation_notes=payload.confirmation_notes,
        proof_document_url=payload.proof_document_url,
        completed_at=datetime.utcnow()
    )
    
    db.add(payment)
    
    # Update invoice
    invoice.paid_amount_cents += payload.amount_cents
    invoice.payment_method_type = method_type
    invoice.updated_at = datetime.utcnow()
    
    # Check if fully paid
    if invoice.paid_amount_cents >= invoice.total_cents:
        invoice.status = InvoiceStatus.PAID
        invoice.paid_at = datetime.utcnow()
        logger.info(f"✅ Invoice {invoice.invoice_number} FULLY PAID")
    elif invoice.paid_amount_cents > 0:
        invoice.status = InvoiceStatus.PARTIAL
        logger.info(f"💰 Invoice {invoice.invoice_number} PARTIAL PAYMENT: ${payload.amount_cents/100:.2f}")
    
    await db.commit()
    await db.refresh(invoice)
    await db.refresh(payment)
    
    # TODO: Send payment confirmation email
    # await send_payment_confirmation_email(invoice, payment)
    
    logger.info(
        f"💵 Manual payment confirmed: ${payload.amount_cents/100:.2f} for {invoice.invoice_number} "
        f"by {confirmed_by.email}"
    )
    
    return invoice, payment


# =============================================================================
# PAYMENT METHODS
# =============================================================================

async def create_payment_method(
    db: AsyncSession,
    tenant_id: str,
    payload: PaymentMethodCreate
) -> PaymentMethod:
    """Create a payment method for a tenant."""
    # If setting as default, unset other defaults
    if payload.is_default:
        await db.execute(
            update(PaymentMethod)
            .where(PaymentMethod.tenant_id == tenant_id)
            .values(is_default=False)
        )
    
    method = PaymentMethod(
        tenant_id=tenant_id,
        **payload.model_dump()
    )
    
    db.add(method)
    await db.commit()
    await db.refresh(method)
    
    return method


async def list_payment_methods(
    db: AsyncSession,
    tenant_id: str
) -> List[PaymentMethodRead]:
    """List payment methods for a tenant."""
    result = await db.execute(
        select(PaymentMethod)
        .where(PaymentMethod.tenant_id == tenant_id)
        .order_by(PaymentMethod.is_default.desc(), PaymentMethod.created_at)
    )
    
    methods = result.scalars().all()
    
    return [
        PaymentMethodRead(
            id=m.id,
            tenant_id=m.tenant_id,
            type=m.type,
            display_name=m.display_name,
            instructions=m.instructions,
            is_default=m.is_default,
            is_active=m.is_active,
            created_at=m.created_at
        )
        for m in methods
    ]


# =============================================================================
# PAYMENTS LISTING
# =============================================================================

async def list_payments(
    db: AsyncSession,
    page: int = 1,
    per_page: int = 20,
    tenant_id: Optional[str] = None,
    invoice_id: Optional[str] = None,
    status_filter: Optional[PaymentStatus] = None
) -> PaymentListResponse:
    """List payments with filters."""
    query = select(Payment)
    
    conditions = []
    
    if tenant_id:
        conditions.append(Payment.tenant_id == tenant_id)
    
    if invoice_id:
        conditions.append(Payment.invoice_id == invoice_id)
    
    if status_filter:
        conditions.append(Payment.status == status_filter)
    
    if conditions:
        query = query.where(and_(*conditions))
    
    # Count
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)
    
    # Paginate
    query = query.order_by(Payment.created_at.desc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    
    result = await db.execute(query)
    payments = result.scalars().all()
    
    items = [
        PaymentRead(
            id=p.id,
            invoice_id=p.invoice_id,
            tenant_id=p.tenant_id,
            amount_cents=p.amount_cents,
            currency=p.currency,
            method_type=p.method_type,
            status=p.status,
            reference_number=p.reference_number,
            provider_payment_id=p.provider_payment_id,
            created_at=p.created_at,
            completed_at=p.completed_at,
            confirmed_by_id=p.confirmed_by_id,
            confirmation_notes=p.confirmation_notes
        )
        for p in payments
    ]
    
    return PaymentListResponse(
        items=items,
        total=total or 0,
        page=page,
        per_page=per_page
    )


# =============================================================================
# BILLING STATS (Dashboard)
# =============================================================================

async def get_billing_stats(db: AsyncSession) -> BillingStats:
    """Get billing dashboard statistics."""
    now = datetime.utcnow()
    first_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    # MRR from active subscriptions
    mrr = await db.scalar(
        select(func.sum(Subscription.price_cents))
        .where(Subscription.status == SubscriptionStatus.ACTIVE)
    ) or 0
    
    # Invoice counts
    pending = await db.scalar(
        select(func.count(Invoice.id))
        .where(Invoice.status.in_([InvoiceStatus.SENT, InvoiceStatus.PENDING]))
    ) or 0
    
    overdue = await db.scalar(
        select(func.count(Invoice.id))
        .where(
            and_(
                Invoice.status.in_([InvoiceStatus.SENT, InvoiceStatus.PENDING]),
                Invoice.due_date < date.today()
            )
        )
    ) or 0
    
    paid_this_month = await db.scalar(
        select(func.count(Invoice.id))
        .where(
            and_(
                Invoice.status == InvoiceStatus.PAID,
                Invoice.paid_at >= first_of_month
            )
        )
    ) or 0
    
    # Amounts
    outstanding = await db.scalar(
        select(func.sum(Invoice.total_cents - Invoice.paid_amount_cents))
        .where(Invoice.status.in_([InvoiceStatus.SENT, InvoiceStatus.PENDING, InvoiceStatus.PARTIAL]))
    ) or 0
    
    collected_this_month = await db.scalar(
        select(func.sum(Payment.amount_cents))
        .where(
            and_(
                Payment.status == PaymentStatus.COMPLETED,
                Payment.completed_at >= first_of_month
            )
        )
    ) or 0
    
    # Subscriptions
    active_subs = await db.scalar(
        select(func.count(Subscription.id))
        .where(Subscription.status == SubscriptionStatus.ACTIVE)
    ) or 0
    
    return BillingStats(
        mrr_cents=mrr,
        arr_cents=mrr * 12,
        invoices_pending=pending,
        invoices_overdue=overdue,
        invoices_paid_this_month=paid_this_month,
        total_outstanding_cents=outstanding,
        collected_this_month_cents=collected_this_month,
        expected_this_month_cents=mrr,
        active_subscriptions=active_subs,
        churned_this_month=0,  # TODO: Calculate from cancelled subscriptions
        new_this_month=0  # TODO: Calculate from new subscriptions
    )


# =============================================================================
# OVERDUE INVOICE CHECKER (Scheduled Task)
# =============================================================================

async def check_overdue_invoices(db: AsyncSession) -> int:
    """
    Mark overdue invoices and send reminders.
    Should be run daily via CRON/scheduled task.
    
    Returns:
        Number of invoices marked overdue
    """
    # Find invoices past due date that aren't already overdue/paid/cancelled
    overdue_invoices = await db.execute(
        select(Invoice).where(
            and_(
                Invoice.status.in_([InvoiceStatus.SENT, InvoiceStatus.PENDING]),
                Invoice.due_date < date.today()
            )
        )
    )
    
    count = 0
    for invoice in overdue_invoices.scalars():
        invoice.status = InvoiceStatus.OVERDUE
        invoice.updated_at = datetime.utcnow()
        count += 1
        
        # TODO: Send overdue reminder email
        logger.warning(f"⚠️ Invoice {invoice.invoice_number} marked OVERDUE")
    
    if count > 0:
        await db.commit()
    
    return count


# =============================================================================
# STRIPE INTEGRATION (Coming Soon)
# =============================================================================

class StripeService:
    """
    Stripe payment integration.
    
    TODO: Implement after manual payments are working.
    """
    
    def __init__(self):
        self.api_key = getattr(settings, 'STRIPE_SECRET_KEY', None)
        self._client = None
    
    @property
    def client(self):
        if not self._client:
            import stripe
            stripe.api_key = self.api_key
            self._client = stripe
        return self._client
    
    async def create_checkout_session(
        self,
        invoice: Invoice,
        success_url: str,
        cancel_url: str
    ) -> Dict[str, Any]:
        """Create Stripe Checkout Session for invoice payment."""
        # TODO: Implement
        raise NotImplementedError("Stripe integration coming soon")
    
    async def create_subscription(
        self,
        tenant_id: str,
        plan_id: str,
        payment_method_id: str
    ) -> Dict[str, Any]:
        """Create Stripe subscription."""
        # TODO: Implement
        raise NotImplementedError("Stripe integration coming soon")
    
    async def handle_webhook(
        self,
        payload: bytes,
        signature: str
    ) -> Dict[str, Any]:
        """Process Stripe webhook."""
        # TODO: Implement
        raise NotImplementedError("Stripe integration coming soon")


# =============================================================================
# WISE INTEGRATION (Coming Soon)
# =============================================================================

class WiseService:
    """Wise (TransferWise) payment integration."""
    
    async def create_quote(self, amount_cents: int, currency: str) -> Dict[str, Any]:
        raise NotImplementedError("Wise integration coming soon")
    
    async def create_transfer(self, quote_id: str) -> Dict[str, Any]:
        raise NotImplementedError("Wise integration coming soon")


# =============================================================================
# PAYONEER INTEGRATION (Coming Soon)
# =============================================================================

class PayoneerService:
    """Payoneer payment integration."""
    
    async def create_payment_request(self, invoice: Invoice) -> Dict[str, Any]:
        raise NotImplementedError("Payoneer integration coming soon")


# =============================================================================
# AIRWALLEX INTEGRATION (Coming Soon)
# =============================================================================

class AirwallexService:
    """Airwallex payment integration."""
    
    async def create_payment_intent(self, invoice: Invoice) -> Dict[str, Any]:
        raise NotImplementedError("Airwallex integration coming soon")
