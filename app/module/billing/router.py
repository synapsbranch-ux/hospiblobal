"""
HOSPIGLOBAL - Billing Module Router
====================================
API endpoints for billing operations.

Two access levels:
    1. Admin endpoints (/admin/billing/*) - Super Admin only
    2. Client endpoints (/billing/*) - Tenant users

Priority: Manual payment confirmation implemented first.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from datetime import date
from uuid import UUID

from app.core.database import get_session
from app.module.auth.dependencies import require_super_admin, get_current_user
from app.module.auth.models import User
from app.module.billing import service
from app.module.billing.models import InvoiceStatus, PaymentStatus
from app.module.billing.schemas import (
    # Invoice
    InvoiceCreate, InvoiceUpdate, InvoiceRead, InvoiceDetailRead,
    InvoiceListResponse, InvoiceSend,
    # Payment
    ManualPaymentConfirm, PaymentRead, PaymentListResponse,
    # Payment Methods
    PaymentMethodCreate, PaymentMethodRead,
    # Stats
    BillingStats,
    # Client
    ClientBillingSummary, ClientInvoiceView,
    QuoteCreate, QuoteUpdate, QuoteRead, QuoteListResponse,
    CloudCostRead
)
from app.module.billing.models import InvoiceStatus, PaymentStatus, QuoteStatus
from app.module.billing.cloud_cost_service import cloud_cost_service
from app.core.response import StandardResponse, ResponseMeta
from app.core.exceptions import (
    ResourceNotFoundException, 
    ValidationException, 
    PermissionDeniedException,
    AppException
)


# =============================================================================
# ADMIN ROUTER (Super Admin Only)
# =============================================================================

admin_router = APIRouter(
    prefix="/admin/billing",
    tags=["Billing (Admin)"],
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Not authorized - Super Admin required"}
    }
)


# --- Dashboard ---

@admin_router.get(
    "/stats",
    response_model=StandardResponse[BillingStats],
    summary="Get Billing Statistics",
    description="Dashboard KPIs: MRR, outstanding, collections, etc."
)
async def get_billing_stats(
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get billing dashboard statistics."""
    stats = await service.get_billing_stats(db)
    return StandardResponse.success(stats)





@admin_router.get(
    "/cloud-costs",
    response_model=StandardResponse[CloudCostRead],
    summary="Get AWS Cloud Costs",
    description="Mocked infrastructure costs."
)
async def get_cloud_costs(
    days: int = Query(30, ge=1, le=90),
    admin: User = Depends(require_super_admin)
):
    """Get cloud cost breakdown."""
    from datetime import date, timedelta
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    
    data = await cloud_cost_service.get_aws_costs(start_date, end_date)
    return StandardResponse.success(data)


