"""
HOSPIGLOBAL - Hospital Service
===============================
Business logic for hospital inpatient management.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from typing import Optional, List
from datetime import datetime, timedelta
from uuid import UUID

from app.module.hospital.models import (
    Admission, Bed, BedAssignment,
    AdmissionType, BedStatus, DischargeDisposition
)
from app.module.hospital.schemas import (
    BedCreate, BedUpdate,
    AdmissionCreate, AdmissionUpdate, DischargeCreate,
    BedAssignmentCreate, BedTransferCreate,
    HospitalDashboard
)


# =============================================================================
# SEQUENCE HELPERS
# =============================================================================

async def generate_admission_id(db: AsyncSession, tenant_id: UUID) -> str:
    """Generate admission ID (ADM-2025-0001)."""
    year = datetime.utcnow().year
    count = (await db.execute(
        select(func.count(Admission.id)).where(
            Admission.tenant_id == tenant_id,
            func.extract('year', Admission.admitted_at) == year
        )
    )).scalar() or 0
    return f"ADM-{year}-{str(count + 1).zfill(5)}"


# =============================================================================
# BED MANAGEMENT
# =============================================================================

async def create_bed(
    db: AsyncSession,
    tenant_id: UUID,
    data: BedCreate
) -> Bed:
    """Create a bed."""
    bed = Bed(
        tenant_id=tenant_id,
        location_id=data.location_id,
        bed_number=data.bed_number,
        display_name=data.display_name or data.bed_number,
        bed_type=data.bed_type,
        status=BedStatus.AVAILABLE,
        has_oxygen=data.has_oxygen,
        has_suction=data.has_suction,
        has_monitoring=data.has_monitoring,
        is_isolation=data.is_isolation,
        daily_rate_cents=data.daily_rate_cents
    )
    db.add(bed)
    await db.commit()
    await db.refresh(bed)
    return bed


async def get_bed(
    db: AsyncSession,
    tenant_id: UUID,
    bed_id: UUID
) -> Optional[Bed]:
    """Get bed by ID."""
    result = await db.execute(
        select(Bed).where(
            Bed.id == bed_id,
            Bed.tenant_id == tenant_id
        )
    )
    return result.scalar_one_or_none()


async def list_beds(
    db: AsyncSession,
    tenant_id: UUID,
    location_id: Optional[UUID] = None,
    status: Optional[BedStatus] = None,
    active_only: bool = True
) -> List[Bed]:
    """List beds with filtering."""
    query = select(Bed).where(Bed.tenant_id == tenant_id)
    
    if active_only:
        query = query.where(Bed.is_active == True)
    
    if location_id:
        query = query.where(Bed.location_id == location_id)
    
    if status:
        query = query.where(Bed.status == status)
    
    query = query.order_by(Bed.bed_number)
    result = await db.execute(query)
    return list(result.scalars().all())


async def update_bed(
    db: AsyncSession,
    bed: Bed,
    data: BedUpdate
) -> Bed:
    """Update bed details."""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(bed, field, value)
    
    bed.updated_at = datetime.utcnow()
    db.add(bed)
    await db.commit()
    await db.refresh(bed)
    return bed


async def get_available_beds(
    db: AsyncSession,
    tenant_id: UUID,
    location_id: Optional[UUID] = None
) -> List[Bed]:
    """Get available beds."""
    return await list_beds(
        db, tenant_id,
        location_id=location_id,
        status=BedStatus.AVAILABLE
    )


# =============================================================================
# ADMISSION MANAGEMENT
# =============================================================================

async def create_admission(
    db: AsyncSession,
    tenant_id: UUID,
    data: AdmissionCreate
) -> Admission:
    """Create an admission."""
    human_id = await generate_admission_id(db, tenant_id)
    
    admission = Admission(
        tenant_id=tenant_id,
        human_id=human_id,
        patient_id=data.patient_id,
        encounter_id=data.encounter_id,
        admission_type=data.admission_type,
        attending_doctor_id=data.attending_doctor_id,
        department_id=data.department_id,
        admission_diagnosis=data.admission_diagnosis,
        admission_diagnosis_code=data.admission_diagnosis_code,
        admitted_at=datetime.utcnow(),
        expected_los_days=data.expected_los_days,
        is_active=True
    )
    db.add(admission)
    await db.flush()
    
    # Initial bed assignment if provided
    if data.bed_id:
        bed = await get_bed(db, tenant_id, data.bed_id)
        if bed and bed.status == BedStatus.AVAILABLE:
            assignment = BedAssignment(
                tenant_id=tenant_id,
                admission_id=admission.id,
                bed_id=data.bed_id,
                start_time=datetime.utcnow(),
                assigned_by_id=data.attending_doctor_id,
                is_current=True
            )
            db.add(assignment)
            
            bed.status = BedStatus.OCCUPIED
            db.add(bed)
    
    await db.commit()
    await db.refresh(admission)
    return admission


async def get_admission(
    db: AsyncSession,
    tenant_id: UUID,
    admission_id: UUID
) -> Optional[Admission]:
    """Get admission by ID."""
    result = await db.execute(
        select(Admission).where(
            Admission.id == admission_id,
            Admission.tenant_id == tenant_id
        )
    )
    return result.scalar_one_or_none()


async def list_admissions(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: Optional[UUID] = None,
    department_id: Optional[UUID] = None,
    attending_doctor_id: Optional[UUID] = None,
    active_only: bool = True,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    skip: int = 0,
    limit: int = 50
) -> tuple[List[Admission], int]:
    """List admissions with filtering."""
    query = select(Admission).where(Admission.tenant_id == tenant_id)
    count_query = select(func.count(Admission.id)).where(Admission.tenant_id == tenant_id)
    
    if active_only:
        query = query.where(Admission.is_active == True)
        count_query = count_query.where(Admission.is_active == True)
    
    if patient_id:
        query = query.where(Admission.patient_id == patient_id)
        count_query = count_query.where(Admission.patient_id == patient_id)
    
    if department_id:
        query = query.where(Admission.department_id == department_id)
        count_query = count_query.where(Admission.department_id == department_id)
    
    if attending_doctor_id:
        query = query.where(Admission.attending_doctor_id == attending_doctor_id)
        count_query = count_query.where(Admission.attending_doctor_id == attending_doctor_id)
    
    if from_date:
        query = query.where(Admission.admitted_at >= from_date)
        count_query = count_query.where(Admission.admitted_at >= from_date)
    
    if to_date:
        query = query.where(Admission.admitted_at <= to_date)
        count_query = count_query.where(Admission.admitted_at <= to_date)
    
    total = (await db.execute(count_query)).scalar() or 0
    query = query.order_by(Admission.admitted_at.desc()).offset(skip).limit(limit)
    
    result = await db.execute(query)
    return list(result.scalars().all()), total


async def update_admission(
    db: AsyncSession,
    admission: Admission,
    data: AdmissionUpdate
) -> Admission:
    """Update admission details."""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(admission, field, value)
    
    admission.updated_at = datetime.utcnow()
    db.add(admission)
    await db.commit()
    await db.refresh(admission)
    return admission


async def discharge_patient(
    db: AsyncSession,
    admission: Admission,
    data: DischargeCreate
) -> Admission:
    """Discharge a patient."""
    # End current bed assignment
    current_assignment = await db.execute(
        select(BedAssignment).where(
            BedAssignment.admission_id == admission.id,
            BedAssignment.is_current == True
        )
    )
    assignment = current_assignment.scalar_one_or_none()
    
    if assignment:
        assignment.is_current = False
        assignment.end_time = datetime.utcnow()
        db.add(assignment)
        
        # Free the bed
        bed = await get_bed(db, admission.tenant_id, assignment.bed_id)
        if bed:
            bed.status = BedStatus.CLEANING
            db.add(bed)
    
    # Update admission
    admission.is_active = False
    admission.discharged_at = datetime.utcnow()
    admission.discharge_disposition = data.discharge_disposition
    admission.discharge_diagnosis = data.discharge_diagnosis
    admission.discharge_diagnosis_code = data.discharge_diagnosis_code
    admission.discharge_notes = data.discharge_notes
    admission.discharge_instructions = data.discharge_instructions
    admission.follow_up_date = data.follow_up_date
    admission.follow_up_doctor_id = data.follow_up_doctor_id
    admission.updated_at = datetime.utcnow()
    db.add(admission)
    
    await db.commit()
    await db.refresh(admission)
    return admission


# =============================================================================
# BED ASSIGNMENT
# =============================================================================

async def assign_bed(
    db: AsyncSession,
    tenant_id: UUID,
    admission_id: UUID,
    user_id: UUID,
    data: BedAssignmentCreate
) -> BedAssignment:
    """Assign a bed to an admission."""
    bed = await get_bed(db, tenant_id, data.bed_id)
    if not bed:
        raise ValueError("Bed not found")
    if bed.status != BedStatus.AVAILABLE:
        raise ValueError("Bed is not available")
    
    assignment = BedAssignment(
        tenant_id=tenant_id,
        admission_id=admission_id,
        bed_id=data.bed_id,
        start_time=datetime.utcnow(),
        assignment_reason=data.assignment_reason,
        assigned_by_id=user_id,
        is_current=True
    )
    db.add(assignment)
    
    bed.status = BedStatus.OCCUPIED
    db.add(bed)
    
    await db.commit()
    await db.refresh(assignment)
    return assignment


async def transfer_bed(
    db: AsyncSession,
    tenant_id: UUID,
    admission_id: UUID,
    user_id: UUID,
    data: BedTransferCreate
) -> BedAssignment:
    """Transfer patient to a new bed."""
    # End current assignment
    current = await db.execute(
        select(BedAssignment).where(
            BedAssignment.admission_id == admission_id,
            BedAssignment.is_current == True
        )
    )
    current_assignment = current.scalar_one_or_none()
    
    if current_assignment:
        current_assignment.is_current = False
        current_assignment.end_time = datetime.utcnow()
        db.add(current_assignment)
        
        # Free old bed
        old_bed = await get_bed(db, tenant_id, current_assignment.bed_id)
        if old_bed:
            old_bed.status = BedStatus.CLEANING
            db.add(old_bed)
    
    # Assign new bed
    new_bed = await get_bed(db, tenant_id, data.new_bed_id)
    if not new_bed:
        raise ValueError("Bed not found")
    if new_bed.status != BedStatus.AVAILABLE:
        raise ValueError("Bed is not available")
    
    new_assignment = BedAssignment(
        tenant_id=tenant_id,
        admission_id=admission_id,
        bed_id=data.new_bed_id,
        start_time=datetime.utcnow(),
        transferred_from_bed_id=current_assignment.bed_id if current_assignment else None,
        transfer_reason=data.transfer_reason,
        assigned_by_id=user_id,
        is_current=True
    )
    db.add(new_assignment)
    
    new_bed.status = BedStatus.OCCUPIED
    db.add(new_bed)
    
    await db.commit()
    await db.refresh(new_assignment)
    return new_assignment


async def get_current_assignment(
    db: AsyncSession,
    admission_id: UUID
) -> Optional[BedAssignment]:
    """Get current bed assignment for admission."""
    result = await db.execute(
        select(BedAssignment).where(
            BedAssignment.admission_id == admission_id,
            BedAssignment.is_current == True
        )
    )
    return result.scalar_one_or_none()


async def get_admission_history(
    db: AsyncSession,
    admission_id: UUID
) -> List[BedAssignment]:
    """Get bed assignment history for admission."""
    result = await db.execute(
        select(BedAssignment)
        .where(BedAssignment.admission_id == admission_id)
        .order_by(BedAssignment.start_time.desc())
    )
    return list(result.scalars().all())


# =============================================================================
# DASHBOARD
# =============================================================================

async def get_hospital_dashboard(
    db: AsyncSession,
    tenant_id: UUID
) -> HospitalDashboard:
    """Get hospital dashboard summary."""
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Total beds
    total_beds = (await db.execute(
        select(func.count(Bed.id)).where(
            Bed.tenant_id == tenant_id,
            Bed.is_active == True
        )
    )).scalar() or 0
    
    # Occupied beds
    occupied = (await db.execute(
        select(func.count(Bed.id)).where(
            Bed.tenant_id == tenant_id,
            Bed.is_active == True,
            Bed.status == BedStatus.OCCUPIED
        )
    )).scalar() or 0
    
    # Available beds
    available = (await db.execute(
        select(func.count(Bed.id)).where(
            Bed.tenant_id == tenant_id,
            Bed.is_active == True,
            Bed.status == BedStatus.AVAILABLE
        )
    )).scalar() or 0
    
    # Occupancy rate
    occupancy_rate = (occupied / total_beds * 100) if total_beds > 0 else 0.0
    
    # Admissions today
    admissions_today = (await db.execute(
        select(func.count(Admission.id)).where(
            Admission.tenant_id == tenant_id,
            Admission.admitted_at >= today
        )
    )).scalar() or 0
    
    # Discharges today
    discharges_today = (await db.execute(
        select(func.count(Admission.id)).where(
            Admission.tenant_id == tenant_id,
            Admission.discharged_at >= today
        )
    )).scalar() or 0
    
    # Expected discharges (based on expected LOS)
    expected_discharges = (await db.execute(
        select(func.count(Admission.id)).where(
            Admission.tenant_id == tenant_id,
            Admission.is_active == True,
            Admission.expected_los_days.isnot(None),
            func.date(Admission.admitted_at) + Admission.expected_los_days <= func.date(datetime.utcnow())
        )
    )).scalar() or 0
    
    # Average LOS (discharged patients)
    avg_los = (await db.execute(
        select(func.avg(
            func.extract('epoch', Admission.discharged_at - Admission.admitted_at) / 86400
        )).where(
            Admission.tenant_id == tenant_id,
            Admission.discharged_at.isnot(None)
        )
    )).scalar() or 0.0
    
    return HospitalDashboard(
        total_beds=total_beds,
        occupied_beds=occupied,
        available_beds=available,
        occupancy_rate=round(float(occupancy_rate), 1),
        admissions_today=admissions_today,
        discharges_today=discharges_today,
        expected_discharges=expected_discharges,
        average_los_days=round(float(avg_los), 1)
    )
