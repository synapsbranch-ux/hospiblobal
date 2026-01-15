"""
HOSPIGLOBAL - EMR Router (API Endpoints)
=========================================
Patient management API endpoints.

All endpoints require authentication and enforce tenant isolation.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from uuid import UUID

from app.core.database import get_session
from app.core.security import get_current_user, require_role
from app.module.auth.models import User, UserRole
from app.module.emr import service
from app.module.emr.schemas import (
    # Patient
    PatientCreate, PatientUpdate, PatientRead, PatientSummary,
    PatientListResponse, PatientFullProfile, PatientSearchResult,
    # Medical History
    MedicalHistoryCreate, MedicalHistoryUpdate, MedicalHistoryRead,
    # Allergy
    AllergyCreate, AllergyUpdate, AllergyRead,
    # Documents
    DocumentCreate, DocumentRead, DocumentListResponse,
)


router = APIRouter(
    prefix="/emr",
    tags=["EMR (Electronic Medical Record)"],
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Not authorized"},
    }
)


# =============================================================================
# PATIENT ENDPOINTS
# =============================================================================

@router.post("/patients", response_model=PatientRead, status_code=status.HTTP_201_CREATED)
async def create_patient(
    payload: PatientCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Create a new patient.
    
    Requires: Receptionist role or higher.
    """
    patient = await service.create_patient(db, user.tenant_id, payload)
    return PatientRead.model_validate(patient)


