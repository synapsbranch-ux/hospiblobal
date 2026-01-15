"""
HOSPIGLOBAL - Clinical Router (API Endpoints)
===============================================
Clinical operations API: Appointments, Encounters, Notes, Vitals, Diagnoses, Prescriptions.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from datetime import date
from uuid import UUID

from app.core.database import get_session
from app.core.security import get_current_user, require_role
from app.module.auth.models import User, UserRole
from app.module.clinical import service
from app.module.clinical.models import AppointmentStatus, EncounterStatus
from app.module.clinical.schemas import (
    # Appointments
    AppointmentCreate, AppointmentUpdate, AppointmentCancel,
    AppointmentRead, AppointmentListResponse,
    # Encounters
    EncounterCreate, EncounterUpdate, EncounterRead, EncounterSummary,
    EncounterListResponse, EncounterFull,
    # Clinical Notes
    ClinicalNoteCreate, ClinicalNoteUpdate, ClinicalNoteRead,
    # Vitals
    VitalsCreate, VitalsUpdate, VitalsRead,
    # Diagnoses
    DiagnosisCreate, DiagnosisRead,
    # Prescriptions
    PrescriptionCreate, PrescriptionDispense, PrescriptionRead,
)


router = APIRouter(
    prefix="/clinical",
    tags=["Clinical"],
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Not authorized"},
    }
)


# =============================================================================
# APPOINTMENT ENDPOINTS
# =============================================================================

@router.post("/appointments", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED)
async def create_appointment(
    payload: AppointmentCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Create a new appointment."""
    appointment = await service.create_appointment(db, user.tenant_id, payload)
    return AppointmentRead.model_validate(appointment)


