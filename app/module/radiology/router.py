"""
HOSPIGLOBAL - Radiology Router
===============================
API endpoints for radiology management.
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
    require_radiology_access
)
from app.module.radiology.models import Modality, StudyStatus
from app.module.radiology.schemas import (
    RadStudyCreate, RadStudyUpdate, RadStudyRead, RadStudySummary, RadStudyListResponse,
    RadReportCreate, CriticalFindingCommunication,
    RadiologyDashboard
)
from app.module.radiology import service


router = APIRouter(
    prefix="/radiology",
    tags=["Radiology"],
    responses={404: {"description": "Not found"}}
)


# Role checkers
require_radiologist = RoleChecker([UserRole.RADIOLOGIST])
require_doctor_or_radio = RoleChecker([UserRole.DOCTOR, UserRole.RADIOLOGIST])


# =============================================================================
# STUDIES
# =============================================================================

@router.get("/studies", response_model=RadStudyListResponse)
async def list_studies(
    patient_id: Optional[UUID] = None,
    modality: Optional[Modality] = None,
    status: Optional[StudyStatus] = None,
    urgent_only: bool = False,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    user: User = Depends(require_doctor_or_radio),
    db: AsyncSession = Depends(get_session)
):
    """List radiology studies."""
    skip = (page - 1) * per_page
    studies, total = await service.list_studies(
        db, user.tenant_id,
        patient_id=patient_id, modality=modality, status=status,
        urgent_only=urgent_only,
        skip=skip, limit=per_page
    )
    
    items = [
        RadStudySummary(
            id=s.id,
            accession_number=s.accession_number,
            modality=s.modality,
            study_description=s.study_description,
            status=s.status,
            is_urgent=s.is_urgent,
            ordered_at=s.ordered_at
        )
        for s in studies
    ]
    
    return RadStudyListResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page
    )


@router.post("/studies", response_model=RadStudyRead, status_code=status.HTTP_201_CREATED)
async def create_study(
    data: RadStudyCreate,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """Order a radiology study (doctors only)."""
    study = await service.create_study(db, user.tenant_id, user.id, data)
    return RadStudyRead.model_validate(study)


@router.get("/studies/{study_id}", response_model=RadStudyRead)
async def get_study(
    study_id: UUID,
    user: User = Depends(require_doctor_or_radio),
    db: AsyncSession = Depends(get_session)
):
    """Get study details."""
    study = await service.get_study(db, user.tenant_id, study_id)
    if not study:
        raise HTTPException(status_code=404, detail="Study not found")
    return RadStudyRead.model_validate(study)


@router.get("/studies/accession/{accession_number}", response_model=RadStudyRead)
async def get_study_by_accession(
    accession_number: str,
    user: User = Depends(require_doctor_or_radio),
    db: AsyncSession = Depends(get_session)
):
    """Get study by accession number."""
    study = await service.get_study_by_accession(db, user.tenant_id, accession_number)
    if not study:
        raise HTTPException(status_code=404, detail="Study not found")
    return RadStudyRead.model_validate(study)


# =============================================================================
# EXAM WORKFLOW
# =============================================================================

@router.post("/studies/{study_id}/start", response_model=RadStudyRead)
async def start_exam(
    study_id: UUID,
    user: User = Depends(require_radiologist),
    db: AsyncSession = Depends(get_session)
):
    """Start performing the exam."""
    study = await service.get_study(db, user.tenant_id, study_id)
    if not study:
        raise HTTPException(status_code=404, detail="Study not found")
    
    if study.status != StudyStatus.ORDERED:
        raise HTTPException(status_code=400, detail="Study must be in ORDERED status")
    
    updated = await service.start_exam(db, study, user.id)
    return RadStudyRead.model_validate(updated)


@router.post("/studies/{study_id}/complete", response_model=RadStudyRead)
async def complete_exam(
    study_id: UUID,
    study_uid: Optional[str] = None,
    pacs_url: Optional[str] = None,
    num_images: Optional[int] = None,
    dose_area_product: Optional[float] = None,
    effective_dose: Optional[float] = None,
    user: User = Depends(require_radiologist),
    db: AsyncSession = Depends(get_session)
):
    """Mark exam as completed with DICOM/PACS info."""
    study = await service.get_study(db, user.tenant_id, study_id)
    if not study:
        raise HTTPException(status_code=404, detail="Study not found")
    
    if study.status != StudyStatus.IN_PROGRESS:
        raise HTTPException(status_code=400, detail="Study must be in progress")
    
    updated = await service.complete_exam(
        db, study, study_uid, pacs_url, num_images,
        dose_area_product, effective_dose
    )
    return RadStudyRead.model_validate(updated)


# =============================================================================
# REPORTING
# =============================================================================

@router.post("/studies/{study_id}/report", response_model=RadStudyRead)
async def add_report(
    study_id: UUID,
    data: RadReportCreate,
    user: User = Depends(require_radiologist),
    db: AsyncSession = Depends(get_session)
):
    """Add radiology report."""
    study = await service.get_study(db, user.tenant_id, study_id)
    if not study:
        raise HTTPException(status_code=404, detail="Study not found")
    
    if study.status != StudyStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Exam must be completed before reporting")
    
    updated = await service.add_report(db, study, user.id, data)
    return RadStudyRead.model_validate(updated)


@router.post("/studies/{study_id}/communicate-critical", response_model=RadStudyRead)
async def communicate_critical_finding(
    study_id: UUID,
    data: CriticalFindingCommunication,
    user: User = Depends(require_radiologist),
    db: AsyncSession = Depends(get_session)
):
    """Document critical finding communication."""
    study = await service.get_study(db, user.tenant_id, study_id)
    if not study:
        raise HTTPException(status_code=404, detail="Study not found")
    
    if not study.has_critical_findings:
        raise HTTPException(status_code=400, detail="Study has no critical findings")
    
    updated = await service.communicate_critical_finding(db, study, data)
    return RadStudyRead.model_validate(updated)


@router.post("/studies/{study_id}/finalize", response_model=RadStudyRead)
async def finalize_study(
    study_id: UUID,
    user: User = Depends(require_radiologist),
    db: AsyncSession = Depends(get_session)
):
    """Finalize the study report."""
    study = await service.get_study(db, user.tenant_id, study_id)
    if not study:
        raise HTTPException(status_code=404, detail="Study not found")
    
    try:
        updated = await service.finalize_study(db, study)
        return RadStudyRead.model_validate(updated)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# =============================================================================
# DASHBOARD
# =============================================================================

@router.get("/dashboard", response_model=RadiologyDashboard)
async def get_radiology_dashboard(
    user: User = Depends(require_radiologist),
    db: AsyncSession = Depends(get_session)
):
    """Get radiology dashboard summary."""
    return await service.get_radiology_dashboard(db, user.tenant_id)
