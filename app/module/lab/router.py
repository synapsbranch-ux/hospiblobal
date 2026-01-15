"""
HOSPIGLOBAL - Lab Router
=========================
API endpoints for laboratory management.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from uuid import UUID
from datetime import datetime

from app.core.database import get_session
from app.module.auth.models import User, UserRole
from app.module.auth.dependencies import (
    get_current_user, 
    RoleChecker,
    require_role,
    require_lab_access
)
from app.module.lab.models import LabOrderStatus
from app.module.lab.schemas import (
    LabOrderCreate, LabOrderUpdate, LabOrderRead, LabOrderSummary, LabOrderListResponse,
    LabResultCreate, LabResultRead,
    SampleCreate, SampleUpdate, SampleRead,
    LabDashboard
)
from app.module.lab import service


router = APIRouter(
    prefix="/lab",
    tags=["Laboratory"],
    responses={404: {"description": "Not found"}}
)


# Role checkers
require_lab_tech = RoleChecker([UserRole.LAB_TECH])
require_doctor_or_lab = RoleChecker([UserRole.DOCTOR, UserRole.LAB_TECH])


# =============================================================================
# LAB ORDERS
# =============================================================================

@router.get("/orders", response_model=LabOrderListResponse)
async def list_lab_orders(
    patient_id: Optional[UUID] = None,
    status: Optional[LabOrderStatus] = None,
    urgent_only: bool = False,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    user: User = Depends(require_doctor_or_lab),
    db: AsyncSession = Depends(get_session)
):
    """List lab orders."""
    skip = (page - 1) * per_page
    orders, total = await service.list_lab_orders(
        db, user.tenant_id,
        patient_id=patient_id, status=status,
        urgent_only=urgent_only,
        skip=skip, limit=per_page
    )
    
    items = [
        LabOrderSummary(
            id=o.id,
            human_id=o.human_id,
            tests_count=len(o.tests_ordered) if o.tests_ordered else 0,
            status=o.status,
            is_urgent=o.is_urgent,
            ordered_at=o.ordered_at
        )
        for o in orders
    ]
    
    return LabOrderListResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page
    )


@router.post("/orders", response_model=LabOrderRead, status_code=status.HTTP_201_CREATED)
async def create_lab_order(
    data: LabOrderCreate,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """Create a lab order (doctors only)."""
    order = await service.create_lab_order(db, user.tenant_id, user.id, data)
    return LabOrderRead.model_validate(order)


@router.get("/orders/{order_id}", response_model=LabOrderRead)
async def get_lab_order(
    order_id: UUID,
    user: User = Depends(require_doctor_or_lab),
    db: AsyncSession = Depends(get_session)
):
    """Get lab order details."""
    order = await service.get_lab_order(db, user.tenant_id, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Lab order not found")
    return LabOrderRead.model_validate(order)


@router.patch("/orders/{order_id}", response_model=LabOrderRead)
async def update_lab_order(
    order_id: UUID,
    data: LabOrderUpdate,
    user: User = Depends(require_doctor_or_lab),
    db: AsyncSession = Depends(get_session)
):
    """Update a lab order."""
    order = await service.get_lab_order(db, user.tenant_id, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Lab order not found")
    
    updated = await service.update_lab_order(db, order, data)
    return LabOrderRead.model_validate(updated)


@router.post("/orders/{order_id}/verify", response_model=LabOrderRead)
async def verify_lab_order(
    order_id: UUID,
    user: User = Depends(require_lab_tech),
    db: AsyncSession = Depends(get_session)
):
    """Verify lab results and mark order as verified."""
    order = await service.get_lab_order(db, user.tenant_id, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Lab order not found")
    
    if order.status not in [LabOrderStatus.IN_PROGRESS, LabOrderStatus.COMPLETED]:
        raise HTTPException(status_code=400, detail="Order must be completed before verification")
    
    updated = await service.update_order_status(db, order, LabOrderStatus.VERIFIED, user.id)
    return LabOrderRead.model_validate(updated)


@router.post("/orders/{order_id}/release", response_model=LabOrderRead)
async def release_lab_results(
    order_id: UUID,
    user: User = Depends(require_lab_tech),
    db: AsyncSession = Depends(get_session)
):
    """Release verified results to physician."""
    order = await service.get_lab_order(db, user.tenant_id, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Lab order not found")
    
    if order.status != LabOrderStatus.VERIFIED:
        raise HTTPException(status_code=400, detail="Order must be verified before release")
    
    updated = await service.update_order_status(db, order, LabOrderStatus.RELEASED)
    return LabOrderRead.model_validate(updated)


# =============================================================================
# LAB RESULTS
# =============================================================================

@router.get("/orders/{order_id}/results", response_model=List[LabResultRead])
async def get_order_results(
    order_id: UUID,
    user: User = Depends(require_doctor_or_lab),
    db: AsyncSession = Depends(get_session)
):
    """Get results for a lab order."""
    results = await service.get_order_results(db, user.tenant_id, order_id)
    return [LabResultRead.model_validate(r) for r in results]


@router.post("/results", response_model=LabResultRead, status_code=status.HTTP_201_CREATED)
async def add_result(
    data: LabResultCreate,
    user: User = Depends(require_lab_tech),
    db: AsyncSession = Depends(get_session)
):
    """Add a result to a lab order."""
    # Verify order exists
    order = await service.get_lab_order(db, user.tenant_id, data.order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Lab order not found")
    
    result = await service.add_result(db, user.tenant_id, user.id, data)
    return LabResultRead.model_validate(result)


# =============================================================================
# SAMPLE TRACKING
# =============================================================================

@router.post("/samples", response_model=SampleRead, status_code=status.HTTP_201_CREATED)
async def register_sample(
    data: SampleCreate,
    user: User = Depends(require_lab_tech),
    db: AsyncSession = Depends(get_session)
):
    """Register a sample for tracking."""
    sample = await service.register_sample(db, user.tenant_id, user.id, data)
    return SampleRead.model_validate(sample)


@router.get("/samples/{barcode}", response_model=SampleRead)
async def get_sample(
    barcode: str,
    user: User = Depends(require_lab_tech),
    db: AsyncSession = Depends(get_session)
):
    """Get sample by barcode."""
    sample = await service.get_sample(db, user.tenant_id, barcode)
    if not sample:
        raise HTTPException(status_code=404, detail="Sample not found")
    return SampleRead.model_validate(sample)


@router.post("/samples/{barcode}/receive", response_model=SampleRead)
async def receive_sample(
    barcode: str,
    user: User = Depends(require_lab_tech),
    db: AsyncSession = Depends(get_session)
):
    """Mark sample as received in lab."""
    sample = await service.get_sample(db, user.tenant_id, barcode)
    if not sample:
        raise HTTPException(status_code=404, detail="Sample not found")
    
    updated = await service.receive_sample(db, sample, user.id)
    return SampleRead.model_validate(updated)


@router.post("/samples/{barcode}/reject", response_model=SampleRead)
async def reject_sample(
    barcode: str,
    reason: str = Query(..., min_length=5),
    user: User = Depends(require_lab_tech),
    db: AsyncSession = Depends(get_session)
):
    """Reject a sample."""
    sample = await service.get_sample(db, user.tenant_id, barcode)
    if not sample:
        raise HTTPException(status_code=404, detail="Sample not found")
    
    updated = await service.reject_sample(db, sample, reason)
    return SampleRead.model_validate(updated)


# =============================================================================
# DASHBOARD
# =============================================================================

@router.get("/dashboard", response_model=LabDashboard)
async def get_lab_dashboard(
    user: User = Depends(require_lab_tech),
    db: AsyncSession = Depends(get_session)
):
    """Get lab dashboard summary."""
    return await service.get_lab_dashboard(db, user.tenant_id)
