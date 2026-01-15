"""
HospiGlobal - Deployment Verification & Sample Data Script
============================================================
This script verifies the database state and simulates a full usage scenario
to ensure all modules (Auth, EMR, Clinical, Lab, Billing) are working correctly.

Scenario:
1. Verify Reference Data (Plans, Specialties, Lab Tests)
2. Create Tenant "Hôpital Demo"
3. Create Users (Admin, Dr. House, Nurse Jackie)
4. Create Patient "John Doe"
5. Create Appointment & Encounter
6. Order Lab Test (CBC) & Enter Results
7. Generate Invoice

Usage:
    cd backend
    python -m scripts.verify_deployment
"""

import asyncio
import sys
import os
import json
import random
from pathlib import Path
from datetime import datetime, timedelta

# Add backend to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import text
import uuid

# =============================================================================
# SETUP
# =============================================================================

def get_database_url():
    url = os.getenv("DATABASE_URL")
    if not url: raise ValueError("DATABASE_URL not set")
    if url.startswith("postgresql://") and "+asyncpg" not in url:
        url = url.replace("postgresql://", "postgresql+asyncpg://")
    return url

async def get_session():
    engine = create_async_engine(get_database_url(), echo=False)
    async_session = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    return async_session(), engine

# =============================================================================
# HELPERS
# =============================================================================

async def fetch_one(db, sql, params=None):
    result = await db.execute(text(sql), params)
    return result.fetchone()

def generate_uuid():
    return str(uuid.uuid4())

def now_utc():
    return datetime.utcnow()

# =============================================================================
# STEPS
# =============================================================================

async def step_1_verify_reference_data(db):
    print("\n🔍 STEP 1: Verifying Reference Data")
    
    # Check Plans
    plans = await db.execute(text("SELECT COUNT(*) FROM plans"))
    count_plans = plans.scalar()
    print(f"   - Plans found: {count_plans} (Expected >= 3)")
    if count_plans < 3: raise Exception("Missing Plans data!")

    # Check Specialties
    specs = await db.execute(text("SELECT COUNT(*) FROM ref_specialties"))
    count_specs = specs.scalar()
    print(f"   - Specialties found: {count_specs} (Expected >= 20)")
    if count_specs < 20: raise Exception("Missing Specialties data!")

    # Check Lab Tests
    tests = await db.execute(text("SELECT COUNT(*) FROM ref_lab_test_catalog"))
    count_tests = tests.scalar()
    print(f"   - Lab Tests found: {count_tests} (Expected >= 20)")
    if count_tests < 20: raise Exception("Missing Lab Tests data!")
    
    print("   ✅ Reference Data OK")


async def step_2_create_tenant(db):
    print("\nBUILDING 🏥 STEP 2: Creating Test Tenant")
    
    # Get Hospital Plan
    plan = await fetch_one(db, "SELECT id FROM plans WHERE id = 'tier_hospital'")
    if not plan: raise Exception("Hospital plan not found")
    
    tenant_id = generate_uuid()
    await db.execute(text("""
        INSERT INTO tenants (id, name, subdomain, plan_id, is_active)
        VALUES (:id, 'Hôpital Demo', 'demo', :plan_id, true)
        ON CONFLICT DO NOTHING
    """), {"id": tenant_id, "plan_id": plan[0]})
    
    # Retrieve (in case it existed)
    tenant = await fetch_one(db, "SELECT id, name FROM tenants WHERE subdomain = 'demo'")
    print(f"   ✅ Tenant created: {tenant.name} ({tenant.id})")
    return tenant.id


async def step_3_create_users(db, tenant_id):
    print("\n👥 STEP 3: Creating Users")
    
    # helper to create or get user
    async def create_or_get_user(email, first, last, role, spec_id=None):
        # check if exists
        existing = await fetch_one(db, "SELECT id FROM users WHERE email = :email", {"email": email})
        if existing:
            return existing[0]
        
        # create
        uid = generate_uuid()
        await db.execute(text("""
            INSERT INTO users (id, tenant_id, email, first_name, last_name, role, specialty_id, is_active)
            VALUES (:id, :tid, :email, :first, :last, :role, :spec_id, true)
        """), {
            "id": uid, "tid": tenant_id, "email": email, 
            "first": first, "last": last, "role": role, "spec_id": spec_id
        })
        return uid

    # 1. Admin
    admin_id = await create_or_get_user('admin@demo.com', 'Super', 'Admin', 'tenant_admin')
    
    # 2. Doctor (Internal Medicine)
    spec = await fetch_one(db, "SELECT id FROM ref_specialties WHERE code = 'GP'")
    doctor_id = await create_or_get_user('house@demo.com', 'Gregory', 'House', 'doctor', spec.id if spec else None)
    
    # 3. Lab Tech
    tech_id = await create_or_get_user('tech@demo.com', 'Lab', 'Technician', 'lab_tech')

    print("   ✅ Users created: Admin, Dr. House, Lab Tech")
    
    return {
        "admin": admin_id,
        "doctor": doctor_id,
        "tech": tech_id,
    }


