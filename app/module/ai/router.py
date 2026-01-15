"""
HOSPIGLOBAL - AI Router
========================
API endpoints for AI-powered features.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from uuid import UUID

from app.core.database import get_session
from app.module.auth.models import User, UserRole
from app.module.auth.dependencies import get_current_user, RoleChecker
from app.module.ai import service as ai_service


router = APIRouter(
    prefix="/ai",
    tags=["AI Features"],
    responses={404: {"description": "Not found"}}
)


# Role checker - Doctors only for AI features
require_doctor = RoleChecker([UserRole.DOCTOR])


# =============================================================================
# SCHEMAS
# =============================================================================

class ScribeRequest(BaseModel):
    """Request for AI Scribe."""
    dictation: str = Field(..., min_length=10, description="Clinical dictation text")
    note_type: str = Field("SOAP", description="Type of note: SOAP, HPI, Progress, Discharge")
    patient_id: Optional[UUID] = None
    encounter_id: Optional[UUID] = None
    language: str = Field("fr", description="Output language: fr, en")


class ScribeResponse(BaseModel):
    """Response from AI Scribe."""
    success: bool
    note_type: Optional[str] = None
    generated_note: Optional[str] = None
    model: Optional[str] = None
    timestamp: Optional[str] = None
    error: Optional[str] = None
    fallback: Optional[str] = None


class SummaryRequest(BaseModel):
    """Request for AI Summary."""
    patient_id: UUID
    include_encounters: int = Field(5, ge=1, le=20)
    language: str = Field("fr", description="Output language: fr, en")


class SummaryResponse(BaseModel):
    """Response from AI Summary."""
    success: bool = False
    patient_id: Optional[str] = None
    patient_name: Optional[str] = None
    summary: Optional[str] = None
    encounters_analyzed: Optional[int] = None
    diagnoses_count: Optional[int] = None
    allergies_count: Optional[int] = None
    model: Optional[str] = None
    timestamp: Optional[str] = None
    error: Optional[str] = None


class CodingRequest(BaseModel):
    """Request for AI Coding."""
    clinical_text: str = Field(..., min_length=10, description="Clinical documentation")
    max_codes: int = Field(5, ge=1, le=10)


class ICD10Code(BaseModel):
    """Suggested ICD-10 code."""
    code: str
    description: str
    confidence: str  # high, medium, low
    is_primary: bool = False


class CodingResponse(BaseModel):
    """Response from AI Coding."""
    success: bool = False
    codes: List[ICD10Code] = []
    raw_response: Optional[str] = None
    model: Optional[str] = None
    timestamp: Optional[str] = None
    error: Optional[str] = None


# =============================================================================
# ENDPOINTS
# =============================================================================

@router.post("/scribe", response_model=ScribeResponse)
async def ai_scribe(
    request: ScribeRequest,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """
    🎙️ AI Scribe - Convert dictation to structured clinical notes.
    
    Takes raw clinical dictation and generates a structured note in SOAP format
    or other specified format.
    """
    # Build patient context if patient_id provided
    patient_context = None
    if request.patient_id:
        from app.module.emr.models import Patient, Allergy
        from app.module.clinical.models import Diagnosis
        from sqlalchemy import select
        
        patient = await db.get(Patient, request.patient_id)
        if patient and patient.tenant_id == user.tenant_id:
            # Get allergies
            allergy_result = await db.execute(
                select(Allergy).where(Allergy.patient_id == request.patient_id)
            )
            allergies = [a.allergen for a in allergy_result.scalars().all()]
            
            # Get active conditions
            diagnosis_result = await db.execute(
                select(Diagnosis).where(
                    Diagnosis.patient_id == request.patient_id,
                    Diagnosis.status == "active"
                ).limit(10)
            )
            conditions = [d.description for d in diagnosis_result.scalars().all()]
            
            patient_context = {
                "age": patient.date_of_birth,  # Will be calculated
                "sex": patient.sex,
                "allergies": allergies,
                "conditions": conditions
            }
    
    result = await ai_service.generate_clinical_note(
        dictation=request.dictation,
        note_type=request.note_type,
        patient_context=patient_context,
        language=request.language
    )
    
    # Log usage
    if result.get("success"):
        await ai_service.log_ai_usage(
            db, user.tenant_id, user.id,
            feature="scribe",
            tokens_used=len(request.dictation) // 4,  # Rough estimate
            model=result.get("model", "")
        )
    
    return ScribeResponse(**result)


@router.post("/summary", response_model=SummaryResponse)
async def ai_summary(
    request: SummaryRequest,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """
    📋 AI Summary - Generate patient case summary.
    
    Analyzes patient's medical history, encounters, diagnoses, and allergies
    to generate a comprehensive clinical summary.
    """
    result = await ai_service.generate_patient_summary(
        db=db,
        tenant_id=user.tenant_id,
        patient_id=request.patient_id,
        include_encounters=request.include_encounters,
        language=request.language
    )
    
    # Log usage
    if result.get("success"):
        await ai_service.log_ai_usage(
            db, user.tenant_id, user.id,
            feature="summary",
            tokens_used=500,  # Estimate
            model=result.get("model", "")
        )
    
    return SummaryResponse(**result)


@router.post("/coding", response_model=CodingResponse)
async def ai_coding(
    request: CodingRequest,
    user: User = Depends(require_doctor),
    db: AsyncSession = Depends(get_session)
):
    """
    🏥 AI Coding - Suggest ICD-10 diagnosis codes.
    
    Analyzes clinical documentation and suggests appropriate ICD-10 codes
    with confidence levels.
    """
    result = await ai_service.suggest_icd10_codes(
        clinical_text=request.clinical_text,
        max_codes=request.max_codes
    )
    
    # Log usage
    if result.get("success"):
        await ai_service.log_ai_usage(
            db, user.tenant_id, user.id,
            feature="coding",
            tokens_used=len(request.clinical_text) // 4,
            model=result.get("model", "")
        )
    
    # Convert codes if present
    if result.get("codes"):
        result["codes"] = [ICD10Code(**c) for c in result["codes"]]
    
    return CodingResponse(**result)


@router.get("/status")
async def ai_status(
    user: User = Depends(require_doctor)
):
    """
    Check AI service availability.
    """
    client = ai_service.get_ai_client()
    
    return {
        "available": client is not None,
        "model": "anthropic.claude-3-haiku-20240307-v1:0",
        "features": ["scribe", "summary", "coding"],
        "message": "AI service ready" if client else "AI service not configured"
    }
