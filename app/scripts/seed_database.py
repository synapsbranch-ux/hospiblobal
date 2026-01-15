"""
HOSPIGLOBAL - Database Seeding Script
======================================
Populates reference tables with the product catalog data.

Tables:
- catalog_quotas: Technical limits (users, storage, AI, emails)
- catalog_features: System capabilities (namespaced)
- plans: Commercial offerings (Specialist, Clinic, Institution, Hospital)
- market_addons: Purchasable add-on modules

Usage:
    python -m app.scripts.seed_database

WARNING: This script DROPS and recreates reference data.
         Do not run in production without backup!
"""

import asyncio
import logging
from typing import List

from app.core.config import settings
from app.core.database import db_manager
from app.module.admin.models import (
    CatalogQuota, CatalogFeature, Plan, MarketAddon,
    PlanFeatureLink, AddonFeatureLink, FeatureCategory
)
from app.module.auth.models import User  # Register User model for create_all

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =============================================================================
# CATALOG QUOTAS - Technical Limits
# =============================================================================

QUOTAS: List[dict] = [
    {
        "id": "q:users",
        "name": "Staff Members",
        "unit": "count",
        "description": "Number of active employee accounts.",
        "default_value": 2
    },
    {
        "id": "q:storage",
        "name": "Disk Space",
        "unit": "GB",
        "description": "File storage capacity (PDF, Images).",
        "default_value": 5
    },
    {
        "id": "q:ai_requests",
        "name": "AI Credits",
        "unit": "credits",
        "description": "Number of AI API calls (Scribe, Diagnostics).",
        "default_value": 0
    },
    {
        "id": "q:emails_marketing",
        "name": "Email Campaigns",
        "unit": "count/mo",
        "description": "Number of marketing/notification emails sent per month.",
        "default_value": 0
    },
    {
        "id": "q:landing_pages",
        "name": "Landing Pages",
        "unit": "count",
        "description": "Number of active public web pages.",
        "default_value": 0
    },
]


# =============================================================================
# CATALOG FEATURES - System Capabilities (Namespaced)
# =============================================================================

FEATURES: List[dict] = [
    # --- A. Core & Admin (Foundation) ---
    {"id": "core:access", "name": "Dashboard Access", "category": FeatureCategory.MODULE, "is_core": True,
     "description": "Access to the main dashboard."},
    {"id": "core:crm:basic", "name": "Patient Management", "category": FeatureCategory.MODULE, "is_core": True,
     "description": "Patient records management (Demographics, Contacts)."},
    {"id": "core:calendar", "name": "Calendar & Appointments", "category": FeatureCategory.MODULE, "is_core": True,
     "description": "Scheduling and appointment management."},
    {"id": "tech:custom_domain", "name": "Custom Domain", "category": FeatureCategory.INTEGRATION,
     "description": "Use your own domain (e.g., portal.myclinic.com)."},
    
    # --- B. Digital Presence (Marketing) ---
    {"id": "mkt:landing:builder", "name": "Landing Page Builder", "category": FeatureCategory.ADDON,
     "description": "Drag & drop web page editor."},
    {"id": "mkt:email:pro", "name": "Pro Email Management", "category": FeatureCategory.ADDON,
     "description": "Professional email management (@myclinic.com)."},
    {"id": "mkt:seo:basic", "name": "SEO Tools", "category": FeatureCategory.ADDON,
     "description": "Basic SEO tools for landing pages."},
    
    # --- C. Administration (Management) ---
    {"id": "adm:billing:cash", "name": "Cash Billing", "category": FeatureCategory.MODULE,
     "description": "Simple billing (Receipts/Cash payments)."},
    {"id": "adm:billing:insurance", "name": "Insurance Billing", "category": FeatureCategory.MODULE,
     "description": "Third-party billing, Insurance claims, Complex quotes."},
    {"id": "adm:hr:staff", "name": "Staff Management", "category": FeatureCategory.MODULE,
     "description": "Employee records and contracts."},
    {"id": "adm:hr:payroll", "name": "Payroll", "category": FeatureCategory.MODULE,
     "description": "Salary calculations and bonuses."},
    {"id": "adm:stock:basic", "name": "Basic Inventory", "category": FeatureCategory.MODULE,
     "description": "Simple stock in/out tracking."},
    {"id": "adm:stock:pharma", "name": "Pharmacy Inventory", "category": FeatureCategory.MODULE,
     "description": "Batch management, expiration tracking, suppliers."},
    {"id": "adm:reports:fin", "name": "Financial Reports", "category": FeatureCategory.REPORTING,
     "description": "Advanced financial reporting."},
    
    # --- D. Clinical / Medical (General) ---
    {"id": "med:consult:note", "name": "Consultation Notes", "category": FeatureCategory.MODULE,
     "description": "Free-form consultation notes."},
    {"id": "med:triage", "name": "Smart Triage", "category": FeatureCategory.MODULE,
     "description": "Intelligent queue management (Emergency)."},
    {"id": "med:inpatient:adt", "name": "Bed Management", "category": FeatureCategory.MODULE,
     "description": "Inpatient bed management (Admission/Discharge/Transfer)."},
    {"id": "med:prescriptions", "name": "E-Prescriptions", "category": FeatureCategory.MODULE,
     "description": "Electronic prescriptions."},
    
    # --- E. Specialties (Verticals) ---
    {"id": "spec:dental:chart", "name": "Dental Chart", "category": FeatureCategory.MODULE,
     "description": "Odontogram (Dental diagram)."},
    {"id": "spec:ophta:refraction", "name": "Refraction Tests", "category": FeatureCategory.MODULE,
     "description": "Visual measurements."},
    {"id": "spec:lab:order", "name": "Lab Orders", "category": FeatureCategory.MODULE,
     "description": "Create laboratory analysis requests."},
    {"id": "spec:lab:process", "name": "Lab Processing", "category": FeatureCategory.MODULE,
     "description": "Results entry and technical validation."},
    {"id": "spec:radio:pacs", "name": "PACS Viewer", "category": FeatureCategory.MODULE,
     "description": "DICOM image viewer (Radiology)."},
    {"id": "spec:radio:voice", "name": "Voice Dictation", "category": FeatureCategory.MODULE,
     "description": "Voice dictation for radiology reports."},
    
    # --- F. Artificial Intelligence (AI) ---
    {"id": "ai:scribe", "name": "AI Scribe", "category": FeatureCategory.ADDON,
     "description": "Automatic consultation transcription."},
    {"id": "ai:doc_parser", "name": "AI Document Parser", "category": FeatureCategory.ADDON,
     "description": "Automatic PDF reading (External lab results)."},
]


