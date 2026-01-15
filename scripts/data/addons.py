"""
HospiGlobal - Marketplace Add-ons Data
========================================
Optional add-ons that can be purchased separately.
"""

ADDONS = [
    {
        "id": "addon_inventory",
        "name": "Inventory & Pharmacy",
        "description": "Complete stock management with drug dispensing, lot tracking, and expiry alerts.",
        "price_cents": 4900,  # $49/month
        "is_active": True,
        "quota_bonuses": {},
        "features": [
            "mod:inventory:products",
            "mod:inventory:stock",
            "mod:inventory:movements",
            "mod:inventory:expiry",
            "mod:inventory:dispensing",
        ]
    },
    {
        "id": "addon_finance",
        "name": "Patient Billing",
        "description": "Full billing suite with invoicing, payments, insurance claims, and financial reports.",
        "price_cents": 7900,  # $79/month
        "is_active": True,
        "quota_bonuses": {},
        "features": [
            "mod:finance:services",
            "mod:finance:invoices",
            "mod:finance:payments",
            "mod:finance:insurance",
            "mod:finance:reports",
        ]
    },
    {
        "id": "addon_lab",
        "name": "Laboratory",
        "description": "Lab information system with test ordering, results management, and analyzer integration.",
        "price_cents": 9900,  # $99/month
        "is_active": True,
        "quota_bonuses": {},
        "features": [
            "mod:lab:orders",
            "mod:lab:results",
            "mod:lab:analyzers",
            "mod:lab:tracking",
        ]
    },
    {
        "id": "addon_radio",
        "name": "Radiology & PACS",
        "description": "Radiology ordering, reporting, PACS integration, and voice dictation.",
        "price_cents": 14900,  # $149/month
        "is_active": True,
        "quota_bonuses": {
            "quota:storage": 50,  # +50GB for images
        },
        "features": [
            "mod:radio:orders",
            "mod:radio:reporting",
            "mod:radio:pacs",
            "mod:radio:dictation",
        ]
    },
    {
        "id": "addon_hospital",
        "name": "Inpatient Management",
        "description": "Hospital module with admissions, bed management, transfers, and discharge planning.",
        "price_cents": 19900,  # $199/month
        "is_active": True,
        "quota_bonuses": {},
        "features": [
            "mod:hospital:admissions",
            "mod:hospital:beds",
            "mod:hospital:transfers",
            "mod:hospital:discharge",
        ]
    },
    {
        "id": "addon_ophtalmo",
        "name": "Ophthalmology",
        "description": "Specialty module for eye clinics with refraction, exams, and optical prescriptions.",
        "price_cents": 5900,  # $59/month
        "is_active": True,
        "quota_bonuses": {},
        "features": [
            "mod:ophtalmo:exams",
            "mod:ophtalmo:refraction",
            "mod:ophtalmo:prescriptions",
        ]
    },
    {
        "id": "addon_dental",
        "name": "Dentistry",
        "description": "Dental specialty module with interactive odontogram and treatment planning.",
        "price_cents": 5900,  # $59/month
        "is_active": True,
        "quota_bonuses": {},
        "features": [
            "mod:dental:charts",
            "mod:dental:treatments",
        ]
    },
    {
        "id": "addon_obgyn",
        "name": "OB/GYN",
        "description": "Obstetrics & Gynecology module with pregnancy tracking and prenatal care.",
        "price_cents": 5900,  # $59/month
        "is_active": True,
        "quota_bonuses": {},
        "features": [
            "mod:obgyn:pregnancies",
            "mod:obgyn:prenatal",
            "mod:obgyn:delivery",
        ]
    },
    {
        "id": "addon_ai",
        "name": "AI Assistant",
        "description": "AI-powered clinical tools: scribe, ICD-10 coding, and patient summaries.",
        "price_cents": 9900,  # $99/month
        "is_active": True,
        "quota_bonuses": {
            "quota:ai_credits": 500,  # +500 credits/month
        },
        "features": [
            "ai:scribe",
            "ai:coding",
            "ai:summary",
        ]
    },
    {
        "id": "addon_security",
        "name": "Enterprise Security",
        "description": "Enhanced security with 2FA enforcement, SSO (SAML), and full audit logging.",
        "price_cents": 7900,  # $79/month
        "is_active": True,
        "quota_bonuses": {},
        "features": [
            "sec:2fa",
            "sec:sso_saml",
            "sec:audit",
        ]
    },
]
