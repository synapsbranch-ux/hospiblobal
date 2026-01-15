"""
HOSPIGLOBAL - Lab Service
==========================
Business logic for laboratory management.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from typing import Optional, List
from datetime import datetime, timedelta
from uuid import UUID

from app.module.lab.models import (
    LabOrder, LabResult, LabSampleTracking, LabAnalyzer,
    LabOrderStatus, SampleStatus
)
from app.module.lab.schemas import (
    LabOrderCreate, LabOrderUpdate,
    LabResultCreate,
    SampleCreate, SampleUpdate,
    LabDashboard
)


# =============================================================================
# SEQUENCE HELPERS
# =============================================================================

async def generate_lab_order_id(db: AsyncSession, tenant_id: UUID) -> str:
    """Generate human-readable lab order ID (LAB-2025-0001)."""
    year = datetime.utcnow().year
    count = (await db.execute(
        select(func.count(LabOrder.id)).where(
            LabOrder.tenant_id == tenant_id,
            func.extract('year', LabOrder.ordered_at) == year
        )
    )).scalar() or 0
    return f"LAB-{year}-{str(count + 1).zfill(5)}"


# =============================================================================
# LAB ORDER CRUD
# =============================================================================

async def create_lab_order(
    db: AsyncSession,
    tenant_id: UUID,
    doctor_id: UUID,
    data: LabOrderCreate
) -> LabOrder:
    """Create a lab order."""
    human_id = await generate_lab_order_id(db, tenant_id)
    
    order = LabOrder(
        tenant_id=tenant_id,
        human_id=human_id,
        encounter_id=data.encounter_id,
        patient_id=data.patient_id,
        ordering_doctor_id=doctor_id,
        status=LabOrderStatus.ORDERED,
        is_urgent=data.is_urgent,
        clinical_info=data.clinical_info,
        diagnosis_code=data.diagnosis_code,
        tests_ordered=data.tests_ordered,
        fasting_required=data.fasting_required,
        special_instructions=data.special_instructions,
        ordered_at=datetime.utcnow()
    )
    db.add(order)
    await db.commit()
    await db.refresh(order)
    return order


async def get_lab_order(
    db: AsyncSession,
    tenant_id: UUID,
    order_id: UUID
) -> Optional[LabOrder]:
    """Get a lab order by ID."""
    result = await db.execute(
        select(LabOrder).where(
            LabOrder.id == order_id,
            LabOrder.tenant_id == tenant_id
        )
    )
    return result.scalar_one_or_none()


async def list_lab_orders(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: Optional[UUID] = None,
    status: Optional[LabOrderStatus] = None,
    doctor_id: Optional[UUID] = None,
    urgent_only: bool = False,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    skip: int = 0,
    limit: int = 50
) -> tuple[List[LabOrder], int]:
    """List lab orders with filtering."""
    query = select(LabOrder).where(LabOrder.tenant_id == tenant_id)
    count_query = select(func.count(LabOrder.id)).where(LabOrder.tenant_id == tenant_id)
    
    if patient_id:
        query = query.where(LabOrder.patient_id == patient_id)
        count_query = count_query.where(LabOrder.patient_id == patient_id)
    
    if status:
        query = query.where(LabOrder.status == status)
        count_query = count_query.where(LabOrder.status == status)
    
    if doctor_id:
        query = query.where(LabOrder.ordering_doctor_id == doctor_id)
        count_query = count_query.where(LabOrder.ordering_doctor_id == doctor_id)
    
    if urgent_only:
        query = query.where(LabOrder.is_urgent == True)
        count_query = count_query.where(LabOrder.is_urgent == True)
    
    if from_date:
        query = query.where(LabOrder.ordered_at >= from_date)
        count_query = count_query.where(LabOrder.ordered_at >= from_date)
    
    if to_date:
        query = query.where(LabOrder.ordered_at <= to_date)
        count_query = count_query.where(LabOrder.ordered_at <= to_date)
    
    total = (await db.execute(count_query)).scalar() or 0
    query = query.order_by(
        LabOrder.is_urgent.desc(),
        LabOrder.ordered_at.desc()
    ).offset(skip).limit(limit)
    
    result = await db.execute(query)
    return list(result.scalars().all()), total


async def update_lab_order(
    db: AsyncSession,
    order: LabOrder,
    data: LabOrderUpdate
) -> LabOrder:
    """Update a lab order."""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(order, field, value)
    
    db.add(order)
    await db.commit()
    await db.refresh(order)
    return order


async def update_order_status(
    db: AsyncSession,
    order: LabOrder,
    new_status: LabOrderStatus,
    user_id: Optional[UUID] = None
) -> LabOrder:
    """Update order status with timestamps."""
    order.status = new_status
    now = datetime.utcnow()
    
    if new_status == LabOrderStatus.COLLECTED:
        order.collected_at = now
    elif new_status == LabOrderStatus.RECEIVED:
        order.received_at = now
    elif new_status == LabOrderStatus.VERIFIED:
        order.verified_at = now
        order.verified_by_id = user_id
    elif new_status == LabOrderStatus.RELEASED:
        order.released_at = now
    
    db.add(order)
    await db.commit()
    await db.refresh(order)
    return order


# =============================================================================
# LAB RESULTS
# =============================================================================

async def add_result(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    data: LabResultCreate
) -> LabResult:
    """Add a result to a lab order."""
    # Auto-detect abnormal
    is_abnormal = data.is_abnormal
    if data.numeric_value is not None:
        if data.reference_low is not None and data.numeric_value < data.reference_low:
            is_abnormal = True
        if data.reference_high is not None and data.numeric_value > data.reference_high:
            is_abnormal = True
    
    result = LabResult(
        tenant_id=tenant_id,
        order_id=data.order_id,
        test_code=data.test_code,
        test_name=data.test_name,
        value=data.value,
        numeric_value=data.numeric_value,
        unit=data.unit,
        reference_range=data.reference_range,
        reference_low=data.reference_low,
        reference_high=data.reference_high,
        is_abnormal=is_abnormal,
        is_critical=data.is_critical,
        abnormal_flag=data.abnormal_flag,
        method=data.method,
        analyzer_id=data.analyzer_id,
        comments=data.comments,
        performed_by_id=user_id,
        analyzed_at=datetime.utcnow()
    )
    db.add(result)
    
    # Update order status to in progress
    order = await get_lab_order(db, tenant_id, data.order_id)
    if order and order.status == LabOrderStatus.RECEIVED:
        order.status = LabOrderStatus.IN_PROGRESS
        db.add(order)
    
    await db.commit()
    await db.refresh(result)
    return result


async def get_order_results(
    db: AsyncSession,
    tenant_id: UUID,
    order_id: UUID
) -> List[LabResult]:
    """Get all results for an order."""
    result = await db.execute(
        select(LabResult).where(
            LabResult.tenant_id == tenant_id,
            LabResult.order_id == order_id
        ).order_by(LabResult.test_name)
    )
    return list(result.scalars().all())


# =============================================================================
# SAMPLE TRACKING
# =============================================================================

async def register_sample(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    data: SampleCreate
) -> LabSampleTracking:
    """Register a sample for tracking."""
    sample = LabSampleTracking(
        tenant_id=tenant_id,
        order_id=data.order_id,
        barcode=data.barcode,
        sample_type=data.sample_type,
        container_type=data.container_type,
        volume_ml=data.volume_ml,
        status=SampleStatus.COLLECTED,
        collected_by_id=user_id,
        collected_at=datetime.utcnow()
    )
    db.add(sample)
    
    # Update order status
    order = await get_lab_order(db, tenant_id, data.order_id)
    if order and order.status == LabOrderStatus.ORDERED:
        order.status = LabOrderStatus.COLLECTED
        order.collected_at = datetime.utcnow()
        db.add(order)
    
    await db.commit()
    await db.refresh(sample)
    return sample


async def get_sample(
    db: AsyncSession,
    tenant_id: UUID,
    barcode: str
) -> Optional[LabSampleTracking]:
    """Get sample by barcode."""
    result = await db.execute(
        select(LabSampleTracking).where(
            LabSampleTracking.tenant_id == tenant_id,
            LabSampleTracking.barcode == barcode
        )
    )
    return result.scalar_one_or_none()


async def receive_sample(
    db: AsyncSession,
    sample: LabSampleTracking,
    user_id: UUID
) -> LabSampleTracking:
    """Mark sample as received in lab."""
    sample.status = SampleStatus.RECEIVED
    sample.received_by_id = user_id
    sample.received_at = datetime.utcnow()
    db.add(sample)
    
    # Update order status
    order = await get_lab_order(db, sample.tenant_id, sample.order_id)
    if order:
        order.status = LabOrderStatus.RECEIVED
        order.received_at = datetime.utcnow()
        db.add(order)
    
    await db.commit()
    await db.refresh(sample)
    return sample


async def reject_sample(
    db: AsyncSession,
    sample: LabSampleTracking,
    reason: str
) -> LabSampleTracking:
    """Reject a sample."""
    sample.status = SampleStatus.REJECTED
    sample.is_rejected = True
    sample.rejection_reason = reason
    db.add(sample)
    await db.commit()
    await db.refresh(sample)
    return sample


# =============================================================================
# DASHBOARD
# =============================================================================

async def get_lab_dashboard(
    db: AsyncSession,
    tenant_id: UUID
) -> LabDashboard:
    """Get lab dashboard summary."""
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Pending orders
    pending = (await db.execute(
        select(func.count(LabOrder.id)).where(
            LabOrder.tenant_id == tenant_id,
            LabOrder.status.in_([LabOrderStatus.ORDERED, LabOrderStatus.COLLECTED])
        )
    )).scalar() or 0
    
    # In progress
    in_progress = (await db.execute(
        select(func.count(LabOrder.id)).where(
            LabOrder.tenant_id == tenant_id,
            LabOrder.status.in_([LabOrderStatus.RECEIVED, LabOrderStatus.IN_PROGRESS])
        )
    )).scalar() or 0
    
    # Completed today
    completed_today = (await db.execute(
        select(func.count(LabOrder.id)).where(
            LabOrder.tenant_id == tenant_id,
            LabOrder.status.in_([LabOrderStatus.VERIFIED, LabOrderStatus.RELEASED]),
            LabOrder.verified_at >= today
        )
    )).scalar() or 0
    
    # Critical results
    critical = (await db.execute(
        select(func.count(LabResult.id)).where(
            LabResult.tenant_id == tenant_id,
            LabResult.is_critical == True,
            LabResult.analyzed_at >= today
        )
    )).scalar() or 0
    
    # Average TAT (completed orders today)
    avg_tat = (await db.execute(
        select(func.avg(
            func.extract('epoch', LabOrder.verified_at - LabOrder.ordered_at) / 3600
        )).where(
            LabOrder.tenant_id == tenant_id,
            LabOrder.verified_at >= today,
            LabOrder.verified_at.isnot(None)
        )
    )).scalar() or 0.0
    
    return LabDashboard(
        pending_orders=pending,
        in_progress=in_progress,
        completed_today=completed_today,
        critical_results=critical,
        average_tat_hours=round(float(avg_tat), 1)
    )