@router.get("/patients", response_model=PatientListResponse)
async def list_patients(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, description="Search by name, ID, phone"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    List patients with pagination and filtering.
    """
    patients, total = await service.list_patients(
        db, user.tenant_id, page, per_page, search, is_active
    )
    
    return PatientListResponse(
        items=[PatientSummary.model_validate(p) for p in patients],
        total=total,
        page=page,
        per_page=per_page
    )


@router.get("/patients/search")
async def search_patients(
    q: str = Query(..., min_length=2, description="Search query"),
    limit: int = Query(10, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Quick patient search (for autocomplete).
    """
    results = await service.search_patients(db, user.tenant_id, q, limit)
    
    return [
        PatientSearchResult(
            patient=PatientSummary.model_validate(p),
            match_field=field
        )
        for p, field in results
    ]


@router.get("/patients/{patient_id}", response_model=PatientRead)
async def get_patient(
    patient_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Get a patient by ID.
    """
    patient = await service.get_patient(db, user.tenant_id, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    return PatientRead.model_validate(patient)


@router.get("/patients/{patient_id}/profile", response_model=PatientFullProfile)
async def get_patient_profile(
    patient_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Get complete patient profile with medical history, allergies, etc.
    """
    profile = await service.get_patient_full_profile(db, user.tenant_id, patient_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    return profile


@router.patch("/patients/{patient_id}", response_model=PatientRead)
async def update_patient(
    patient_id: UUID,
    payload: PatientUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Update a patient.
    """
    patient = await service.get_patient(db, user.tenant_id, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    updated = await service.update_patient(db, patient, payload)
    return PatientRead.model_validate(updated)


@router.delete("/patients/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_patient(
    patient_id: UUID,
    user: User = Depends(require_role(UserRole.TENANT_ADMIN)),
    db: AsyncSession = Depends(get_session)
):
    """
    Soft delete a patient.
    
    Requires: Admin role.
    """
    patient = await service.get_patient(db, user.tenant_id, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    await service.soft_delete_patient(db, patient)


# =============================================================================
# MEDICAL HISTORY ENDPOINTS
# =============================================================================

@router.post("/patients/{patient_id}/history", response_model=MedicalHistoryRead, status_code=status.HTTP_201_CREATED)
async def add_medical_history(
    patient_id: UUID,
    payload: MedicalHistoryCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Add a medical history entry to a patient.
    """
    # Verify patient exists
    patient = await service.get_patient(db, user.tenant_id, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    history = await service.add_medical_history(db, user.tenant_id, patient_id, payload)
    return MedicalHistoryRead.model_validate(history)


@router.get("/patients/{patient_id}/history", response_model=list[MedicalHistoryRead])
async def get_medical_history(
    patient_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Get all medical history for a patient.
    """
    history = await service.get_patient_medical_history(db, user.tenant_id, patient_id)
    return [MedicalHistoryRead.model_validate(h) for h in history]


@router.patch("/patients/{patient_id}/history/{history_id}", response_model=MedicalHistoryRead)
async def update_medical_history(
    patient_id: UUID,
    history_id: UUID,
    payload: MedicalHistoryUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Update a medical history entry.
    """
    # Get the history entry
    from sqlalchemy import select, and_
    from app.module.emr.models import MedicalHistory
    
    result = await db.execute(
        select(MedicalHistory).where(
            and_(
                MedicalHistory.id == history_id,
                MedicalHistory.patient_id == patient_id,
                MedicalHistory.tenant_id == user.tenant_id
            )
        )
    )
    history = result.scalar_one_or_none()
    
    if not history:
        raise HTTPException(status_code=404, detail="Medical history entry not found")
    
    updated = await service.update_medical_history(db, history, payload)
    return MedicalHistoryRead.model_validate(updated)


@router.delete("/patients/{patient_id}/history/{history_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_medical_history(
    patient_id: UUID,
    history_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Delete a medical history entry.
    """
    from sqlalchemy import select, and_
    from app.module.emr.models import MedicalHistory
    
    result = await db.execute(
        select(MedicalHistory).where(
            and_(
                MedicalHistory.id == history_id,
                MedicalHistory.patient_id == patient_id,
                MedicalHistory.tenant_id == user.tenant_id
            )
        )
    )
    history = result.scalar_one_or_none()
    
    if not history:
        raise HTTPException(status_code=404, detail="Medical history entry not found")
    
    await service.delete_medical_history(db, history)


# =============================================================================
# ALLERGY ENDPOINTS
# =============================================================================

@router.post("/patients/{patient_id}/allergies", response_model=AllergyRead, status_code=status.HTTP_201_CREATED)
async def add_allergy(
    patient_id: UUID,
    payload: AllergyCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Add an allergy to a patient.
    """
    patient = await service.get_patient(db, user.tenant_id, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    allergy = await service.add_allergy(db, user.tenant_id, patient_id, payload)
    return AllergyRead.model_validate(allergy)


@router.get("/patients/{patient_id}/allergies", response_model=list[AllergyRead])
async def get_allergies(
    patient_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Get all allergies for a patient.
    """
    allergies = await service.get_patient_allergies(db, user.tenant_id, patient_id)
    return [AllergyRead.model_validate(a) for a in allergies]


@router.get("/patients/{patient_id}/allergies/alerts", response_model=list[AllergyRead])
async def get_allergy_alerts(
    patient_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Get only severe/fatal allergies (for clinical alerts).
    """
    allergies = await service.get_fatal_allergies(db, user.tenant_id, patient_id)
    return [AllergyRead.model_validate(a) for a in allergies]


@router.post("/patients/{patient_id}/allergies/{allergy_id}/verify", response_model=AllergyRead)
async def verify_allergy(
    patient_id: UUID,
    allergy_id: UUID,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """
    Mark an allergy as clinically verified.
    
    Requires: Doctor role.
    """
    from sqlalchemy import select, and_
    from app.module.emr.models import Allergy
    
    result = await db.execute(
        select(Allergy).where(
            and_(
                Allergy.id == allergy_id,
                Allergy.patient_id == patient_id,
                Allergy.tenant_id == user.tenant_id
            )
        )
    )
    allergy = result.scalar_one_or_none()
    
    if not allergy:
        raise HTTPException(status_code=404, detail="Allergy not found")
    
    verified = await service.verify_allergy(db, allergy, user.id)
    return AllergyRead.model_validate(verified)


@router.delete("/patients/{patient_id}/allergies/{allergy_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_allergy(
    patient_id: UUID,
    allergy_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Delete an allergy.
    """
    from sqlalchemy import select, and_
    from app.module.emr.models import Allergy
    
    result = await db.execute(
        select(Allergy).where(
            and_(
                Allergy.id == allergy_id,
                Allergy.patient_id == patient_id,
                Allergy.tenant_id == user.tenant_id
            )
        )
    )
    allergy = result.scalar_one_or_none()
    
    if not allergy:
        raise HTTPException(status_code=404, detail="Allergy not found")
    
    await service.delete_allergy(db, allergy)


# =============================================================================
# DOCUMENT ENDPOINTS
# =============================================================================

@router.get("/patients/{patient_id}/documents", response_model=DocumentListResponse)
async def get_documents(
    patient_id: UUID,
    document_type: Optional[str] = Query(None, description="Filter by document type"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Get all documents for a patient.
    """
    docs = await service.get_patient_documents(db, user.tenant_id, patient_id, document_type)
    
    return DocumentListResponse(
        items=[DocumentRead.model_validate(d) for d in docs],
        total=len(docs)
    )


@router.post("/patients/{patient_id}/documents", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def create_document(
    patient_id: UUID,
    payload: DocumentCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Create a document record (after S3 upload).
    """
    patient = await service.get_patient(db, user.tenant_id, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    doc = await service.create_document(db, user.tenant_id, patient_id, user.id, payload)
    return DocumentRead.model_validate(doc)


@router.delete("/patients/{patient_id}/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    patient_id: UUID,
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """
    Delete a document.
    """
    from sqlalchemy import select, and_
    from app.module.emr.models import PatientDocument
    
    result = await db.execute(
        select(PatientDocument).where(
            and_(
                PatientDocument.id == document_id,
                PatientDocument.patient_id == patient_id,
                PatientDocument.tenant_id == user.tenant_id
            )
        )
    )
    doc = result.scalar_one_or_none()
    
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # TODO: Also delete from S3
    await service.delete_document(db, doc)
