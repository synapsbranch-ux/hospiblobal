"""
HOSPIGLOBAL - OB/GYN Schemas
=============================
Pydantic DTOs for obstetrics and gynecology module.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, date
from uuid import UUID
from enum import Enum


class PregnancyOutcome(str, Enum):
    """Pregnancy outcomes."""
    ONGOING = "ongoing"
    LIVE_BIRTH = "live_birth"
    STILLBIRTH = "stillbirth"
    MISCARRIAGE = "miscarriage"
    ECTOPIC = "ectopic"
    THERAPEUTIC_ABORTION = "therapeutic_abortion"


class DeliveryMethod(str, Enum):
    """Delivery methods."""
    VAGINAL = "vaginal"
    VAGINAL_ASSISTED = "vaginal_assisted"
    CESAREAN_ELECTIVE = "cesarean_elective"
    CESAREAN_EMERGENCY = "cesarean_emergency"


class RiskLevel(str, Enum):
    """Pregnancy risk levels."""
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


# =============================================================================
# PREGNANCY SCHEMAS
# =============================================================================

class PregnancyCreate(BaseModel):
    """Schema for creating a pregnancy record."""
    patient_id: UUID
    lmp_date: date  # Last menstrual period
    edd: Optional[date] = None  # Estimated due date
    gravida: int = Field(1, ge=1)  # Number of pregnancies
    para: int = Field(0, ge=0)  # Number of deliveries
    risk_level: RiskLevel = RiskLevel.LOW
    risk_factors: List[str] = []
    blood_type: Optional[str] = None
    rh_factor: Optional[str] = None
    notes: Optional[str] = None


class PregnancyUpdate(BaseModel):
    """Schema for updating pregnancy."""
    edd: Optional[date] = None
    risk_level: Optional[RiskLevel] = None
    risk_factors: Optional[List[str]] = None
    outcome: Optional[PregnancyOutcome] = None
    outcome_date: Optional[date] = None
    delivery_method: Optional[DeliveryMethod] = None
    delivery_notes: Optional[str] = None
    baby_weight_grams: Optional[int] = None
    baby_length_cm: Optional[float] = None
    apgar_1min: Optional[int] = Field(None, ge=0, le=10)
    apgar_5min: Optional[int] = Field(None, ge=0, le=10)
    complications: Optional[str] = None
    notes: Optional[str] = None


class PregnancyRead(BaseModel):
    """Schema for reading a pregnancy."""
    id: UUID
    patient_id: UUID
    lmp_date: date
    edd: Optional[date]
    gestational_age_weeks: Optional[int] = None
    gravida: int
    para: int
    risk_level: RiskLevel
    risk_factors: List[str]
    blood_type: Optional[str]
    rh_factor: Optional[str]
    outcome: Optional[PregnancyOutcome]
    outcome_date: Optional[date]
    delivery_method: Optional[DeliveryMethod]
    delivery_notes: Optional[str]
    baby_weight_grams: Optional[int]
    baby_length_cm: Optional[float]
    apgar_1min: Optional[int]
    apgar_5min: Optional[int]
    complications: Optional[str]
    notes: Optional[str]
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


# =============================================================================
# PRENATAL VISIT SCHEMAS
# =============================================================================

class PrenatalVitals(BaseModel):
    """Prenatal visit vitals."""
    weight_kg: Optional[float] = None
    blood_pressure_systolic: Optional[int] = None
    blood_pressure_diastolic: Optional[int] = None
    fundal_height_cm: Optional[float] = None
    fetal_heart_rate: Optional[int] = None
    presentation: Optional[str] = None  # cephalic, breech, transverse
    edema: Optional[str] = None
    urine_protein: Optional[str] = None
    urine_glucose: Optional[str] = None


class PrenatalVisitCreate(BaseModel):
    """Schema for creating a prenatal visit."""
    pregnancy_id: UUID
    encounter_id: Optional[UUID] = None
    gestational_age_weeks: int = Field(..., ge=0, le=45)
    gestational_age_days: int = Field(0, ge=0, le=6)
    vitals: Optional[PrenatalVitals] = None
    fetal_movements: Optional[str] = None
    contractions: bool = False
    bleeding: bool = False
    vaginal_discharge: Optional[str] = None
    complaints: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    next_appointment: Optional[date] = None
    ultrasound_done: bool = False
    ultrasound_findings: Optional[str] = None
    labs_ordered: List[str] = []


class PrenatalVisitRead(BaseModel):
    """Schema for reading a prenatal visit."""
    id: UUID
    pregnancy_id: UUID
    encounter_id: Optional[UUID]
    provider_id: UUID
    gestational_age_weeks: int
    gestational_age_days: int
    vitals: Optional[Dict[str, Any]]
    fetal_movements: Optional[str]
    contractions: bool
    bleeding: bool
    vaginal_discharge: Optional[str]
    complaints: Optional[str]
    assessment: Optional[str]
    plan: Optional[str]
    next_appointment: Optional[date]
    ultrasound_done: bool
    ultrasound_findings: Optional[str]
    labs_ordered: List[str]
    visit_date: datetime
    
    class Config:
        from_attributes = True


# =============================================================================
# LIST RESPONSES
# =============================================================================

class PregnancyListResponse(BaseModel):
    """List of pregnancies."""
    items: List[PregnancyRead]
    total: int


class PrenatalVisitListResponse(BaseModel):
    """List of prenatal visits."""
    items: List[PrenatalVisitRead]
    total: int
