"""
HOSPIGLOBAL - Seed Script for Features and Add-ons
===================================================
Seeds the catalog_features and market_addons tables with initial data.

Usage:
    python -m app.scripts.seed_addons
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import db_manager
from app.core.config import settings
from app.module.admin.models import (
    CatalogFeature, 
    CatalogQuota, 
    Plan, 
    MarketAddon,
    FeatureCategory,
    PlanFeatureLink,
    AddonFeatureLink,
)
from app.module.reference.models import Specialty


# =============================================================================
# CATALOG FEATURES
# =============================================================================

FEATURES = [
    # Core EMR (included in all plans)
    {"id": "mod:emr:patients", "name": "Patient Management", "category": FeatureCategory.MODULE, "is_core": True, "description": "Create, search, and manage patient records"},
    {"id": "mod:emr:history", "name": "Medical History", "category": FeatureCategory.MODULE, "is_core": True, "description": "Track patient medical history and conditions"},
    {"id": "mod:emr:allergies", "name": "Allergy Management", "category": FeatureCategory.MODULE, "is_core": True, "description": "Record and alert on patient allergies"},
    {"id": "mod:emr:documents", "name": "Document Storage", "category": FeatureCategory.MODULE, "is_core": True, "description": "Upload and manage patient documents"},
    
    # Core Clinical
    {"id": "mod:clinical:appointments", "name": "Appointments", "category": FeatureCategory.MODULE, "is_core": True, "description": "Schedule and manage appointments"},
    {"id": "mod:clinical:encounters", "name": "Encounters", "category": FeatureCategory.MODULE, "is_core": True, "description": "Document patient visits and consultations"},
    {"id": "mod:clinical:vitals", "name": "Vital Signs", "category": FeatureCategory.MODULE, "is_core": True, "description": "Record patient vital signs"},
    {"id": "mod:clinical:diagnoses", "name": "Diagnosis Entry", "category": FeatureCategory.MODULE, "is_core": True, "description": "Enter ICD-10 diagnoses"},
    {"id": "mod:clinical:prescriptions", "name": "Basic Prescriptions", "category": FeatureCategory.MODULE, "is_core": True, "description": "Write and manage prescriptions"},
    
    # Add-on: Inventory (Pharmacy)
    {"id": "mod:inventory:products", "name": "Product Catalog", "category": FeatureCategory.ADDON, "description": "Manage drug and supply catalog"},
    {"id": "mod:inventory:stock", "name": "Stock Management", "category": FeatureCategory.ADDON, "description": "Track inventory levels and lots"},
    {"id": "mod:inventory:movements", "name": "Stock Movements", "category": FeatureCategory.ADDON, "description": "Audit trail for stock changes"},
    {"id": "mod:inventory:expiry", "name": "Expiry Tracking", "category": FeatureCategory.ADDON, "description": "Track and alert on expiring items"},
    {"id": "mod:inventory:dispensing", "name": "Drug Dispensing", "category": FeatureCategory.ADDON, "description": "Dispense drugs from prescriptions"},
    
    # Add-on: Patient Billing
    {"id": "mod:finance:services", "name": "Service Catalog", "category": FeatureCategory.ADDON, "description": "Define billable services"},
    {"id": "mod:finance:invoices", "name": "Patient Invoicing", "category": FeatureCategory.ADDON, "description": "Create and manage patient invoices"},
    {"id": "mod:finance:payments", "name": "Payment Processing", "category": FeatureCategory.ADDON, "description": "Record patient payments"},
    {"id": "mod:finance:insurance", "name": "Insurance Claims", "category": FeatureCategory.ADDON, "description": "Manage insurance policies and claims"},
    {"id": "mod:finance:reports", "name": "Financial Reports", "category": FeatureCategory.ADDON, "description": "Generate financial reports"},
    
    # Add-on: Laboratory
    {"id": "mod:lab:orders", "name": "Lab Orders", "category": FeatureCategory.ADDON, "description": "Order laboratory tests"},
    {"id": "mod:lab:results", "name": "Lab Results", "category": FeatureCategory.ADDON, "description": "Record and view lab results"},
    {"id": "mod:lab:analyzers", "name": "Analyzer Integration", "category": FeatureCategory.ADDON, "description": "Connect lab analyzers (HL7/ASTM)"},
    {"id": "mod:lab:tracking", "name": "Sample Tracking", "category": FeatureCategory.ADDON, "description": "Track sample chain of custody"},
    
    # Add-on: Radiology
    {"id": "mod:radio:orders", "name": "Radiology Orders", "category": FeatureCategory.ADDON, "description": "Order imaging studies"},
    {"id": "mod:radio:reporting", "name": "Radiology Reporting", "category": FeatureCategory.ADDON, "description": "Create radiology reports"},
    {"id": "mod:radio:pacs", "name": "PACS Integration", "category": FeatureCategory.ADDON, "description": "Connect to PACS viewer"},
    {"id": "mod:radio:dictation", "name": "Voice Dictation", "category": FeatureCategory.ADDON, "description": "Voice-to-text for reports"},
    
    # Add-on: Hospital (Inpatient)
    {"id": "mod:hospital:admissions", "name": "Patient Admissions", "category": FeatureCategory.ADDON, "description": "Manage inpatient admissions"},
    {"id": "mod:hospital:beds", "name": "Bed Management", "category": FeatureCategory.ADDON, "description": "Track bed inventory and availability"},
    {"id": "mod:hospital:transfers", "name": "Patient Transfers", "category": FeatureCategory.ADDON, "description": "Transfer patients between beds/units"},
    {"id": "mod:hospital:discharge", "name": "Discharge Planning", "category": FeatureCategory.ADDON, "description": "Manage patient discharge"},
    
    # Add-on: Ophthalmology
    {"id": "mod:ophtalmo:exams", "name": "Eye Exams", "category": FeatureCategory.ADDON, "description": "Record eye examination data"},
    {"id": "mod:ophtalmo:refraction", "name": "Refraction Data", "category": FeatureCategory.ADDON, "description": "Store vision measurements"},
    {"id": "mod:ophtalmo:prescriptions", "name": "Glasses Prescriptions", "category": FeatureCategory.ADDON, "description": "Issue optical prescriptions"},
    
    # Add-on: Dental
    {"id": "mod:dental:charts", "name": "Dental Charts", "category": FeatureCategory.ADDON, "description": "Interactive dental chart (odontogram)"},
    {"id": "mod:dental:treatments", "name": "Dental Treatments", "category": FeatureCategory.ADDON, "description": "Record dental procedures"},
    
    # Add-on: OB/GYN
    {"id": "mod:obgyn:pregnancies", "name": "Pregnancy Tracking", "category": FeatureCategory.ADDON, "description": "Track patient pregnancies"},
    {"id": "mod:obgyn:prenatal", "name": "Prenatal Visits", "category": FeatureCategory.ADDON, "description": "Record prenatal care visits"},
    {"id": "mod:obgyn:delivery", "name": "Delivery Recording", "category": FeatureCategory.ADDON, "description": "Document deliveries and outcomes"},
    
    # Integrations
    {"id": "int:hl7_v2", "name": "HL7 v2.x Integration", "category": FeatureCategory.INTEGRATION, "description": "Connect HL7 v2 systems"},
    {"id": "int:fhir", "name": "FHIR API", "category": FeatureCategory.INTEGRATION, "description": "FHIR R4 interoperability"},
    {"id": "int:sms", "name": "SMS Notifications", "category": FeatureCategory.INTEGRATION, "description": "Send SMS to patients"},
    {"id": "int:email", "name": "Email Notifications", "category": FeatureCategory.INTEGRATION, "description": "Send email to patients"},
    
    # Security
    {"id": "sec:2fa", "name": "Two-Factor Authentication", "category": FeatureCategory.SECURITY, "description": "Enforce 2FA for users"},
    {"id": "sec:sso_saml", "name": "SSO (SAML)", "category": FeatureCategory.SECURITY, "description": "Single Sign-On via SAML"},
    {"id": "sec:audit", "name": "Audit Logging", "category": FeatureCategory.SECURITY, "description": "Full audit trail"},
    
    # AI Features
    {"id": "ai:scribe", "name": "AI Scribe", "category": FeatureCategory.ADDON, "description": "AI-powered clinical note transcription"},
    {"id": "ai:coding", "name": "AI Coding", "category": FeatureCategory.ADDON, "description": "AI ICD-10 code suggestions"},
    {"id": "ai:summary", "name": "AI Summary", "category": FeatureCategory.ADDON, "description": "AI patient summary generation"},
]


# =============================================================================
# QUOTAS
# =============================================================================

QUOTAS = [
    {"id": "quota:users", "name": "Users", "unit": "users", "description": "Maximum number of active users", "default_value": 10},
    {"id": "quota:patients", "name": "Patients", "unit": "patients", "description": "Maximum number of patients", "default_value": 1000},
    {"id": "quota:storage", "name": "Storage", "unit": "GB", "description": "Document storage limit", "default_value": 10},
    {"id": "quota:encounters", "name": "Encounters/month", "unit": "encounters", "description": "Monthly encounter limit", "default_value": 500},
    {"id": "quota:api_calls", "name": "API Calls/month", "unit": "calls", "description": "Monthly API call limit", "default_value": 10000},
    {"id": "quota:ai_tokens", "name": "AI Tokens/month", "unit": "tokens", "description": "Monthly AI token limit", "default_value": 100000},
]


# =============================================================================
# PLANS
# =============================================================================

PLANS = [
    {
        "id": "tier_starter",
        "name": "Starter",
        "description": "Perfect for small clinics just getting started",
        "price_cents": 4900,
        "quota_limits": {
            "quota:users": 5,
            "quota:patients": 500,
            "quota:storage": 5,
            "quota:encounters": 200,
        },
        "features": [
            # Core features only
            "mod:emr:patients", "mod:emr:history", "mod:emr:allergies", "mod:emr:documents",
            "mod:clinical:appointments", "mod:clinical:encounters", "mod:clinical:vitals",
            "mod:clinical:diagnoses", "mod:clinical:prescriptions",
        ]
    },
    {
        "id": "tier_clinic",
        "name": "Clinic",
        "description": "For growing clinics with more needs",
        "price_cents": 14900,
        "quota_limits": {
            "quota:users": 20,
            "quota:patients": 5000,
            "quota:storage": 25,
            "quota:encounters": 1000,
        },
        "features": [
            # Core + Inventory + Billing
            "mod:emr:patients", "mod:emr:history", "mod:emr:allergies", "mod:emr:documents",
            "mod:clinical:appointments", "mod:clinical:encounters", "mod:clinical:vitals",
            "mod:clinical:diagnoses", "mod:clinical:prescriptions",
            "mod:inventory:products", "mod:inventory:stock", "mod:inventory:movements",
            "mod:finance:services", "mod:finance:invoices", "mod:finance:payments",
            "int:sms", "int:email",
        ]
    },
    {
        "id": "tier_hospital",
        "name": "Hospital",
        "description": "Complete solution for hospitals",
        "price_cents": 49900,
        "quota_limits": {
            "quota:users": 100,
            "quota:patients": 50000,
            "quota:storage": 100,
            "quota:encounters": 10000,
            "quota:ai_tokens": 500000,
        },
        "features": [
            # Everything except specialty add-ons
            "mod:emr:patients", "mod:emr:history", "mod:emr:allergies", "mod:emr:documents",
            "mod:clinical:appointments", "mod:clinical:encounters", "mod:clinical:vitals",
            "mod:clinical:diagnoses", "mod:clinical:prescriptions",
            "mod:inventory:products", "mod:inventory:stock", "mod:inventory:movements",
            "mod:inventory:expiry", "mod:inventory:dispensing",
            "mod:finance:services", "mod:finance:invoices", "mod:finance:payments",
            "mod:finance:insurance", "mod:finance:reports",
            "mod:lab:orders", "mod:lab:results", "mod:lab:analyzers", "mod:lab:tracking",
            "mod:radio:orders", "mod:radio:reporting", "mod:radio:pacs",
            "mod:hospital:admissions", "mod:hospital:beds", "mod:hospital:transfers", "mod:hospital:discharge",
            "int:hl7_v2", "int:fhir", "int:sms", "int:email",
            "sec:audit",
        ]
    },
]


# =============================================================================
# MARKET ADD-ONS
# =============================================================================

ADDONS = [
    {
        "id": "addon_inventory",
        "name": "Inventory & Pharmacy",
        "description": "Complete pharmacy and inventory management with stock tracking, expiry alerts, and drug dispensing",
        "price_cents": 4900,
        "features": [
            "mod:inventory:products", "mod:inventory:stock", "mod:inventory:movements",
            "mod:inventory:expiry", "mod:inventory:dispensing",
        ]
    },
    {
        "id": "addon_finance",
        "name": "Patient Billing",
        "description": "Full patient billing with service catalog, invoicing, payments, and insurance claims",
        "price_cents": 7900,
        "features": [
            "mod:finance:services", "mod:finance:invoices", "mod:finance:payments",
            "mod:finance:insurance", "mod:finance:reports",
        ]
    },
    {
        "id": "addon_lab",
        "name": "Laboratory",
        "description": "Complete laboratory management with orders, results, analyzer integration, and sample tracking",
        "price_cents": 9900,
        "features": [
            "mod:lab:orders", "mod:lab:results", "mod:lab:analyzers", "mod:lab:tracking",
        ]
    },
    {
        "id": "addon_radio",
        "name": "Radiology & PACS",
        "description": "Radiology workflow with orders, reporting, PACS integration, and voice dictation",
        "price_cents": 14900,
        "features": [
            "mod:radio:orders", "mod:radio:reporting", "mod:radio:pacs", "mod:radio:dictation",
        ]
    },
    {
        "id": "addon_hospital",
        "name": "Inpatient Management",
        "description": "Full inpatient workflow with admissions, bed management, transfers, and discharge planning",
        "price_cents": 19900,
        "features": [
            "mod:hospital:admissions", "mod:hospital:beds", "mod:hospital:transfers", "mod:hospital:discharge",
        ]
    },
    {
        "id": "addon_ophtalmo",
        "name": "Ophthalmology",
        "description": "Specialized tools for eye care including exams, refraction data, and optical prescriptions",
        "price_cents": 5900,
        "features": [
            "mod:ophtalmo:exams", "mod:ophtalmo:refraction", "mod:ophtalmo:prescriptions",
        ]
    },
    {
        "id": "addon_dental",
        "name": "Dentistry",
        "description": "Dental practice tools with interactive charts and treatment recording",
        "price_cents": 5900,
        "features": [
            "mod:dental:charts", "mod:dental:treatments",
        ]
    },
    {
        "id": "addon_obgyn",
        "name": "OB/GYN",
        "description": "Obstetrics and gynecology with pregnancy tracking, prenatal visits, and delivery recording",
        "price_cents": 5900,
        "features": [
            "mod:obgyn:pregnancies", "mod:obgyn:prenatal", "mod:obgyn:delivery",
        ]
    },
    {
        "id": "addon_ai",
        "name": "AI Assistant",
        "description": "AI-powered features including clinical transcription, coding suggestions, and patient summaries",
        "price_cents": 9900,
        "features": [
            "ai:scribe", "ai:coding", "ai:summary",
        ]
    },
]


# =============================================================================
# SPECIALTIES
# =============================================================================

SPECIALTIES = [
    {"code": "GP", "name": "Médecine Générale", "name_en": "General Practice", "icon": "stethoscope", "color": "#3B82F6", "default_duration_minutes": 20},
    {"code": "CARDIO", "name": "Cardiologie", "name_en": "Cardiology", "icon": "heart", "color": "#EF4444", "default_duration_minutes": 30},
    {"code": "NEURO", "name": "Neurologie", "name_en": "Neurology", "icon": "brain", "color": "#8B5CF6", "default_duration_minutes": 45},
    {"code": "ORTHO", "name": "Orthopédie", "name_en": "Orthopedics", "icon": "bone", "color": "#F59E0B", "default_duration_minutes": 30},
    {"code": "DERMA", "name": "Dermatologie", "name_en": "Dermatology", "icon": "fingerprint", "color": "#EC4899", "default_duration_minutes": 20},
    {"code": "OPHTALMO", "name": "Ophtalmologie", "name_en": "Ophthalmology", "icon": "eye", "color": "#06B6D4", "default_duration_minutes": 30},
    {"code": "ORL", "name": "Oto-Rhino-Laryngologie", "name_en": "ENT", "icon": "ear", "color": "#10B981", "default_duration_minutes": 25},
    {"code": "PEDIA", "name": "Pédiatrie", "name_en": "Pediatrics", "icon": "baby", "color": "#F472B6", "default_duration_minutes": 25},
    {"code": "GYNECO", "name": "Gynécologie", "name_en": "Gynecology", "icon": "venus", "color": "#A855F7", "default_duration_minutes": 30},
    {"code": "OBST", "name": "Obstétrique", "name_en": "Obstetrics", "icon": "pregnant", "color": "#F97316", "default_duration_minutes": 30},
    {"code": "URO", "name": "Urologie", "name_en": "Urology", "icon": "kidney", "color": "#0EA5E9", "default_duration_minutes": 30},
    {"code": "GASTRO", "name": "Gastro-entérologie", "name_en": "Gastroenterology", "icon": "stomach", "color": "#84CC16", "default_duration_minutes": 30},
    {"code": "PNEUMO", "name": "Pneumologie", "name_en": "Pulmonology", "icon": "lungs", "color": "#22D3EE", "default_duration_minutes": 30},
    {"code": "ENDOC", "name": "Endocrinologie", "name_en": "Endocrinology", "icon": "thyroid", "color": "#FBBF24", "default_duration_minutes": 30},
    {"code": "NEPHRO", "name": "Néphrologie", "name_en": "Nephrology", "icon": "kidney", "color": "#7C3AED", "default_duration_minutes": 30},
    {"code": "RHEUMA", "name": "Rhumatologie", "name_en": "Rheumatology", "icon": "bone", "color": "#DC2626", "default_duration_minutes": 30},
    {"code": "DENTAL", "name": "Dentisterie", "name_en": "Dentistry", "icon": "tooth", "color": "#14B8A6", "default_duration_minutes": 45},
    {"code": "PSYCH", "name": "Psychiatrie", "name_en": "Psychiatry", "icon": "brain", "color": "#6366F1", "default_duration_minutes": 60},
    {"code": "RADIO", "name": "Radiologie", "name_en": "Radiology", "icon": "xray", "color": "#64748B", "default_duration_minutes": 15},
    {"code": "PATHO", "name": "Pathologie", "name_en": "Pathology", "icon": "microscope", "color": "#A3A3A3", "default_duration_minutes": 0},
    {"code": "ANESTH", "name": "Anesthésiologie", "name_en": "Anesthesiology", "icon": "syringe", "color": "#475569", "default_duration_minutes": 30},
    {"code": "SURG", "name": "Chirurgie Générale", "name_en": "General Surgery", "icon": "scalpel", "color": "#1E40AF", "default_duration_minutes": 30},
    {"code": "ER", "name": "Urgences", "name_en": "Emergency Medicine", "icon": "ambulance", "color": "#B91C1C", "default_duration_minutes": 15},
]


# =============================================================================
# SEED FUNCTIONS
# =============================================================================

async def seed_features(db: AsyncSession):
    """Seed catalog features."""
    print("Seeding features...")
    for feature_data in FEATURES:
        # Check if exists
        result = await db.execute(
            select(CatalogFeature).where(CatalogFeature.id == feature_data["id"])
        )
        if not result.scalar_one_or_none():
            feature = CatalogFeature(**feature_data)
            db.add(feature)
            print(f"  Added feature: {feature_data['id']}")
    
    await db.commit()
    print(f"✅ Seeded {len(FEATURES)} features")


async def seed_quotas(db: AsyncSession):
    """Seed catalog quotas."""
    print("Seeding quotas...")
    for quota_data in QUOTAS:
        result = await db.execute(
            select(CatalogQuota).where(CatalogQuota.id == quota_data["id"])
        )
        if not result.scalar_one_or_none():
            quota = CatalogQuota(**quota_data)
            db.add(quota)
            print(f"  Added quota: {quota_data['id']}")
    
    await db.commit()
    print(f"✅ Seeded {len(QUOTAS)} quotas")


async def seed_plans(db: AsyncSession):
    """Seed subscription plans."""
    print("Seeding plans...")
    for plan_data in PLANS:
        result = await db.execute(
            select(Plan).where(Plan.id == plan_data["id"])
        )
        if not result.scalar_one_or_none():
            plan = Plan(
                id=plan_data["id"],
                name=plan_data["name"],
                description=plan_data["description"],
                price_cents=plan_data["price_cents"],
                quota_limits=plan_data["quota_limits"],
            )
            db.add(plan)
            await db.flush()
            
            # Add feature links
            for feature_id in plan_data.get("features", []):
                link = PlanFeatureLink(plan_id=plan.id, feature_id=feature_id)
                db.add(link)
            
            print(f"  Added plan: {plan_data['id']}")
    
    await db.commit()
    print(f"✅ Seeded {len(PLANS)} plans")


async def seed_addons(db: AsyncSession):
    """Seed marketplace add-ons."""
    print("Seeding add-ons...")
    for addon_data in ADDONS:
        result = await db.execute(
            select(MarketAddon).where(MarketAddon.id == addon_data["id"])
        )
        if not result.scalar_one_or_none():
            addon = MarketAddon(
                id=addon_data["id"],
                name=addon_data["name"],
                description=addon_data["description"],
                price_cents=addon_data["price_cents"],
            )
            db.add(addon)
            await db.flush()
            
            # Add feature links
            for feature_id in addon_data.get("features", []):
                link = AddonFeatureLink(addon_id=addon.id, feature_id=feature_id)
                db.add(link)
            
            print(f"  Added addon: {addon_data['id']}")
    
    await db.commit()
    print(f"✅ Seeded {len(ADDONS)} add-ons")


async def seed_specialties(db: AsyncSession):
    """Seed medical specialties."""
    print("Seeding specialties...")
    for spec_data in SPECIALTIES:
        result = await db.execute(
            select(Specialty).where(Specialty.code == spec_data["code"])
        )
        if not result.scalar_one_or_none():
            specialty = Specialty(**spec_data)
            db.add(specialty)
            print(f"  Added specialty: {spec_data['code']}")
    
    await db.commit()
    print(f"✅ Seeded {len(SPECIALTIES)} specialties")


async def main():
    """Main seed function."""
    print("=" * 60)
    print("HOSPIGLOBAL - Database Seeding")
    print("=" * 60)
    
    # Initialize database
    db_manager.init(settings.DATABASE_URL)
    
    async with db_manager.get_session() as db:
        await seed_features(db)
        await seed_quotas(db)
        await seed_plans(db)
        await seed_addons(db)
        await seed_specialties(db)
    
    print("=" * 60)
    print("✅ All seed data inserted successfully!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
