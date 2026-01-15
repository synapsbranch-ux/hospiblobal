"""
HOSPIGLOBAL - Specialty Modules (Add-ons)
==========================================
Specialty-specific extensions:
    - Ophthalmology: Eye exams and glasses prescriptions
    - Dental: Dental charts and treatments
    - OB/GYN: Pregnancy and prenatal care
"""

from app.module.specialty.ophthalmology import (
    OphExam,
    OphExamType,
    OphPrescription,
    OphPrescriptionType,
)
from app.module.specialty.dental import (
    DentalChart,
    DentalTreatment,
)
from app.module.specialty.obgyn import (
    Pregnancy,
    PregnancyStatus,
    PrenatalVisit,
)

__all__ = [
    # Ophthalmology
    "OphExam",
    "OphExamType",
    "OphPrescription",
    "OphPrescriptionType",
    # Dental
    "DentalChart",
    "DentalTreatment",
    # OB/GYN
    "Pregnancy",
    "PregnancyStatus",
    "PrenatalVisit",
]
