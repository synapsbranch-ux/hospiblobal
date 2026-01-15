"""
HOSPIGLOBAL - EMR Service Layer
================================
Business logic for patient management operations.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import selectinload
from typing import Optional, List, Tuple
from datetime import datetime
from uuid import UUID
import uuid

from app.module.emr.models import (
    Patient, MedicalHistory, Allergy, PatientDocument,
    MedicalHistoryStatus, AllergySeverity
)
from app.module.emr.schemas import (
    PatientCreate, PatientUpdate,
    MedicalHistoryCreate, MedicalHistoryUpdate,
    AllergyCreate, AllergyUpdate,
    DocumentCreate,
    PatientRead, PatientSummary, PatientFullProfile,
    MedicalHistoryRead, AllergyRead, DocumentRead,
)


# =============================================================================
# SEQUENCE GENERATOR (Human IDs)
# =============================================================================

async def generate_patient_id(db: AsyncSession, tenant_id: UUID) -> str:
    """
    Generate a human-readable patient ID.
    
    Format: PAT-{YEAR}-{SEQUENCE}
    Example: PAT-2025-0001
    
    TODO: Use sys_sequences table when implemented
    """
    year = datetime.utcnow().year
    
    # Count existing patients for this tenant this year
    result = await db.execute(
        select(func.count(Patient.id)).where(
            and_(
                Patient.tenant_id == tenant_id,
                func.extract('year', Patient.created_at) == year
            )
        )
    )
    count = result.scalar_one() + 1
    
    return f"PAT-{year}-{count:04d}"


# =============================================================================
# PATIENT CRUD
# =============================================================================

async def create_patient(
    db: AsyncSession,
    tenant_id: UUID,
    data: PatientCreate
) -> Patient:
    """Create a new patient."""
    
    human_id = await generate_patient_id(db, tenant_id)
    
    patient = Patient(
        tenant_id=tenant_id,
        human_id=human_id,
        first_name=data.first_name,
        last_name=data.last_name,
        date_of_birth=data.date_of_birth,
        sex=data.sex,
        blood_type=data.blood_type,
        phone=data.phone,
        email=data.email,
        address=data.address.model_dump() if data.address else {},
        emergency_contact=data.emergency_contact.model_dump() if data.emergency_contact else {},
        national_id=data.national_id,
    )
    
    db.add(patient)
    await db.commit()
    await db.refresh(patient)
    
    return patient


async def get_patient(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID
) -> Optional[Patient]:
    """Get a patient by ID."""
    result = await db.execute(
        select(Patient).where(
            and_(
                Patient.id == patient_id,
                Patient.tenant_id == tenant_id,
                Patient.deleted_at.is_(None)
            )
        )
    )
    return result.scalar_one_or_none()


async def get_patient_by_human_id(
    db: AsyncSession,
    tenant_id: UUID,
    human_id: str
) -> Optional[Patient]:
    """Get a patient by human-readable ID."""
    result = await db.execute(
        select(Patient).where(
            and_(
                Patient.human_id == human_id,
                Patient.tenant_id == tenant_id,
                Patient.deleted_at.is_(None)
            )
        )
    )
    return result.scalar_one_or_none()


async def update_patient(
    db: AsyncSession,
    patient: Patient,
    data: PatientUpdate
) -> Patient:
    """Update a patient."""
    
    update_data = data.model_dump(exclude_unset=True)
    
    # Handle nested objects
    if "address" in update_data and update_data["address"]:
        update_data["address"] = update_data["address"].model_dump() if hasattr(update_data["address"], "model_dump") else update_data["address"]
    if "emergency_contact" in update_data and update_data["emergency_contact"]:
        update_data["emergency_contact"] = update_data["emergency_contact"].model_dump() if hasattr(update_data["emergency_contact"], "model_dump") else update_data["emergency_contact"]
    
    for field, value in update_data.items():
        setattr(patient, field, value)
    
    patient.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(patient)
    
    return patient


async def soft_delete_patient(
    db: AsyncSession,
    patient: Patient
) -> Patient:
    """Soft delete a patient (set deleted_at)."""
    patient.deleted_at = datetime.utcnow()
    patient.is_active = False
    
    await db.commit()
    await db.refresh(patient)
    
    return patient


async def list_patients(
    db: AsyncSession,
    tenant_id: UUID,
    page: int = 1,
    per_page: int = 20,
    search: Optional[str] = None,
    is_active: Optional[bool] = None
) -> Tuple[List[Patient], int]:
    """List patients with pagination and filtering."""
    
    query = select(Patient).where(
        and_(
            Patient.tenant_id == tenant_id,
            Patient.deleted_at.is_(None)
        )
    )
    
    # Apply filters
    if is_active is not None:
        query = query.where(Patient.is_active == is_active)
    
    if search:
        search_term = f"%{search}%"
        query = query.where(
            or_(
                Patient.first_name.ilike(search_term),
                Patient.last_name.ilike(search_term),
                Patient.human_id.ilike(search_term),
                Patient.phone.ilike(search_term),
                Patient.national_id.ilike(search_term),
            )
        )
    
    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()
    
    # Paginate
    query = query.order_by(Patient.created_at.desc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    
    result = await db.execute(query)
    patients = result.scalars().all()
    
    return list(patients), total


async def search_patients(
    db: AsyncSession,
    tenant_id: UUID,
    query: str,
    limit: int = 10
) -> List[Tuple[Patient, str]]:
    """
    Quick search for patients.
    Returns patients with the field that matched.
    """
    search_term = f"%{query}%"
    
    results = []
    
    # Search by human_id (exact match priority)
    stmt = select(Patient).where(
        and_(
            Patient.tenant_id == tenant_id,
            Patient.deleted_at.is_(None),
            Patient.human_id.ilike(search_term)
        )
    ).limit(limit)
    result = await db.execute(stmt)
    for p in result.scalars().all():
        results.append((p, "human_id"))
    
    if len(results) >= limit:
        return results[:limit]
    
    # Search by name
    stmt = select(Patient).where(
        and_(
            Patient.tenant_id == tenant_id,
            Patient.deleted_at.is_(None),
            or_(
                Patient.first_name.ilike(search_term),
                Patient.last_name.ilike(search_term)
            )
        )
    ).limit(limit - len(results))
    result = await db.execute(stmt)
    for p in result.scalars().all():
        if p.id not in [r[0].id for r in results]:
            results.append((p, "name"))
    
    return results[:limit]


# =============================================================================
# MEDICAL HISTORY CRUD
# =============================================================================

async def add_medical_history(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID,
    data: MedicalHistoryCreate
) -> MedicalHistory:
    """Add a medical history entry."""
    
    history = MedicalHistory(
        tenant_id=tenant_id,
        patient_id=patient_id,
        **data.model_dump()
    )
    
    db.add(history)
    await db.commit()
    await db.refresh(history)
    
    return history


async def get_patient_medical_history(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID
) -> List[MedicalHistory]:
    """Get all medical history for a patient."""
    result = await db.execute(
        select(MedicalHistory).where(
            and_(
                MedicalHistory.tenant_id == tenant_id,
                MedicalHistory.patient_id == patient_id
            )
        ).order_by(MedicalHistory.diagnosed_date.desc())
    )
    return list(result.scalars().all())


async def update_medical_history(
    db: AsyncSession,
    history: MedicalHistory,
    data: MedicalHistoryUpdate
) -> MedicalHistory:
    """Update a medical history entry."""
    
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(history, field, value)
    
    history.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(history)
    
    return history


async def delete_medical_history(
    db: AsyncSession,
    history: MedicalHistory
) -> None:
    """Delete a medical history entry."""
    await db.delete(history)
    await db.commit()


# =============================================================================
# ALLERGY CRUD
# =============================================================================

async def add_allergy(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID,
    data: AllergyCreate
) -> Allergy:
    """Add an allergy entry."""
    
    allergy = Allergy(
        tenant_id=tenant_id,
        patient_id=patient_id,
        **data.model_dump()
    )
    
    db.add(allergy)
    await db.commit()
    await db.refresh(allergy)
    
    return allergy


async def get_patient_allergies(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID
) -> List[Allergy]:
    """Get all allergies for a patient."""
    result = await db.execute(
        select(Allergy).where(
            and_(
                Allergy.tenant_id == tenant_id,
                Allergy.patient_id == patient_id
            )
        ).order_by(Allergy.severity.desc())
    )
    return list(result.scalars().all())


async def get_fatal_allergies(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID
) -> List[Allergy]:
    """Get only fatal/severe allergies (for alerts)."""
    result = await db.execute(
        select(Allergy).where(
            and_(
                Allergy.tenant_id == tenant_id,
                Allergy.patient_id == patient_id,
                Allergy.severity.in_([AllergySeverity.SEVERE, AllergySeverity.FATAL])
            )
        )
    )
    return list(result.scalars().all())


async def verify_allergy(
    db: AsyncSession,
    allergy: Allergy,
    verified_by_id: UUID
) -> Allergy:
    """Mark an allergy as verified by a doctor."""
    allergy.verified = True
    allergy.verified_by_id = verified_by_id
    allergy.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(allergy)
    
    return allergy


async def delete_allergy(
    db: AsyncSession,
    allergy: Allergy
) -> None:
    """Delete an allergy entry."""
    await db.delete(allergy)
    await db.commit()


# =============================================================================
# DOCUMENT CRUD
# =============================================================================

async def create_document(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID,
    uploaded_by_id: UUID,
    data: DocumentCreate
) -> PatientDocument:
    """Create a document record."""
    
    doc = PatientDocument(
        tenant_id=tenant_id,
        patient_id=patient_id,
        uploaded_by_id=uploaded_by_id,
        **data.model_dump()
    )
    
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    
    return doc


async def get_patient_documents(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID,
    document_type: Optional[str] = None
) -> List[PatientDocument]:
    """Get all documents for a patient."""
    
    query = select(PatientDocument).where(
        and_(
            PatientDocument.tenant_id == tenant_id,
            PatientDocument.patient_id == patient_id
        )
    )
    
    if document_type:
        query = query.where(PatientDocument.document_type == document_type)
    
    query = query.order_by(PatientDocument.created_at.desc())
    
    result = await db.execute(query)
    return list(result.scalars().all())


async def delete_document(
    db: AsyncSession,
    document: PatientDocument
) -> None:
    """Delete a document record."""
    # Note: Should also delete from S3
    await db.delete(document)
    await db.commit()


# =============================================================================
# PATIENT FULL PROFILE
# =============================================================================

async def get_patient_full_profile(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID
) -> Optional[PatientFullProfile]:
    """Get complete patient profile with all related data."""
    
    # Get patient with relationships
    result = await db.execute(
        select(Patient)
        .options(
            selectinload(Patient.medical_history),
            selectinload(Patient.allergies),
            selectinload(Patient.documents)
        )
        .where(
            and_(
                Patient.id == patient_id,
                Patient.tenant_id == tenant_id,
                Patient.deleted_at.is_(None)
            )
        )
    )
    patient = result.scalar_one_or_none()
    
    if not patient:
        return None
    
    # Build profile
    medical_history = [MedicalHistoryRead.model_validate(h) for h in patient.medical_history]
    allergies = [AllergyRead.model_validate(a) for a in patient.allergies]
    
    return PatientFullProfile(
        patient=PatientRead.model_validate(patient),
        medical_history=medical_history,
        allergies=allergies,
        documents_count=len(patient.documents),
        has_fatal_allergies=any(a.severity in [AllergySeverity.SEVERE, AllergySeverity.FATAL] for a in patient.allergies),
        active_conditions_count=sum(1 for h in patient.medical_history if h.status == MedicalHistoryStatus.ACTIVE)
    )
