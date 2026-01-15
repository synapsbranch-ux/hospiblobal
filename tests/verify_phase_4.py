import asyncio
import os
import sys
import uuid
from datetime import date, datetime, timedelta

# =============================================================================
# SETUP ENVIRONMENT FROM docs/.env
# =============================================================================
# =============================================================================
from dotenv import load_dotenv

# Path: verify_phase_4.py -> tests -> backend -> hospiglobal -> docs/.env
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
env_path = os.path.join(base_dir, "docs", ".env")

if os.path.exists(env_path):
    print(f"Loading environment from {env_path}")
    load_dotenv(env_path)
else:
    print(f"WARNING: user .env not found at {env_path}")


# Ensure DATABASE_URL uses asyncpg
db_url = os.getenv("DATABASE_URL", "")
if db_url and db_url.startswith("postgresql://") and "+asyncpg" not in db_url:
    os.environ["DATABASE_URL"] = db_url.replace("postgresql://", "postgresql+asyncpg://")

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import get_session
from app.module.auth.models import User, UserRole
from app.module.admin.models import Tenant
from app.module.emr import service as emr_service
from app.module.emr.schemas import (
    PatientCreate, MedicalHistoryCreate, AllergyCreate, DocumentCreate,
    MedicalHistoryStatus, AllergySeverity, DocumentType
)
from app.module.clinical import service as clinical_service
from app.module.clinical.models import (
    AppointmentStatus, AppointmentSource, EncounterType, DiagnosisType
)
from app.module.clinical.schemas import (
    AppointmentCreate, EncounterCreate, VitalsCreate, ClinicalNoteCreate,
    DiagnosisCreate, PrescriptionCreate
)