@router.get("/appointments", response_model=AppointmentListResponse)
async def list_appointments(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    doctor_id: Optional[UUID] = Query(None),
    patient_id: Optional[UUID] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    status: Optional[AppointmentStatus] = Query(None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """List appointments with filtering."""
    appointments, total = await service.list_appointments(
        db, user.tenant_id, page, per_page,
        doctor_id, patient_id, date_from, date_to, status
    )
    
    return AppointmentListResponse(
        items=[AppointmentRead.model_validate(a) for a in appointments],
        total=total,
        page=page,
        per_page=per_page
    )


@router.get("/appointments/my-schedule")
async def get_my_schedule(
    target_date: date = Query(..., description="Date to get schedule for"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get current doctor's schedule for a date."""
    appointments = await service.get_doctor_schedule(db, user.tenant_id, user.id, target_date)
    return [AppointmentRead.model_validate(a) for a in appointments]


@router.get("/appointments/{appointment_id}", response_model=AppointmentRead)
async def get_appointment(
    appointment_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get an appointment by ID."""
    appointment = await service.get_appointment(db, user.tenant_id, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    return AppointmentRead.model_validate(appointment)


@router.patch("/appointments/{appointment_id}", response_model=AppointmentRead)
async def update_appointment(
    appointment_id: UUID,
    payload: AppointmentUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Update an appointment."""
    appointment = await service.get_appointment(db, user.tenant_id, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    
    if appointment.status in [AppointmentStatus.COMPLETED, AppointmentStatus.CANCELLED]:
        raise HTTPException(status_code=400, detail="Cannot update completed or cancelled appointment")
    
    updated = await service.update_appointment(db, appointment, payload)
    return AppointmentRead.model_validate(updated)


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentRead)
async def cancel_appointment(
    appointment_id: UUID,
    payload: AppointmentCancel,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Cancel an appointment."""
    appointment = await service.get_appointment(db, user.tenant_id, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    
    if appointment.status == AppointmentStatus.CANCELLED:
        raise HTTPException(status_code=400, detail="Appointment already cancelled")
    
    cancelled = await service.cancel_appointment(db, appointment, payload.reason)
    return AppointmentRead.model_validate(cancelled)


@router.post("/appointments/{appointment_id}/check-in", response_model=AppointmentRead)
async def check_in_appointment(
    appointment_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Check in a patient (mark as arrived)."""
    appointment = await service.get_appointment(db, user.tenant_id, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    
    updated = await service.update_appointment_status(db, appointment, AppointmentStatus.ARRIVED)
    return AppointmentRead.model_validate(updated)


@router.post("/appointments/{appointment_id}/start", response_model=EncounterRead)
async def start_appointment(
    appointment_id: UUID,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """Start an appointment (create encounter)."""
    appointment = await service.get_appointment(db, user.tenant_id, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    
    if appointment.status not in [AppointmentStatus.ARRIVED, AppointmentStatus.CONFIRMED, AppointmentStatus.SCHEDULED]:
        raise HTTPException(status_code=400, detail=f"Cannot start appointment with status {appointment.status}")
    
    # Create encounter from appointment
    encounter_data = EncounterCreate(
        patient_id=appointment.patient_id,
        doctor_id=appointment.doctor_id,
        location_id=appointment.location_id,
        appointment_id=appointment.id,
        chief_complaint=appointment.reason
    )
    
    encounter = await service.create_encounter(db, user.tenant_id, user.id, encounter_data)
    return EncounterRead.model_validate(encounter)


# =============================================================================
# ENCOUNTER ENDPOINTS
# =============================================================================

@router.post("/encounters", response_model=EncounterRead, status_code=status.HTTP_201_CREATED)
async def create_encounter(
    payload: EncounterCreate,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """Create a new encounter (walk-in or direct)."""
    encounter = await service.create_encounter(db, user.tenant_id, user.id, payload)
    return EncounterRead.model_validate(encounter)


@router.get("/encounters", response_model=EncounterListResponse)
async def list_encounters(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    doctor_id: Optional[UUID] = Query(None),
    patient_id: Optional[UUID] = Query(None),
    status: Optional[EncounterStatus] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """List encounters with filtering."""
    encounters, total = await service.list_encounters(
        db, user.tenant_id, page, per_page,
        doctor_id, patient_id, status, date_from, date_to
    )
    
    return EncounterListResponse(
        items=[EncounterSummary(
            id=e.id,
            patient_id=e.patient_id,
            patient_name="",  # TODO: Join patient
            patient_human_id="",
            doctor_id=e.doctor_id,
            doctor_name="",  # TODO: Join user
            encounter_type=e.encounter_type,
            status=e.status,
            start_time=e.start_time,
            chief_complaint=e.chief_complaint,
        ) for e in encounters],
        total=total,
        page=page,
        per_page=per_page
    )


@router.get("/encounters/{encounter_id}", response_model=EncounterRead)
async def get_encounter(
    encounter_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get an encounter by ID."""
    encounter = await service.get_encounter(db, user.tenant_id, encounter_id)
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    return EncounterRead.model_validate(encounter)


@router.get("/encounters/{encounter_id}/full", response_model=EncounterFull)
async def get_encounter_full(
    encounter_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get encounter with all clinical data."""
    encounter = await service.get_encounter(db, user.tenant_id, encounter_id, with_relations=True)
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    
    return EncounterFull(
        encounter=EncounterRead.model_validate(encounter),
        clinical_note=ClinicalNoteRead.model_validate(encounter.clinical_note) if encounter.clinical_note else None,
        vitals=VitalsRead.model_validate(encounter.vitals) if encounter.vitals else None,
        diagnoses=[DiagnosisRead.model_validate(d) for d in encounter.diagnoses],
        prescriptions=[PrescriptionRead.model_validate(p) for p in encounter.prescriptions],
    )


@router.post("/encounters/{encounter_id}/finalize", response_model=EncounterRead)
async def finalize_encounter(
    encounter_id: UUID,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """Finalize an encounter (lock for editing)."""
    encounter = await service.get_encounter(db, user.tenant_id, encounter_id)
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    
    if encounter.status != EncounterStatus.IN_PROGRESS:
        raise HTTPException(status_code=400, detail="Only in-progress encounters can be finalized")
    
    finalized = await service.finalize_encounter(db, encounter, user.id)
    return EncounterRead.model_validate(finalized)


# =============================================================================
# CLINICAL NOTES ENDPOINTS
# =============================================================================

@router.put("/encounters/{encounter_id}/notes", response_model=ClinicalNoteRead)
async def save_clinical_notes(
    encounter_id: UUID,
    payload: ClinicalNoteCreate,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """Create or update clinical notes for an encounter."""
    encounter = await service.get_encounter(db, user.tenant_id, encounter_id)
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    
    if encounter.status == EncounterStatus.FINALIZED:
        raise HTTPException(status_code=400, detail="Cannot modify finalized encounter")
    
    note = await service.create_or_update_clinical_note(db, user.tenant_id, encounter_id, payload)
    return ClinicalNoteRead.model_validate(note)


@router.get("/encounters/{encounter_id}/notes", response_model=ClinicalNoteRead)
async def get_clinical_notes(
    encounter_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get clinical notes for an encounter."""
    note = await service.get_clinical_note(db, user.tenant_id, encounter_id)
    if not note:
        raise HTTPException(status_code=404, detail="Clinical notes not found")
    return ClinicalNoteRead.model_validate(note)


# =============================================================================
# VITALS ENDPOINTS
# =============================================================================

@router.put("/encounters/{encounter_id}/vitals", response_model=VitalsRead)
async def record_vitals(
    encounter_id: UUID,
    payload: VitalsCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Record or update vitals for an encounter."""
    encounter = await service.get_encounter(db, user.tenant_id, encounter_id)
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    
    if encounter.status == EncounterStatus.FINALIZED:
        raise HTTPException(status_code=400, detail="Cannot modify finalized encounter")
    
    vitals = await service.record_vitals(db, user.tenant_id, encounter_id, user.id, payload)
    
    # Add alert flags
    result = VitalsRead.model_validate(vitals)
    result.is_fever = (vitals.temperature_c or 0) > 38
    result.is_hypertensive = (vitals.systolic_bp or 0) > 140 or (vitals.diastolic_bp or 0) > 90
    result.is_hypoxic = (vitals.spo2 or 100) < 95
    
    return result


@router.get("/encounters/{encounter_id}/vitals", response_model=VitalsRead)
async def get_vitals(
    encounter_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get vitals for an encounter."""
    vitals = await service.get_vitals(db, user.tenant_id, encounter_id)
    if not vitals:
        raise HTTPException(status_code=404, detail="Vitals not recorded")
    return VitalsRead.model_validate(vitals)


# =============================================================================
# DIAGNOSIS ENDPOINTS
# =============================================================================

@router.post("/encounters/{encounter_id}/diagnoses", response_model=DiagnosisRead, status_code=status.HTTP_201_CREATED)
async def add_diagnosis(
    encounter_id: UUID,
    payload: DiagnosisCreate,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """Add a diagnosis to an encounter."""
    encounter = await service.get_encounter(db, user.tenant_id, encounter_id)
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    
    if encounter.status == EncounterStatus.FINALIZED:
        raise HTTPException(status_code=400, detail="Cannot modify finalized encounter")
    
    diagnosis = await service.add_diagnosis(db, user.tenant_id, encounter_id, payload)
    return DiagnosisRead.model_validate(diagnosis)


@router.get("/encounters/{encounter_id}/diagnoses", response_model=list[DiagnosisRead])
async def get_diagnoses(
    encounter_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get all diagnoses for an encounter."""
    diagnoses = await service.get_encounter_diagnoses(db, user.tenant_id, encounter_id)
    return [DiagnosisRead.model_validate(d) for d in diagnoses]


@router.delete("/encounters/{encounter_id}/diagnoses/{diagnosis_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_diagnosis(
    encounter_id: UUID,
    diagnosis_id: UUID,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """Delete a diagnosis."""
    from sqlalchemy import select, and_
    from app.module.clinical.models import Diagnosis
    
    result = await db.execute(
        select(Diagnosis).where(
            and_(
                Diagnosis.id == diagnosis_id,
                Diagnosis.encounter_id == encounter_id,
                Diagnosis.tenant_id == user.tenant_id
            )
        )
    )
    diagnosis = result.scalar_one_or_none()
    
    if not diagnosis:
        raise HTTPException(status_code=404, detail="Diagnosis not found")
    
    await service.delete_diagnosis(db, diagnosis)


# =============================================================================
# PRESCRIPTION ENDPOINTS
# =============================================================================

@router.post("/encounters/{encounter_id}/prescriptions", response_model=PrescriptionRead, status_code=status.HTTP_201_CREATED)
async def add_prescription(
    encounter_id: UUID,
    payload: PrescriptionCreate,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """Add a prescription to an encounter."""
    encounter = await service.get_encounter(db, user.tenant_id, encounter_id)
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    
    if encounter.status == EncounterStatus.FINALIZED:
        raise HTTPException(status_code=400, detail="Cannot modify finalized encounter")
    
    # TODO: Check for drug interactions with patient allergies
    
    prescription = await service.add_prescription(db, user.tenant_id, encounter_id, payload)
    return PrescriptionRead.model_validate(prescription)


@router.get("/encounters/{encounter_id}/prescriptions", response_model=list[PrescriptionRead])
async def get_prescriptions(
    encounter_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get all prescriptions for an encounter."""
    prescriptions = await service.get_encounter_prescriptions(db, user.tenant_id, encounter_id)
    return [PrescriptionRead.model_validate(p) for p in prescriptions]


@router.post("/encounters/{encounter_id}/prescriptions/{prescription_id}/dispense", response_model=PrescriptionRead)
async def dispense_prescription(
    encounter_id: UUID,
    prescription_id: UUID,
    payload: PrescriptionDispense,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Mark a prescription as dispensed."""
    from sqlalchemy import select, and_
    from app.module.clinical.models import Prescription
    
    result = await db.execute(
        select(Prescription).where(
            and_(
                Prescription.id == prescription_id,
                Prescription.encounter_id == encounter_id,
                Prescription.tenant_id == user.tenant_id
            )
        )
    )
    prescription = result.scalar_one_or_none()
    
    if not prescription:
        raise HTTPException(status_code=404, detail="Prescription not found")
    
    if prescription.dispensed:
        raise HTTPException(status_code=400, detail="Prescription already dispensed")
    
    dispensed = await service.dispense_prescription(db, prescription, user.id, payload.quantity)
    return PrescriptionRead.model_validate(dispensed)


@router.delete("/encounters/{encounter_id}/prescriptions/{prescription_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_prescription(
    encounter_id: UUID,
    prescription_id: UUID,
    user: User = Depends(require_role(UserRole.DOCTOR)),
    db: AsyncSession = Depends(get_session)
):
    """Delete a prescription."""
    from sqlalchemy import select, and_
    from app.module.clinical.models import Prescription
    
    result = await db.execute(
        select(Prescription).where(
            and_(
                Prescription.id == prescription_id,
                Prescription.encounter_id == encounter_id,
                Prescription.tenant_id == user.tenant_id
            )
        )
    )
    prescription = result.scalar_one_or_none()
    
    if not prescription:
        raise HTTPException(status_code=404, detail="Prescription not found")
    
    if prescription.dispensed:
        raise HTTPException(status_code=400, detail="Cannot delete dispensed prescription")
    
    await service.delete_prescription(db, prescription)


# =============================================================================
# PATIENT ENCOUNTER HISTORY
# =============================================================================

@router.get("/patients/{patient_id}/encounters", response_model=list[EncounterRead])
async def get_patient_encounters(
    patient_id: UUID,
    limit: int = Query(10, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get encounter history for a patient."""
    encounters = await service.get_patient_encounter_history(db, user.tenant_id, patient_id, limit)
    return [EncounterRead.model_validate(e) for e in encounters]
