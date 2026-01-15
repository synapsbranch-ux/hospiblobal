"""
HOSPIGLOBAL - AI Service
=========================
AI-powered features using AWS Bedrock (Claude/Llama).
- AI Scribe: Transcription and clinical note generation
- AI Summary: Patient case summarization
- AI Coding: ICD-10/CPT code suggestions
"""

import logging
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.module.emr.models import Patient, MedicalHistory, Allergy
from app.module.clinical.models import Encounter, ClinicalNote, VitalSigns, Diagnosis

logger = logging.getLogger(__name__)


# =============================================================================
# AI CLIENT INITIALIZATION
# =============================================================================

def get_ai_client():
    """
    Get AWS Bedrock client for AI inference.
    Uses boto3 to invoke foundation models.
    """
    try:
        import boto3
        
        client = boto3.client(
            "bedrock-runtime",
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )
        return client
    except Exception as e:
        logger.warning(f"⚠️ AI client not available: {e}")
        return None


# =============================================================================
# PROMPTS
# =============================================================================

SCRIBE_SYSTEM_PROMPT = """You are a medical scribe assistant. Your role is to:
1. Convert clinical dictation/notes into structured clinical documentation
2. Extract key medical information (symptoms, findings, diagnoses, plans)
3. Format the output in a professional medical note format (SOAP format)

Guidelines:
- Use proper medical terminology
- Be concise but complete
- Never add information that wasn't mentioned
- Flag any unclear or potentially missing information
- Output in the same language as the input
"""

SUMMARY_SYSTEM_PROMPT = """You are a clinical case summarizer. Your role is to:
1. Synthesize patient information into a concise clinical summary
2. Highlight key diagnoses, treatments, and ongoing issues
3. Note important allergies and contraindications
4. Identify relevant trends in vital signs or lab values

Guidelines:
- Prioritize clinically relevant information
- Use bullet points for readability
- Include dates for significant events
- Maximum 500 words unless specified otherwise
- Output in the same language as the patient data
"""

ICD10_CODING_PROMPT = """You are a medical coding assistant. Based on the clinical documentation provided:
1. Suggest appropriate ICD-10 diagnosis codes
2. Provide the code, description, and confidence level
3. List them in order of primary diagnosis first

Output format (JSON):
{
  "codes": [
    {"code": "J06.9", "description": "Acute upper respiratory infection, unspecified", "confidence": "high", "is_primary": true},
    {"code": "R50.9", "description": "Fever, unspecified", "confidence": "medium", "is_primary": false}
  ]
}

Only suggest codes clearly supported by the documentation.
"""


# =============================================================================
# AI SCRIBE SERVICE
# =============================================================================

async def generate_clinical_note(
    dictation: str,
    note_type: str = "SOAP",
    patient_context: Optional[Dict[str, Any]] = None,
    language: str = "fr"
) -> Dict[str, Any]:
    """
    Generate a structured clinical note from dictation.
    
    Args:
        dictation: Raw clinical dictation text
        note_type: Type of note (SOAP, HPI, Progress, etc.)
        patient_context: Optional patient demographics/history
        language: Output language (default French)
    
    Returns:
        Structured clinical note with sections
    """
    client = get_ai_client()
    if not client:
        return {
            "error": "AI service not available",
            "fallback": dictation
        }
    
    # Build context
    context = ""
    if patient_context:
        context = f"""
Patient Context:
- Age: {patient_context.get('age', 'Unknown')}
- Sex: {patient_context.get('sex', 'Unknown')}
- Known Conditions: {', '.join(patient_context.get('conditions', [])) or 'None'}
- Allergies: {', '.join(patient_context.get('allergies', [])) or 'None'}
"""
    
    prompt = f"""
{SCRIBE_SYSTEM_PROMPT}

{context}

Dictation to convert into {note_type} format:
---
{dictation}
---

Generate a structured clinical note in {language}:
"""
    
    try:
        import json
        
        response = client.invoke_model(
            modelId=settings.BEDROCK_MODEL_ID or "anthropic.claude-3-haiku-20240307-v1:0",
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 2000,
                "messages": [
                    {"role": "user", "content": prompt}
                ]
            })
        )
        
        response_body = json.loads(response["body"].read())
        generated_text = response_body.get("content", [{}])[0].get("text", "")
        
        return {
            "success": True,
            "note_type": note_type,
            "generated_note": generated_text,
            "model": settings.BEDROCK_MODEL_ID,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"AI Scribe error: {e}")
        return {
            "error": str(e),
            "fallback": dictation
        }


# =============================================================================
# AI SUMMARY SERVICE
# =============================================================================

