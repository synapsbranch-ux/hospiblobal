"""
HOSPIGLOBAL - Radiology Service
================================
Business logic for radiology management.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Optional, List, Dict
from datetime import datetime
from uuid import UUID

from app.module.radiology.models import RadStudy, Modality, StudyStatus
from app.module.radiology.schemas import (
    RadStudyCreate, RadStudyUpdate, RadReportCreate,
    CriticalFindingCommunication, RadiologyDashboard
)


# =============================================================================
# SEQUENCE HELPERS
# =============================================================================

async def generate_accession_number(db: AsyncSession, tenant_id: UUID) -> str:
    """Generate accession number (RAD-2025-0001)."""
    year = datetime.utcnow().year
    count = (await db.execute(
        select(func.count(RadStudy.id)).where(
            RadStudy.tenant_id == tenant_id,
            func.extract('year', RadStudy.ordered_at) == year
        )
    )).scalar() or 0
    return f"RAD-{year}-{str(count + 1).zfill(5)}"


# =============================================================================
# RAD STUDY CRUD
# =============================================================================

async def create_study(
    db: AsyncSession,
    tenant_id: UUID,
    doctor_id: UUID,
    data: RadStudyCreate
) -> RadStudy:
    """Create a radiology study order."""
    accession = await generate_accession_number(db, tenant_id)
    
    study = RadStudy(
        tenant_id=tenant_id,
        accession_number=accession,
        encounter_id=data.encounter_id,
        patient_id=data.patient_id,
        ordering_doctor_id=doctor_id,
        modality=data.modality,
        study_description=data.study_description,
        body_part=data.body_part,
        clinical_indication=data.clinical_indication,
        status=StudyStatus.ORDERED,
        is_urgent=data.is_urgent,
        ordered_at=datetime.utcnow()
    )
    db.add(study)
    await db.commit()
    await db.refresh(study)
    return study


async def get_study(
    db: AsyncSession,
    tenant_id: UUID,
    study_id: UUID
) -> Optional[RadStudy]:
    """Get study by ID."""
    result = await db.execute(
        select(RadStudy).where(
            RadStudy.id == study_id,
            RadStudy.tenant_id == tenant_id
        )
    )
    return result.scalar_one_or_none()


async def get_study_by_accession(
    db: AsyncSession,
    tenant_id: UUID,
    accession_number: str
) -> Optional[RadStudy]:
    """Get study by accession number."""
    result = await db.execute(
        select(RadStudy).where(
            RadStudy.accession_number == accession_number,
            RadStudy.tenant_id == tenant_id
        )
    )
    return result.scalar_one_or_none()


async def list_studies(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: Optional[UUID] = None,
    modality: Optional[Modality] = None,
    status: Optional[StudyStatus] = None,
    radiologist_id: Optional[UUID] = None,
    urgent_only: bool = False,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    skip: int = 0,
    limit: int = 50
) -> tuple[List[RadStudy], int]:
    """List studies with filtering."""
    query = select(RadStudy).where(RadStudy.tenant_id == tenant_id)
    count_query = select(func.count(RadStudy.id)).where(RadStudy.tenant_id == tenant_id)
    
    if patient_id:
        query = query.where(RadStudy.patient_id == patient_id)
        count_query = count_query.where(RadStudy.patient_id == patient_id)
    
    if modality:
        query = query.where(RadStudy.modality == modality)
        count_query = count_query.where(RadStudy.modality == modality)
    
    if status:
        query = query.where(RadStudy.status == status)
        count_query = count_query.where(RadStudy.status == status)
    
    if radiologist_id:
        query = query.where(RadStudy.radiologist_id == radiologist_id)
        count_query = count_query.where(RadStudy.radiologist_id == radiologist_id)
    
    if urgent_only:
        query = query.where(RadStudy.is_urgent == True)
        count_query = count_query.where(RadStudy.is_urgent == True)
    
    if from_date:
        query = query.where(RadStudy.ordered_at >= from_date)
        count_query = count_query.where(RadStudy.ordered_at >= from_date)
    
    if to_date:
        query = query.where(RadStudy.ordered_at <= to_date)
        count_query = count_query.where(RadStudy.ordered_at <= to_date)
    
    total = (await db.execute(count_query)).scalar() or 0
    query = query.order_by(
        RadStudy.is_urgent.desc(),
        RadStudy.ordered_at.desc()
    ).offset(skip).limit(limit)
    
    result = await db.execute(query)
    return list(result.scalars().all()), total


async def update_study(
    db: AsyncSession,
    study: RadStudy,
    data: RadStudyUpdate
) -> RadStudy:
    """Update a study."""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(study, field, value)
    
    study.updated_at = datetime.utcnow()
    db.add(study)
    await db.commit()
    await db.refresh(study)
    return study


async def start_exam(
    db: AsyncSession,
    study: RadStudy,
    technician_id: UUID
) -> RadStudy:
    """Start performing the exam."""
    study.status = StudyStatus.IN_PROGRESS
    study.performed_by_id = technician_id
    study.performed_at = datetime.utcnow()
    study.updated_at = datetime.utcnow()
    db.add(study)
    await db.commit()
    await db.refresh(study)
    return study


async def complete_exam(
    db: AsyncSession,
    study: RadStudy,
    study_uid: Optional[str] = None,
    pacs_url: Optional[str] = None,
    num_images: Optional[int] = None,
    dose_area_product: Optional[float] = None,
    effective_dose: Optional[float] = None
) -> RadStudy:
    """Mark exam as completed."""
    study.status = StudyStatus.COMPLETED
    if study_uid:
        study.study_instance_uid = study_uid
    if pacs_url:
        study.pacs_url = pacs_url
    if num_images:
        study.num_images = num_images
    if dose_area_product:
        study.dose_area_product = dose_area_product
    if effective_dose:
        study.effective_dose = effective_dose
    
    study.updated_at = datetime.utcnow()
    db.add(study)
    await db.commit()
    await db.refresh(study)
    return study


async def add_report(
    db: AsyncSession,
    study: RadStudy,
    radiologist_id: UUID,
    data: RadReportCreate
) -> RadStudy:
    """Add radiology report."""
    study.radiologist_id = radiologist_id
    study.report_content = data.report_content
    study.report_impression = data.report_impression
    study.has_critical_findings = data.has_critical_findings
    study.reported_at = datetime.utcnow()
    study.status = StudyStatus.REPORTED
    study.updated_at = datetime.utcnow()
    db.add(study)
    await db.commit()
    await db.refresh(study)
    return study


async def communicate_critical_finding(
    db: AsyncSession,
    study: RadStudy,
    data: CriticalFindingCommunication
) -> RadStudy:
    """Document critical finding communication."""
    study.critical_findings_communicated = True
    study.critical_findings_communicated_to = data.communicated_to
    study.critical_findings_communicated_at = datetime.utcnow()
    study.updated_at = datetime.utcnow()
    db.add(study)
    await db.commit()
    await db.refresh(study)
    return study


async def finalize_study(
    db: AsyncSession,
    study: RadStudy
) -> RadStudy:
    """Finalize the study report."""
    if not study.report_content:
        raise ValueError("Cannot finalize without a report")
    
    if study.has_critical_findings and not study.critical_findings_communicated:
        raise ValueError("Critical findings must be communicated before finalization")
    
    study.status = StudyStatus.FINAL
    study.updated_at = datetime.utcnow()
    db.add(study)
    await db.commit()
    await db.refresh(study)
    return study


# =============================================================================
# DASHBOARD
# =============================================================================

async def get_radiology_dashboard(
    db: AsyncSession,
    tenant_id: UUID
) -> RadiologyDashboard:
    """Get radiology dashboard summary."""
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Pending orders
    pending = (await db.execute(
        select(func.count(RadStudy.id)).where(
            RadStudy.tenant_id == tenant_id,
            RadStudy.status == StudyStatus.ORDERED
        )
    )).scalar() or 0
    
    # In progress
    in_progress = (await db.execute(
        select(func.count(RadStudy.id)).where(
            RadStudy.tenant_id == tenant_id,
            RadStudy.status == StudyStatus.IN_PROGRESS
        )
    )).scalar() or 0
    
    # Awaiting report
    awaiting_report = (await db.execute(
        select(func.count(RadStudy.id)).where(
            RadStudy.tenant_id == tenant_id,
            RadStudy.status == StudyStatus.COMPLETED
        )
    )).scalar() or 0
    
    # Completed today
    completed_today = (await db.execute(
        select(func.count(RadStudy.id)).where(
            RadStudy.tenant_id == tenant_id,
            RadStudy.status.in_([StudyStatus.REPORTED, StudyStatus.FINAL]),
            RadStudy.reported_at >= today
        )
    )).scalar() or 0
    
    # Critical findings today
    critical = (await db.execute(
        select(func.count(RadStudy.id)).where(
            RadStudy.tenant_id == tenant_id,
            RadStudy.has_critical_findings == True,
            RadStudy.reported_at >= today
        )
    )).scalar() or 0
    
    # By modality
    modality_counts = await db.execute(
        select(RadStudy.modality, func.count(RadStudy.id))
        .where(
            RadStudy.tenant_id == tenant_id,
            RadStudy.ordered_at >= today
        )
        .group_by(RadStudy.modality)
    )
    by_modality = {str(row[0].value): row[1] for row in modality_counts.all()}
    
    return RadiologyDashboard(
        pending_orders=pending,
        in_progress=in_progress,
        awaiting_report=awaiting_report,
        completed_today=completed_today,
        critical_findings=critical,
        by_modality=by_modality
    )