@admin_router.post(
    "/cron/check-overdue",
    summary="Trigger Overdue Check",
    description="Manual trigger for overdue invoice check."
)
async def check_overdue_invoices(
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Check and mark overdue invoices."""
    count = await service.check_overdue_invoices(db)
    return StandardResponse.success({"marked_overdue": count})


# --- Invoices ---

@admin_router.get(
    "/invoices",
    response_model=StandardResponse[InvoiceListResponse],
    summary="List All Invoices",
    description="Paginated list of all invoices with filters."
)
async def list_invoices(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    tenant_id: Optional[str] = Query(None, description="Filter by tenant"),
    status: Optional[str] = Query(None, description="Filter by status"),
    from_date: Optional[date] = Query(None, description="From issue date"),
    to_date: Optional[date] = Query(None, description="To issue date"),
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """List all invoices (admin view)."""
    status_enum = None
    if status:
        try:
            status_enum = InvoiceStatus(status)
        except ValueError:
            raise ValidationException(f"Invalid status: {status}")
    
    result = await service.list_invoices(
        db, page, per_page, tenant_id, status_enum, from_date, to_date
    )
    # Map pagination meta if available in result (assuming result has total/page/per_page)
    # result is likely a Pydantic model response
    return StandardResponse.success(result)


@admin_router.post(
    "/invoices",
    response_model=StandardResponse[InvoiceRead],
    status_code=status.HTTP_201_CREATED,
    summary="Create Invoice",
    description="Create a new invoice for a tenant."
)
async def create_invoice(
    payload: InvoiceCreate,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Create a new invoice."""
    try:
        invoice = await service.create_invoice(db, payload, admin)
        data = InvoiceRead(
            id=invoice.id,
            tenant_id=invoice.tenant_id,
            invoice_number=invoice.invoice_number,
            period_start=invoice.period_start,
            period_end=invoice.period_end,
            issue_date=invoice.issue_date,
            due_date=invoice.due_date,
            subtotal_cents=invoice.subtotal_cents,
            tax_cents=invoice.tax_cents,
            discount_cents=invoice.discount_cents,
            total_cents=invoice.total_cents,
            currency=invoice.currency,
            status=invoice.status,
            paid_amount_cents=invoice.paid_amount_cents,
            amount_due_cents=invoice.amount_due_cents,
            created_at=invoice.created_at,
            sent_at=invoice.sent_at,
            paid_at=invoice.paid_at
        )
        return StandardResponse.created(data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.get(
    "/invoices/{invoice_id}",
    response_model=StandardResponse[InvoiceDetailRead],
    summary="Get Invoice Details",
    description="Full invoice details with line items and tenant info."
)
async def get_invoice_details(
    invoice_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get invoice with full details."""
    invoice = await service.get_invoice_detail(db, invoice_id)
    if not invoice:
        raise ResourceNotFoundException(resource="Invoice", id=invoice_id)
    return StandardResponse.success(invoice)


@admin_router.patch(
    "/invoices/{invoice_id}",
    response_model=StandardResponse[InvoiceRead],
    summary="Update Invoice",
    description="Update invoice (only while DRAFT)."
)
async def update_invoice(
    invoice_id: str,
    payload: InvoiceUpdate,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Update a draft invoice."""
    try:
        invoice = await service.update_invoice(db, invoice_id, payload)
        if not invoice:
             raise ResourceNotFoundException(resource="Invoice", id=invoice_id)
        
        data = InvoiceRead(
            id=invoice.id,
            tenant_id=invoice.tenant_id,
            invoice_number=invoice.invoice_number,
            period_start=invoice.period_start,
            period_end=invoice.period_end,
            issue_date=invoice.issue_date,
            due_date=invoice.due_date,
            subtotal_cents=invoice.subtotal_cents,
            tax_cents=invoice.tax_cents,
            discount_cents=invoice.discount_cents,
            total_cents=invoice.total_cents,
            currency=invoice.currency,
            status=invoice.status,
            paid_amount_cents=invoice.paid_amount_cents,
            amount_due_cents=invoice.amount_due_cents,
            created_at=invoice.created_at,
            sent_at=invoice.sent_at,
            paid_at=invoice.paid_at
        )
        return StandardResponse.success(data)
    except ValueError as e:
        raise ValidationException(str(e))


@admin_router.delete(
    "/invoices/{invoice_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete/Cancel Invoice",
    description="Delete draft invoice or cancel sent invoice."
)
async def delete_invoice(
    invoice_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Delete or cancel an invoice."""
    try:
        success = await service.delete_invoice(db, invoice_id)
        if not success:
            raise ResourceNotFoundException(resource="Invoice", id=invoice_id)
    except ValueError as e:
        raise ValidationException(str(e))


@admin_router.post(
    "/invoices/{invoice_id}/send",
    response_model=StandardResponse[InvoiceRead],
    summary="Send Invoice",
    description="Send invoice to client via email."
)
async def send_invoice(
    invoice_id: str,
    payload: Optional[InvoiceSend] = None,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Send invoice to client."""
    try:
        invoice = await service.send_invoice(
            db, 
            invoice_id, 
            email_override=payload.email_override if payload else None,
            custom_message=payload.message if payload else None
        )
        data = InvoiceRead(
            id=invoice.id,
            tenant_id=invoice.tenant_id,
            invoice_number=invoice.invoice_number,
            period_start=invoice.period_start,
            period_end=invoice.period_end,
            issue_date=invoice.issue_date,
            due_date=invoice.due_date,
            subtotal_cents=invoice.subtotal_cents,
            tax_cents=invoice.tax_cents,
            discount_cents=invoice.discount_cents,
            total_cents=invoice.total_cents,
            currency=invoice.currency,
            status=invoice.status,
            paid_amount_cents=invoice.paid_amount_cents,
            amount_due_cents=invoice.amount_due_cents,
            created_at=invoice.created_at,
            sent_at=invoice.sent_at,
            paid_at=invoice.paid_at
        )
        return StandardResponse.success(data)
    except ValueError as e:
        raise ValidationException(str(e))


# --- QUOTES (Estimates) ---

@admin_router.get(
    "/quotes",
    response_model=StandardResponse[QuoteListResponse],
    summary="List Quotes",
    description="Paginated list of quotes."
)
async def list_quotes(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    tenant_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """List quotes."""
    status_enum = None
    if status:
        try:
            status_enum = QuoteStatus(status)
        except ValueError:
            raise ValidationException(f"Invalid status: {status}")
            
    result = await service.list_quotes(db, page, per_page, tenant_id, status_enum)
    return StandardResponse.success(result)


@admin_router.post(
    "/quotes",
    response_model=StandardResponse[QuoteRead],
    status_code=status.HTTP_201_CREATED,
    summary="Create Quote",
    description="Create a new quote (estimate)."
)
async def create_quote(
    payload: QuoteCreate,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Create a quote."""
    try:
        quote = await service.create_quote(db, payload, admin)
        data = QuoteRead.model_validate(quote)
        return StandardResponse.created(data)
    except ValueError as e:
        raise ValidationException(str(e))


@admin_router.get(
    "/quotes/{quote_id}",
    response_model=StandardResponse[QuoteRead],
    summary="Get Quote",
    description="Get quote details."
)
async def get_quote(
    quote_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Get quote details."""
    quote = await service.get_quote(db, quote_id)
    if not quote:
        raise ResourceNotFoundException(resource="Quote", id=quote_id)
    return StandardResponse.success(quote)


@admin_router.patch(
    "/quotes/{quote_id}",
    response_model=StandardResponse[QuoteRead],
    summary="Update Quote",
    description="Update quote (only while DRAFT)."
)
async def update_quote(
    quote_id: str,
    payload: QuoteUpdate,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Update a draft quote."""
    try:
        quote = await service.update_quote(db, quote_id, payload)
        if not quote:
            existing = await service.get_quote(db, quote_id)
            if not existing:
                raise ResourceNotFoundException(resource="Quote", id=quote_id)
            raise ValidationException("Cannot update quote (must be DRAFT)")
            
        data = QuoteRead.model_validate(quote)
        return StandardResponse.success(data)
    except ValueError as e:
        raise ValidationException(str(e))


@admin_router.delete(
    "/quotes/{quote_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete/Cancel Quote",
    description="Delete draft quote or decline sent quote."
)
async def delete_quote(
    quote_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Delete or cancel a quote."""
    try:
        success = await service.delete_quote(db, quote_id)
        if not success:
            raise ResourceNotFoundException(resource="Quote", id=quote_id)
    except ValueError as e:
        raise ValidationException(str(e))


@admin_router.post(
    "/quotes/{quote_id}/convert",
    response_model=StandardResponse[InvoiceRead],
    status_code=status.HTTP_201_CREATED,
    summary="Convert Quote to Invoice",
    description="Convert accepted quote to invoice."
)
async def convert_quote(
    quote_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Convert quote to invoice."""
    try:
        invoice = await service.convert_quote_to_invoice(db, quote_id, admin)
        
        data = InvoiceRead(
            id=invoice.id,
            tenant_id=invoice.tenant_id,
            invoice_number=invoice.invoice_number,
            period_start=invoice.period_start,
            period_end=invoice.period_end,
            issue_date=invoice.issue_date,
            due_date=invoice.due_date,
            subtotal_cents=invoice.subtotal_cents,
            tax_cents=invoice.tax_cents,
            discount_cents=invoice.discount_cents,
            total_cents=invoice.total_cents,
            currency=invoice.currency,
            status=invoice.status,
            paid_amount_cents=invoice.paid_amount_cents,
            amount_due_cents=invoice.amount_due_cents,
            created_at=invoice.created_at,
            sent_at=invoice.sent_at,
            paid_at=invoice.paid_at
        )
        return StandardResponse.created(data)
    except ValueError as e:
        raise ValidationException(str(e))


# --- MANUAL PAYMENT CONFIRMATION (PRIORITY FEATURE) ---

@admin_router.post(
    "/invoices/{invoice_id}/confirm-payment",
    response_model=StandardResponse[PaymentRead],
    summary="Confirm Manual Payment",
    description="""
    ⭐ PRIORITY FEATURE: Record a manual payment (cash or bank transfer).
    
    Use this when payment was received outside of automated systems:
    - Cash payment at office
    - Bank transfer (wire, ACH)
    - Check
    
    The invoice will be marked as PAID once the full amount is confirmed.
    """
)
async def confirm_manual_payment(
    invoice_id: str,
    payload: ManualPaymentConfirm,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """
    Confirm a manual payment for an invoice.
    
    This is the primary way to record offline payments.
    """
    try:
        invoice, payment = await service.confirm_manual_payment(
            db, invoice_id, payload, admin
        )
        
    except ValueError as e:
        raise ValidationException(str(e))
    
    data = PaymentRead(
        id=payment.id,
        invoice_id=payment.invoice_id,
        tenant_id=payment.tenant_id,
        amount_cents=payment.amount_cents,
        currency=payment.currency,
        method_type=payment.method_type,
        status=payment.status,
        reference_number=payment.reference_number,
        provider_payment_id=payment.provider_payment_id,
        created_at=payment.created_at,
        completed_at=payment.completed_at,
        confirmed_by_id=payment.confirmed_by_id,
        confirmation_notes=payment.confirmation_notes
    )
    return StandardResponse.success(data)


# --- Payments ---

@admin_router.get(
    "/payments",
    response_model=StandardResponse[PaymentListResponse],
    summary="List All Payments",
    description="Paginated list of all payment transactions."
)
async def list_payments(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    tenant_id: Optional[str] = Query(None),
    invoice_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """List all payments."""
    status_enum = None
    if status:
        try:
            status_enum = PaymentStatus(status)
        except ValueError:
            raise ValidationException(f"Invalid status: {status}")
    
    result = await service.list_payments(
        db, page, per_page, tenant_id, invoice_id, status_enum
    )
    return StandardResponse.success(result)


# --- Payment Methods ---

@admin_router.post(
    "/tenants/{tenant_id}/payment-methods",
    response_model=StandardResponse[PaymentMethodRead],
    status_code=status.HTTP_201_CREATED,
    summary="Add Payment Method",
    description="Configure a payment method for a tenant."
)
async def create_payment_method(
    tenant_id: str,
    payload: PaymentMethodCreate,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Add a payment method for a tenant."""
    method = await service.create_payment_method(db, tenant_id, payload)
    data = PaymentMethodRead(
        id=method.id,
        tenant_id=method.tenant_id,
        type=method.type,
        display_name=method.display_name,
        instructions=method.instructions,
        is_default=method.is_default,
        is_active=method.is_active,
        created_at=method.created_at
    )
    return StandardResponse.created(data)


@admin_router.get(
    "/tenants/{tenant_id}/payment-methods",
    response_model=StandardResponse[List[PaymentMethodRead]],
    summary="List Payment Methods",
    description="Get payment methods configured for a tenant."
)
async def list_payment_methods(
    tenant_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """List payment methods for a tenant."""
    methods = await service.list_payment_methods(db, tenant_id)
    return StandardResponse.success(methods)


# --- PDF Generation ---

@admin_router.post(
    "/invoices/{invoice_id}/generate-pdf",
    summary="Generate Invoice PDF",
    description="Generate PDF invoice and upload to S3."
)
async def generate_invoice_pdf_endpoint(
    invoice_id: str,
    upload_to_s3: bool = Query(True, description="Upload to S3"),
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Generate PDF for an invoice."""
    from app.module.billing.pdf_generator import generate_invoice_pdf
    from app.module.admin.models import Tenant
    from app.module.auth.models import User as UserModel
    from sqlalchemy import select, and_
    
    invoice = await service.get_invoice(db, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    tenant = await db.get(Tenant, invoice.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    # Get admin email
    tenant_admin = await db.scalar(
        select(UserModel).where(
            and_(UserModel.tenant_id == tenant.id, UserModel.role == "admin")
        ).limit(1)
    )
    
    try:
        result = await generate_invoice_pdf(
            invoice=invoice,
            tenant=tenant,
            tenant_email=tenant_admin.email if tenant_admin else None,
            upload=upload_to_s3
        )
        
        if upload_to_s3:
            # Update invoice with PDF URL
            invoice.pdf_url = result
            await db.commit()
            
            return {"pdf_url": result, "uploaded": True}
        else:
            return {"pdf_base64": result, "uploaded": False}
            
            
    except Exception as e:
        raise AppException(f"PDF generation failed: {str(e)}")


# =============================================================================
# STRIPE ENDPOINTS
# =============================================================================

@admin_router.post(
    "/invoices/{invoice_id}/stripe-checkout",
    summary="Create Stripe Checkout Session",
    description="Generate a Stripe Checkout URL for invoice payment."
)
async def create_stripe_checkout(
    invoice_id: str,
    success_url: Optional[str] = Query(None),
    cancel_url: Optional[str] = Query(None),
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Create Stripe Checkout Session for an invoice."""
    from app.module.billing.providers.stripe_provider import stripe_provider
    
    invoice = await service.get_invoice(db, invoice_id)
    if not invoice:
        raise ResourceNotFoundException(resource="Invoice", id=invoice_id)
    
    if invoice.status in [InvoiceStatus.PAID, InvoiceStatus.CANCELLED]:
        raise ValidationException(f"Cannot pay invoice with status {invoice.status}")
    
    try:
        result = await stripe_provider.create_checkout_session(
            db, invoice, success_url, cancel_url
        )
        return StandardResponse.success(result)
    except ValueError as e:
        raise ValidationException(str(e))


@admin_router.post(
    "/invoices/{invoice_id}/stripe-payment-intent",
    summary="Create Stripe Payment Intent",
    description="Create a Payment Intent for embedded payment form."
)
async def create_stripe_payment_intent(
    invoice_id: str,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Create Stripe Payment Intent for an invoice."""
    from app.module.billing.providers.stripe_provider import stripe_provider
    
    invoice = await service.get_invoice(db, invoice_id)
    if not invoice:
        raise ResourceNotFoundException(resource="Invoice", id=invoice_id)
    
    try:
        result = await stripe_provider.create_payment_intent(db, invoice)
        return StandardResponse.success(result)
    except ValueError as e:
        raise ValidationException(str(e))


@admin_router.post(
    "/subscriptions",
    summary="Create Subscription",
    description="Create a recurring subscription for a tenant."
)
async def create_subscription(
    tenant_id: str,
    plan_id: str,
    billing_period: str = "monthly",
    trial_days: int = 0,
    payment_method_id: Optional[str] = None,
    coupon_code: Optional[str] = None,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Create a Stripe subscription for a tenant."""
    from app.module.billing.providers.stripe_provider import stripe_provider
    from app.module.billing.models import BillingPeriod
    from app.module.admin.models import Tenant, Plan
    
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    plan = await db.get(Plan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    try:
        period = BillingPeriod(billing_period)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid billing period: {billing_period}")
    
    try:
        subscription = await stripe_provider.create_subscription(
            db, tenant, plan, period, trial_days, payment_method_id, coupon_code
        )
        
        data = {
            "id": str(subscription.id),
            "tenant_id": str(subscription.tenant_id),
            "plan_id": subscription.plan_id,
            "status": subscription.status.value,
            "stripe_subscription_id": subscription.stripe_subscription_id,
            "current_period_start": subscription.current_period_start.isoformat(),
            "current_period_end": subscription.current_period_end.isoformat()
        }
        return StandardResponse.success(data)
    except ValueError as e:
        raise ValidationException(str(e))


@admin_router.post(
    "/subscriptions/{subscription_id}/cancel",
    summary="Cancel Subscription",
    description="Cancel a subscription (optionally at period end)."
)
async def cancel_subscription(
    subscription_id: str,
    at_period_end: bool = True,
    admin: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_session)
):
    """Cancel a Stripe subscription."""
    from app.module.billing.providers.stripe_provider import stripe_provider
    from app.module.billing.models import Subscription
    
    subscription = await db.get(Subscription, subscription_id)
    if not subscription:
        raise HTTPException(status_code=404, detail="Subscription not found")
    
    try:
        result = await stripe_provider.cancel_subscription(db, subscription, at_period_end)
        data = {
            "id": str(result.id),
            "status": result.status.value,
            "cancel_at_period_end": result.cancel_at_period_end,
            "cancelled_at": result.cancelled_at.isoformat() if result.cancelled_at else None
        }
        return StandardResponse.success(data)
    except ValueError as e:
        raise ValidationException(str(e))


# =============================================================================
# WEBHOOK ROUTER (No auth - verified by signature)
# =============================================================================

webhook_router = APIRouter(
    prefix="/webhooks",
    tags=["Webhooks"],
    include_in_schema=False  # Hide from OpenAPI docs
)


@webhook_router.post("/stripe")
async def stripe_webhook(
    request: Request,
    db: AsyncSession = Depends(get_session)
):
    """
    Handle Stripe webhooks.
    
    Verifies signature and processes events:
    - checkout.session.completed
    - invoice.paid
    - invoice.payment_failed
    - customer.subscription.updated
    - customer.subscription.deleted
    """
    from app.module.billing.providers.stripe_provider import stripe_provider
    import stripe
    
    # Get raw body and signature
    payload = await request.body()
    signature = request.headers.get("stripe-signature")
    
    if not signature:
        raise HTTPException(status_code=400, detail="Missing Stripe signature")
    
    try:
        event = stripe_provider.verify_webhook_signature(payload, signature)
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid signature")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # Process the event
    result = await stripe_provider.handle_webhook(db, event)
    
    return {"received": True, **result}


# =============================================================================
# CLIENT ROUTER (Tenant Users)
# =============================================================================

client_router = APIRouter(
    prefix="/billing",
    tags=["Billing (Client)"],
    responses={
        401: {"description": "Not authenticated"}
    }
)


@client_router.get(
    "/summary",
    response_model=StandardResponse[ClientBillingSummary],
    summary="Get Billing Summary",
    description="Current plan, outstanding invoices, and payment methods."
)
async def get_billing_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get billing summary for current tenant."""
    # TODO: Implement client billing summary
    # This requires tenant context from the middleware
    raise AppException("Coming soon")


@client_router.get(
    "/invoices",
    response_model=StandardResponse[List[ClientInvoiceView]],
    summary="My Invoices",
    description="List invoices for current tenant."
)
async def get_my_invoices(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get invoices for current user's tenant."""
    result = await service.list_invoices(
        db, page, per_page, tenant_id=str(current_user.tenant_id)
    )
    
    data = [
        ClientInvoiceView(
            id=inv.id,
            invoice_number=inv.invoice_number,
            issue_date=inv.issue_date,
            due_date=inv.due_date,
            total_cents=inv.total_cents,
            currency=inv.currency,
            status=inv.status,
            amount_due_cents=inv.amount_due_cents,
            pdf_url=None  # TODO: Add PDF URL
        )
        for inv in result.items
    ]
    return StandardResponse.success(data)


@client_router.get(
    "/invoices/{invoice_id}",
    response_model=StandardResponse[InvoiceDetailRead],
    summary="Invoice Details",
    description="Get invoice details (tenant-scoped)."
)
async def get_my_invoice(
    invoice_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get invoice details (verified for tenant ownership)."""
    invoice = await service.get_invoice_detail(db, invoice_id)
    
    if not invoice:
        raise ResourceNotFoundException(resource="Invoice", id=invoice_id)
    
    # Verify tenant ownership
    if invoice.tenant_id != current_user.tenant_id:
        raise PermissionDeniedException("Access denied")
    
    return StandardResponse.success(invoice)


@client_router.get(
    "/invoices/{invoice_id}/pay",
    summary="Get Payment Link",
    description="Get a Stripe Checkout URL to pay an invoice."
)
async def get_payment_link(
    invoice_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get Stripe Checkout URL for invoice payment."""
    from app.module.billing.providers.stripe_provider import stripe_provider
    
    invoice = await service.get_invoice(db, invoice_id)
    
    if not invoice:
        raise ResourceNotFoundException(resource="Invoice", id=invoice_id)
    
    if invoice.tenant_id != current_user.tenant_id:
        raise PermissionDeniedException("Access denied")
    
    if invoice.status in [InvoiceStatus.PAID, InvoiceStatus.CANCELLED]:
        raise ValidationException(f"Invoice is {invoice.status.value}")
    
    try:
        result = await stripe_provider.create_checkout_session(db, invoice)
        data = {
            "checkout_url": result["checkout_url"],
            "expires_at": result["expires_at"].isoformat()
        }
        return StandardResponse.success(data)
    except ValueError as e:
        raise ValidationException(str(e))


@client_router.get(
    "/invoices/{invoice_id}/pdf",
    summary="Download Invoice PDF",
    description="Get PDF download URL for an invoice."
)
async def download_invoice_pdf(
    invoice_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get PDF download URL."""
    invoice = await service.get_invoice(db, invoice_id)
    
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    if invoice.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if not invoice.pdf_url:
        raise HTTPException(status_code=404, detail="PDF not generated yet")
    
    # TODO: Generate presigned URL for S3
    return {"pdf_url": invoice.pdf_url}


@client_router.get(
    "/payment-methods",
    response_model=StandardResponse[List[PaymentMethodRead]],
    summary="My Payment Methods",
    description="List available payment methods for current tenant."
)
async def get_my_payment_methods(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get payment methods for current tenant."""
    methods = await service.list_payment_methods(db, str(current_user.tenant_id))
    return StandardResponse.success(methods)


# =============================================================================
# COMBINED ROUTER (for main.py registration)
# =============================================================================

# Create a combined router that includes all routes
router = APIRouter()
router.include_router(admin_router)
router.include_router(client_router)
router.include_router(webhook_router)

