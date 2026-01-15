"""
HOSPIGLOBAL - Specialty Router
===============================
Unified router for specialty modules (Ophthalmology, Dental, OB/GYN).
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Optional, List
from uuid import UUID
from datetime import datetime, date, timedelta

from app.core.database import get_session
from app.module.auth.models import User, UserRole
from app.module.auth.dependencies import get_current_user, RoleChecker, require_role

# Import models
from app.module.specialty.ophthalmology import OphthalmicExam, EyeglassPrescription
from app.module.specialty.dental import DentalChart, DentalTreatment
from app.module.specialty.obgyn import Pregnancy, PrenatalVisit

# Import schemas
from app.module.specialty.ophthalmology_schemas import (
    OphExamCreate, OphExamUpdate, OphExamRead, OphExamListResponse,
    OphPrescriptionCreate, OphPrescriptionRead, OphPrescriptionListResponse
)
from app.module.specialty.dental_schemas import (
    DentalChartCreate, DentalChartUpdate, DentalChartRead, DentalChartListResponse,
    DentalTreatmentCreate, DentalTreatmentRead, DentalTreatmentListResponse
)
from app.module.specialty.obgyn_schemas import (
    PregnancyCreate, PregnancyUpdate, PregnancyRead, PregnancyListResponse,
    PrenatalVisitCreate, PrenatalVisitRead, PrenatalVisitListResponse
)


router = APIRouter(
    prefix="/specialty",
    tags=["Specialties"],
    responses={404: {"description": "Not found"}}
)


# Role checkers - DOCTOR only for specialty modules
require_doctor = RoleChecker([UserRole.DOCTOR])


# =============================================================================
# OPHTHALMOLOGY - EXAMS
# =============================================================================

@router.post("/ophthalmology/exams", response_model=OphExamRead, status_code=status.HTTP_201_CREATED)
async def create_oph_exam(
    data: OphExamCreate,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """Create an ophthalmic exam."""
    exam = OphthalmicExam(
        tenant_id=user.tenant_id,
        encounter_id=data.encounter_id,
        patient_id=data.patient_id,
        examiner_id=user.id,
        visual_acuity=data.visual_acuity.model_dump() if data.visual_acuity else None,
        refraction=data.refraction.model_dump() if data.refraction else None,
        iop=data.iop.model_dump() if data.iop else None,
        pupil_exam=data.pupil_exam,
        slit_lamp_od=data.slit_lamp_od,
        slit_lamp_os=data.slit_lamp_os,
        fundoscopy_od=data.fundoscopy_od,
        fundoscopy_os=data.fundoscopy_os,
        oct_findings=data.oct_findings,
        visual_field_findings=data.visual_field_findings,
        diagnosis=data.diagnosis,
        plan=data.plan,
        exam_date=datetime.utcnow()
    )
    db.add(exam)
    await db.commit()
    await db.refresh(exam)
    return OphExamRead.model_validate(exam)


@router.get("/ophthalmology/exams", response_model=OphExamListResponse)
async def list_oph_exams(
    patient_id: Optional[UUID] = None,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """List ophthalmic exams."""
    query = select(OphthalmicExam).where(OphthalmicExam.tenant_id == user.tenant_id)
    if patient_id:
        query = query.where(OphthalmicExam.patient_id == patient_id)
    query = query.order_by(OphthalmicExam.exam_date.desc())
    
    result = await db.execute(query)
    exams = list(result.scalars().all())
    
    return OphExamListResponse(
        items=[OphExamRead.model_validate(e) for e in exams],
        total=len(exams)
    )


@router.get("/ophthalmology/exams/{exam_id}", response_model=OphExamRead)
async def get_oph_exam(
    exam_id: UUID,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """Get ophthalmic exam details."""
    exam = await db.get(OphthalmicExam, exam_id)
    if not exam or exam.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Exam not found")
    return OphExamRead.model_validate(exam)


# =============================================================================
# OPHTHALMOLOGY - PRESCRIPTIONS
# =============================================================================

@router.post("/ophthalmology/prescriptions", response_model=OphPrescriptionRead, status_code=status.HTTP_201_CREATED)
async def create_oph_prescription(
    data: OphPrescriptionCreate,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """Create an eyeglass/contact lens prescription."""
    rx = EyeglassPrescription(
        tenant_id=user.tenant_id,
        patient_id=data.patient_id,
        prescriber_id=user.id,
        exam_id=data.exam_id,
        prescription_type=data.prescription_type,
        od_sphere=data.od_sphere,
        od_cylinder=data.od_cylinder,
        od_axis=data.od_axis,
        od_add=data.od_add,
        od_prism=data.od_prism,
        os_sphere=data.os_sphere,
        os_cylinder=data.os_cylinder,
        os_axis=data.os_axis,
        os_add=data.os_add,
        os_prism=data.os_prism,
        pd=data.pd,
        lens_type=data.lens_type,
        lens_material=data.lens_material,
        lens_coating=data.lens_coating,
        frame_recommendation=data.frame_recommendation,
        notes=data.notes,
        prescribed_at=datetime.utcnow(),
        valid_until=data.valid_until or (date.today() + timedelta(days=365))
    )
    db.add(rx)
    await db.commit()
    await db.refresh(rx)
    return OphPrescriptionRead.model_validate(rx)


@router.get("/ophthalmology/prescriptions", response_model=OphPrescriptionListResponse)
async def list_oph_prescriptions(
    patient_id: UUID,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """List prescriptions for a patient."""
    result = await db.execute(
        select(EyeglassPrescription)
        .where(
            EyeglassPrescription.tenant_id == user.tenant_id,
            EyeglassPrescription.patient_id == patient_id
        )
        .order_by(EyeglassPrescription.prescribed_at.desc())
    )
    prescriptions = list(result.scalars().all())
    
    return OphPrescriptionListResponse(
        items=[OphPrescriptionRead.model_validate(p) for p in prescriptions],
        total=len(prescriptions)
    )


# =============================================================================
# DENTAL - CHARTS
# =============================================================================

@router.post("/dental/charts", response_model=DentalChartRead, status_code=status.HTTP_201_CREATED)
async def create_dental_chart(
    data: DentalChartCreate,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """Create a dental chart."""
    chart = DentalChart(
        tenant_id=user.tenant_id,
        patient_id=data.patient_id,
        encounter_id=data.encounter_id,
        examiner_id=user.id,
        teeth=[t.model_dump() for t in data.teeth],
        periodontal_status=data.periodontal_status,
        occlusion_notes=data.occlusion_notes,
        tmj_notes=data.tmj_notes,
        oral_hygiene_score=data.oral_hygiene_score,
        general_notes=data.general_notes,
        exam_date=datetime.utcnow()
    )
    db.add(chart)
    await db.commit()
    await db.refresh(chart)
    return DentalChartRead.model_validate(chart)


@router.get("/dental/charts", response_model=DentalChartListResponse)
async def list_dental_charts(
    patient_id: UUID,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """List dental charts for a patient."""
    result = await db.execute(
        select(DentalChart)
        .where(
            DentalChart.tenant_id == user.tenant_id,
            DentalChart.patient_id == patient_id
        )
        .order_by(DentalChart.exam_date.desc())
    )
    charts = list(result.scalars().all())
    
    return DentalChartListResponse(
        items=[DentalChartRead.model_validate(c) for c in charts],
        total=len(charts)
    )


@router.get("/dental/charts/{chart_id}", response_model=DentalChartRead)
async def get_dental_chart(
    chart_id: UUID,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """Get dental chart details."""
    chart = await db.get(DentalChart, chart_id)
    if not chart or chart.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Chart not found")
    return DentalChartRead.model_validate(chart)


# =============================================================================
# DENTAL - TREATMENTS
# =============================================================================

@router.post("/dental/treatments", response_model=DentalTreatmentRead, status_code=status.HTTP_201_CREATED)
async def create_dental_treatment(
    data: DentalTreatmentCreate,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """Record a dental treatment."""
    treatment = DentalTreatment(
        tenant_id=user.tenant_id,
        patient_id=data.patient_id,
        encounter_id=data.encounter_id,
        chart_id=data.chart_id,
        dentist_id=user.id,
        tooth_number=data.tooth_number,
        surfaces=[s.value for s in data.surfaces],
        treatment_type=data.treatment_type.value,
        treatment_code=data.treatment_code,
        description=data.description,
        materials_used=data.materials_used,
        anesthesia_type=data.anesthesia_type,
        anesthesia_quantity=data.anesthesia_quantity,
        complications=data.complications,
        post_op_instructions=data.post_op_instructions,
        follow_up_needed=data.follow_up_needed,
        follow_up_date=data.follow_up_date,
        fee_cents=data.fee_cents,
        treatment_date=datetime.utcnow()
    )
    db.add(treatment)
    await db.commit()
    await db.refresh(treatment)
    return DentalTreatmentRead.model_validate(treatment)


@router.get("/dental/treatments", response_model=DentalTreatmentListResponse)
async def list_dental_treatments(
    patient_id: UUID,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """List dental treatments for a patient."""
    result = await db.execute(
        select(DentalTreatment)
        .where(
            DentalTreatment.tenant_id == user.tenant_id,
            DentalTreatment.patient_id == patient_id
        )
        .order_by(DentalTreatment.treatment_date.desc())
    )
    treatments = list(result.scalars().all())
    
    return DentalTreatmentListResponse(
        items=[DentalTreatmentRead.model_validate(t) for t in treatments],
        total=len(treatments)
    )


# =============================================================================
# OB/GYN - PREGNANCIES
# =============================================================================

@router.post("/obgyn/pregnancies", response_model=PregnancyRead, status_code=status.HTTP_201_CREATED)
async def create_pregnancy(
    data: PregnancyCreate,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """Create a pregnancy record."""
    # Calculate EDD if not provided (Naegele's rule: LMP + 280 days)
    edd = data.edd or (data.lmp_date + timedelta(days=280))
    
    pregnancy = Pregnancy(
        tenant_id=user.tenant_id,
        patient_id=data.patient_id,
        lmp_date=data.lmp_date,
        edd=edd,
        gravida=data.gravida,
        para=data.para,
        risk_level=data.risk_level.value,
        risk_factors=data.risk_factors,
        blood_type=data.blood_type,
        rh_factor=data.rh_factor,
        notes=data.notes,
        is_active=True
    )
    db.add(pregnancy)
    await db.commit()
    await db.refresh(pregnancy)
    return PregnancyRead.model_validate(pregnancy)


@router.get("/obgyn/pregnancies", response_model=PregnancyListResponse)
async def list_pregnancies(
    patient_id: UUID,
    active_only: bool = True,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """List pregnancies for a patient."""
    query = select(Pregnancy).where(
        Pregnancy.tenant_id == user.tenant_id,
        Pregnancy.patient_id == patient_id
    )
    if active_only:
        query = query.where(Pregnancy.is_active == True)
    
    query = query.order_by(Pregnancy.created_at.desc())
    result = await db.execute(query)
    pregnancies = list(result.scalars().all())
    
    return PregnancyListResponse(
        items=[PregnancyRead.model_validate(p) for p in pregnancies],
        total=len(pregnancies)
    )


@router.get("/obgyn/pregnancies/{pregnancy_id}", response_model=PregnancyRead)
async def get_pregnancy(
    pregnancy_id: UUID,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """Get pregnancy details."""
    pregnancy = await db.get(Pregnancy, pregnancy_id)
    if not pregnancy or pregnancy.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Pregnancy not found")
    return PregnancyRead.model_validate(pregnancy)


@router.patch("/obgyn/pregnancies/{pregnancy_id}", response_model=PregnancyRead)
async def update_pregnancy(
    pregnancy_id: UUID,
    data: PregnancyUpdate,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """Update pregnancy (including delivery outcome)."""
    pregnancy = await db.get(Pregnancy, pregnancy_id)
    if not pregnancy or pregnancy.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Pregnancy not found")
    
    for field, value in data.model_dump(exclude_unset=True).items():
        if field == "outcome" and value:
            setattr(pregnancy, field, value.value)
        elif field == "risk_level" and value:
            setattr(pregnancy, field, value.value)
        elif field == "delivery_method" and value:
            setattr(pregnancy, field, value.value)
        else:
            setattr(pregnancy, field, value)
    
    # Mark inactive if outcome recorded
    if data.outcome:
        pregnancy.is_active = False
    
    pregnancy.updated_at = datetime.utcnow()
    db.add(pregnancy)
    await db.commit()
    await db.refresh(pregnancy)
    return PregnancyRead.model_validate(pregnancy)


# =============================================================================
# OB/GYN - PRENATAL VISITS
# =============================================================================

@router.post("/obgyn/prenatal-visits", response_model=PrenatalVisitRead, status_code=status.HTTP_201_CREATED)
async def create_prenatal_visit(
    data: PrenatalVisitCreate,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """Create a prenatal visit."""
    visit = PrenatalVisit(
        tenant_id=user.tenant_id,
        pregnancy_id=data.pregnancy_id,
        encounter_id=data.encounter_id,
        provider_id=user.id,
        gestational_age_weeks=data.gestational_age_weeks,
        gestational_age_days=data.gestational_age_days,
        vitals=data.vitals.model_dump() if data.vitals else None,
        fetal_movements=data.fetal_movements,
        contractions=data.contractions,
        bleeding=data.bleeding,
        vaginal_discharge=data.vaginal_discharge,
        complaints=data.complaints,
        assessment=data.assessment,
        plan=data.plan,
        next_appointment=data.next_appointment,
        ultrasound_done=data.ultrasound_done,
        ultrasound_findings=data.ultrasound_findings,
        labs_ordered=data.labs_ordered,
        visit_date=datetime.utcnow()
    )
    db.add(visit)
    await db.commit()
    await db.refresh(visit)
    return PrenatalVisitRead.model_validate(visit)


@router.get("/obgyn/pregnancies/{pregnancy_id}/visits", response_model=PrenatalVisitListResponse)
async def list_prenatal_visits(
    pregnancy_id: UUID,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """List prenatal visits for a pregnancy."""
    result = await db.execute(
        select(PrenatalVisit)
        .where(
            PrenatalVisit.tenant_id == user.tenant_id,
            PrenatalVisit.pregnancy_id == pregnancy_id
        )
        .order_by(PrenatalVisit.visit_date.desc())
    )
    visits = list(result.scalars().all())
    
    return PrenatalVisitListResponse(
        items=[PrenatalVisitRead.model_validate(v) for v in visits],
        total=len(visits)
    )