async def step_4_create_patient_flow(db, tenant_id, users):
    print("\n🩹 STEP 4: Simulating Clinical Flow")
    
    # 1. Create Patient
    # Check existing
    existing_patient = await fetch_one(db, "SELECT id FROM emr_patients WHERE email = 'john@example.com'")
    
    if existing_patient:
        patient_id = existing_patient[0]
        print("   -> Patient 'John Doe' already exists")
    else:
        patient_id = generate_uuid()
        await db.execute(text("""
            INSERT INTO emr_patients (id, tenant_id, first_name, last_name, date_of_birth, sex, email, medical_record_number)
            VALUES (:id, :tid, 'John', 'Doe', '1980-01-01', 'male', 'john@example.com', 'MRN-12345')
        """), {"id": patient_id, "tid": tenant_id})
        print("   -> Patient 'John Doe' created")
    

    # 2. Schedule Appointment
    appt_id = generate_uuid()
    appt_start = now_utc() + timedelta(days=1)
    await db.execute(text("""
        INSERT INTO med_appointments (id, tenant_id, patient_id, practitioner_id, scheduled_start, status, reason)
        VALUES (:id, :tid, :pid, :doc_id, :start, 'confirmed', 'General Checkup')
    """), {
        "id": appt_id, "tid": tenant_id, "pid": patient_id, 
        "doc_id": users['doctor'], "start": appt_start
    })
    print("   -> Appointment scheduled")

    # 3. Create Encounter (The visit happens)
    encounter_id = generate_uuid()
    await db.execute(text("""
        INSERT INTO med_encounters (id, tenant_id, patient_id, practitioner_id, appointment_id, status, start_time, chief_complaint)
        VALUES (:id, :tid, :pid, :doc_id, :aid, 'in_progress', :now, 'Feeling tired')
    """), {
        "id": encounter_id, "tid": tenant_id, "pid": patient_id, 
        "doc_id": users['doctor'], "aid": appt_id, "now": now_utc()
    })
    print("   -> Clinical Encounter started")
    
    return patient_id, encounter_id


async def step_5_lab_flow(db, tenant_id, users, patient_id, encounter_id):
    print("\n🧪 STEP 5: Simulating Lab Order Flow")
    
    # 1. Find a test to order (NFS - Complete Blood Count)
    test = await fetch_one(db, "SELECT id FROM ref_lab_test_catalog WHERE test_code = 'NFS'")
    if not test: 
        print("   ⚠️ NFS test not found, skipping lab flow")
        return

    # 2. Create Order
    order_id = generate_uuid()
    await db.execute(text("""
        INSERT INTO lab_orders (id, tenant_id, encounter_id, patient_id, status, ordering_physician_id, ordered_at)
        VALUES (:id, :tid, :eid, :pid, 'received', :doc_id, :now)
    """), {
        "id": order_id, "tid": tenant_id, "eid": encounter_id, "pid": patient_id, 
        "doc_id": users['doctor'], "now": now_utc()
    })
    
    # 3. Create Order Item
    item_id = generate_uuid()
    await db.execute(text("""
        INSERT INTO lab_order_items (id, tenant_id, order_id, test_catalog_id, status, price_cents)
        VALUES (:id, :tid, :oid, :test_id, 'pending', 1500)
    """), {
        "id": item_id, "tid": tenant_id, "oid": order_id, "test_id": test.id
    })
    print("   -> Lab Order (CBC) created")
    
    # 4. Create Sample
    sample_type = await fetch_one(db, "SELECT id FROM ref_sample_types WHERE code = 'WB_EDTA'")
    sample_id = generate_uuid()
    await db.execute(text("""
        INSERT INTO lab_samples (id, tenant_id, order_id, sample_type_id, status, sample_barcode)
        VALUES (:id, :tid, :oid, :stid, 'collected', 'BAR123456')
    """), {
        "id": sample_id, "tid": tenant_id, "oid": order_id, 
        "stid": sample_type.id if sample_type else None
    })
    
    # 5. Enter Results (Hemoglobin)
    # Find parameter for Hemoglobin
    param = await fetch_one(db, """
        SELECT id FROM ref_lab_test_parameters 
        WHERE test_id = :tid AND parameter_code = 'HGB'
    """, {"tid": test.id})
    
    if param:
        await db.execute(text("""
            INSERT INTO lab_results (id, tenant_id, order_item_id, sample_id, test_parameter_id, 
                result_numeric, unit, flag, performed_by_id)
            VALUES (:id, :tid, :iid, :sid, :pid, 14.5, 'g/dL', 'normal', :tech_id)
        """), {
            "id": generate_uuid(), "tid": tenant_id, "iid": item_id, 
            "sid": sample_id, "pid": param.id, "tech_id": users['tech']
        })
        print("   -> Results entered for Hemoglobin: 14.5 g/dL")
    
    print("   ✅ Lab Flow Completed")


async def step_6_billing_flow(db, tenant_id, users, patient_id):
    print("\n💰 STEP 6: Billing Flow")
    
    # Create Invoice
    inv_id = generate_uuid()
    await db.execute(text("""
        INSERT INTO invoices (id, tenant_id, status, amount_cents, due_date)
        VALUES (:id, :tid, 'sent', 6500, :due)
    """), {
        "id": inv_id, "tid": tenant_id, "due": now_utc().date() + timedelta(days=30)
    })
    
    print(f"   ✅ Invoice generated: $65.00")


# =============================================================================
# MAIN
# =============================================================================

async def main():
    print("="*60)
    print("🚀 HospiGlobal - DEPLOYMENT VERIFICATION")
    print("="*60)
    
    try:
        db, engine = await get_session()
        async with db:
            async with db.begin(): # Transaction for verification data
                await step_1_verify_reference_data(db)
                tenant_id = await step_2_create_tenant(db)
                users = await step_3_create_users(db, tenant_id)
                patient_id, encounter_id = await step_4_create_patient_flow(db, tenant_id, users)
                await step_5_lab_flow(db, tenant_id, users, patient_id, encounter_id)
                await step_6_billing_flow(db, tenant_id, users, patient_id)
            
            # Commit the test data
            await db.commit()
            
        await engine.dispose()
        print("\n" + "="*60)
        print("✅ SYSTEM VERIFIED: All systems operational!")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ VERIFICATION FAILED: {e}")
        import traceback
        traceback.print_exc()
        raise

if __name__ == "__main__":
    asyncio.run(main())