# =============================================================================
# PLANS - Commercial Offerings
# =============================================================================

PLANS: List[dict] = [
    {
        "id": "tier_specialist",
        "name": "Specialist / Solo",
        "description": "For independent practices (Dentist, Ophthalmologist, Psychiatrist).",
        "price_cents": 5000,  # $50.00
        "is_active": True,
        "quota_limits": {
            "q:users": 2,
            "q:storage": 5,
            "q:ai_requests": 0,
            "q:emails_marketing": 0,
            "q:landing_pages": 0
        },
        "features": [
            "core:access", "core:crm:basic", "core:calendar",
            "adm:billing:cash",
            "med:consult:note", "med:prescriptions"
        ]
    },
    {
        "id": "tier_clinic",
        "name": "Clinic Standard",
        "description": "For group practices (General Practitioners).",
        "price_cents": 7500,  # $75.00
        "is_active": True,
        "quota_limits": {
            "q:users": 5,
            "q:storage": 20,
            "q:ai_requests": 0,
            "q:emails_marketing": 0,
            "q:landing_pages": 0
        },
        "features": [
            # Tier 1 features
            "core:access", "core:crm:basic", "core:calendar",
            "adm:billing:cash",
            "med:consult:note", "med:prescriptions",
            # Tier 2 additions
            "spec:lab:order"
        ]
    },
    {
        "id": "tier_institution",
        "name": "Institution / Polyclinic",
        "description": "For multi-specialty centers.",
        "price_cents": 20000,  # $200.00
        "is_active": True,
        "quota_limits": {
            "q:users": 20,
            "q:storage": 100,
            "q:ai_requests": 0,
            "q:emails_marketing": 500,
            "q:landing_pages": 5
        },
        "features": [
            # Tier 2 features
            "core:access", "core:crm:basic", "core:calendar",
            "adm:billing:cash",
            "med:consult:note", "med:prescriptions",
            "spec:lab:order",
            # Tier 3 additions
            "adm:billing:insurance", "adm:hr:staff", "adm:stock:basic",
            # Digital Pack INCLUDED
            "mkt:landing:builder", "mkt:email:pro", "mkt:seo:basic", "tech:custom_domain"
        ]
    },
    {
        "id": "tier_hospital",
        "name": "Hospital Enterprise",
        "description": "Full-service hospital (Beds + Emergency).",
        "price_cents": 50000,  # $500.00
        "is_active": True,
        "quota_limits": {
            "q:users": 50,
            "q:storage": 1000,  # 1 TB
            "q:ai_requests": 0,
            "q:emails_marketing": 5000,
            "q:landing_pages": 10
        },
        "features": [
            # Tier 3 features
            "core:access", "core:crm:basic", "core:calendar",
            "adm:billing:cash", "adm:billing:insurance",
            "adm:hr:staff",
            "adm:stock:basic",
            "med:consult:note", "med:prescriptions",
            "spec:lab:order",
            "mkt:landing:builder", "mkt:email:pro", "mkt:seo:basic", "tech:custom_domain",
            # Tier 4 additions
            "med:inpatient:adt", "med:triage",
            "spec:lab:process",
            "adm:stock:pharma",
            "adm:hr:payroll"
        ]
    },
]


