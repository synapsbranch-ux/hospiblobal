"""
HospiGlobal - Database Seed Script
====================================
Populates all reference tables with initial data.

Usage:
    cd backend
    python -m scripts.seed_reference_data

Requirements:
    - PostgreSQL database must be running
    - DATABASE_URL must be set in .env
    - Tables must already exist (run migrations first)
"""

import asyncio
import sys
import os
from pathlib import Path

# Add backend to path for imports
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import text
from datetime import datetime
import uuid
import json

# Import data
from scripts.data.features import FEATURES, FeatureCategory
from scripts.data.plans import PLANS, QUOTAS
from scripts.data.addons import ADDONS
from scripts.data.specialties import SPECIALTIES
from scripts.data.sample_types import SAMPLE_TYPES
from scripts.data.lab_tests import LAB_TESTS, LabTestCategory, ParameterType


# =============================================================================
# DATABASE CONNECTION
# =============================================================================

def get_database_url():
    """Get database URL from environment, convert to async if needed."""
    url = os.getenv("DATABASE_URL")
    if not url:
        raise ValueError("DATABASE_URL not set in environment")
    
    # Convert postgresql:// to postgresql+asyncpg://
    if url.startswith("postgresql://") and "+asyncpg" not in url:
        url = url.replace("postgresql://", "postgresql+asyncpg://")
    
    return url


async def get_session():
    """Create async database session."""
    engine = create_async_engine(get_database_url(), echo=False)
    async_session = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False
    )
    return async_session(), engine


# =============================================================================
# SEED FUNCTIONS
# =============================================================================

async def seed_quotas(db: AsyncSession):
    """Seed catalog_quotas table."""
    print("📊 Seeding quotas...")
    
    for quota in QUOTAS:
        await db.execute(text("""
            INSERT INTO catalog_quotas (id, name, unit, description, default_value)
            VALUES (:id, :name, :unit, :description, :default_value)
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name,
                unit = EXCLUDED.unit,
                description = EXCLUDED.description,
                default_value = EXCLUDED.default_value
        """), quota)
    
    print(f"   ✅ {len(QUOTAS)} quotas seeded")


async def seed_features(db: AsyncSession):
    """Seed catalog_features table."""
    print("🧩 Seeding features...")
    
    for feature in FEATURES:
        await db.execute(text("""
            INSERT INTO catalog_features (id, name, category, is_core, description, created_at)
            VALUES (:id, :name, :category, :is_core, :description, :created_at)
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name,
                category = EXCLUDED.category,
                is_core = EXCLUDED.is_core,
                description = EXCLUDED.description
        """), {
            **feature,
            "category": feature["category"].value,
            "created_at": datetime.utcnow()
        })
    
    print(f"   ✅ {len(FEATURES)} features seeded")


async def seed_plans(db: AsyncSession):
    """Seed plans table and plan_feature_links."""
    print("💳 Seeding plans...")
    
    for plan in PLANS:
        # Insert plan - use CAST for jsonb
        quota_json = json.dumps(plan["quota_limits"])
        await db.execute(text("""
            INSERT INTO plans (id, name, description, price_cents, is_active, quota_limits)
            VALUES (:id, :name, :description, :price_cents, :is_active, CAST(:quota_limits AS jsonb))
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name,
                description = EXCLUDED.description,
                price_cents = EXCLUDED.price_cents,
                is_active = EXCLUDED.is_active,
                quota_limits = EXCLUDED.quota_limits
        """), {
            "id": plan["id"],
            "name": plan["name"],
            "description": plan["description"],
            "price_cents": plan["price_cents"],
            "is_active": plan["is_active"],
            "quota_limits": quota_json
        })
        
        # Insert plan-feature links
        for feature_id in plan["features"]:
            await db.execute(text("""
                INSERT INTO plan_feature_links (plan_id, feature_id)
                VALUES (:plan_id, :feature_id)
                ON CONFLICT DO NOTHING
            """), {"plan_id": plan["id"], "feature_id": feature_id})
    
    print(f"   ✅ {len(PLANS)} plans seeded with feature links")


