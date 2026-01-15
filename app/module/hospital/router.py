"""
HOSPIGLOBAL - Hospital Router
==============================
API endpoints for hospital inpatient management.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from uuid import UUID
from datetime import datetime

from app.core.database import get_session
from app.module.auth.models import User, UserRole
from app.module.auth.dependencies import get_current_user, RoleChecker, require_role
from app.module.hospital.models import BedStatus, AdmissionType
from app.module.hospital.schemas import (
    BedCreate, BedUpdate, BedRead, BedListResponse,
    AdmissionCreate, AdmissionUpdate, DischargeCreate,
    AdmissionRead, AdmissionSummary, AdmissionListResponse,
    BedAssignmentCreate, BedTransferCreate, BedAssignmentRead,
    HospitalDashboard
)
from app.module.hospital import service


router = APIRouter(
    prefix="/hospital",
    tags=["Hospital"],
    responses={404: {"description": "Not found"}}
)


# Role checkers
require_nurse = RoleChecker([UserRole.NURSE])
require_medical = RoleChecker([UserRole.DOCTOR, UserRole.NURSE])
require_admission_staff = RoleChecker([UserRole.DOCTOR, UserRole.NURSE, UserRole.RECEPTIONIST])


# =============================================================================
# BEDS
# =============================================================================

@router.get("/beds", response_model=BedListResponse)
async def list_beds(
    location_id: Optional[UUID] = None,
    status: Optional[BedStatus] = None,
    user: User = Depends(require_medical),
    db: AsyncSession = Depends(get_session)
):
    """List beds with filtering."""
    beds = await service.list_beds(
        db, user.tenant_id,
        location_id=location_id, status=status
    )
    
    return BedListResponse(
        items=[BedRead.model_validate(b) for b in beds],
        total=len(beds)
    )


@router.get("/beds/available", response_model=List[BedRead])
async def get_available_beds(
    location_id: Optional[UUID] = None,
    user: User = Depends(require_admission_staff),
    db: AsyncSession = Depends(get_session)
):
    """Get available beds."""
    beds = await service.get_available_beds(db, user.tenant_id, location_id)
    return [BedRead.model_validate(b) for b in beds]


@router.post("/beds", response_model=BedRead, status_code=status.HTTP_201_CREATED)
async def create_bed(
    data: BedCreate,
    user: User = Depends(require_role(UserRole.TENANT_ADMIN)),
    db: AsyncSession = Depends(get_session)
):
    """Create a bed (admin only)."""
    bed = await service.create_bed(db, user.tenant_id, data)
    return BedRead.model_validate(bed)


@router.get("/beds/{bed_id}", response_model=BedRead)
async def get_bed(
    bed_id: UUID,
    user: User = Depends(require_medical),
    db: AsyncSession = Depends(get_session)
):
    """Get bed details."""
    bed = await service.get_bed(db, user.tenant_id, bed_id)
    if not bed:
        raise HTTPException(status_code=404, detail="Bed not found")
    return BedRead.model_validate(bed)


@router.patch("/beds/{bed_id}", response_model=BedRead)
async def update_bed(
    bed_id: UUID,
    data: BedUpdate,
    user: User = Depends(require_nurse),
    db: AsyncSession = Depends(get_session)
):
    """Update bed (status, notes, etc.)."""
    bed = await service.get_bed(db, user.tenant_id, bed_id)
    if not bed:
        raise HTTPException(status_code=404, detail="Bed not found")
    
    updated = await service.update_bed(db, bed, data)
    return BedRead.model_validate(updated)


# =============================================================================
# ADMISSIONS
# =============================================================================

@router.get("/admissions", response_model=AdmissionListResponse)
async def list_admissions(
    patient_id: Optional[UUID] = None,
    department_id: Optional[UUID] = None,
    active_only: bool = True,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    user: User = Depends(require_medical),
    db: AsyncSession = Depends(get_session)
):
    """List admissions."""
    skip = (page - 1) * per_page
    admissions, total = await service.list_admissions(
        db, user.tenant_id,
        patient_id=patient_id, department_id=department_id,
        active_only=active_only,
        skip=skip, limit=per_page
    )
    
    items = [
        AdmissionSummary(
            id=a.id,
            human_id=a.human_id,
            admission_type=a.admission_type,
            admitted_at=a.admitted_at,
            is_active=a.is_active
        )
        for a in admissions
    ]
    
    return AdmissionListResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page
    )


@router.post("/admissions", response_model=AdmissionRead, status_code=status.HTTP_201_CREATED)
async def create_admission(
    data: AdmissionCreate,
    user: User = Depends(require_admission_staff),
    db: AsyncSession = Depends(get_session)
):
    """Admit a patient."""
    admission = await service.create_admission(db, user.tenant_id, data)
    return AdmissionRead.model_validate(admission)


@router.get("/admissions/{admission_id}", response_model=AdmissionRead)
async def get_admission(
    admission_id: UUID,
    user: User = Depends(require_medical),
    db: AsyncSession = Depends(get_session)
):
    """Get admission details."""
    admission = await service.get_admission(db, user.tenant_id, admission_id)
    if not admission:
        raise HTTPException(status_code=404, detail="Admission not found")
    return AdmissionRead.model_validate(admission)


@router.patch("/admissions/{admission_id}", response_model=AdmissionRead)
async def update_admission(
    admission_id: UUID,
    data: AdmissionUpdate,
    user: User = Depends(require_medical),
    db: AsyncSession = Depends(get_session)
):
    """Update admission details."""
    admission = await service.get_admission(db, user.tenant_id, admission_id)
    if not admission:
        raise HTTPException(status_code=404, detail="Admission not found")
    
    updated = await service.update_admission(db, admission, data)
    return AdmissionRead.model_validate(updated)


@router.post("/admissions/{admission_id}/discharge", response_model=AdmissionRead)
async def discharge_patient(
    admission_id: UUID,
    data: DischargeCreate,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """Discharge a patient (doctors only)."""
    admission = await service.get_admission(db, user.tenant_id, admission_id)
    if not admission:
        raise HTTPException(status_code=404, detail="Admission not found")
    if not admission.is_active:
        raise HTTPException(status_code=400, detail="Patient already discharged")
    
    updated = await service.discharge_patient(db, admission, data)
    return AdmissionRead.model_validate(updated)


# =============================================================================
# BED ASSIGNMENTS
# =============================================================================

@router.post("/admissions/{admission_id}/assign-bed", response_model=BedAssignmentRead)
async def assign_bed(
    admission_id: UUID,
    data: BedAssignmentCreate,
    user: User = Depends(require_nurse),
    db: AsyncSession = Depends(get_session)
):
    """Assign a bed to an admission."""
    admission = await service.get_admission(db, user.tenant_id, admission_id)
    if not admission:
        raise HTTPException(status_code=404, detail="Admission not found")
    
    try:
        assignment = await service.assign_bed(
            db, user.tenant_id, admission_id, user.id, data
        )
        return BedAssignmentRead.model_validate(assignment)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/admissions/{admission_id}/transfer", response_model=BedAssignmentRead)
async def transfer_bed(
    admission_id: UUID,
    data: BedTransferCreate,
    user: User = Depends(require_nurse),
    db: AsyncSession = Depends(get_session)
):
    """Transfer patient to a new bed."""
    admission = await service.get_admission(db, user.tenant_id, admission_id)
    if not admission:
        raise HTTPException(status_code=404, detail="Admission not found")
    
    try:
        assignment = await service.transfer_bed(
            db, user.tenant_id, admission_id, user.id, data
        )
        return BedAssignmentRead.model_validate(assignment)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/admissions/{admission_id}/bed-history", response_model=List[BedAssignmentRead])
async def get_bed_history(
    admission_id: UUID,
    user: User = Depends(require_medical),
    db: AsyncSession = Depends(get_session)
):
    """Get bed assignment history for an admission."""
    history = await service.get_admission_history(db, admission_id)
    return [BedAssignmentRead.model_validate(a) for a in history]


# =============================================================================
# DASHBOARD
# =============================================================================

@router.get("/dashboard", response_model=HospitalDashboard)
async def get_hospital_dashboard(
    user: User = Depends(require_medical),
    db: AsyncSession = Depends(get_session)
):
    """Get hospital dashboard summary."""
    return await service.get_hospital_dashboard(db, user.tenant_id)
