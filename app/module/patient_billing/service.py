"""
HOSPIGLOBAL - Patient Billing Service
======================================
Business logic for patient billing.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from typing import Optional, List
from datetime import date, datetime, timedelta
from uuid import UUID

from app.module.patient_billing.models import (
    Service, Invoice, InvoiceItem, Payment, InsurancePolicy,
    InvoiceStatus, ItemType, PaymentMethod
)
from app.module.patient_billing.schemas import (
    ServiceCreate, ServiceUpdate,
    InvoiceCreate, InvoiceUpdate, InvoiceItemCreate,
    PaymentCreate, InsurancePolicyCreate, InsurancePolicyUpdate,
    BillingSummary
)


# =============================================================================
# SEQUENCE HELPERS
# =============================================================================

async def generate_invoice_id(db: AsyncSession, tenant_id: UUID) -> str:
    """Generate a human-readable invoice ID (INV-2025-0001)."""
    year = datetime.utcnow().year
    
    # Count invoices for this tenant this year
    count = (await db.execute(
        select(func.count(Invoice.id)).where(
            Invoice.tenant_id == tenant_id,
            func.extract('year', Invoice.created_at) == year
        )
    )).scalar() or 0
    
    return f"INV-{year}-{str(count + 1).zfill(5)}"


# =============================================================================
# SERVICE CRUD
# =============================================================================

async def create_service(
    db: AsyncSession,
    tenant_id: UUID,
    data: ServiceCreate
) -> Service:
    """Create a medical service in the catalog."""
    service = Service(
        tenant_id=tenant_id,
        **data.model_dump()
    )
    db.add(service)
    await db.commit()
    await db.refresh(service)
    return service


async def get_service(
    db: AsyncSession,
    tenant_id: UUID,
    service_id: UUID
) -> Optional[Service]:
    """Get a service by ID."""
    result = await db.execute(
        select(Service).where(
            Service.id == service_id,
            Service.tenant_id == tenant_id
        )
    )
    return result.scalar_one_or_none()


async def list_services(
    db: AsyncSession,
    tenant_id: UUID,
    search: Optional[str] = None,
    category: Optional[str] = None,
    active_only: bool = True,
    skip: int = 0,
    limit: int = 50
) -> tuple[List[Service], int]:
    """List services with filtering."""
    query = select(Service).where(Service.tenant_id == tenant_id)
    count_query = select(func.count(Service.id)).where(Service.tenant_id == tenant_id)
    
    if active_only:
        query = query.where(Service.is_active == True)
        count_query = count_query.where(Service.is_active == True)
    
    if search:
        filter_cond = or_(
            Service.name.ilike(f"%{search}%"),
            Service.code.ilike(f"%{search}%")
        )
        query = query.where(filter_cond)
        count_query = count_query.where(filter_cond)
    
    if category:
        query = query.where(Service.category == category)
        count_query = count_query.where(Service.category == category)
    
    total = (await db.execute(count_query)).scalar() or 0
    query = query.order_by(Service.name).offset(skip).limit(limit)
    result = await db.execute(query)
    
    return list(result.scalars().all()), total


async def update_service(
    db: AsyncSession,
    service: Service,
    data: ServiceUpdate
) -> Service:
    """Update a service."""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(service, field, value)
    
    service.updated_at = datetime.utcnow()
    db.add(service)
    await db.commit()
    await db.refresh(service)
    return service


# =============================================================================
# INVOICE CRUD
# =============================================================================

async def create_invoice(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    data: InvoiceCreate
) -> Invoice:
    """Create an invoice with line items."""
    human_id = await generate_invoice_id(db, tenant_id)
    
    # Calculate totals
    subtotal = 0
    tax_amount = 0
    items_to_create = []
    
    for i, item_data in enumerate(data.items):
        item_subtotal = item_data.unit_price_cents * item_data.quantity
        item_discount = item_data.discount_cents
        item_taxable = item_subtotal - item_discount
        item_tax = int(item_taxable * item_data.tax_rate)
        item_total = item_taxable + item_tax
        
        subtotal += item_subtotal - item_discount
        tax_amount += item_tax
        
        items_to_create.append(InvoiceItem(
            item_type=item_data.item_type,
            item_id=item_data.item_id,
            code=item_data.code,
            description=item_data.description,
            quantity=item_data.quantity,
            unit_price_cents=item_data.unit_price_cents,
            discount_cents=item_data.discount_cents,
            tax_rate=item_data.tax_rate,
            tax_amount_cents=item_tax,
            total_cents=item_total,
            sort_order=i
        ))
    
    total = subtotal + tax_amount - data.discount_cents
    
    # Check for insurance
    insurance_share = 0
    policy = await get_active_insurance(db, tenant_id, data.patient_id)
    if policy:
        insurance_share = int(total * (policy.coverage_percent / 100))
    
    patient_share = total - insurance_share
    
    invoice = Invoice(
        tenant_id=tenant_id,
        human_id=human_id,
        patient_id=data.patient_id,
        encounter_id=data.encounter_id,
        subtotal_cents=subtotal,
        tax_amount_cents=tax_amount,
        discount_cents=data.discount_cents,
        total_amount_cents=total,
        insurance_share_cents=insurance_share,
        patient_share_cents=patient_share,
        amount_paid_cents=0,
        balance_due_cents=total,
        status=InvoiceStatus.DRAFT,
        issue_date=date.today(),
        due_date=data.due_date or (date.today() + timedelta(days=30)),
        notes=data.notes,
        created_by_id=user_id
    )
    db.add(invoice)
    await db.flush()
    
    # Link items to invoice
    for item in items_to_create:
        item.invoice_id = invoice.id
        db.add(item)
    
    await db.commit()
    await db.refresh(invoice)
    return invoice


async def get_invoice(
    db: AsyncSession,
    tenant_id: UUID,
    invoice_id: UUID
) -> Optional[Invoice]:
    """Get an invoice with items."""
    result = await db.execute(
        select(Invoice).where(
            Invoice.id == invoice_id,
            Invoice.tenant_id == tenant_id
        )
    )
    return result.scalar_one_or_none()


async def get_invoice_items(
    db: AsyncSession,
    invoice_id: UUID
) -> List[InvoiceItem]:
    """Get invoice line items."""
    result = await db.execute(
        select(InvoiceItem)
        .where(InvoiceItem.invoice_id == invoice_id)
        .order_by(InvoiceItem.sort_order)
    )
    return list(result.scalars().all())


async def list_invoices(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: Optional[UUID] = None,
    status: Optional[InvoiceStatus] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    skip: int = 0,
    limit: int = 50
) -> tuple[List[Invoice], int]:
    """List invoices with filtering."""
    query = select(Invoice).where(Invoice.tenant_id == tenant_id)
    count_query = select(func.count(Invoice.id)).where(Invoice.tenant_id == tenant_id)
    
    if patient_id:
        query = query.where(Invoice.patient_id == patient_id)
        count_query = count_query.where(Invoice.patient_id == patient_id)
    
    if status:
        query = query.where(Invoice.status == status)
        count_query = count_query.where(Invoice.status == status)
    
    if from_date:
        query = query.where(Invoice.issue_date >= from_date)
        count_query = count_query.where(Invoice.issue_date >= from_date)
    
    if to_date:
        query = query.where(Invoice.issue_date <= to_date)
        count_query = count_query.where(Invoice.issue_date <= to_date)
    
    total = (await db.execute(count_query)).scalar() or 0
    query = query.order_by(Invoice.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    
    return list(result.scalars().all()), total


async def update_invoice(
    db: AsyncSession,
    invoice: Invoice,
    data: InvoiceUpdate
) -> Invoice:
    """Update invoice details."""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(invoice, field, value)
    
    invoice.updated_at = datetime.utcnow()
    db.add(invoice)
    await db.commit()
    await db.refresh(invoice)
    return invoice


async def finalize_invoice(
    db: AsyncSession,
    invoice: Invoice
) -> Invoice:
    """Finalize a draft invoice (make it pending)."""
    if invoice.status != InvoiceStatus.DRAFT:
        raise ValueError("Only draft invoices can be finalized")
    
    invoice.status = InvoiceStatus.PENDING
    invoice.updated_at = datetime.utcnow()
    db.add(invoice)
    await db.commit()
    await db.refresh(invoice)
    return invoice


async def void_invoice(
    db: AsyncSession,
    invoice: Invoice
) -> Invoice:
    """Void an invoice."""
    if invoice.status == InvoiceStatus.PAID:
        raise ValueError("Cannot void a paid invoice")
    
    invoice.status = InvoiceStatus.CANCELLED
    invoice.updated_at = datetime.utcnow()
    db.add(invoice)
    await db.commit()
    await db.refresh(invoice)
    return invoice


# =============================================================================
# PAYMENT CRUD
# =============================================================================

async def record_payment(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    data: PaymentCreate
) -> Payment:
    """Record a payment against an invoice."""
    invoice = await get_invoice(db, tenant_id, data.invoice_id)
    if not invoice:
        raise ValueError("Invoice not found")
    
    if invoice.status in [InvoiceStatus.PAID, InvoiceStatus.CANCELLED]:
        raise ValueError(f"Cannot pay {invoice.status.value} invoice")
    
    if data.amount_cents > invoice.balance_due_cents:
        raise ValueError("Payment amount exceeds balance due")
    
    payment = Payment(
        tenant_id=tenant_id,
        invoice_id=data.invoice_id,
        amount_cents=data.amount_cents,
        payment_method=data.payment_method,
        reference_number=data.reference_number,
        insurance_policy_id=data.insurance_policy_id,
        insurance_claim_number=data.insurance_claim_number,
        notes=data.notes,
        received_by_id=user_id,
        paid_at=datetime.utcnow()
    )
    db.add(payment)
    
    # Update invoice
    invoice.amount_paid_cents += data.amount_cents
    invoice.balance_due_cents -= data.amount_cents
    
    if invoice.balance_due_cents <= 0:
        invoice.status = InvoiceStatus.PAID
        invoice.paid_at = datetime.utcnow()
    elif invoice.status == InvoiceStatus.PENDING:
        invoice.status = InvoiceStatus.PARTIAL
    
    invoice.updated_at = datetime.utcnow()
    db.add(invoice)
    
    await db.commit()
    await db.refresh(payment)
    return payment


async def list_payments(
    db: AsyncSession,
    tenant_id: UUID,
    invoice_id: Optional[UUID] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None
) -> List[Payment]:
    """List payments with filtering."""
    query = select(Payment).where(Payment.tenant_id == tenant_id)
    
    if invoice_id:
        query = query.where(Payment.invoice_id == invoice_id)
    
    if from_date:
        query = query.where(func.date(Payment.paid_at) >= from_date)
    
    if to_date:
        query = query.where(func.date(Payment.paid_at) <= to_date)
    
    query = query.order_by(Payment.paid_at.desc())
    result = await db.execute(query)
    return list(result.scalars().all())


# =============================================================================
# INSURANCE POLICY
# =============================================================================

async def create_insurance_policy(
    db: AsyncSession,
    tenant_id: UUID,
    data: InsurancePolicyCreate
) -> InsurancePolicy:
    """Create an insurance policy for a patient."""
    # If this is primary, unset other primary policies
    if data.is_primary:
        await db.execute(
            InsurancePolicy.__table__.update()
            .where(
                InsurancePolicy.tenant_id == tenant_id,
                InsurancePolicy.patient_id == data.patient_id,
                InsurancePolicy.is_primary == True
            )
            .values(is_primary=False)
        )
    
    policy = InsurancePolicy(
        tenant_id=tenant_id,
        **data.model_dump()
    )
    db.add(policy)
    await db.commit()
    await db.refresh(policy)
    return policy


async def get_insurance_policy(
    db: AsyncSession,
    tenant_id: UUID,
    policy_id: UUID
) -> Optional[InsurancePolicy]:
    """Get an insurance policy by ID."""
    result = await db.execute(
        select(InsurancePolicy).where(
            InsurancePolicy.id == policy_id,
            InsurancePolicy.tenant_id == tenant_id
        )
    )
    return result.scalar_one_or_none()


async def get_active_insurance(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID
) -> Optional[InsurancePolicy]:
    """Get the active primary insurance for a patient."""
    today = date.today()
    result = await db.execute(
        select(InsurancePolicy).where(
            InsurancePolicy.tenant_id == tenant_id,
            InsurancePolicy.patient_id == patient_id,
            InsurancePolicy.is_active == True,
            InsurancePolicy.is_primary == True,
            InsurancePolicy.valid_from <= today,
            InsurancePolicy.valid_until >= today
        )
    )
    return result.scalar_one_or_none()


async def list_patient_insurance(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID
) -> List[InsurancePolicy]:
    """List all insurance policies for a patient."""
    result = await db.execute(
        select(InsurancePolicy).where(
            InsurancePolicy.tenant_id == tenant_id,
            InsurancePolicy.patient_id == patient_id
        ).order_by(InsurancePolicy.is_primary.desc(), InsurancePolicy.created_at.desc())
    )
    return list(result.scalars().all())


async def update_insurance_policy(
    db: AsyncSession,
    policy: InsurancePolicy,
    data: InsurancePolicyUpdate
) -> InsurancePolicy:
    """Update an insurance policy."""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(policy, field, value)
    
    if data.verified:
        policy.verified_at = datetime.utcnow()
    
    policy.updated_at = datetime.utcnow()
    db.add(policy)
    await db.commit()
    await db.refresh(policy)
    return policy


# =============================================================================
# DASHBOARD / REPORTS
# =============================================================================

async def get_billing_summary(
    db: AsyncSession,
    tenant_id: UUID,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None
) -> BillingSummary:
    """Get billing summary for dashboard."""
    # Default to current month
    if not from_date:
        from_date = date.today().replace(day=1)
    if not to_date:
        to_date = date.today()
    
    # Total invoiced
    total_invoiced = (await db.execute(
        select(func.sum(Invoice.total_amount_cents)).where(
            Invoice.tenant_id == tenant_id,
            Invoice.issue_date >= from_date,
            Invoice.issue_date <= to_date,
            Invoice.status != InvoiceStatus.CANCELLED
        )
    )).scalar() or 0
    
    # Total collected
    total_collected = (await db.execute(
        select(func.sum(Payment.amount_cents)).where(
            Payment.tenant_id == tenant_id,
            func.date(Payment.paid_at) >= from_date,
            func.date(Payment.paid_at) <= to_date
        )
    )).scalar() or 0
    
    # Outstanding balance
    outstanding = (await db.execute(
        select(func.sum(Invoice.balance_due_cents)).where(
            Invoice.tenant_id == tenant_id,
            Invoice.status.in_([InvoiceStatus.PENDING, InvoiceStatus.PARTIAL, InvoiceStatus.OVERDUE])
        )
    )).scalar() or 0
    
    # Invoice counts
    invoices_count = (await db.execute(
        select(func.count(Invoice.id)).where(
            Invoice.tenant_id == tenant_id,
            Invoice.issue_date >= from_date,
            Invoice.issue_date <= to_date,
            Invoice.status != InvoiceStatus.CANCELLED
        )
    )).scalar() or 0
    
    pending_count = (await db.execute(
        select(func.count(Invoice.id)).where(
            Invoice.tenant_id == tenant_id,
            Invoice.status.in_([InvoiceStatus.PENDING, InvoiceStatus.PARTIAL])
        )
    )).scalar() or 0
    
    overdue_count = (await db.execute(
        select(func.count(Invoice.id)).where(
            Invoice.tenant_id == tenant_id,
            Invoice.status == InvoiceStatus.OVERDUE
        )
    )).scalar() or 0
    
    # Insurance pending
    insurance_pending = (await db.execute(
        select(func.sum(Invoice.insurance_share_cents)).where(
            Invoice.tenant_id == tenant_id,
            Invoice.insurance_share_cents > 0,
            Invoice.status.in_([InvoiceStatus.PENDING, InvoiceStatus.PARTIAL])
        )
    )).scalar() or 0
    
    return BillingSummary(
        total_invoiced_cents=int(total_invoiced),
        total_collected_cents=int(total_collected),
        outstanding_balance_cents=int(outstanding),
        invoices_count=invoices_count,
        pending_count=pending_count,
        overdue_count=overdue_count,
        insurance_pending_cents=int(insurance_pending)
    )
