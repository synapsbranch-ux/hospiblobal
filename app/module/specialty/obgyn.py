"""
HOSPIGLOBAL - OB/GYN Models (Add-on)
=====================================
Obstetrics and Gynecology models.

Tables:
    - obs_pregnancies: Pregnancy tracking
    - obs_prenatal_visits: Prenatal care visits
"""

from sqlmodel import SQLModel, Field
from sqlalchemy import Column, String, ForeignKey, Text, Integer, Float, Date, Boolean
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from typing import Optional, Dict, Any
from datetime import datetime, date
from enum import Enum
import uuid


# =============================================================================
# ENUMS
# =============================================================================

class PregnancyStatus(str, Enum):
    """Pregnancy status."""
    ACTIVE = "active"           # Currently pregnant
    DELIVERED = "delivered"     # Delivered (live birth)
    MISCARRIAGE = "miscarriage" # Spontaneous abortion
    ECTOPIC = "ectopic"         # Ectopic pregnancy
    STILLBIRTH = "stillbirth"   # Stillbirth
    TERMINATED = "terminated"   # Therapeutic termination


class DeliveryMethod(str, Enum):
    """Delivery method."""
    VAGINAL = "vaginal"
    VAGINAL_ASSISTED = "vaginal_assisted"  # Vacuum/forceps
    CESAREAN_ELECTIVE = "cesarean_elective"
    CESAREAN_EMERGENCY = "cesarean_emergency"


# =============================================================================
# PREGNANCY
# =============================================================================

class Pregnancy(SQLModel, table=True):
    """
    Pregnancy record.
    
    Container for all pregnancy-related data and prenatal visits.
    One patient can have multiple pregnancies (historical).
    
    Obstetric history:
        - Gravida: Total pregnancies (including current)
        - Para: Deliveries after 20 weeks
        - Abortus: Pregnancies ending before 20 weeks
        
    GTPAL format:
        G=Gravida, T=Term births, P=Preterm births, A=Abortions, L=Living children
    """
    __tablename__ = "obs_pregnancies"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Patient
    patient_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("emr_patients.id"), nullable=False, index=True)
    )
    
    # Status
    status: PregnancyStatus = Field(
        default=PregnancyStatus.ACTIVE,
        sa_column=Column(String(20), nullable=False)
    )
    
    # Dates
    lmp_date: date = Field(
        sa_column=Column(Date, nullable=False),
        description="Last Menstrual Period"
    )
    
    edd_date: date = Field(
        sa_column=Column(Date, nullable=False),
        description="Estimated Due Date"
    )
    
    conception_method: Optional[str] = Field(
        default="natural",
        max_length=50,
        description="Natural, IVF, IUI, etc."
    )
    
    # Obstetric history at time of this pregnancy
    gravida: int = Field(
        default=1,
        ge=1,
        description="Total pregnancies including this one"
    )
    
    para: int = Field(
        default=0,
        ge=0,
        description="Previous deliveries after 20 weeks"
    )
    
    abortus: int = Field(
        default=0,
        ge=0,
        description="Previous pregnancies ending before 20 weeks"
    )
    
    living_children: int = Field(
        default=0,
        ge=0
    )
    
    # Blood type (critical for Rh incompatibility)
    blood_type: Optional[str] = Field(
        default=None,
        max_length=10
    )
    
    rh_factor: Optional[str] = Field(
        default=None,
        max_length=10,
        description="Positive/Negative"
    )
    
    rh_antibody_status: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Sensitized/Not sensitized"
    )
    
    # Risk factors
    is_high_risk: bool = Field(default=False)
    risk_factors: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="List of risk factors"
    )
    
    # Multiple pregnancy
    is_multiple: bool = Field(default=False)
    fetus_count: int = Field(default=1)
    
    # Delivery outcome (filled when delivered)
    delivery_date: Optional[datetime] = Field(default=None)
    delivery_method: Optional[DeliveryMethod] = Field(
        default=None,
        sa_column=Column(String(30), nullable=True)
    )
    
    delivery_location_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True)
    )
    
    deliverer_id: Optional[uuid.UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True),
        description="Doctor who performed delivery"
    )
    
    # Newborn info (for live births)
    newborn_data: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Newborn info: weight, apgar, etc."
    )
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    
    @property
    def gestational_age_weeks(self) -> Optional[int]:
        """Calculate current gestational age in weeks."""
        if self.status != PregnancyStatus.ACTIVE:
            return None
        days = (date.today() - self.lmp_date).days
        return days // 7
    
    @property
    def gestational_age_days(self) -> Optional[int]:
        """Calculate current gestational age in days."""
        if self.status != PregnancyStatus.ACTIVE:
            return None
        days = (date.today() - self.lmp_date).days
        return days % 7
    
    @property
    def trimester(self) -> Optional[int]:
        """Calculate current trimester."""
        weeks = self.gestational_age_weeks
        if weeks is None:
            return None
        if weeks < 14:
            return 1
        elif weeks < 28:
            return 2
        else:
            return 3
    
    def __repr__(self) -> str:
        return f"<Pregnancy {self.patient_id} - G{self.gravida}P{self.para} ({self.status})>"


