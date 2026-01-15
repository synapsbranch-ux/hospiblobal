"""
HOSPIGLOBAL - Patient Billing Router
=====================================
API endpoints for patient billing management.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from uuid import UUID
from datetime import date

from app.core.database import get_session
from app.module.auth.models import User, UserRole
from app.module.auth.dependencies import get_current_user, RoleChecker, require_role
from app.module.patient_billing.models import InvoiceStatus, PaymentMethod
from app.module.patient_billing.schemas import (
    ServiceCreate, ServiceUpdate, ServiceRead, ServiceListResponse,
    InvoiceCreate, InvoiceUpdate, InvoiceRead, InvoiceSummary, InvoiceListResponse,
    PaymentCreate, PaymentRead, PaymentListResponse,
    InsurancePolicyCreate, InsurancePolicyUpdate, InsurancePolicyRead,
    BillingSummary
)
from app.module.patient_billing import service


router = APIRouter(
    prefix="/billing",
    tags=["Patient Billing"],
    responses={404: {"description": "Not found"}}
)


# Role checkers
require_billing = RoleChecker([UserRole.BILLING_AGENT])
require_billing_or_reception = RoleChecker([UserRole.BILLING_AGENT, UserRole.RECEPTIONIST])


# =============================================================================
# SERVICES CATALOG
# =============================================================================

@router.get("/services", response_model=ServiceListResponse)
async def list_services(
    search: Optional[str] = None,
    category: Optional[str] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    user: User = Depends(require_billing_or_reception),
    db: AsyncSession = Depends(get_session)
):
    """List medical services in the catalog."""
    skip = (page - 1) * per_page
    services, total = await service.list_services(
        db, user.tenant_id,
        search=search, category=category,
        skip=skip, limit=per_page
    )
    
    return ServiceListResponse(
        items=[ServiceRead.model_validate(s) for s in services],
        total=total,
        page=page,
        per_page=per_page
    )


@router.post("/services", response_model=ServiceRead, status_code=status.HTTP_201_CREATED)
async def create_service(
    data: ServiceCreate,
    user: User = Depends(require_role(UserRole.TENANT_ADMIN)),
    db: AsyncSession = Depends(get_session)
):
    """Create a new medical service."""
    svc = await service.create_service(db, user.tenant_id, data)
    return ServiceRead.model_validate(svc)


@router.get("/services/{service_id}", response_model=ServiceRead)
async def get_service(
    service_id: UUID,
    user: User = Depends(require_billing_or_reception),
    db: AsyncSession = Depends(get_session)
):
    """Get service details."""
    svc = await service.get_service(db, user.tenant_id, service_id)
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    return ServiceRead.model_validate(svc)


@router.patch("/services/{service_id}", response_model=ServiceRead)
async def update_service(
    service_id: UUID,
    data: ServiceUpdate,
    user: User = Depends(require_role(UserRole.TENANT_ADMIN)),
    db: AsyncSession = Depends(get_session)
):
    """Update service details."""
    svc = await service.get_service(db, user.tenant_id, service_id)
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    
    updated = await service.update_service(db, svc, data)
    return ServiceRead.model_validate(updated)


# =============================================================================
# INVOICES
# =============================================================================

@router.get("/invoices", response_model=InvoiceListResponse)
async def list_invoices(
    patient_id: Optional[UUID] = None,
    status: Optional[InvoiceStatus] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    user: User = Depends(require_billing),
    db: AsyncSession = Depends(get_session)
):
    """List invoices with filtering."""
    skip = (page - 1) * per_page
    invoices, total = await service.list_invoices(
        db, user.tenant_id,
        patient_id=patient_id, status=status,
        from_date=from_date, to_date=to_date,
        skip=skip, limit=per_page
    )
    
    items = [
        InvoiceSummary(
            id=inv.id,
            human_id=inv.human_id,
            patient_id=inv.patient_id,
            total_amount_cents=inv.total_amount_cents,
            balance_due_cents=inv.balance_due_cents,
            status=inv.status,
            issue_date=inv.issue_date,
            due_date=inv.due_date
        )
        for inv in invoices
    ]
    
    return InvoiceListResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page
    )


@router.post("/invoices", response_model=InvoiceRead, status_code=status.HTTP_201_CREATED)
async def create_invoice(
    data: InvoiceCreate,
    user: User = Depends(require_billing),
    db: AsyncSession = Depends(get_session)
):
    """Create a new invoice."""
    invoice = await service.create_invoice(db, user.tenant_id, user.id, data)
    items = await service.get_invoice_items(db, invoice.id)
    
    return InvoiceRead(
        **invoice.__dict__,
        items=[item for item in items]
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceRead)
async def get_invoice(
    invoice_id: UUID,
    user: User = Depends(require_billing),
    db: AsyncSession = Depends(get_session)
):
    """Get invoice details with line items."""
    invoice = await service.get_invoice(db, user.tenant_id, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    items = await service.get_invoice_items(db, invoice_id)
    
    return InvoiceRead(
        **invoice.__dict__,
        items=items
    )


@router.patch("/invoices/{invoice_id}", response_model=InvoiceRead)
async def update_invoice(
    invoice_id: UUID,
    data: InvoiceUpdate,
    user: User = Depends(require_billing),
    db: AsyncSession = Depends(get_session)
):
    """Update invoice details."""
    invoice = await service.get_invoice(db, user.tenant_id, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    updated = await service.update_invoice(db, invoice, data)
    items = await service.get_invoice_items(db, invoice_id)
    
    return InvoiceRead(
        **updated.__dict__,
        items=items
    )


@router.post("/invoices/{invoice_id}/finalize", response_model=InvoiceRead)
async def finalize_invoice(
    invoice_id: UUID,
    user: User = Depends(require_billing),
    db: AsyncSession = Depends(get_session)
):
    """Finalize a draft invoice (make it pending)."""
    invoice = await service.get_invoice(db, user.tenant_id, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    try:
        updated = await service.finalize_invoice(db, invoice)
        items = await service.get_invoice_items(db, invoice_id)
        return InvoiceRead(**updated.__dict__, items=items)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/invoices/{invoice_id}/void", response_model=InvoiceRead)
async def void_invoice(
    invoice_id: UUID,
    user: User = Depends(require_role(UserRole.TENANT_ADMIN)),
    db: AsyncSession = Depends(get_session)
):
    """Void an invoice."""
    invoice = await service.get_invoice(db, user.tenant_id, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    try:
        updated = await service.void_invoice(db, invoice)
        items = await service.get_invoice_items(db, invoice_id)
        return InvoiceRead(**updated.__dict__, items=items)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# =============================================================================
# PAYMENTS
# =============================================================================

@router.post("/payments", response_model=PaymentRead, status_code=status.HTTP_201_CREATED)
async def record_payment(
    data: PaymentCreate,
    user: User = Depends(require_billing),
    db: AsyncSession = Depends(get_session)
):
    """Record a payment against an invoice."""
    try:
        payment = await service.record_payment(db, user.tenant_id, user.id, data)
        return PaymentRead.model_validate(payment)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/payments", response_model=PaymentListResponse)
async def list_payments(
    invoice_id: Optional[UUID] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    user: User = Depends(require_billing),
    db: AsyncSession = Depends(get_session)
):
    """List payments."""
    payments = await service.list_payments(
        db, user.tenant_id,
        invoice_id=invoice_id, from_date=from_date, to_date=to_date
    )
    
    return PaymentListResponse(
        items=[PaymentRead.model_validate(p) for p in payments],
        total=len(payments)
    )


# =============================================================================
# INSURANCE POLICIES
# =============================================================================

@router.get("/patients/{patient_id}/insurance", response_model=List[InsurancePolicyRead])
async def list_patient_insurance(
    patient_id: UUID,
    user: User = Depends(require_billing_or_reception),
    db: AsyncSession = Depends(get_session)
):
    """List insurance policies for a patient."""
    policies = await service.list_patient_insurance(db, user.tenant_id, patient_id)
    return [InsurancePolicyRead.model_validate(p) for p in policies]


@router.post("/insurance", response_model=InsurancePolicyRead, status_code=status.HTTP_201_CREATED)
async def create_insurance_policy(
    data: InsurancePolicyCreate,
    user: User = Depends(require_billing_or_reception),
    db: AsyncSession = Depends(get_session)
):
    """Create an insurance policy for a patient."""
    policy = await service.create_insurance_policy(db, user.tenant_id, data)
    return InsurancePolicyRead.model_validate(policy)


@router.get("/insurance/{policy_id}", response_model=InsurancePolicyRead)
async def get_insurance_policy(
    policy_id: UUID,
    user: User = Depends(require_billing_or_reception),
    db: AsyncSession = Depends(get_session)
):
    """Get insurance policy details."""
    policy = await service.get_insurance_policy(db, user.tenant_id, policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail="Insurance policy not found")
    return InsurancePolicyRead.model_validate(policy)


@router.patch("/insurance/{policy_id}", response_model=InsurancePolicyRead)
async def update_insurance_policy(
    policy_id: UUID,
    data: InsurancePolicyUpdate,
    user: User = Depends(require_billing),
    db: AsyncSession = Depends(get_session)
):
    """Update an insurance policy."""
    policy = await service.get_insurance_policy(db, user.tenant_id, policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail="Insurance policy not found")
    
    updated = await service.update_insurance_policy(db, policy, data)
    return InsurancePolicyRead.model_validate(updated)


# =============================================================================
# DASHBOARD
# =============================================================================

@router.get("/dashboard", response_model=BillingSummary)
async def get_billing_dashboard(
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    user: User = Depends(require_billing),
    db: AsyncSession = Depends(get_session)
):
    """Get billing summary for dashboard."""
    return await service.get_billing_summary(
        db, user.tenant_id,
        from_date=from_date, to_date=to_date
    )
