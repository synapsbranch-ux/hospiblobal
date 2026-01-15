"""
HospiGlobal - Feature Catalog Data
===================================
All available features in the system.
"""

from enum import Enum


class FeatureCategory(str, Enum):
    MODULE = "module"
    INTEGRATION = "integration"
    SECURITY = "security"
    REPORTING = "reporting"
    ADDON = "addon"


FEATURES = [
    # ==========================================================================
    # CORE EMR (Included in all plans)
    # ==========================================================================
    {"id": "mod:emr:patients", "name": "Patient Management", "category": FeatureCategory.MODULE, "is_core": True, "description": "Create, search, and manage patient records"},
    {"id": "mod:emr:history", "name": "Medical History", "category": FeatureCategory.MODULE, "is_core": True, "description": "Track patient medical history and conditions"},
    {"id": "mod:emr:allergies", "name": "Allergy Management", "category": FeatureCategory.MODULE, "is_core": True, "description": "Record and alert on patient allergies"},
    {"id": "mod:emr:documents", "name": "Document Storage", "category": FeatureCategory.MODULE, "is_core": True, "description": "Upload and manage patient documents"},
    
    # ==========================================================================
    # CORE CLINICAL (Included in all plans)
    # ==========================================================================
    {"id": "mod:clinical:appointments", "name": "Appointments", "category": FeatureCategory.MODULE, "is_core": True, "description": "Schedule and manage appointments"},
    {"id": "mod:clinical:encounters", "name": "Encounters", "category": FeatureCategory.MODULE, "is_core": True, "description": "Document patient visits and consultations"},
    {"id": "mod:clinical:vitals", "name": "Vital Signs", "category": FeatureCategory.MODULE, "is_core": True, "description": "Record patient vital signs"},
    {"id": "mod:clinical:diagnoses", "name": "Diagnosis Entry", "category": FeatureCategory.MODULE, "is_core": True, "description": "Enter ICD-10 diagnoses"},
    {"id": "mod:clinical:prescriptions", "name": "Basic Prescriptions", "category": FeatureCategory.MODULE, "is_core": True, "description": "Write and manage prescriptions"},
    
    # ==========================================================================
    # INVENTORY MODULE
    # ==========================================================================
    {"id": "mod:inventory:products", "name": "Product Catalog", "category": FeatureCategory.ADDON, "is_core": False, "description": "Manage drug and supply catalog"},
    {"id": "mod:inventory:stock", "name": "Stock Management", "category": FeatureCategory.ADDON, "is_core": False, "description": "Track inventory levels and lots"},
    {"id": "mod:inventory:movements", "name": "Stock Movements", "category": FeatureCategory.ADDON, "is_core": False, "description": "Audit trail for stock changes"},
    {"id": "mod:inventory:expiry", "name": "Expiry Tracking", "category": FeatureCategory.ADDON, "is_core": False, "description": "Track and alert on expiring items"},
    {"id": "mod:inventory:dispensing", "name": "Drug Dispensing", "category": FeatureCategory.ADDON, "is_core": False, "description": "Dispense drugs from prescriptions"},
    
    # ==========================================================================
    # FINANCE / BILLING MODULE
    # ==========================================================================
    {"id": "mod:finance:services", "name": "Service Catalog", "category": FeatureCategory.ADDON, "is_core": False, "description": "Define billable services"},
    {"id": "mod:finance:invoices", "name": "Patient Invoicing", "category": FeatureCategory.ADDON, "is_core": False, "description": "Create and manage patient invoices"},
    {"id": "mod:finance:payments", "name": "Payment Processing", "category": FeatureCategory.ADDON, "is_core": False, "description": "Record patient payments"},
    {"id": "mod:finance:insurance", "name": "Insurance Claims", "category": FeatureCategory.ADDON, "is_core": False, "description": "Manage insurance policies and claims"},
    {"id": "mod:finance:reports", "name": "Financial Reports", "category": FeatureCategory.ADDON, "is_core": False, "description": "Generate financial reports"},
    
    # ==========================================================================
    # LABORATORY MODULE
    # ==========================================================================
    {"id": "mod:lab:orders", "name": "Lab Orders", "category": FeatureCategory.ADDON, "is_core": False, "description": "Order laboratory tests"},
    {"id": "mod:lab:results", "name": "Lab Results", "category": FeatureCategory.ADDON, "is_core": False, "description": "Record and view lab results"},
    {"id": "mod:lab:analyzers", "name": "Analyzer Integration", "category": FeatureCategory.ADDON, "is_core": False, "description": "Connect lab analyzers (HL7/ASTM)"},
    {"id": "mod:lab:tracking", "name": "Sample Tracking", "category": FeatureCategory.ADDON, "is_core": False, "description": "Track sample chain of custody"},
    
    # ==========================================================================
    # RADIOLOGY MODULE
    # ==========================================================================
    {"id": "mod:radio:orders", "name": "Radiology Orders", "category": FeatureCategory.ADDON, "is_core": False, "description": "Order imaging studies"},
    {"id": "mod:radio:reporting", "name": "Radiology Reporting", "category": FeatureCategory.ADDON, "is_core": False, "description": "Create radiology reports"},
    {"id": "mod:radio:pacs", "name": "PACS Integration", "category": FeatureCategory.ADDON, "is_core": False, "description": "Connect to PACS viewer"},
    {"id": "mod:radio:dictation", "name": "Voice Dictation", "category": FeatureCategory.ADDON, "is_core": False, "description": "Voice-to-text for reports"},
    
    # ==========================================================================
    # HOSPITAL / INPATIENT MODULE
    # ==========================================================================
    {"id": "mod:hospital:admissions", "name": "Patient Admissions", "category": FeatureCategory.ADDON, "is_core": False, "description": "Manage inpatient admissions"},
    {"id": "mod:hospital:beds", "name": "Bed Management", "category": FeatureCategory.ADDON, "is_core": False, "description": "Track bed inventory and availability"},
    {"id": "mod:hospital:transfers", "name": "Patient Transfers", "category": FeatureCategory.ADDON, "is_core": False, "description": "Transfer patients between beds/units"},
    {"id": "mod:hospital:discharge", "name": "Discharge Planning", "category": FeatureCategory.ADDON, "is_core": False, "description": "Manage patient discharge"},
    
    # ==========================================================================
    # OPHTHALMOLOGY SPECIALTY
    # ==========================================================================
    {"id": "mod:ophtalmo:exams", "name": "Eye Exams", "category": FeatureCategory.ADDON, "is_core": False, "description": "Record eye examination data"},
    {"id": "mod:ophtalmo:refraction", "name": "Refraction Data", "category": FeatureCategory.ADDON, "is_core": False, "description": "Store vision measurements"},
    {"id": "mod:ophtalmo:prescriptions", "name": "Optical Prescriptions", "category": FeatureCategory.ADDON, "is_core": False, "description": "Issue glasses/contact prescriptions"},
    
    # ==========================================================================
    # DENTAL SPECIALTY
    # ==========================================================================
    {"id": "mod:dental:charts", "name": "Dental Charts", "category": FeatureCategory.ADDON, "is_core": False, "description": "Interactive dental chart (odontogram)"},
    {"id": "mod:dental:treatments", "name": "Dental Treatments", "category": FeatureCategory.ADDON, "is_core": False, "description": "Record dental procedures"},
    
    # ==========================================================================
    # OB/GYN SPECIALTY
    # ==========================================================================
    {"id": "mod:obgyn:pregnancies", "name": "Pregnancy Tracking", "category": FeatureCategory.ADDON, "is_core": False, "description": "Track patient pregnancies"},
    {"id": "mod:obgyn:prenatal", "name": "Prenatal Visits", "category": FeatureCategory.ADDON, "is_core": False, "description": "Record prenatal care visits"},
    {"id": "mod:obgyn:delivery", "name": "Delivery Recording", "category": FeatureCategory.ADDON, "is_core": False, "description": "Document deliveries and outcomes"},
    
    # ==========================================================================
    # INTEGRATIONS
    # ==========================================================================
    {"id": "int:hl7_v2", "name": "HL7 v2.x Integration", "category": FeatureCategory.INTEGRATION, "is_core": False, "description": "Connect HL7 v2 systems"},
    {"id": "int:fhir", "name": "FHIR API", "category": FeatureCategory.INTEGRATION, "is_core": False, "description": "FHIR R4 interoperability"},
    {"id": "int:sms", "name": "SMS Notifications", "category": FeatureCategory.INTEGRATION, "is_core": False, "description": "Send SMS to patients"},
    {"id": "int:email", "name": "Email Notifications", "category": FeatureCategory.INTEGRATION, "is_core": False, "description": "Send email to patients"},
    
    # ==========================================================================
    # SECURITY
    # ==========================================================================
    {"id": "sec:2fa", "name": "Two-Factor Auth", "category": FeatureCategory.SECURITY, "is_core": False, "description": "Enforce 2FA for users"},
    {"id": "sec:sso_saml", "name": "SSO (SAML)", "category": FeatureCategory.SECURITY, "is_core": False, "description": "Single Sign-On via SAML"},
    {"id": "sec:audit", "name": "Audit Logging", "category": FeatureCategory.SECURITY, "is_core": False, "description": "Full audit trail"},
    
    # ==========================================================================
    # AI FEATURES
    # ==========================================================================
    {"id": "ai:scribe", "name": "AI Scribe", "category": FeatureCategory.ADDON, "is_core": False, "description": "AI-powered clinical note transcription"},
    {"id": "ai:coding", "name": "AI Coding", "category": FeatureCategory.ADDON, "is_core": False, "description": "AI ICD-10 code suggestions"},
    {"id": "ai:summary", "name": "AI Summary", "category": FeatureCategory.ADDON, "is_core": False, "description": "AI patient summary generation"},
]
