"""
HOSPIGLOBAL - Clinical Module
==============================
Core clinical operations: Appointments, Encounters, Notes, Vitals, Diagnoses, Prescriptions.

This module handles the daily medical workflow from appointment scheduling
to encounter documentation and prescription writing.
"""

from app.module.clinical.models import (
    # Appointments
    Appointment,
    AppointmentStatus,
    AppointmentSource,
    # Encounters
    Encounter,
    EncounterType,
    EncounterStatus,
    # Clinical Notes
    ClinicalNote,
    # Vitals
    Vitals,
    # Diagnoses
    Diagnosis,
    DiagnosisType,
    # Prescriptions
    Prescription,
)

__all__ = [
    "Appointment",
    "AppointmentStatus",
    "AppointmentSource",
    "Encounter",
    "EncounterType",
    "EncounterStatus",
    "ClinicalNote",
    "Vitals",
    "Diagnosis",
    "DiagnosisType",
    "Prescription",
]
