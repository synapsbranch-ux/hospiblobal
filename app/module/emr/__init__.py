"""
HOSPIGLOBAL - EMR Module (Electronic Medical Record)
====================================================
Core patient management: Patient records, Medical History, Allergies, Documents.

This is the foundation of the medical system - all clinical modules
build upon the patient entity defined here.
"""

from app.module.emr.models import (
    Patient,
    PatientSex,
    BloodType,
    MedicalHistory,
    MedicalHistoryStatus,
    Allergy,
    AllergySeverity,
    PatientDocument,
    DocumentType,
)

__all__ = [
    "Patient",
    "PatientSex",
    "BloodType",
    "MedicalHistory",
    "MedicalHistoryStatus",
    "Allergy",
    "AllergySeverity",
    "PatientDocument",
    "DocumentType",
]
