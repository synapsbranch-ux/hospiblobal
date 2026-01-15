"""
HOSPIGLOBAL - Clinical Service Layer
======================================
Business logic for clinical operations.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import selectinload
from typing import Optional, List, Tuple
from datetime import datetime, date, timedelta
from uuid import UUID

from app.module.clinical.models import (
    Appointment, AppointmentStatus, AppointmentSource,
    Encounter, EncounterStatus, EncounterType,
    ClinicalNote, Vitals, Diagnosis, Prescription, DiagnosisType
)
from app.module.emr.models import Allergy
from app.module.clinical.schemas import (
    AppointmentCreate, AppointmentUpdate, AppointmentCancel,
    EncounterCreate, EncounterUpdate,
    ClinicalNoteCreate, ClinicalNoteUpdate,
    VitalsCreate, VitalsUpdate,
    DiagnosisCreate, PrescriptionCreate, PrescriptionDispense,
)


# =============================================================================
# APPOINTMENT CRUD
# =============================================================================

async def create_appointment(
    db: AsyncSession,
    tenant_id: UUID,
    data: AppointmentCreate
) -> Appointment:
    """Create a new appointment."""
    
    appointment = Appointment(
        tenant_id=tenant_id,
        patient_id=data.patient_id,
        doctor_id=data.doctor_id,
        location_id=data.location_id,
        scheduled_at=data.scheduled_at,
        duration_minutes=data.duration_minutes,
        source=data.source,
        reason=data.reason,
        notes=data.notes,
    )
    
    db.add(appointment)
    await db.commit()
    await db.refresh(appointment)
    
    return appointment


async def get_appointment(
    db: AsyncSession,
    tenant_id: UUID,
    appointment_id: UUID
) -> Optional[Appointment]:
    """Get an appointment by ID."""
    result = await db.execute(
        select(Appointment).where(
            and_(
                Appointment.id == appointment_id,
                Appointment.tenant_id == tenant_id
            )
        )
    )
    return result.scalar_one_or_none()


async def update_appointment(
    db: AsyncSession,
    appointment: Appointment,
    data: AppointmentUpdate
) -> Appointment:
    """Update an appointment."""
    
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(appointment, field, value)
    
    appointment.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(appointment)
    
    return appointment


async def cancel_appointment(
    db: AsyncSession,
    appointment: Appointment,
    reason: str
) -> Appointment:
    """Cancel an appointment."""
    appointment.status = AppointmentStatus.CANCELLED
    appointment.cancelled_at = datetime.utcnow()
    appointment.cancellation_reason = reason
    appointment.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(appointment)
    
    return appointment


async def update_appointment_status(
    db: AsyncSession,
    appointment: Appointment,
    status: AppointmentStatus
) -> Appointment:
    """Update appointment status."""
    appointment.status = status
    appointment.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(appointment)
    
    return appointment


async def list_appointments(
    db: AsyncSession,
    tenant_id: UUID,
    page: int = 1,
    per_page: int = 20,
    doctor_id: Optional[UUID] = None,
    patient_id: Optional[UUID] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    status: Optional[AppointmentStatus] = None
) -> Tuple[List[Appointment], int]:
    """List appointments with filtering."""
    
    query = select(Appointment).where(Appointment.tenant_id == tenant_id)
    
    if doctor_id:
        query = query.where(Appointment.doctor_id == doctor_id)
    if patient_id:
        query = query.where(Appointment.patient_id == patient_id)
    if date_from:
        query = query.where(Appointment.scheduled_at >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        query = query.where(Appointment.scheduled_at <= datetime.combine(date_to, datetime.max.time()))
    if status:
        query = query.where(Appointment.status == status)
    
    # Count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()
    
    # Paginate
    query = query.order_by(Appointment.scheduled_at.asc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    
    result = await db.execute(query)
    appointments = result.scalars().all()
    
    return list(appointments), total


async def get_doctor_schedule(
    db: AsyncSession,
    tenant_id: UUID,
    doctor_id: UUID,
    target_date: date
) -> List[Appointment]:
    """Get a doctor's appointments for a specific date."""
    
    start_of_day = datetime.combine(target_date, datetime.min.time())
    end_of_day = datetime.combine(target_date, datetime.max.time())
    
    result = await db.execute(
        select(Appointment).where(
            and_(
                Appointment.tenant_id == tenant_id,
                Appointment.doctor_id == doctor_id,
                Appointment.scheduled_at >= start_of_day,
                Appointment.scheduled_at <= end_of_day,
                Appointment.status.notin_([AppointmentStatus.CANCELLED])
            )
        ).order_by(Appointment.scheduled_at.asc())
    )
    
    return list(result.scalars().all())