# =============================================================================
# MARKET ADDONS - Purchasable Modules
# =============================================================================

ADDONS: List[dict] = [
    {
        "id": "addon_digital_pack",
        "name": "Digital Presence Pack",
        "description": "Website, professional email, SEO, custom domain.",
        "price_cents": 2000,  # $20.00
        "is_active": True,
        "features": ["mkt:landing:builder", "mkt:email:pro", "mkt:seo:basic", "tech:custom_domain"],
        "quota_bonuses": {"q:emails_marketing": 1000, "q:landing_pages": 5}
    },
    {
        "id": "addon_lab_full",
        "name": "Full Laboratory",
        "description": "Laboratory order creation and result processing.",
        "price_cents": 3000,  # $30.00
        "is_active": True,
        "features": ["spec:lab:order", "spec:lab:process"],
        "quota_bonuses": {}
    },
    {
        "id": "addon_pharma_retail",
        "name": "Pharmacy Retail",
        "description": "Pharmacy management with batch and expiration tracking.",
        "price_cents": 3000,  # $30.00
        "is_active": True,
        "features": ["adm:stock:pharma", "med:prescriptions"],
        "quota_bonuses": {}
    },
    {
        "id": "addon_radiology",
        "name": "Radiology Center",
        "description": "DICOM viewer and voice dictation.",
        "price_cents": 4000,  # $40.00
        "is_active": True,
        "features": ["spec:radio:pacs", "spec:radio:voice"],
        "quota_bonuses": {"q:storage": 50}
    },
    {
        "id": "addon_billing_adv",
        "name": "Billing Expert",
        "description": "Insurance billing and financial reports.",
        "price_cents": 3000,  # $30.00
        "is_active": True,
        "features": ["adm:billing:insurance", "adm:reports:fin"],
        "quota_bonuses": {}
    },
    {
        "id": "addon_ai_copilot",
        "name": "AI Copilot",
        "description": "AI transcription and document parsing.",
        "price_cents": 5000,  # $50.00
        "is_active": True,
        "features": ["ai:scribe", "ai:doc_parser"],
        "quota_bonuses": {"q:ai_requests": 500}
    },
]


# =============================================================================
# SEEDING FUNCTIONS
# =============================================================================

async def seed_quotas(db) -> int:
    """Insert all quota definitions."""
    count = 0
    for data in QUOTAS:
        quota = CatalogQuota(**data)
        db.add(quota)
        count += 1
    await db.flush()
    logger.info(f"✅ Inserted {count} quotas")
    return count


async def seed_features(db) -> int:
    """Insert all feature definitions."""
    count = 0
    for data in FEATURES:
        feature = CatalogFeature(**data)
        db.add(feature)
        count += 1
    await db.flush()
    logger.info(f"✅ Inserted {count} features")
    return count


async def seed_plans(db) -> int:
    """Insert all plans with their feature links."""
    count = 0
    for data in PLANS:
        feature_ids = data.pop("features")
        plan = Plan(**data)
        db.add(plan)
        await db.flush()
        
        # Create feature links
        for feature_id in feature_ids:
            link = PlanFeatureLink(plan_id=plan.id, feature_id=feature_id)
            db.add(link)
        
        count += 1
    await db.flush()
    logger.info(f"✅ Inserted {count} plans")
    return count


async def seed_addons(db) -> int:
    """Insert all addons with their feature links."""
    count = 0
    for data in ADDONS:
        feature_ids = data.pop("features")
        data.pop("quota_bonuses", None)  # Stored separately or in description
        addon = MarketAddon(**data)
        db.add(addon)
        await db.flush()
        
        # Create feature links
        for feature_id in feature_ids:
            link = AddonFeatureLink(addon_id=addon.id, feature_id=feature_id)
            db.add(link)
        
        count += 1
    await db.flush()
    logger.info(f"✅ Inserted {count} addons")
    return count


async def run_seed():
    """Main seeding function."""
    logger.info("🌱 Starting database seeding...")
    
    # Initialize database
    db_manager.init(settings.DATABASE_URL)
    
    # Drop and recreate tables for clean seed
    logger.warning("⚠️ Dropping all tables...")
    await db_manager.drop_tables()
    
    logger.info("📦 Creating tables...")
    await db_manager.create_tables()
    
    # Run seeding in transaction
    async with db_manager.get_session() as db:
        try:
            await seed_quotas(db)
            await seed_features(db)
            await seed_plans(db)
            await seed_addons(db)
            
            await db.commit()
            logger.info("🎉 Database seeding completed successfully!")
            
        except Exception as e:
            await db.rollback()
            logger.error(f"❌ Seeding failed: {e}")
            raise
    
    await db_manager.disconnect()


if __name__ == "__main__":
    asyncio.run(run_seed())