async def seed_addons(db: AsyncSession):
    """Seed market_addons table and addon_feature_links."""
    print("🛒 Seeding add-ons...")
    
    for addon in ADDONS:
        # Insert addon - use CAST for jsonb
        bonus_json = json.dumps(addon["quota_bonuses"]) if addon["quota_bonuses"] else "{}"
        await db.execute(text("""
            INSERT INTO market_addons (id, name, description, price_cents, is_active, quota_bonuses)
            VALUES (:id, :name, :description, :price_cents, :is_active, CAST(:quota_bonuses AS jsonb))
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name,
                description = EXCLUDED.description,
                price_cents = EXCLUDED.price_cents,
                is_active = EXCLUDED.is_active,
                quota_bonuses = EXCLUDED.quota_bonuses
        """), {
            "id": addon["id"],
            "name": addon["name"],
            "description": addon["description"],
            "price_cents": addon["price_cents"],
            "is_active": addon["is_active"],
            "quota_bonuses": bonus_json
        })
        
        # Insert addon-feature links
        for feature_id in addon["features"]:
            await db.execute(text("""
                INSERT INTO addon_feature_links (addon_id, feature_id)
                VALUES (:addon_id, :feature_id)
                ON CONFLICT DO NOTHING
            """), {"addon_id": addon["id"], "feature_id": feature_id})
    
    print(f"   ✅ {len(ADDONS)} add-ons seeded with feature links")


async def seed_specialties(db: AsyncSession):
    """Seed ref_specialties table."""
    print("🏥 Seeding specialties...")
    
    for specialty in SPECIALTIES:
        await db.execute(text("""
            INSERT INTO ref_specialties (id, code, name, name_en, icon, color, default_duration_minutes, is_active, created_at)
            VALUES (:id, :code, :name, :name_en, :icon, :color, :default_duration_minutes, true, :created_at)
            ON CONFLICT (code) DO UPDATE SET
                name = EXCLUDED.name,
                name_en = EXCLUDED.name_en,
                icon = EXCLUDED.icon,
                color = EXCLUDED.color,
                default_duration_minutes = EXCLUDED.default_duration_minutes
        """), {
            **specialty,
            "id": str(uuid.uuid4()),
            "created_at": datetime.utcnow()
        })
    
    print(f"   ✅ {len(SPECIALTIES)} specialties seeded")


async def seed_sample_types(db: AsyncSession):
    """Seed ref_sample_types table."""
    print("🧪 Seeding sample types...")
    
    for sample_type in SAMPLE_TYPES:
        await db.execute(text("""
            INSERT INTO ref_sample_types (id, code, name, name_en, description, collection_instructions, 
                handling_requirements, container_type, container_color, stability_hours, requires_fasting, is_active)
            VALUES (:id, :code, :name, :name_en, :description, :collection_instructions, 
                :handling_requirements, :container_type, :container_color, :stability_hours, :requires_fasting, true)
            ON CONFLICT (code) DO UPDATE SET
                name = EXCLUDED.name,
                name_en = EXCLUDED.name_en,
                description = EXCLUDED.description,
                collection_instructions = EXCLUDED.collection_instructions,
                handling_requirements = EXCLUDED.handling_requirements,
                container_type = EXCLUDED.container_type,
                container_color = EXCLUDED.container_color,
                stability_hours = EXCLUDED.stability_hours,
                requires_fasting = EXCLUDED.requires_fasting
        """), {
            **sample_type,
            "id": str(uuid.uuid4()),
        })
    
    print(f"   ✅ {len(SAMPLE_TYPES)} sample types seeded")