# =============================================================================
# ENCOUNTER CRUD
# =============================================================================

async def create_encounter(
    db: AsyncSession,
    tenant_id: UUID,
    doctor_id: UUID,
    data: EncounterCreate
) -> Encounter:
    """Create a new encounter."""
    
    encounter = Encounter(
        tenant_id=tenant_id,
        patient_id=data.patient_id,
        doctor_id=data.doctor_id or doctor_id,
        location_id=data.location_id,
        appointment_id=data.appointment_id,
        encounter_type=data.encounter_type,
        chief_complaint=data.chief_complaint,
        status=EncounterStatus.IN_PROGRESS,
        start_time=datetime.utcnow(),
    )
    
    db.add(encounter)
    await db.commit()
    await db.refresh(encounter)
    
    # If created from appointment, update appointment
    if data.appointment_id:
        result = await db.execute(
            select(Appointment).where(Appointment.id == data.appointment_id)
        )
        appointment = result.scalar_one_or_none()
        if appointment:
            appointment.status = AppointmentStatus.IN_PROGRESS
            appointment.encounter_id = encounter.id
            await db.commit()
    
    return encounter


async def get_encounter(
    db: AsyncSession,
    tenant_id: UUID,
    encounter_id: UUID,
    with_relations: bool = False
) -> Optional[Encounter]:
    """Get an encounter by ID."""
    
    query = select(Encounter).where(
        and_(
            Encounter.id == encounter_id,
            Encounter.tenant_id == tenant_id
        )
    )
    
    if with_relations:
        query = query.options(
            selectinload(Encounter.clinical_note),
            selectinload(Encounter.vitals),
            selectinload(Encounter.diagnoses),
            selectinload(Encounter.prescriptions),
        )
    
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def finalize_encounter(
    db: AsyncSession,
    encounter: Encounter,
    user_id: UUID
) -> Encounter:
    """Finalize an encounter (lock for editing)."""
    
    encounter.status = EncounterStatus.FINALIZED
    encounter.end_time = datetime.utcnow()
    encounter.finalized_at = datetime.utcnow()
    encounter.finalized_by_id = user_id
    encounter.updated_at = datetime.utcnow()
    
    # Update appointment if linked
    if encounter.appointment_id:
        result = await db.execute(
            select(Appointment).where(Appointment.id == encounter.appointment_id)
        )
        appointment = result.scalar_one_or_none()
        if appointment:
            appointment.status = AppointmentStatus.COMPLETED
            await db.commit()
    
    await db.commit()
    await db.refresh(encounter)
    
    return encounter


