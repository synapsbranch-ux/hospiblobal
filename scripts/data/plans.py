"""
HospiGlobal - Subscription Plans Data
======================================
Subscription tiers with pricing, quotas, and included features.
"""

# Quotas définitions
QUOTAS = [
    {"id": "quota:users", "name": "Users", "unit": "users", "description": "Maximum number of staff users", "default_value": 5},
    {"id": "quota:patients", "name": "Patients", "unit": "patients", "description": "Maximum number of patient records", "default_value": 500},
    {"id": "quota:storage", "name": "Storage", "unit": "GB", "description": "Document storage capacity", "default_value": 5},
    {"id": "quota:ai_credits", "name": "AI Credits", "unit": "credits/month", "description": "Monthly AI assistant credits", "default_value": 0},
    {"id": "quota:sms", "name": "SMS", "unit": "sms/month", "description": "Monthly SMS notifications", "default_value": 0},
    {"id": "quota:api_calls", "name": "API Calls", "unit": "calls/day", "description": "Daily API integration calls", "default_value": 0},
]

# Plans d'abonnement
PLANS = [
    {
        "id": "tier_starter",
        "name": "Starter",
        "description": "Perfect for small clinics and solo practitioners. Essential EMR and appointment management.",
        "price_cents": 4900,  # $49/month
        "is_active": True,
        "quota_limits": {
            "quota:users": 5,
            "quota:patients": 500,
            "quota:storage": 5,
            "quota:ai_credits": 0,
            "quota:sms": 0,
            "quota:api_calls": 0,
        },
        "features": [
            # Core EMR (9 features)
            "mod:emr:patients",
            "mod:emr:history",
            "mod:emr:allergies",
            "mod:emr:documents",
            "mod:clinical:appointments",
            "mod:clinical:encounters",
            "mod:clinical:vitals",
            "mod:clinical:diagnoses",
            "mod:clinical:prescriptions",
        ]
    },
    {
        "id": "tier_clinic",
        "name": "Clinic",
        "description": "For growing clinics needing inventory, billing, and communication tools.",
        "price_cents": 14900,  # $149/month
        "is_active": True,
        "quota_limits": {
            "quota:users": 20,
            "quota:patients": 5000,
            "quota:storage": 25,
            "quota:ai_credits": 100,
            "quota:sms": 500,
            "quota:api_calls": 1000,
        },
        "features": [
            # All Starter features
            "mod:emr:patients", "mod:emr:history", "mod:emr:allergies", "mod:emr:documents",
            "mod:clinical:appointments", "mod:clinical:encounters", "mod:clinical:vitals",
            "mod:clinical:diagnoses", "mod:clinical:prescriptions",
            # Inventory features
            "mod:inventory:products", "mod:inventory:stock", "mod:inventory:movements",
            "mod:inventory:expiry", "mod:inventory:dispensing",
            # Finance features
            "mod:finance:services", "mod:finance:invoices", "mod:finance:payments",
            # Integrations
            "int:sms", "int:email",
        ]
    },
    {
        "id": "tier_hospital",
        "name": "Hospital",
        "description": "Enterprise solution for hospitals with lab, radiology, inpatient, and interoperability.",
        "price_cents": 49900,  # $499/month
        "is_active": True,
        "quota_limits": {
            "quota:users": 100,
            "quota:patients": 50000,
            "quota:storage": 100,
            "quota:ai_credits": 1000,
            "quota:sms": 5000,
            "quota:api_calls": 10000,
        },
        "features": [
            # All Clinic features
            "mod:emr:patients", "mod:emr:history", "mod:emr:allergies", "mod:emr:documents",
            "mod:clinical:appointments", "mod:clinical:encounters", "mod:clinical:vitals",
            "mod:clinical:diagnoses", "mod:clinical:prescriptions",
            "mod:inventory:products", "mod:inventory:stock", "mod:inventory:movements",
            "mod:inventory:expiry", "mod:inventory:dispensing",
            "mod:finance:services", "mod:finance:invoices", "mod:finance:payments",
            "mod:finance:insurance", "mod:finance:reports",
            "int:sms", "int:email",
            # Lab features
            "mod:lab:orders", "mod:lab:results", "mod:lab:analyzers", "mod:lab:tracking",
            # Radiology features
            "mod:radio:orders", "mod:radio:reporting", "mod:radio:pacs",
            # Hospital features
            "mod:hospital:admissions", "mod:hospital:beds", "mod:hospital:transfers", "mod:hospital:discharge",
            # Interoperability
            "int:hl7_v2", "int:fhir",
            # Security
            "sec:audit",
        ]
    },
]