async def seed_lab_tests(db: AsyncSession):
    """Seed ref_lab_test_catalog and ref_lab_test_parameters tables."""
    print("🔬 Seeding lab test catalog...")
    
    total_params = 0
    
    for test in LAB_TESTS:
        test_id = str(uuid.uuid4())
        
        # Get sample type ID
        result = await db.execute(text("""
            SELECT id FROM ref_sample_types WHERE code = :code
        """), {"code": test["sample_type_code"]})
        sample_type_row = result.fetchone()
        sample_type_id = sample_type_row[0] if sample_type_row else None
        
        # Insert test
        await db.execute(text("""
            INSERT INTO ref_lab_test_catalog (id, test_code, test_name, test_name_en, category, 
                sample_type_id, loinc_code, turnaround_hours, price_cents, requires_fasting, 
                is_panel, is_active, created_at)
            VALUES (:id, :test_code, :test_name, :test_name_en, :category, 
                :sample_type_id, :loinc_code, :turnaround_hours, :price_cents, :requires_fasting, 
                :is_panel, true, :created_at)
            ON CONFLICT (test_code) DO UPDATE SET
                test_name = EXCLUDED.test_name,
                test_name_en = EXCLUDED.test_name_en,
                category = EXCLUDED.category,
                sample_type_id = EXCLUDED.sample_type_id,
                loinc_code = EXCLUDED.loinc_code,
                turnaround_hours = EXCLUDED.turnaround_hours,
                price_cents = EXCLUDED.price_cents,
                requires_fasting = EXCLUDED.requires_fasting,
                is_panel = EXCLUDED.is_panel
            RETURNING id
        """), {
            "id": test_id,
            "test_code": test["test_code"],
            "test_name": test["test_name"],
            "test_name_en": test["test_name_en"],
            "category": test["category"].value,
            "sample_type_id": sample_type_id,
            "loinc_code": test["loinc_code"],
            "turnaround_hours": test["turnaround_hours"],
            "price_cents": test["price_cents"],
            "requires_fasting": test["requires_fasting"],
            "is_panel": test["is_panel"],
            "created_at": datetime.utcnow()
        })
        
        # Get actual test_id after upsert
        result = await db.execute(text("""
            SELECT id FROM ref_lab_test_catalog WHERE test_code = :test_code
        """), {"test_code": test["test_code"]})
        actual_test_id = result.fetchone()[0]
        
        # Insert parameters
        for i, param in enumerate(test["parameters"]):
            await db.execute(text("""
                INSERT INTO ref_lab_test_parameters (id, test_id, parameter_code, parameter_name, 
                    loinc_code, value_type, unit, ref_range_min_male, ref_range_max_male, 
                    ref_range_min_female, ref_range_max_female, critical_low, critical_high, 
                    sort_order, is_reportable)
                VALUES (:id, :test_id, :parameter_code, :parameter_name, 
                    :loinc_code, :value_type, :unit, :ref_range_min_male, :ref_range_max_male, 
                    :ref_range_min_female, :ref_range_max_female, :critical_low, :critical_high, 
                    :sort_order, true)
                ON CONFLICT (test_id, parameter_code) DO UPDATE SET
                    parameter_name = EXCLUDED.parameter_name,
                    loinc_code = EXCLUDED.loinc_code,
                    value_type = EXCLUDED.value_type,
                    unit = EXCLUDED.unit,
                    ref_range_min_male = EXCLUDED.ref_range_min_male,
                    ref_range_max_male = EXCLUDED.ref_range_max_male,
                    ref_range_min_female = EXCLUDED.ref_range_min_female,
                    ref_range_max_female = EXCLUDED.ref_range_max_female,
                    critical_low = EXCLUDED.critical_low,
                    critical_high = EXCLUDED.critical_high
            """), {
                "id": str(uuid.uuid4()),
                "test_id": actual_test_id,
                "parameter_code": param["code"],
                "parameter_name": param["name"],
                "loinc_code": param["loinc"],
                "value_type": param["value_type"].value,
                "unit": param.get("unit"),
                "ref_range_min_male": param.get("ref_min_m"),
                "ref_range_max_male": param.get("ref_max_m"),
                "ref_range_min_female": param.get("ref_min_f"),
                "ref_range_max_female": param.get("ref_max_f"),
                "critical_low": param.get("critical_low"),
                "critical_high": param.get("critical_high"),
                "sort_order": i + 1,
            })
            total_params += 1
    
    print(f"   ✅ {len(LAB_TESTS)} tests + {total_params} parameters seeded")


# =============================================================================
# MAIN
# =============================================================================

async def main():
    """Main seeding function."""
    print("=" * 60)
    print("🌱 HospiGlobal - Database Seeding")
    print("=" * 60)
    
    try:
        db, engine = await get_session()
        
        async with db:
            # Seed in order (respecting foreign keys)
            await seed_quotas(db)
            await seed_features(db)
            await seed_plans(db)
            await seed_addons(db)
            await seed_specialties(db)
            await seed_sample_types(db)
            await seed_lab_tests(db)
            
            # Commit all changes
            await db.commit()
        
        await engine.dispose()
        
        print("=" * 60)
        print("✅ All reference data seeded successfully!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