async def list_encounters(
    db: AsyncSession,
    tenant_id: UUID,
    page: int = 1,
    per_page: int = 20,
    doctor_id: Optional[UUID] = None,
    patient_id: Optional[UUID] = None,
    status: Optional[EncounterStatus] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> Tuple[List[Encounter], int]:
    """List encounters with filtering."""
    
    query = select(Encounter).where(Encounter.tenant_id == tenant_id)
    
    if doctor_id:
        query = query.where(Encounter.doctor_id == doctor_id)
    if patient_id:
        query = query.where(Encounter.patient_id == patient_id)
    if status:
        query = query.where(Encounter.status == status)
    if date_from:
        query = query.where(Encounter.start_time >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        query = query.where(Encounter.start_time <= datetime.combine(date_to, datetime.max.time()))
    
    # Count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()
    
    # Paginate
    query = query.order_by(Encounter.start_time.desc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    
    result = await db.execute(query)
    encounters = result.scalars().all()
    
    return list(encounters), total


async def get_patient_encounter_history(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID,
    limit: int = 10
) -> List[Encounter]:
    """Get recent encounters for a patient."""
    
    result = await db.execute(
        select(Encounter)
        .options(
            selectinload(Encounter.diagnoses),
            selectinload(Encounter.prescriptions),
        )
        .where(
            and_(
                Encounter.tenant_id == tenant_id,
                Encounter.patient_id == patient_id
            )
        )
        .order_by(Encounter.start_time.desc())
        .limit(limit)
    )
    
    return list(result.scalars().all())


# =============================================================================
# CLINICAL NOTES CRUD
# =============================================================================

async def create_or_update_clinical_note(
    db: AsyncSession,
    tenant_id: UUID,
    encounter_id: UUID,
    data: ClinicalNoteCreate
) -> ClinicalNote:
    """Create or update clinical notes for an encounter."""
    
    # Check if note exists
    result = await db.execute(
        select(ClinicalNote).where(
            and_(
                ClinicalNote.encounter_id == encounter_id,
                ClinicalNote.tenant_id == tenant_id
            )
        )
    )
    note = result.scalar_one_or_none()
    
    if note:
        # Update existing
        note.subjective = data.subjective
        note.objective = data.objective
        note.assessment = data.assessment
        note.plan = data.plan
        note.specialty_data = data.specialty_data
        note.template_id = data.template_id
        note.updated_at = datetime.utcnow()
    else:
        # Create new
        note = ClinicalNote(
            tenant_id=tenant_id,
            encounter_id=encounter_id,
            subjective=data.subjective,
            objective=data.objective,
            assessment=data.assessment,
            plan=data.plan,
            specialty_data=data.specialty_data,
            template_id=data.template_id,
        )
        db.add(note)
    
    await db.commit()
    await db.refresh(note)
    
    return note


async def get_clinical_note(
    db: AsyncSession,
    tenant_id: UUID,
    encounter_id: UUID
) -> Optional[ClinicalNote]:
    """Get clinical notes for an encounter."""
    result = await db.execute(
        select(ClinicalNote).where(
            and_(
                ClinicalNote.encounter_id == encounter_id,
                ClinicalNote.tenant_id == tenant_id
            )
        )
    )
    return result.scalar_one_or_none()


# =============================================================================
# VITALS CRUD
# =============================================================================

def calculate_bmi(height_cm: Optional[float], weight_kg: Optional[float]) -> Optional[float]:
    """Calculate BMI from height and weight."""
    if height_cm and weight_kg and height_cm > 0:
        height_m = height_cm / 100
        return round(weight_kg / (height_m ** 2), 1)
    return None


async def record_vitals(
    db: AsyncSession,
    tenant_id: UUID,
    encounter_id: UUID,
    recorded_by_id: UUID,
    data: VitalsCreate
) -> Vitals:
    """Record or update vitals for an encounter."""
    
    # Check if vitals exist
    result = await db.execute(
        select(Vitals).where(
            and_(
                Vitals.encounter_id == encounter_id,
                Vitals.tenant_id == tenant_id
            )
        )
    )
    vitals = result.scalar_one_or_none()
    
    update_data = data.model_dump(exclude_unset=True)
    
    # Calculate BMI
    height = update_data.get('height_cm') or (vitals.height_cm if vitals else None)
    weight = update_data.get('weight_kg') or (vitals.weight_kg if vitals else None)
    bmi = calculate_bmi(height, weight)
    
    if vitals:
        # Update existing
        for field, value in update_data.items():
            setattr(vitals, field, value)
        vitals.bmi = bmi
    else:
        # Create new
        vitals = Vitals(
            tenant_id=tenant_id,
            encounter_id=encounter_id,
            recorded_by_id=recorded_by_id,
            bmi=bmi,
            **update_data
        )
        db.add(vitals)
    
    await db.commit()
    await db.refresh(vitals)
    
    return vitals


async def get_vitals(
    db: AsyncSession,
    tenant_id: UUID,
    encounter_id: UUID
) -> Optional[Vitals]:
    """Get vitals for an encounter."""
    result = await db.execute(
        select(Vitals).where(
            and_(
                Vitals.encounter_id == encounter_id,
                Vitals.tenant_id == tenant_id
            )
        )
    )
    return result.scalar_one_or_none()


# =============================================================================
# DIAGNOSIS CRUD
# =============================================================================

async def add_diagnosis(
    db: AsyncSession,
    tenant_id: UUID,
    encounter_id: UUID,
    data: DiagnosisCreate
) -> Diagnosis:
    """Add a diagnosis to an encounter."""
    
    diagnosis = Diagnosis(
        tenant_id=tenant_id,
        encounter_id=encounter_id,
        icd10_code=data.icd10_code,
        description=data.description,
        diagnosis_type=data.diagnosis_type,
        notes=data.notes,
    )
    
    db.add(diagnosis)
    await db.commit()
    await db.refresh(diagnosis)
    
    return diagnosis


async def get_encounter_diagnoses(
    db: AsyncSession,
    tenant_id: UUID,
    encounter_id: UUID
) -> List[Diagnosis]:
    """Get all diagnoses for an encounter."""
    result = await db.execute(
        select(Diagnosis).where(
            and_(
                Diagnosis.encounter_id == encounter_id,
                Diagnosis.tenant_id == tenant_id
            )
        ).order_by(Diagnosis.diagnosis_type.asc())
    )
    return list(result.scalars().all())


async def delete_diagnosis(
    db: AsyncSession,
    diagnosis: Diagnosis
) -> None:
    """Delete a diagnosis."""
    await db.delete(diagnosis)
    await db.commit()


# =============================================================================
# PRESCRIPTION CRUD
# =============================================================================

async def add_prescription(
    db: AsyncSession,
    tenant_id: UUID,
    encounter_id: UUID,
    data: PrescriptionCreate
) -> Prescription:
    """Add a prescription to an encounter."""
    
    # 1. Check for allergies
    await check_drug_allergy_interaction(db, tenant_id, data.drug_name, encounter_id)

    prescription = Prescription(
        tenant_id=tenant_id,
        encounter_id=encounter_id,
        product_id=data.product_id,
        drug_name=data.drug_name,
        dosage=data.dosage,
        frequency=data.frequency,
        duration=data.duration,
        route=data.route,
        quantity=data.quantity,
        instructions=data.instructions,
    )
    
    db.add(prescription)
    await db.commit()
    await db.refresh(prescription)
    
    return prescription


async def get_encounter_prescriptions(
    db: AsyncSession,
    tenant_id: UUID,
    encounter_id: UUID
) -> List[Prescription]:
    """Get all prescriptions for an encounter."""
    result = await db.execute(
        select(Prescription).where(
            and_(
                Prescription.encounter_id == encounter_id,
                Prescription.tenant_id == tenant_id
            )
        ).order_by(Prescription.created_at.asc())
    )
    return list(result.scalars().all())


async def dispense_prescription(
    db: AsyncSession,
    prescription: Prescription,
    dispensed_by_id: UUID,
    quantity: int
) -> Prescription:
    """Mark a prescription as dispensed."""
    
    prescription.dispensed = True
    prescription.dispensed_at = datetime.utcnow()
    prescription.dispensed_by_id = dispensed_by_id
    prescription.dispensed_quantity = quantity
    
    # TODO: Update stock levels if product_id is set
    
    await db.commit()
    await db.refresh(prescription)
    
    return prescription


async def delete_prescription(
    db: AsyncSession,
    prescription: Prescription
) -> None:
    """Delete a prescription."""
    await db.delete(prescription)
    await db.commit()


async def check_drug_allergy_interaction(
    db: AsyncSession,
    tenant_id: UUID,
    drug_name: str,
    encounter_id: UUID
) -> None:
    """
    Check if patient is allergic to the drug.
    Raises ValueError if interaction found.
    """
    # Get patient ID from encounter
    encounter = await get_encounter(db, tenant_id, encounter_id)
    if not encounter:
        raise ValueError("Encounter not found")
        
    # Get patient allergies
    stmt = select(Allergy).where(
        Allergy.tenant_id == tenant_id,
        Allergy.patient_id == encounter.patient_id
    )
    result = await db.execute(stmt)
    allergies = result.scalars().all()
    
    # Simple string match (case-insensitive)
    # In a real system, this would use RxNorm or SNOMED CT codes
    drug_normalized = drug_name.lower().strip()
    
    for allergy in allergies:
        allergen_normalized = allergy.allergen.lower().strip()
        if allergen_normalized in drug_normalized or drug_normalized in allergen_normalized:
            raise ValueError(
                f"POTENTIAL ALLERGY INTERACTION: Patient is allergic to '{allergy.allergen}' "
                f"(Severity: {allergy.severity}). Prescription blocked."
            )