# =============================================================================
# PRENATAL VISIT
# =============================================================================

class PrenatalVisit(SQLModel, table=True):
    """
    Prenatal care visit.
    
    Extension of med_encounters for pregnancy-specific data.
    Tracks fetal development and maternal health.
    """
    __tablename__ = "obs_prenatal_visits"
    
    # Primary key
    id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True)
    )
    
    # Tenant isolation
    tenant_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    )
    
    # Encounter (extends encounter with prenatal data)
    encounter_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("med_encounters.id"), nullable=False, unique=True)
    )
    
    # Pregnancy
    pregnancy_id: uuid.UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("obs_pregnancies.id"), nullable=False, index=True)
    )
    
    # Gestational age at visit
    gestational_weeks: int = Field(
        ge=0,
        le=45,
        description="Gestational age in weeks"
    )
    
    gestational_days: int = Field(
        default=0,
        ge=0,
        le=6,
        description="Additional days"
    )
    
    # Maternal measurements
    weight_kg: Optional[float] = Field(default=None)
    weight_gain_kg: Optional[float] = Field(
        default=None,
        description="Weight gain since last visit"
    )
    
    blood_pressure_systolic: Optional[int] = Field(default=None)
    blood_pressure_diastolic: Optional[int] = Field(default=None)
    
    # Fundal height (cm, correlates with weeks after 20 weeks)
    fundal_height_cm: Optional[float] = Field(
        default=None,
        description="Fundal height in cm"
    )
    
    # Fetal data
    fetal_heart_rate: Optional[int] = Field(
        default=None,
        ge=60,
        le=200,
        description="Fetal heart rate (BPM)"
    )
    
    fetal_movement: Optional[bool] = Field(
        default=None,
        description="Fetal movement reported"
    )
    
    fetal_presentation: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Cephalic, Breech, Transverse"
    )
    
    fetal_position: Optional[str] = Field(
        default=None,
        max_length=50,
        description="LOA, ROA, etc."
    )
    
    # Cervical exam (later in pregnancy)
    cervical_dilation_cm: Optional[float] = Field(default=None)
    cervical_effacement_percent: Optional[int] = Field(default=None)
    station: Optional[str] = Field(
        default=None,
        max_length=10,
        description="-3 to +3"
    )
    
    # Urine
    urine_protein: Optional[str] = Field(
        default=None,
        max_length=20,
        description="Negative, Trace, +1, +2, etc."
    )
    
    urine_glucose: Optional[str] = Field(
        default=None,
        max_length=20
    )
    
    # Edema
    edema: Optional[str] = Field(
        default=None,
        max_length=50,
        description="None, Mild, Moderate, Severe"
    )
    
    # Symptoms
    symptoms: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Symptoms reported: nausea, bleeding, contractions, etc."
    )
    
    # Ultrasound data (if performed)
    ultrasound_data: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
        description="Ultrasound findings if performed"
    )
    
    # Labs ordered
    labs_ordered: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="[]"),
        description="Lab tests ordered at this visit"
    )
    
    # Next appointment
    next_visit_weeks: Optional[int] = Field(
        default=None,
        description="Weeks until next visit"
    )
    
    # Notes
    notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True)
    )
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"<PrenatalVisit {self.gestational_weeks}w{self.gestational_days}d>"