async def generate_patient_summary(
    db: AsyncSession,
    tenant_id: UUID,
    patient_id: UUID,
    include_encounters: int = 5,
    language: str = "fr"
) -> Dict[str, Any]:
    """
    Generate an AI-powered patient case summary.
    
    Args:
        db: Database session
        tenant_id: Tenant ID
        patient_id: Patient UUID
        include_encounters: Number of recent encounters to include
        language: Output language
    
    Returns:
        AI-generated summary with key clinical points
    """
    client = get_ai_client()
    if not client:
        return {"error": "AI service not available"}
    
    # Fetch patient data
    patient = await db.get(Patient, patient_id)
    if not patient or patient.tenant_id != tenant_id:
        return {"error": "Patient not found"}
    
    # Fetch medical history
    history_result = await db.execute(
        select(MedicalHistory)
        .where(MedicalHistory.patient_id == patient_id)
        .limit(20)
    )
    medical_history = list(history_result.scalars().all())
    
    # Fetch allergies
    allergy_result = await db.execute(
        select(Allergy)
        .where(Allergy.patient_id == patient_id)
    )
    allergies = list(allergy_result.scalars().all())
    
    # Fetch recent encounters
    encounter_result = await db.execute(
        select(Encounter)
        .where(
            Encounter.tenant_id == tenant_id,
            Encounter.patient_id == patient_id
        )
        .order_by(Encounter.start_time.desc())
        .limit(include_encounters)
    )
    encounters = list(encounter_result.scalars().all())
    
    # Fetch diagnoses
    diagnosis_result = await db.execute(
        select(Diagnosis)
        .where(
            Diagnosis.tenant_id == tenant_id,
            Diagnosis.patient_id == patient_id
        )
        .order_by(Diagnosis.diagnosed_at.desc())
        .limit(15)
    )
    diagnoses = list(diagnosis_result.scalars().all())
    
    # Build patient data for AI
    patient_data = f"""
PATIENT INFORMATION:
- Name: {patient.first_name} {patient.last_name}
- Date of Birth: {patient.date_of_birth}
- Sex: {patient.sex}
- Blood Type: {patient.blood_type or 'Unknown'}

ALLERGIES:
{chr(10).join([f"- {a.allergen} ({a.severity}): {a.reaction}" for a in allergies]) or "- None documented"}

MEDICAL HISTORY:
{chr(10).join([f"- {h.condition} ({h.status})" for h in medical_history]) or "- None documented"}

RECENT DIAGNOSES:
{chr(10).join([f"- {d.icd_code}: {d.description} ({d.diagnosed_at.date()})" for d in diagnoses]) or "- None"}

RECENT ENCOUNTERS ({len(encounters)}):
{chr(10).join([f"- {e.start_time.date()}: {e.chief_complaint or 'N/A'}" for e in encounters]) or "- None"}
"""
    
    prompt = f"""
{SUMMARY_SYSTEM_PROMPT}

{patient_data}

Generate a clinical summary in {language}:
"""
    
    try:
        import json
        
        response = client.invoke_model(
            modelId=settings.BEDROCK_MODEL_ID or "anthropic.claude-3-haiku-20240307-v1:0",
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 1500,
                "messages": [
                    {"role": "user", "content": prompt}
                ]
            })
        )
        
        response_body = json.loads(response["body"].read())
        summary = response_body.get("content", [{}])[0].get("text", "")
        
        return {
            "success": True,
            "patient_id": str(patient_id),
            "patient_name": f"{patient.first_name} {patient.last_name}",
            "summary": summary,
            "encounters_analyzed": len(encounters),
            "diagnoses_count": len(diagnoses),
            "allergies_count": len(allergies),
            "model": settings.BEDROCK_MODEL_ID,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"AI Summary error: {e}")
        return {"error": str(e)}


# =============================================================================
# AI CODING SERVICE
# =============================================================================

async def suggest_icd10_codes(
    clinical_text: str,
    max_codes: int = 5
) -> Dict[str, Any]:
    """
    Suggest ICD-10 codes based on clinical documentation.
    
    Args:
        clinical_text: Clinical note or diagnosis text
        max_codes: Maximum number of codes to suggest
    
    Returns:
        List of suggested ICD-10 codes with confidence
    """
    client = get_ai_client()
    if not client:
        return {"error": "AI service not available"}
    
    prompt = f"""
{ICD10_CODING_PROMPT}

Clinical Documentation:
---
{clinical_text}
---

Suggest up to {max_codes} ICD-10 codes:
"""
    
    try:
        import json
        
        response = client.invoke_model(
            modelId=settings.BEDROCK_MODEL_ID or "anthropic.claude-3-haiku-20240307-v1:0",
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 1000,
                "messages": [
                    {"role": "user", "content": prompt}
                ]
            })
        )
        
        response_body = json.loads(response["body"].read())
        generated_text = response_body.get("content", [{}])[0].get("text", "")
        
        # Try to parse JSON from response
        try:
            # Find JSON block in response
            json_start = generated_text.find("{")
            json_end = generated_text.rfind("}") + 1
            if json_start != -1 and json_end > json_start:
                codes_json = json.loads(generated_text[json_start:json_end])
                return {
                    "success": True,
                    "codes": codes_json.get("codes", []),
                    "model": settings.BEDROCK_MODEL_ID,
                    "timestamp": datetime.utcnow().isoformat()
                }
        except json.JSONDecodeError:
            pass
        
        # Fallback: return raw text
        return {
            "success": True,
            "raw_response": generated_text,
            "model": settings.BEDROCK_MODEL_ID,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"AI Coding error: {e}")
        return {"error": str(e)}


# =============================================================================
# USAGE TRACKING
# =============================================================================

async def log_ai_usage(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    feature: str,
    tokens_used: int = 0,
    model: str = ""
):
    """Log AI usage for billing and analytics."""
    from app.module.system.models import AIUsageLog
    
    try:
        log = AIUsageLog(
            tenant_id=tenant_id,
            user_id=user_id,
            feature_name=feature,
            tokens_used=tokens_used,
            model_used=model,
            created_at=datetime.utcnow()
        )
        db.add(log)
        await db.commit()
    except Exception as e:
        logger.warning(f"Failed to log AI usage: {e}")
