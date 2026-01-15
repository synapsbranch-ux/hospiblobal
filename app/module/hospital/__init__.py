"""
HOSPIGLOBAL - Hospital Module (Add-on)
=======================================
Inpatient management: Admissions, Beds, Bed Assignments.
"""

from app.module.hospital.models import (
    Admission,
    DischargeDisposition,
    Bed,
    BedStatus,
    BedAssignment,
)

__all__ = [
    "Admission",
    "DischargeDisposition",
    "Bed",
    "BedStatus",
    "BedAssignment",
]