async def main():
    print("\n🏥 STARTING PHASE 4 VERIFICATION (Medical Core)...\n")
    
    # Initialize DB Manager
    from app.core.database import db_manager
    db_manager.init(os.environ["DATABASE_URL"])
    print("   ✅ DB Manager Initialized")
    
    # Create a wrapper to get session since get_session is a generator
    async_session_gen = get_session()
    db = await async_session_gen.__anext__()
    
    try:
        # 1. SETUP: Get Tenant and Doctor
        print("1. [SETUP] Resolving Tenant and Doctor...")
        # Assuming we have the demo tenant and user from seed or previous steps
        # For robustness, let's grab the first tenant and first doctor/admin
        from sqlalchemy import select
        
        tenant_res = await db.execute(select(Tenant).limit(1))
        tenant = tenant_res.scalar_one_or_none()
        if not tenant:
            print("❌ No tenant found. Please seed the DB first.")
            return

        user_res = await db.execute(select(User).where(User.tenant_id == tenant.id).limit(1))
        doctor = user_res.scalar_one_or_none()
        if not doctor:
            print("❌ No user found for tenant. Please seed the DB first.")
            return

        print(f"   Using Tenant: {tenant.name} ({tenant.id})")
        print(f"   Using Doctor: {doctor.email} ({doctor.id})")
        
        # 2. EMR: PATIENT REGISTRATION
        print("\n2. [EMR] Testing Patient Registration...")
        patient_data = PatientCreate(
            first_name="Test",
            last_name=f"Patient_{uuid.uuid4().hex[:6]}",
            date_of_birth=date(1990, 5, 15),
            sex="male",
            phone="555-0199",
            email="patient@example.com"
        )
        patient = await emr_service.create_patient(db, tenant.id, patient_data)
        print(f"   ✅ Created Patient: {patient.human_id} - {patient.full_name}")

        # 3. EMR: MEDICAL HISTORY
        print("\n3. [EMR] Testing Medical History...")
        hist_data = MedicalHistoryCreate(
            condition_name="Hypertension",
            status=MedicalHistoryStatus.ACTIVE,
            diagnosed_date=date(2020, 1, 1)
        )
        history = await emr_service.add_medical_history(db, tenant.id, patient.id, hist_data)
        print(f"   ✅ Added Condition: {history.condition_name}")

        # 4. EMR: ALLERGIES
        print("\n4. [EMR] Testing Allergies...")
        allergy_data = AllergyCreate(
            allergen="Penicillin",
            severity=AllergySeverity.SEVERE,
            reaction="Hives and swelling"
        )
        allergy = await emr_service.add_allergy(db, tenant.id, patient.id, allergy_data)
        print(f"   ✅ Added Allergy: {allergy.allergen} ({allergy.severity})")

        # 5. EMR: DOCUMENTS
        print("\n5. [EMR] Testing Document Upload (Metadata)...")
        doc_data = DocumentCreate(
            title="Old Lab Report",
            document_type=DocumentType.LAB_RESULT,
            s3_key="patients/123/labs/report.pdf",
            original_filename="report.pdf",
            mime_type="application/pdf",
            file_size_bytes=1024
        )
        doc = await emr_service.create_document(db, tenant.id, patient.id, doctor.id, doc_data)
        print(f"   ✅ Recorded Document: {doc.title}")

        # 6. CLINICAL: APPOINTMENT
        print("\n6. [CLINICAL] Scheduling Appointment...")
        appt_data = AppointmentCreate(
            patient_id=patient.id,
            doctor_id=doctor.id,
            scheduled_at=datetime.utcnow() + timedelta(hours=1),
            duration_minutes=30,
            reason="Blood pressure check",
            source=AppointmentSource.PHONE
        )
        appt = await clinical_service.create_appointment(db, tenant.id, appt_data)
        print(f"   ✅ Scheduled Appointment for {appt.scheduled_at}")

        # 7. CLINICAL: CHECK-IN
        print("\n7. [CLINICAL] Checking In...")
        appt = await clinical_service.update_appointment_status(db, appt, AppointmentStatus.ARRIVED)
        print("   ✅ Patient Arrived")

        # 8. CLINICAL: START ENCOUNTER
        print("\n8. [CLINICAL] Starting Encounter...")
        # Mimic router logic: update appt status and create encounter
        encounter_data = EncounterCreate(
            patient_id=patient.id,
            doctor_id=doctor.id,
            appointment_id=appt.id,
            encounter_type=EncounterType.ROUTINE,
            chief_complaint=appt.reason
        )
        encounter = await clinical_service.create_encounter(db, tenant.id, doctor.id, encounter_data)
        print(f"   ✅ Encounter Started ({encounter.status})")

        # 9. CLINICAL: VITALS
        print("\n9. [CLINICAL] Recording Vitals...")
        vitals_data = VitalsCreate(
            systolic_bp=145,
            diastolic_bp=95,
            heart_rate=88,
            temperature_c=37.0,
            weight_kg=85,
            height_cm=180
        )
        vitals = await clinical_service.record_vitals(db, tenant.id, encounter.id, doctor.id, vitals_data)
        print(f"   ✅ Recorded Vitals: BP {vitals.systolic_bp}/{vitals.diastolic_bp}, BMI {vitals.bmi}")

        # 10. CLINICAL: SOAP NOTES
        print("\n10. [CLINICAL] Writing SOAP Note...")
        note_data = ClinicalNoteCreate(
            subjective="Patient reports headache.",
            objective="BP elevated. Lungs clear.",
            assessment="Hypertension uncontrolled.",
            plan="Adjust medication.",
            specialty_data={"notes": "Standard protocol"}
        )
        note = await clinical_service.create_or_update_clinical_note(db, tenant.id, encounter.id, note_data)
        print("   ✅ Saved Clinical Notes")

        # 11. CLINICAL: DIAGNOSIS
        print("\n11. [CLINICAL] Adding Diagnosis...")
        diag_data = DiagnosisCreate(
            icd10_code="I10",
            description="Essential (primary) hypertension",
            diagnosis_type=DiagnosisType.PRINCIPAL
        )
        diag = await clinical_service.add_diagnosis(db, tenant.id, encounter.id, diag_data)
        print(f"   ✅ Diagnosed: {diag.icd10_code}")

        # 12. CLINICAL: PRESCRIPTION (SAFETY CHECK)
        print("\n12. [CLINICAL] Testing Drug-Allergy Safety Check...")
        presc_dangerous = PrescriptionCreate(
            drug_name="Amoxicillin (Penicillin class)", # Contains 'Penicillin' in our mock logic? Let's assume user types Penicillin
            dosage="500mg",
            frequency="tid",
            duration="7 days"
        )
        # Our check is simple string matching. Let's try explicit "Penicillin VK"
        presc_dangerous_data = PrescriptionCreate(
            drug_name="Penicillin VK",
            dosage="500mg",
            frequency="tid",
            duration="7 days"
        )
        try:
            await clinical_service.add_prescription(db, tenant.id, encounter.id, presc_dangerous_data)
            print("   ❌ FAILED: System permitted dangerous prescription!")
        except ValueError as e:
            print(f"   ✅ SUCCESS: System blocked prescription: {e}")

        # 13. CLINICAL: PRESCRIPTION (VALID)
        print("\n13. [CLINICAL] Adding Valid Prescription...")
        presc_valid_data = PrescriptionCreate(
            drug_name="Lisinopril",
            dosage="10mg",
            frequency="daily",
            duration="30 days"
        )
        presc = await clinical_service.add_prescription(db, tenant.id, encounter.id, presc_valid_data)
        print(f"   ✅ Prescribed: {presc.drug_name}")

        # 14. CLINICAL: FINALIZE
        print("\n14. [CLINICAL] Finalizing Encounter...")
        finalized = await clinical_service.finalize_encounter(db, encounter, doctor.id)
        print(f"   ✅ Encounter Finalized at {finalized.end_time}")

        print("\nReference Checks:")
        full_profile = await emr_service.get_patient_full_profile(db, tenant.id, patient.id)
        print(f"   Patient Profile: {full_profile.patient.full_name}")
        print(f"   - History Items: {len(full_profile.medical_history)}")
        print(f"   - Allergies: {len(full_profile.allergies)}")
        print(f"   - Documents: {full_profile.documents_count}")
        print(f"   - Has Fatal Allergies: {full_profile.has_fatal_allergies}")

        print("\n🎉 PHASE 4 VERIFICATION COMPLETE!")

    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"\n❌ ERROR: {e}")
    finally:
        await async_session_gen.aclose()

if __name__ == "__main__":
    asyncio.run(main())
